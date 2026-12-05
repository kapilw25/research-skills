---
name: check-table-yesno
description: Turn any table of checks, sanity tests, validations or ablation outcomes (in a paper, a supplement, a README or a page) into the reviewer-fast format Check | Answer | Evidence - each row a plain yes/no question, an answer column that holds only Yes or No, and the evidence numbers with their denominators - and refuse with check_table.py any table that drifts back (a label instead of a question, "Partly" or "Mostly" in the answer column, evidence with no number). Use when the owner says a table is too wordy, asks for yes/no, binary, reviewer-friendly or "5-year-old" tables, when writing a new checks or validation table, and before a submission build that carries one.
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
| Answer | `Yes` or `No` only | never "Partly", "Mostly", "Limited", a number or a symbol legend |
| Evidence | the numbers behind the answer | counts with their denominators, intervals, p-values; from the project's macro files, never typed |

Before and after (real rows):

| Before: Check | Before: Outcome | After: Check | After: Answer |
|---|---|---|---|
| Agreement by grading outcome | Passes yes, fails no | Do blinded raters confirm the grader's passes? | Yes |
| | | Do blinded raters confirm the grader's fails? | No |
| Pairwise model discrimination | Limited | Does the score separate most model pairs? | No |
| Stricter-rule completion audit | Partly clear | Are all completions clean under a stricter rule? | No |
| Failure severity distribution | Mostly ordinary | Are failures mostly ordinary misses? | Yes |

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
