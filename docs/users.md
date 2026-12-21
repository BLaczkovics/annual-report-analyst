# Users and existing tools

Who this is for, how they work today, which tools they have, and what that changes here. Desk research of 17 December 2026: published studies, surveys, reviews and vendor pages. **No user was interviewed, so the two users below are assumptions.**

## Who it is for

**Main user: a credit analyst in a small team.** Assesses companies from their annual reports, many of them private companies that publish only a PDF. Writes a credit note and has to defend every figure in it. Documents may be confidential, so sending them to an outside service can be a problem.

**Second user: an auditor who reviews the plausibility of figures.** Compares them with the year before and with similar companies [1], asks what explains a change, and has to leave a trail that someone else can follow.

Both ask the same kind of question: *what changed, what explains it, and where does it say so?*

**Not for:** investment recommendations, share prices, forecasts, or screening hundreds of companies.

## What changes for them

| Step | Today | With this product |
|---|---|---|
| Get the figures | find the line in the PDF, type it into a spreadsheet | ask for it, or download it as a spreadsheet (UI-6) |
| Compare years | notice by hand that last year's figure was changed later | both values are shown, marked `restated` |
| Calculate ratios, sums and shares | own formulas | calculated by code, formula and inputs shown (TL-2, TL-6) |
| Explain a change | read the commentary and match it with the figures | parts of the result sorted by effect (TL-5), next to the passages that give reasons |
| Check | go back to the PDF for each figure | page, status and the sums it passed stand next to the figure |
| Judge | the analyst | **still the analyst** |

## What the sources say

1. **Figures come first, and about half of the work is out of reach.** A study sorted 4,964 statements from 72 equity research reports [2]. 48% could be found in the companies' own reports, and four out of five of those were numbers. The rest needs market data or judgement. The study covers equity analysts; we found none for credit analysts.
2. **Comparing matters more than looking up.** In a set of 565 questions written by financial analysts, 220 are about comparisons and trends and 188 about ratios [3].
3. **Being able to check is worth as much as being right.** Among 270 finance chiefs, 75% named missing auditability as a reason not to trust such tools fully, and 71% named accuracy. Their teams spend 26% of the week checking or correcting output [4]. A software vendor published this survey.
4. **Sources and checks build trust, speed does not.** More than 100 decision-makers in UK finance were asked what gives them the most confidence: 32% chose a system that names its sources, 30% built-in error checking, 25% human oversight, 9% sophisticated language and 5% speed. Half named invented facts or wrong numbers as their main concern [8]. This was a live poll at the event of a company that sells such a system.
5. **Analysts read for changes.** A training institute describes starting with the risk factors and comparing their wording with the year before, then management's explanations, then the statements [5].
6. **Auditors cross-reference, add up and compare with last year, and tables are where their tool fails them.** This comes from the 25 reviews of DataSnipper shown first on Capterra [11]. Three value comparing with prior-year figures or with another version of the statements. Five say that tables are read wrongly or incompletely; a supervisor describes a line missed where a table continues on the next page. A proofreader misses a view of the arithmetic checks that an update removed.

7. **The small team is the gap.** The two large research tools are praised for speed and for sources one can open, and criticised for price and for being hard to learn [6, 7]. That fits our main user, but it is weak evidence: most reviewers were invited or rewarded by the review site, and only a few of the 20 work in finance.

## Existing tools

We have not used these products. *Claimed* means that the vendor says so.

| Tool | Made for | Worth borrowing | Where it leaves a gap |
|---|---|---|---|
| AlphaSense | searching and questioning large collections of documents | answers linked to the sentence they come from | 9 of the 10 reviews shown first say that it takes time to learn or overwhelms new users. Three call it expensive. Two still check against the source or met invented facts [6] |
| Hebbia | the same, as a table: one row for each document, one column for each question | one click on a cell opens the passage in the PDF, and the sources stay in the Excel export | 6 of the 10 reviews shown first call it too expensive for small teams, 8 mention the time to learn it. Three still check its output by hand, and one reports wrong details from scanned or untidy tables [7] |
| Bloomberg document search | users of its terminal | source named with each answer (claimed) [9] | needs the terminal |
| NotebookLM | anyone with their own documents | answers only from the documents one adds | one reviewer criticises that it hides the PDF page and cannot show its tables and pictures [10] |
| DataSnipper | auditors who match figures with documents in Excel | cross-references and an audit trail next to the figures, inside Excel | tables read wrongly, and Excel slow or unstable with many files [11]. Links to the wrong page when a number occurs more than once [13] |
| Kepler | financial research | the model writes a reference, and code supplies the number [12] | no independent test found |

Writing references instead of numbers is therefore **not our invention**. What we can offer is narrower: it runs on one's own computer, every figure shows which sums it passed, and its errors are measured and published. The other tools cover far more documents and companies. The list is a selection, not a complete market overview.

## What we change

| Change | Because of | Where |
|---|---|---|
| The picture of the cited table is no longer optional, and no longer among the first things to be cut | 3, 4, 7, NotebookLM | UI-5, T23 |
| Each source links to the page in the original PDF | 3, 4, 7 | UI-7, T23 |
| The empty page says which companies and years it knows, shows one example for each kind of question, and says what it cannot answer | 1, 7 | UI-8, T23 |
| We measure how long a person needs to check a figure, with the product and with the PDF alone | 3, 4 | EV-10, T25 |
| What changed in the risk section since last year | 5 | `improvements.md`, takes longer |

**What the timing showed:** for single figures from the statements, one person was about as fast with the PDF alone ([evaluation](evaluation.md#checking-time)). So saving time on such figures is not proven.

Already planned, and supported by what we found: the spreadsheet (UI-6), both values of a restated figure, the parts behind a change (TL-5), and the sums shown under each figure. Those sums also catch what finding 6 describes: a missing line no longer adds up.

## What would prove us wrong

One conversation with a real credit analyst or auditor. Three questions matter most: When did you last type figures from a PDF? What do you do before you trust a figure somebody gives you? What would stop you from using this?

## Sources

Marked *(summary)*: the page could not be opened, or we read only what a search engine reported about it. Those statements are weaker.

1. [ISA 520, Analytical procedures](https://is.muni.cz/el/econ/podzim2016/MPF_AAUD/um/60366355/ISA_520.pdf?lang=en) *(summary)*
2. [Pop and Spörer, questions answered in equity research reports](https://arxiv.org/pdf/2407.18327), table II
3. [SECQUE, a benchmark of financial analysis questions](https://arxiv.org/html/2504.04596v1), table 2
4. [CPA Practice Advisor, 7 October 2026, on a survey by Datarails](https://cpapracticeadvisor.com/2026/10/07/fact-checking-ai-is-taking-up-more-of-cfos-and-finance-teams-time/191230)
5. [New York Institute of Finance, reading a 10-K](https://info.nyif.com/blog/how-to-read-a-10-k/)
6. [G2, AlphaSense reviews](https://www.g2.com/products/alphasense/reviews), 10 of 369, read on 17 December 2026
7. [G2, Hebbia reviews](https://www.g2.com/products/hebbia-ai-2026-02-24/reviews), 10 of 84, read on 17 December 2026
8. [Bloomberg, survey of UK finance leaders, 21 April 2026](https://www.bloomberg.com/professional/insights/press-announcement/bloomberg-survey-uk-finance-leaders-say-inaccurate-outputs-are-the-biggest-barrier-to-ai-adoption/)
9. [Bloomberg, document search](https://www.bloomberg.com/professional/solutions/ai/document-search-and-analysis) *(summary)*
10. [Android Authority, October 2025, one author's opinion](https://www.androidauthority.com/notebooklm-lacks-crucial-feature-3603778/)
11. [Capterra, DataSnipper reviews](https://www.capterra.com/p/10002513/DataSnipper/reviews/), 25 of 132, read on 17 December 2026. Most are from 2023
12. [Talk by the founder of Kepler](https://ai.engineer/talks/Tt2kX2sgQio-kepler-built-verifiable-ai-financial-services), written summary
13. [GetApp, DataSnipper reviews](https://www.getapp.com/security-software/a/datasnipper/) *(summary)*
