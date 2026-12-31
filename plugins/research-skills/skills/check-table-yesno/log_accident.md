# check-table-yesno: accident log

Dated accidents that led to a rule or a code gate of this skill. [SKILL.md](SKILL.md) holds only the rules; each entry here says
what happened, why, and which rule or check now stops it. No project names: describe the draft by its kind (a 4-page workshop
paper, a conference draft).

## Sun Dec 13 2026: table bold printed in colour

Owner, after seeing every bold table cell of three 4-page workshop drafts printed dark green: "why text is green, instead of simple
BOLD + black color? ... correct the SKILL.md prompt to NOT repeat this mistake".

| ❓ Question | 🔎 Cause | 🛠️ Fix |
|---|---|---|
| 1 Why green? | The session read the owner's argument "[ bold color] for each [(row, col), ("yes" in yes/no)]" as bold plus a colour, and redefined `\textbf` inside every table to print dark green; SKILL.md said nothing about colour | SKILL.md rule "Plain bold"; `check_table.py --all` refuses colour inside a table and any redefinition of `\textbf` (selftest case 7) |
| 2 Why an old copy of this skill? | `.claude-plugin/marketplace.json` still listed 0.10.4 while `plugin.json` said 0.12.0, so the Skill tool loaded the 0.10.4 cache, which did not have the latest rules | Keep the marketplace version equal to `plugin.json` on every release; before applying a skill, compare the cache path the Skill tool prints with `plugin.json` |
| 3 Why was the colour not caught before the owner saw it? | The checker looked for `\textbf{` around a number and passed coloured bold as bold | Same gate as row 1: the drafts that printed green are now REFUSED ("the draft redefines \\textbf") |

## Tue Dec 8 2026: first run of the every-table rules

Before the four rules of SKILL.md, a workshop draft passed 5 of 5 tables after the change (Tables 1 and 2 generated with bold, Table 3
bold by column, Tables 4 and 5 yes/no); a second conference draft has 14 problems in 18 tables, to fix before its own submission. With the four rules, the submitted workshop PDF shows 6 more (arrows in Tables 1 to 3, tiny half-widths in Tables 2 and 3, Table 4 cited after its float): the other drafts fix these.

## Tue Dec 8 2026 (~4:34 AM PST): a 4-page workshop draft missed the bold rule

| ❓ Why | 🔎 Found | 🩹 Fix |
|---|---|---|
| 1 Why no bold in the tables? | The session ran this skill from the plugin cache at version 0.9.0, which held only the yes/no rule; the bold, arrow, order, tiny-number and cited-first rules arrived in 0.10.x the same night | Before applying a skill, compare the cache path the Skill tool prints with the repo's `plugin.json` version; on a mismatch run the repo copy (`check_table.py --all`) |
| 2 Why not caught? | The session checked one table by `--label`, not every table with `--all` | Always run `--all` on every draft (main and supplement) before a push |
| 3 Why "Yes" not bold? | The format asked for plain Yes/No | Now `\textbf{Yes}` (or `**Yes**`), plain No; `check_table.py` refuses an unbolded Yes and a bolded No (selftest 6 of 6) |

Fixes then made in that upload: S9 (M2) yes/no with bold Yes, S10 and S11 bold best per column with arrows; Table 1
stayed numeric, because bold plus arrows pushed the 4-page paper to 5 pages minutes before the deadline (fix before camera-ready).

## Thu Dec 31 2026: two false alarms and many tables with no bold value

| ❓ Why | 🔎 Found | 🩹 Fix |
|---|---|---|
| 1 Why did good tables fail? | A two-line header and a cell spanning two columns were read as extra rows or missing columns | `check_table.py` reads both correctly (selftest 9 of 9) |
| 2 Why did bad tables pass? | The appendix was never checked with `--all`: 136 of 164 problems sat there | Check paper and appendix as one text |
| 3 Why did bold go missing again? | A cron rewrote the generated tables | Set bold, arrows and row order in one script that runs after every generator |
