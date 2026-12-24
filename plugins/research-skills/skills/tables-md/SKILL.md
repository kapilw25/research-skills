---
name: tables-md
description: How every table a reader sees must be written - every cell starts with an emoji, a repo path is a clickable link and never code text, a results table is a narrow scoreboard (name, metrics, status; at most 6 columns, short names) with descriptions and links in a separate details table, words per cell stay short, model price tables run cheapest first. Covers markdown on GitHub (README results, notes, plans) gated by check_md_tables.py and check_words.py, and interactive HTML table pages (data in JSON, tabs, chips, filters, sort, shareable view links) gated by check_html_table.js and shoot_html_page.js. Use whenever writing or editing a table, a file reference in a .md, or a filterable HTML table page.
---

# /tables-md: tables that fit the screen, paths that can be clicked, pages that filter

Why: a results table whose name column wrapped to ten lines per row, whose link column fell off the right edge, and whose file references were backticked paths nobody could click.

**Project facts** (path folders, metric words, scoreboard marks, the files the word check watches, the extra HTML view checks) live in
the project's profile, `.claude/skill-profiles/tables-md.md`, one ```json block. Keys: `path_dirs`, `metric_words`, `max_cols`, `max_cell`,
`max_row`, `max_score_rows`, `scoreboard`, `price_tags`, `price_mark`, `words_max`, `words_globs`, `words_skip_prefixes`, `words_skip_dirs`,
`words_recent_minutes`, `words_block_reason`, `html_views`, `audit_agent`. Unknown keys are refused; with no profile the defaults
in each script's header apply. This file is the method, the same in every project. A table of words that must also be yes/no follows
research-skills:check-table-yesno; a table token that joins more than 2 words follows research-skills:tables-joined-words (do not repeat their rules here).

## Rules (each one gated unless marked "by hand")

1. **A repo path is a link.** Never `results/x.md` in backticks: write `[band table](results/x.md)`, relative to the repo root. Full blob URLs only when the text leaves the repo (chat, a shared doc). Run ids and job names stay in backticks, with a link beside them when the artifact exists.
2. **A results section is two tables.** A scoreboard (arm, metric up, metric down, status; bold the best per column among trained arms) and a details table (arm, data, recipe, base, checkpoint link). Arm names are short: glyph, dataset with size, a recipe CODE and the base. Recipe codes are defined once above the scoreboard. Numbers keep their plus-minus interval. The scoreboard header starts with the profile's arm word; the details header reads "arm (details)".
3. **Width budget.** At most 6 columns. A scoreboard (any metric column, or more than 4 columns) has no cell over 60 visible characters (link labels count, URLs do not) and its longest cells sum to at most 190. A prose table of at most 4 columns may hold long cells. One deliberate exception per table, on the line above it: `<!-- md-tables: max_cols=7 max_row=240 -->`, or `<!-- md-tables: prose -->` to skip the width budget. Why: a README container is about 900 px; past the budget the right columns vanish behind a scrollbar.
4. **A scoreboard is one row per arm, not an experiment log.** Every arm appears once at its best configuration; sweeps, superseded rows and probe results live in a sweep table reached from ONE note. The gate fails a README scoreboard with more than 12 rows, more than 2 rows for one dataset or more than one "ours" row. Before adding a row, figure or note, ask whether the reader needs it for the decision the page serves; if not, it goes to the record (sweep table, log, tracker), linked once.
5. **References and trained arms are two tables.** Floors, ceilings, as-released targets and a previous paper's row were not trained under the shared recipe. They sit in a table titled "References, not trained here" above the trained table, and only the trained table competes for bold. A diagnostic row never sits on a README scoreboard. The gate fails a mix.
6. **Lists inside a cell use `<br>`.** The gate measures a cell by its widest line.
7. **Interactive HTML tables** (a comparison too wide or long for markdown):
   - data: one JSON file per table next to the page, rows are facts with a source, never typed into HTML;
   - page: one self-contained `index.html` from a small builder, no network requests;
   - tabs: top tabs (`#tabs button[data-top]`) and sub-tabs (`#subtabs button[data-view]`);
   - chips: facet chips per sub-category (`#facets .chip[data-f][data-v]`, an All chip, a count in `<small>`);
   - filters: a text box under every column (`thead input.f`), numeric columns also take `>N`, `<N`, `A-B`; sort by header click (asc, desc, off), status columns by rank; a search box with highlights; a column picker with rarely used columns hidden; the name column pinned; "Showing N of M"; Reset;
   - links: the address keeps tab, chips, filters, sort and hidden columns so a view can be shared; every external link answers HTTP 200 before publishing;
   - look: colour tokens with dark mode, badges carry words as well as colour, a 16 px phone gutter, no sideways page scroll.
   Verify every time, before telling anyone it works: (1) `node check_html_table.js <page>` prints OK (needs jsdom; it finds tabs, chips, filters, sort, search, group-by, picker, reset and saved links itself and fails a page whose chip filter is broken; extra view suites load from `--views <file>`, `TABLES_MD_VIEWS` or the profile key `html_views`); (2) `node shoot_html_page.js <page> <dir>` screenshots every sub-tab in light, dark and phone views and reports page errors and horizontal overflow (both 0), then READ every image (research-skills:plot-standards); a page change is done only after its screenshot was taken and read. Tooling lives in a scratch folder: `npm install jsdom@24 playwright@1`, then `PLAYWRIGHT_BROWSERS_PATH=$PWD/browsers npx playwright install chromium`; run both with `NODE_PATH=<scratch>/node_modules`; the header of shoot_html_page.js lists the system libraries a bare container lacks.
8. **One change, the whole document (by hand, plus an audit).** When a document gains or loses an item that several tables list (a paper, a model, an arm, a row, a column), update EVERY table that lists the set in the same edit. Then audit uniformity (same rows in the same order, same names and emoji, same orientation, same number format) and redundancy (each fact in ONE table; a column that repeats another table's column is merged or dropped). The profile key `audit_agent` names the read-only agent that does this audit.
9. **Tables a reader decides from are short.** At most 4 columns, 2 to 6 words per cell, one number per cell where possible, no `<br>` prose. A file whose first line is `# RULE (do NOT EDIT): ...` follows that line exactly. No intro paragraph above a table, at most one footnote line. Each table gets one "ELI5" line a 5-year-old gets (no numbers, no jargon).
10. **Every cell starts with ONE emoji (two at most).** Header and body cells alike, one glyph family per column, the same meaning for the same glyph across the document, a legend line when glyphs carry meaning (see research-skills:emojies). check_md_tables.py names the row and column of each bare cell. Skill and agent files under `.claude/` are exempt; one table may opt out with `<!-- tables-md: no-emoji -->` above it and a line under it saying why.
11. **Model price tables run cheapest first with a strength tag.** Every priced row starts with a tag (frontier tier, or light tier: the vendor's own efficiency tier), rows run by the first price column, totals and caps stay at the bottom, a new model goes in at its price rank. The gate fails a tagged table whose prices fall; `<!-- tables-md: unsorted -->` opts one out with the reason under it.
12. **A task tracker shows when and how far.** A `Last updated: <date> <time> <zone>` line right above the table, refreshed on every edit; four columns: task (with its done-when folded in), who, ETA with date, time and zone, status (not started, running, done, late). ETAs come from measured durations named in that line, never squeezed into a window the work cannot fit. The owner's header lines above a tracker are never edited.
13. **Decision, rule and change logs run newest first.** A new row is inserted under the header, never appended, and the summary line says "newest first".
14. **A table that was asked for goes in the reply (by hand).** When the reader asks for a table, it appears in the chat reply as markdown with an emoji in every cell, never only in a file; a prompt asked for in copy-paste form goes in a fenced block.
15. **Formatting a file someone wrote keeps every word (by hand, checkable).** Copy the originals into an `_original/` folder beside the files, then add only headings, tables, bullets, bold and emoji. Every sentence stays unbroken and in order; compare words in order before saying done.

## The verbosity gate: at most 15 words per cell

`check_words.py` counts words per table cell (link text counts, link targets do not; a file may set `<!-- words: max=N -->`). `--stop` runs it as a Stop hook on the files the profile's `words_globs` names that changed in the last `words_recent_minutes`, skipping `words_skip_prefixes` and `words_skip_dirs`, and blocks once per turn until the long cells are cut. Wire it in settings as `python3 <this folder>/check_words.py --stop`. A decision log becomes a short table (date, decision, link) so the gate can check it.

## Workflow

1. Write or edit the .md; if an item was added or removed, update every table listing that set (rule 8).
2. `python3 -I check_md_tables.py <every .md you wrote or edited>` until it prints OK (links, width, an emoji in every cell). Run it on every table you write, notes included, never only READMEs. `python3 -I check_words.py <files>` for the word limit.
3. Run the audit agent from the profile on each edited document and fix every finding.
4. HTML pages: the two checks of rule 7, then publish.
5. Selftests: `python3 -I check_md_tables.py --selftest`, `python3 -I check_words.py --selftest` (8 and 5 cases).

Related: research-skills:emojies (glyph palettes), research-skills:tables-joined-words, research-skills:check-table-yesno, research-skills:audit-like-a-human (reading a page like a first-time reader).
