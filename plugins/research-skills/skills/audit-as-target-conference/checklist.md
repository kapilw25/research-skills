# The checklist: every row gets PASS or FAIL with page and line

Used by the fresh reviewer agent (`conference-reviewer`) and by `print_reject_table.py`. The rows are conference-neutral. Where a row
needs a fact of the target conference (page limit, template, required statements, anonymity, link and supplement rules, scale), the
session reads it from the profile (`conferences.<name>`) or gathers it from the official call at run time and puts it in the reviewer's
brief. A row without evidence is a FAIL.

Legend: 🚪 desk reject · 👁️ legibility · 🧭 contribution · 🧪 benchmark validity · 📊 experiments · 📦 release · ⚖️ ethics · ✍️ writing.
Source ids are listed at the bottom; CALL is the target conference's own call, read at run time.

### 🚪 Desk reject and format (any FAIL here ends the review)

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| 🚪 D01 pages | 🔹 main text over the call's page limit | 🔹 main text ends within the limit; only references and statements the call exempts follow | CALL |
| 🚪 D02 template | 🔹 wrong template, shrunk margins or fonts, squeezed figures | 🔹 the conference's style, ruler visible if the style has one, fonts and margins unaltered | CALL |
| 🚪 D03 required statements | 🔹 a statement the call requires is missing (for example AI use, ethics, checklist) | 🔹 every statement the call lists is present, in the place the call names, with no identity | CALL |
| 🚪 D04 anonymity | 🔹 names, institution, grant IDs, repo URL, identifying acknowledgments, in a blind review | 🔹 none on any page, "will be released" only | CALL |
| 🚪 D05 links | 🔹 links that expand content (videos, pages) where the call forbids them | 🔹 none; all content inside the PDF and its supplement | CALL |
| 🚪 D06 supplement | 🔹 unreadable, identifying, or never referenced | 🔹 legible, anonymous, each part cited from the main text | CALL |
| 🚪 D07 reviewable | 🔹 question, setup or claims cannot be determined | 🔹 an expert can state the task, protocol and claims after one read | CALL |
| 🚪 D08 references | 🔹 citations to work that does not exist, broken "?" refs | 🔹 no "[?]" or "??" on any page, every cited work real | CALL |

### 👁️ Legibility at 100% zoom (the reason for the screenshots)

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| 👁️ L01 figure text | 🔹 axis, label or legend text too small to read | 🔹 every figure and table word readable at 96 dpi without zoom | CALL |
| 👁️ L02 captions | 🔹 figure needs the text to be understood | 🔹 caption states what to see and the takeaway | CALL |
| 👁️ L03 tables | 🔹 dense tables, no bold best, no units | 🔹 best per column marked, units and n stated, fits the column | CALL |
| 👁️ L04 layout | 🔹 overflow into margins, figure far from its text, orphan lines | 🔹 nothing crosses the margin; each figure within a page of its first mention | CALL |
| 👁️ L05 color | 🔹 meaning carried by color alone | 🔹 classes still tell apart in grayscale (marks, labels) | CALL |

### 🧭 Contribution and positioning

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| 🧭 C01 type | 🔹 unclear what is contributed | 🔹 abstract and intro name the contribution type the call lists (dataset, benchmark, method) | S7 |
| 🧭 C02 gap | 🔹 "why another benchmark" | 🔹 one concrete gap versus named closest benchmarks, with a comparison table | CALL, S7 |
| 🧭 C03 claims | 🔹 adjectives or claims with no number | 🔹 every claim in abstract and intro matches a table or figure on a named page | CALL |
| 🧭 C04 novelty | 🔹 "done before" and a restyled old idea | 🔹 the new mechanism is stated and separated from decoration | CALL |
| 🧭 C05 scope | 🔹 overreach beyond what was tested | 🔹 claims say how many tasks, models, runs and states they cover | CALL |

### 🧪 Benchmark validity (what benchmark reviewers cite most)

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| 🧪 B01 construct | 🔹 task does not measure the named skill | 🔹 each task maps to the capability claimed, with a reason | S10 |
| 🧪 B02 size | 🔹 too small to separate models | 🔹 counts of tasks, sub-tasks, scenes and links, justified for the task | S7 |
| 🧪 B03 headroom | 🔹 saturated or at floor with no signal | 🔹 scores spread across models; floor and ceiling stated | S10 |
| 🧪 B04 baselines | 🔹 no human, random or scripted-oracle line | 🔹 an oracle or human pass shows the task is doable; a guess floor is shown | S10 |
| 🧪 B05 metric | 🔹 unclear or gameable score | 🔹 each metric defined once with its formula and how to read it | S10, S11 |
| 🧪 B06 grader | 🔹 wrong passes, empty answers counted as success | 🔹 grader checks outcome from state, with a cheating check named | S11 |
| 🧪 B07 leakage | 🔹 test items seen in training or on the web | 🔹 hidden test states, unique IDs or canaries, contamination stated | S10, S12 |
| 🧪 B08 construction | 🔹 how items were made and checked is vague | 🔹 build, quality control and who or what verified each task | S6 |

### 📊 Experiments

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| 📊 E01 models | 🔹 strongest models missing | 🔹 current frontier closed and open models, versions and dates named | S10 |
| 📊 E02 statistics | 🔹 single run, no uncertainty | 🔹 several seeds or runs with CI or range; "n/a" cells explained | S10, S13 |
| 📊 E03 fairness | 🔹 prompts or tools differ per model | 🔹 one protocol for all models; settings and cost listed | S10 |
| 📊 E04 analysis | 🔹 a leaderboard with no why | 🔹 failure modes, ablations or per-step breakdown that explain the scores | CALL |
| 📊 E05 evidence | 🔹 cherry-picked examples, claims with no result | 🔹 results exist for every headline claim, or the paper says they do not exist yet | CALL |

### 📦 Release and documentation

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| 📦 R01 public | 🔹 dataset claimed but release uncertain | 🔹 public at a stable URL by camera-ready, non-public parts disclosed | CALL, S7 |
| 📦 R02 license | 🔹 no license for data, assets, simulator | 🔹 license of the release and of each asset stated | S6 |
| 📦 R03 docs | 🔹 no intended use, structure or datasheet | 🔹 datasheet-style documentation with intended and unintended uses | S4, S6 |
| 📦 R04 code | 🔹 results cannot be rerun | 🔹 evaluation harness and a replication script promised, with versions and seeds | S10 |
| 📦 R05 upkeep | 🔹 no hosting or maintenance plan | 🔹 hosting, versioning, contact (anonymous) and retirement stated | S4, S10 |

### ⚖️ Ethics and limitations

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| ⚖️ X01 limitations | 🔹 limits hidden or only implied | 🔹 candid limitations paragraph: scope, assumptions, what the score does not show | CALL |
| ⚖️ X02 impact | 🔹 no societal impact or misuse thought | 🔹 stakeholders, harms and misuse named; proxy events not sold as safety proof | CALL, S6 |
| ⚖️ X03 people | 🔹 human subjects or personal data without a statement | 🔹 IRB or "no human subjects, no personal data" stated | CALL |
| ⚖️ X04 assets | 🔹 used datasets or models uncited or withdrawn | 🔹 each asset cited with its version | CALL |

### ✍️ Writing

| 🏷️ Criterion | 🔍 Reviewer looks for | ✅ Passes when | 🔗 Source |
|---|---|---|---|
| ✍️ W01 abstract | 🔹 abstract with no result | 🔹 states task, scale, finding and a number | CALL |
| ✍️ W02 terms | 🔹 one word for two things | 🔹 the project's key terms used one way on every page | CALL |
| ✍️ W03 related | 🔹 a laundry list of citations | 🔹 each group of work ends with how this paper differs | CALL |
| ✍️ W04 polish | 🔹 typos, "n/a" walls, draft marks, TODO | 🔹 none on any page | CALL |
| ✍️ W05 AI signatures | 🔹 semicolons joining sentences, em dashes, "delve / underscore / showcase / pivotal / notably / moreover", "it is important to note", the "X, not Y" reflex, label-colon lists | 🔹 0 semicolons and 0 em dashes in prose; LLM words and stock phrases 0; "not" contrasts and colons rare | S14, S15 |

**Rating guide.** Any D row FAIL = Reject (desk). Otherwise the label follows the weight of the open FAILs: several B or E FAILs =
Weak Reject or Reject; one or two with a clear fix = Borderline; only L, W, R rows = Weak Accept. The label names come from the target
conference's own scale (profile or call); a conference with a different scale maps these five.

## Sources

| 🔗 Id | 📄 Source | 🧩 What it gave |
|---|---|---|
| 🔗 CALL | 🔹 the target conference's call, author guidelines, reviewer guidelines and reviewer training, read at run time | 🔹 page limit, template, statements, anonymity, links, supplement, review form, scale |
| 🔗 S4 | 🔹 [NeurIPS D&B 2023 review guidelines](https://neurips.cc/Conferences/2023/DatasetsAndBenchmarks/ReviewGuidelines) | 🔹 documentation, intended use, hosting, licensing, maintenance, reproducibility |
| 🔗 S6 | 🔹 [NeurIPS 2026 datasets hosting](https://neurips.cc/Conferences/2026/EvaluationsDatasetsHosting) | 🔹 Croissant, license, responsible-AI fields, desk-reject on inaccessible data |
| 🔗 S7 | 🔹 [ECCV 2026 contribution types](https://eccv.ecva.net/Conferences/2026/AuthorContributionTypes) | 🔹 benchmark papers judged on motivation, design, quality, baselines, utility |
| 🔗 S10 | 🔹 [BetterBench](https://arxiv.org/abs/2411.12990) | 🔹 46 practices; 14 of 24 benchmarks report no significance; 17 of 24 no replication script |
| 🔗 S11 | 🔹 [Agentic Benchmark Checklist](https://arxiv.org/abs/2507.02825) | 🔹 grader and reward flaws shift scores up to 100% relative; a do-nothing agent scored as success on impossible tasks |
| 🔗 S12 | 🔹 [Data contamination position paper](https://arxiv.org/abs/2310.18018) | 🔹 contamination inflates scores; measure it per benchmark |
| 🔗 S13 | 🔹 [Why AI evaluations need error bars](https://iclr.cc/virtual/2026/poster/10012112) | 🔹 uncertainty on stochastic model and agent scores |
| 🔗 S14 | 🔹 [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) | 🔹 words to watch (moreover, furthermore, pivotal, testament), stock phrases, em dashes, summary closers |
| 🔗 S15 | 🔹 [arXiv 2509.09596](https://arxiv.org/abs/2509.09596) and [arXiv 2502.09606](https://arxiv.org/abs/2502.09606) | 🔹 delve +1,500%, underscore +1,000%, intricate +700% in papers 2022 to 2024; authors now prune them |
| 🔗 S16 | 🔹 [NeurIPS 2026 Evaluations and Datasets reviewing guidelines](https://neurips.cc/Conferences/2026/EvaluationsDatasetsReviewerGuidelines) | 🔹 quality, clarity, significance, originality; transparency and reproducibility |

Gaps stated plainly: a conference's exact review form fields and numeric scale are often not public before the season, and most
conferences have no dedicated dataset-paper reviewer page, so the benchmark rows (B, E, R) come from NeurIPS D&B, ECCV, BetterBench and
the Agentic Benchmark Checklist. The reject list is built from review guidelines and benchmark audits: no published count of real
rejection reasons exists. Re-check the call each season.
