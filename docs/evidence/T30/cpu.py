"""Three questions with the models on the processor alone, asked one after the other."""

import time

from analyst.config import Settings
from analyst.graph.build import Analyst
from analyst.llm import LLM
from analyst.store import Store

QUESTIONS = {
    "figure": "What were MOL's total assets in 2025?",
    "change": "How did MOL's operating profit change in 2025?",
    "reason": "How did MVM's revenue change in 2025, and what does management give as the reason?",
}

settings = Settings.from_env()
llm = LLM(settings)
started = time.perf_counter()
llm.load()
print(f"models loaded after {time.perf_counter() - started:.0f} s", flush=True)
for model in llm.states():
    print(f"  {model.name}: {model.gpu_share:.0%} on a graphics card", flush=True)
analyst = Analyst(llm, Store(settings.database))
for kind, question in QUESTIONS.items():
    started = time.perf_counter()
    state = analyst.answer(question)
    seconds = time.perf_counter() - started
    steps = ", ".join(f"{step.node} {step.seconds:.0f}" for step in state["timings"])
    print(f"{kind}: {seconds:.0f} s ({steps})\n  {question}", flush=True)
    print(f"  {state['answer'].text.splitlines()[0]}", flush=True)
