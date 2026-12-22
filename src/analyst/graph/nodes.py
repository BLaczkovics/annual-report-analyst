"""The nodes of the main graph. Each one does one job and returns what it adds to the state."""

import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from fractions import Fraction

from analyst import quotes, verify
from analyst.calculations import Lines
from analyst.cite import inputs as sources
from analyst.compose import about_figures, about_text, below, plain, shown
from analyst.dates import months_beside_an_event, parts_of_a_year
from analyst.graph import prompts
from analyst.graph.routing import MAX_DRAFTS, open_task
from analyst.graph.state import State, Timing
from analyst.llm import LLM, Call, InvalidAnswer, Unavailable
from analyst.plans import (
    CalculationStep,
    ChangeStep,
    FactStep,
    Formula,
    NarrativeStep,
    Plan,
    RatioStep,
    Refusal,
    formula_for,
    in_words,
    inputs,
    plan_for,
    tasks,
)
from analyst.question import asks_for_nothing, companies, is_told
from analyst.rag.graph import Searcher
from analyst.settle import Reports, needs_lines, settle
from analyst.statements import name, statements
from analyst.store import Store
from analyst.tools import compute_ratio, explain_change, lookup_fact, search_reports, work_out
from analyst.types import (
    Answer,
    Calculation,
    Choice,
    Fact,
    Figure,
    Finding,
    Passage,
    Reading,
    SearchResult,
    StepResult,
    Writing,
)
from analyst.wording import stems

REFUSED: dict[Refusal, str] = {
    "no_question": "That is not a question I can look up.",
    "off_topic": "I cannot answer this from the reports I have.",
    "not_covered": "The reports I have do not cover {names}.",
    "no_company": "Please name the company. I have reports of {companies}.",
    "no_plan": "I could not split this question into steps. Please ask it in smaller parts.",
}
ABOUT = (
    " I answer questions about the annual reports of {companies}. They give figures for {years},"
    " and management's explanations for {report_years}. You can ask, for example: What were"
    " {company}'s total assets in {last}? How did {company}'s revenue change in {last}, and why?"
)
FULL_YEARS = (
    " The statements have full years and their last day only. So I looked up no figure for this"
    " question. Please ask for full years separately."
)
FULL = "Your question may ask for more than I looked up. Please ask for the rest separately."
IN_QUOTES = (
    "In quotation marks: the words of the report. My own sentence about them did not pass the"
    " checks."
)
REMOVED = "Part of the answer was left out, because it could not be supported by the reports."


def timed(node: Callable[[State], tuple[State, tuple[Call, ...]]]) -> Callable[[State], State]:
    """Add the duration of a node, and the part of it spent in the model, to the state."""

    def run(state: State) -> State:
        started = time.perf_counter()
        update, calls = node(state)
        seconds = time.perf_counter() - started
        model_seconds = sum(call.model_seconds for call in calls)
        return {**update, "timings": [Timing(node.__name__, seconds, model_seconds)]}

    return run


Key = tuple[str, str, int]


def _key(fact: Fact) -> Key:
    return fact.company, fact.key, fact.year


def _wanted(state: State) -> set[Key]:
    """The figures the question asks for, not only as an input of a ratio or a change."""
    changed = {
        _key(fact)
        for result in state.get("results", {}).values()
        for change in result.changes
        for fact in (change.old, change.new)
        if isinstance(fact, Fact)
    }
    wanted: set[Key] = set()
    for step in state["plan"].steps:
        if isinstance(step, FactStep):
            wanted |= inputs(step)
        elif isinstance(step, ChangeStep):  # if it has no result, the figure stands for itself
            wanted |= inputs(step) - changed
    return wanted


def asked(state: State) -> Iterator[tuple[StepResult, list[Figure]]]:
    """The results with the figures the answer is written about.

    Inputs that nobody asked for are left out: they would stand beside the ratio as if they were
    part of the answer.
    """
    wanted = _wanted(state)
    for result in state.get("results", {}).values():
        figures = [f for f in result.figures if not isinstance(f, Fact) or _key(f) in wanted]
        if figures or not result.facts:
            yield result, figures


def asked_for(state: State) -> list[Figure]:
    """The figures the answer is about, each one once."""
    found = [figure for _, figures in asked(state) for figure in figures]
    return [figure for n, figure in enumerate(found) if figure not in found[:n]]


def left_over(state: State) -> list[Fact]:
    """Inputs of a calculation that has no result. Code adds them under their own name."""
    results = state["results"].values()
    calculated = [f for r in results for f in r.figures if not isinstance(f, Fact)]
    shown = _wanted(state) | {_key(fact) for figure in calculated for fact in sources(figure)}
    return [fact for result in results for fact in result.facts if _key(fact) not in shown]


def _once(findings: Sequence[Finding]) -> list[Finding]:
    """Without those that repeat an earlier one. One row of a table can say two things."""
    kept: list[Finding] = []
    for finding in findings:
        if not any(
            _same_quote(finding, earlier)
            and verify.adds_nothing(finding.sentence, earlier.sentence, finding.quote)
            for earlier in kept
        ):
            kept.append(finding)
    return kept


def _same_quote(one: Finding, other: Finding) -> bool:
    return one.passage.id == other.passage.id and quotes.same_words(one.quote, other.quote)


def _corrects(second: Finding, first: Finding) -> bool:
    """The sentence takes the place of the wrong one: it speaks of the same thing."""
    is_true = quotes.is_quoted(first)
    if is_true and not _same_quote(first, second):
        return False
    name = stems(first.passage.company)
    one, other = (stems(finding.sentence) - name for finding in (first, second))
    enough = Fraction(1, 2) if is_true else Fraction(3, 4)
    return bool(one and other) and len(one & other) >= enough * min(len(one), len(other))


def _mended(first: Reading, second: Reading) -> Reading:
    """What was right in the first draft stays, and the second one adds what is right now.

    Nothing of the first draft is lost without a word. If a sentence is still wrong, its quote is
    shown, and if the quote is not in the report either, the user is told.
    """
    wrong = [finding for finding, _ in verify.wrong(first)]
    still_wrong = [finding for finding, _ in verify.wrong(second)]
    better = [finding for finding in second.findings if finding not in still_wrong]
    if second.stated == "no":
        better = []
    kept: list[Finding] = []
    left_out = False
    for finding in first.findings:
        corrected = [other for other in better if _corrects(other, finding)]
        if finding not in wrong or (quotes.is_quoted(finding) and not corrected):
            kept.append(finding)
        elif corrected:
            kept.append(corrected[0])
        else:
            left_out = True
    for finding in still_wrong:  # a new one, whose quote or removal has to be shown as well
        if not any(_same_quote(finding, other) for other in [*kept, *better]):
            if quotes.is_quoted(finding):
                kept.append(finding)
            else:
                left_out = True
    both = _once([*kept, *better])  # more than one draft may have, so that nothing right is lost
    if not both:
        return second.model_copy(update={"left_out": left_out})
    stated = "partly" if second.stated == "partly" else first.stated
    return Reading(stated=stated, not_stated=first.not_stated, findings=both, left_out=left_out)


def _finding(passages: Sequence[Passage], number: int, quote: str, sentence: str) -> Finding:
    """The model sometimes names another passage than the one it quotes."""
    named = passages[number - 1]
    for passage in [named, *passages]:
        finding = Finding(passage=passage, quote=quote, sentence=sentence)
        if quotes.is_quoted(finding):
            whole = quotes.whole_sentence(passage.text, quote)
            return finding.model_copy(update={"quote": whole})
    return Finding(passage=named, quote=quote, sentence=sentence)


class Nodes:
    def __init__(self, llm: LLM, store: Store, searcher: Searcher) -> None:
        self._llm = llm
        self._store = store
        self._searcher = searcher
        names = {who: {one.name: one.key for one in own} for who, own in store.lines.items()}
        self._lines = Lines(names, store.parts_of)

    def plan(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Split the question into steps, or refuse it with the reason."""
        question, store = state["question"], self._store
        calls: tuple[Call, ...] = ()
        if asks_for_nothing(question, store.companies):
            plan = Plan(refusal="no_question")
        else:
            prompt = prompts.plan(question, store.companies, store.years, store.report_years)
            allowed = companies(question, store.companies) or store.companies
            schema = plan_for(allowed, store.years, store.report_years)
            try:
                reply = self._llm.complete(prompt, schema)
                calls, formula = reply.calls, None
                if needs_lines(question, reply.value, self._lines):
                    formula, used = self._formula(question, allowed)
                    calls += used
                reports = Reports(store.years, store.reports, self._lines)
                plan = settle(question, reply.value, reports, formula)
            except InvalidAnswer as error:  # twice, the second time with the reason
                plan, calls = Plan(refusal="no_plan"), error.calls
        update: State = {"plan": plan, "tasks": tasks(plan.steps), "attempts": 0}
        if plan.refusal:
            update["answer"] = self._refuse(plan.refusal, plan.not_covered, question)
        return update, calls

    def _formula(
        self, question: str, companies: Sequence[str]
    ) -> tuple[Formula | None, tuple[Call, ...]]:
        """Let the model pick the lines of a calculation. It does not see their values."""
        lines = {company: self._store.lines[company] for company in companies}
        names = prompts.line_names(lines)
        try:
            prompt = prompts.formula(question, lines, self._store.years)
            reply = self._llm.complete(prompt, formula_for(names, self._store.years))
        except InvalidAnswer as error:  # then the text is searched
            return None, error.calls
        return reply.value, reply.calls

    def _refuse(
        self, reason: Refusal, not_covered: Sequence[str] = (), question: str = ""
    ) -> Answer:
        store = self._store
        own = prompts.names(store.companies)
        text = REFUSED[reason].format(names=prompts.names(not_covered), companies=own)
        if set(not_covered) & set(parts_of_a_year(question)):
            text += FULL_YEARS
        about = ABOUT.format(
            companies=own,
            years=prompts.names([str(year) for year in store.years]),
            report_years=prompts.names([str(year) for year in store.report_years]),
            company=store.companies[0],
            last=store.report_years[-1],
        )
        return Answer(text=text + about, refused=True)

    def facts(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Look up the figures of the next step. No model."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, FactStep)  # the routing made sure
        step = task.step
        result = lookup_fact(self._store, step.company, step.item, step.years)
        return {"results": {task.id: result}}, ()

    def calculate(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Work out a ratio, a change or a formula of the user. No model."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, RatioStep | ChangeStep | CalculationStep)
        step = task.step
        if isinstance(step, CalculationStep):
            others = [
                other
                for other in state["plan"].steps
                if isinstance(other, CalculationStep)
                and (other.company, in_words(other.terms)) == (step.company, in_words(step.terms))
                and other.years != step.years
            ]
            result = work_out(self._store, step, state["question"], others)
        elif isinstance(step, ChangeStep):
            result = explain_change(self._store, step.company, step.item, step.years)
        else:
            calculate = explain_change if step.change else compute_ratio
            result = calculate(self._store, step.company, step.name, step.years)
        return {"results": {task.id: result}}, ()

    def research(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Search the text of the reports. The module for it has a graph of its own."""
        task = open_task(state)
        assert task is not None and isinstance(task.step, NarrativeStep)
        # If the question also asks for a figure, a page about the figure would count as an answer.
        only_text = all(isinstance(step, NarrativeStep) for step in state["plan"].steps)
        question = state["question"] if only_text else ""
        result, calls = search_reports(self._searcher, question, task.step)
        return {"results": {task.id: result}}, calls

    def synthesise(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Let the model choose what to say about the figures, and quote the passages.

        If it cannot be used, the answer still has all figures and the pages that were found.
        """
        writing = state.get("draft", Writing())
        calls: list[Call] = []
        failed = ""
        try:
            if state["attempts"] == 0 and (figures := asked_for(state)):
                choice, used = self._choose(state, figures)
                writing = writing.model_copy(update={"choice": choice})
                calls += used
        except (InvalidAnswer, Unavailable) as error:
            failed = str(error)
            calls += error.calls if isinstance(error, InvalidAnswer) else ()
        readings = dict(writing.readings)
        for task, result in state.get("results", {}).items():
            search = result.search
            if not search or not search.found or search.failed:
                continue
            problems = verify.problems(readings[task]) if task in readings else {}
            if task in readings and not problems:
                continue  # nothing to write again
            try:
                reading, used = self._read(state["question"], search, problems)
                calls += used
                readings[task] = _mended(readings[task], reading) if problems else reading
            except (InvalidAnswer, Unavailable) as error:
                failed = str(error)
                calls += error.calls if isinstance(error, InvalidAnswer) else ()
        draft = writing.model_copy(update={"readings": readings, "failed": failed})
        return {"draft": draft, "attempts": state["attempts"] + 1}, tuple(calls)

    def _choose(self, state: State, figures: Sequence[Figure]) -> tuple[Choice, tuple[Call, ...]]:
        question = state["question"]
        possible = statements(figures, question)
        if not possible and all(isinstance(f, Calculation) and f.signs for f in figures):
            return Choice(), ()  # worked out for this very question
        topics = [step.topic for step in state["plan"].steps if isinstance(step, NarrativeStep)]
        reply = self._llm.complete(
            prompts.choose(question, figures, possible, topics),
            prompts.choice_for(len(figures), len(possible)),
        )
        found = reply.value.model_dump()
        other = [name(f) for n, f in enumerate(figures, 1) if found[f"figure_{n}"] != "asked for"]
        chosen = dict.fromkeys(possible[number - 1] for number in found.get("statements", []))
        choice = Choice(
            quantity=found["quantity"],
            other=list(dict.fromkeys(other)),
            statements=list(chosen),
        )
        return choice, reply.calls

    def _read(
        self, question: str, search: SearchResult, problems: Mapping[str, str]
    ) -> tuple[Reading, tuple[Call, ...]]:
        passages = search.found
        reply = self._llm.complete(
            prompts.read(question, search.topic, search.company, passages, problems),
            prompts.reading_for(len(passages)),
        )
        found = reply.value.model_dump()
        findings = [
            _finding(
                passages,
                int(one["passage"].removeprefix("passage_")),
                one["quote"],
                one["sentence"],
            )
            for one in found["findings"]
        ]
        # The right ones first, so that a wrong one cannot take the place of its repetition.
        right = [finding for finding in findings if not verify.problem(finding)]
        wrong = [finding for finding in findings if finding not in right]
        return Reading(
            stated=found["stated"], not_stated=found["not_stated"], findings=_once(right + wrong)
        ), reply.calls

    def verify(self, state: State) -> tuple[State, tuple[Call, ...]]:
        """Check what the model wrote, then put the answer together. No model."""
        draft = state["draft"]
        problems: dict[str, str] = {}
        for reading in draft.readings.values():
            problems |= verify.problems(reading)
        if problems and state["attempts"] < MAX_DRAFTS:
            return {"problems": problems}, ()

        results, plan = state["results"], state["plan"]
        figures, added = asked_for(state), left_over(state)
        parts = [*about_figures(state["question"], figures, added, draft.choice)]
        findings: list[Finding] = []
        removed = in_quotes = False
        relevant = [result for result, _ in asked(state)]
        for task, result in results.items():
            if result.search and task in draft.readings:
                reading = draft.readings[task]
                if reading.stated == "no":  # only the words of the report, not of the model
                    close: list[Finding] = []
                    for one in filter(quotes.is_quoted, reading.findings):
                        if not any(_same_quote(one, earlier) for earlier in close):
                            close.append(shown(one))
                    only = reading.model_copy(update={"findings": close})
                    parts += about_text(result.search, only)
                    findings += close
                    removed = removed or reading.left_out
                    continue
                wrong = [finding for finding, _ in verify.wrong(reading)]
                kept = [
                    shown(f) if f in wrong else f
                    for f in reading.findings
                    if f not in wrong or quotes.is_quoted(f)
                ]
                in_quotes = in_quotes or any(quotes.is_quoted(f) for f in wrong)
                removed = removed or reading.left_out or len(kept) < len(reading.findings)
                parts += about_text(result.search, reading.model_copy(update={"findings": kept}))
                findings += kept
                if kept:
                    continue
            if result in relevant:  # nobody asked for the inputs of a ratio
                parts += map(plain, result.notes)
        if in_quotes:
            parts.append(IN_QUOTES)
        if removed:
            parts.append(REMOVED)
        parts += [plain(error) for result in results.values() for error in result.errors]
        searched = [p.text for r in results.values() if r.search for p in r.search.found]
        question, latest = state["question"], max(self._store.years)
        missing = [n for n in plan.not_covered if not is_told(n, question, searched, latest)]
        missing += [line for result in results.values() for line in result.missing]
        if missing:
            reason = FULL_YEARS if {*missing} & {*parts_of_a_year(question)} else ""
            parts.append(plain(f"Not in the reports I have: {'; '.join(missing)}.{reason}"))
        if figures and (months := months_beside_an_event(question)):
            parts.append(
                f"The figures are for full years and their last day, not for {' or '.join(months)}."
            )
        if plan.full:
            parts.append(FULL)
        parts += below([*figures, *added])
        text = "\n\n".join(dict.fromkeys(parts))
        answer = Answer(text=text, figures=[*figures, *added], findings=findings)
        return {"problems": problems, "answer": answer}, ()
