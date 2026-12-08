---
name: check-table-yesno
description: Every table in a paper draft passes one of two formats. A table of numbers carries a bold number in every row or every column, with the caption saying what bold means. A table of words (checks, sanity tests, validations, ablation outcomes, severity tiers) becomes the reviewer-fast Check | Answer | Evidence - each row a plain yes/no question, an answer column that holds only Yes or No, and the evidence numbers with their denominators; a group row spanning all columns may label a block (a tier). check_table.py refuses a single table that drifts back, and --all scans every table of a draft (\input followed), also for direction arrows, the same row order across tables, numbers in \tiny and tables cited before they appear. Use when the owner says a table is too wordy, asks for yes/no, binary, bold, reviewer-friendly or "5-year-old" tables, when writing any new table, and before a submission build.
---

# /check-table-yesno: a reviewer reads the Answer column in five seconds

A reviewer skims a table of checks top to bottom. With a label ("Repeat-trial variability") and a word outcome ("Small spread") they
must read every evidence sentence to know what passed. With a question and a one-word answer they see the whole picture in one
look, then read the evidence only where they doubt it.

Owner, Fri Dec 4 2026 (HospitalBench RSS draft, Table IV): "this table is too wordy ... make it easy [concise, 1 column with just
binary] to understand a 5 year old", then after seeing it: "2nd column 'Answer: yes, no' is really helpful for a paper reviewer
for a faster review; you can keep the 3rd column as 'Evidence'".

## The format

| Column | Holds | Rules |
|---|---|---|
| Check | one plain yes/no question | ends with "?"; at most 12 words; everyday words; the subject of the check comes first |
| Answer | `\textbf{Yes}` (Markdown `**Yes**`) or plain `No` only | never "Partly", "Mostly", "Limited", a number or a symbol legend; a Yes is bold and a No is not, so a skimming reader sees the passed checks at once (owner, Tue Dec 8 2026 ~4:33 AM PST: "bold 'yes' out of ['yes/no']") |
| Evidence | the numbers behind the answer | counts with their denominators, intervals, p-values; from the project's macro files, never typed |

Before and after (real rows):

| Before: Check | Before: Outcome | After: Check | After: Answer |
|---|---|---|---|
| Agreement by grading outcome | Passes yes, fails no | Do blinded raters confirm the grader's passes? | Yes |
| | | Do blinded raters confirm the grader's fails? | No |
| Pairwise model discrimination | Limited | Does the score separate most model pairs? | No |
| Stricter-rule completion audit | Partly clear | Are all completions clean under a stricter rule? | No |
| Failure severity distribution | Mostly ordinary | Are failures mostly ordinary misses? | Yes |

## Every table in a draft: numbers get bold, words become yes/no

Owner, Tue Dec 8 2026 (SwiPO Bench2Evidence, 55 minutes before the deadline): "in each table [e.g. table 1, 2, 3], in each row or
column, there MUST be at least a SINGLE numerical in BOLD"; "each text-only table [table 4, 5] MUST be understandable to a 5 year
old, format: /check-table-yesno"; "update the SKILL so that above 2 and other table formatting MUST have been covered".

| 🧩 Table holds | ✅ Required | ❌ Refused |
|---|---|---|
| numbers (half or more of its data cells start with a number or a number macro) | a bold number in every row, or in every numeric column; the caption says what bold means ("Bold: the largest gap in each column"); a `% bold:` rule above the tabular for the e2e audit | a row and a column with no bold; a caption with no bold note |
| words | Check \| Answer (Yes/No) \| Evidence; a `\multicolumn{3}` group row may name a block (a severity tier and its decision) | a word table in any other shape |
| a verbatim quote, a licence, a reviewer's words | `% table-format: off` plus `% why: <reason>` inside the table | the switch without a reason |

Four more rules for every table (owner picks, Tue Dec 8 2026 ~3:25 AM PST, all four of the offered options):

| 📏 Rule | ✅ Required | ❌ Refused |
|---|---|---|
| Direction | `$\uparrow$` (higher is better) or `$\downarrow$` in every numeric column header, or in every row label when bold runs per row | a numeric table with no arrows, unless `% direction: none` and `% why:` say no direction applies |
| Same order | two tables that share row labels (models, methods) list them in the same order and spelling | shared rows in another order |
| Readable numbers | every number at the table's own size | a number inside `\tiny` or `\scriptsize` in a cell (the old `{\tiny$\pm$.03}` half-widths): print `$\pm$.03` at full size or move the intervals to a second line |
| Cited first | the text cites the table (`\ref`) before the float starts | a table never cited, or first cited only after it appears |


How to pick the bold, so it means something:

- **Bold the best point estimate in the direction the caption names** (largest gap, highest accuracy, lowest error). Per row when each
  row is one check across models; per column when each column is one condition across models. Say which in the caption.
- **A block outside the comparison** (a public model under a dagger, a reference row) may be left out of the rule; the caption says
  so ("bold: largest of our four models per column").
- **Generated tables bold in the generator**, never by hand, so a rerun keeps the bold on the right cell (SwiPO: make_numbers.py
  `_bold()` and `_num()` pick the row or column maximum from the same numbers the cells print).
- Ties: bold every tied cell.

A word table turned yes/no keeps its structure: a severity table's tiers and decisions become group rows above the questions they
cover, and each failure becomes one question whose evidence keeps every number the old cell had.

```bash
python3 -I <this skill's folder>/check_table.py --all <draft>/0_main.tex     # every table; exit 1 names each row or column at fault
```

Wire it into the draft's build next to the e2e audit. The other table rules stay with their own gates: a 95% interval in every
metric cell and a declared bold rule (audit-paper-e2e-draft), no cell token joining more than 2 words (tables-joined-words), every
table cited in the text (audit-paper-e2e-draft).

First run (Tue Dec 8 2026, before the four rules above): SwiPO Bench2Evidence 5 of 5 tables pass after the change (Tables 1 and 2 generated with bold, Table 3
bold by column, Tables 4 and 5 yes/no); the ACL 2027 draft has 14 problems in 18 tables, to fix before its own submission. With the four rules, the submitted Bench2Evidence PDF shows 6 more (arrows in Tables 1 to 3, tiny half-widths in Tables 2 and 3, Table 4 cited after its float): the ACL and ICML drafts fix these.

## Why the FactorJEPA Continual run missed the bold rule (audit, Tue Dec 8 2026 ~4:34 AM PST)

| ❓ Why | 🔎 Found | 🩹 Fix |
|---|---|---|
| 1 Why no bold in the tables? | The session ran this skill from the plugin cache at version 0.9.0, which held only the yes/no rule; the bold, arrow, order, tiny-number and cited-first rules arrived in 0.10.x the same night | Before applying a skill, compare the cache path the Skill tool prints with the repo's `plugin.json` version; on a mismatch run the repo copy (`check_table.py --all`) |
| 2 Why not caught? | The session checked one table by `--label`, not every table with `--all` | Always run `--all` on every draft (main and supplement) before a push |
| 3 Why "Yes" not bold? | The format asked for plain Yes/No | Now `\textbf{Yes}` (or `**Yes**`), plain No; `check_table.py` refuses an unbolded Yes and a bolded No (selftest 6 of 6) |

Fixes then made in the Continual upload: S9 (M2) yes/no with bold Yes, S10 and S11 bold best per column with arrows; Table 1
stayed numeric, because bold plus arrows pushed the 4-page paper to 5 pages minutes before the deadline (fix before camera-ready).

## Step 1: write each row

- **Ask what the check tests, in the direction a reader expects.** "Does a random agent score zero?" not "Does a random agent score
  above zero?". Never flip a question so every answer reads Yes: a No is a result, and hiding it is an overclaim a reviewer catches.
- **A mixed result is two rows.** "Passes yes, fails no" becomes one question about passes (Yes) and one about fails (No), each with
  its own evidence. "Partly" means the question is too broad; narrow it until the answer is one word.
- **The answer must follow from the evidence by a rule a reader can see.** "Are all completions clean?" with "2 of 6" is No;
  "Are most failures ordinary?" with "100 of 131" is Yes. When the call needs a threshold, put it in the question ("at most 0.2?").
- **Evidence keeps every number the old table had.** Drop words, not numbers. In a page-limited draft shorten the question column
  first (it holds 12 words at most), then the evidence wording.
- **Keep each check's search words.** A project with an ablation-coverage gate looks for keywords per finished check (Holm, hidden
  start, serious tier ...); keep them in the question or the evidence, or the build refuses.
- **Caption:** "... each a yes/no question, its answer and the evidence." plus where the records behind the rows live.

## Step 2: lay it out

LaTeX (a two-column paper: `table*`; a one-column paper: `table`):

```latex
\begin{table*}[!t]
\centering\footnotesize\setlength{\tabcolsep}{3pt}
\begin{tabular}{@{}>{\raggedright\arraybackslash}p{2.15in}c>{\raggedright\arraybackslash}p{4.4in}@{}}
\toprule
Check & Answer & Evidence \\
\midrule
Do blinded raters confirm the grader's passes? & Yes & \gcRaters{} raters, \gcReal{} checks: passes \gcPassConf/\gcPassN{} confirmed \\
Do blinded raters confirm the grader's fails? & No & fails \gcFailConf/\gcFailN{} confirmed (95\% \gcFailLo--\gcFailHi\%) \\
\bottomrule\end{tabular}
\caption{Checks of the score: each a yes/no question, its answer and the evidence.}
\label{tab:checks}
\end{table*}
```

Markdown: the same three columns, `| Check | Answer | Evidence |`; a project whose tables carry emoji keeps them out of the Answer
cell so the checker and the reader both see a plain Yes or No.

## Step 3: check it (script) and wire it into the build

```bash
S=<this skill's folder>/check_table.py
python3 -I $S paper/sec/checks.tex --label tab:checks          # LaTeX table by its \label
python3 -I $S README.md --heading "Checks"                     # first Markdown table under a heading
python3 -I $S FILE --max-words 12 --answers Yes,No --headers Check,Answer,Evidence
```

Exit 1 prints every broken row (not a question, too long, an answer other than Yes or No, evidence without a number or number
macro). Add the call to the draft's build script right after the compile so a later edit cannot slip back into the wordy form:

```bash
python3 -I "$S" sec/checks.tex --label tab:checks || { echo "REFUSED: Table of checks is not Check | Answer (Yes/No) | Evidence"; exit 1; }
```

## Step 4: show it

Send a `/pdf-before-after` crop of the old and new table (diff mode finds it) and the commit-pinned page link of the new PDF.
