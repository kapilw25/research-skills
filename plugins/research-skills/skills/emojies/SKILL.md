---
name: emojies
description: Add colorful, distinct-shape emojis to tables, mermaid or flowchart diagram nodes, checklists, and status or comparison grids in ANY document (.md, .html, .txt, and similar) so a reader can eyeball status, category, and outcome at a glance. Use whenever you create or modify a table, a diagram, a checklist, or a comparison or status matrix in a document file, or when the user asks to make one "colorful", "add emojis", "different shapes", or "easy to eyeball". Provides one consistent shape-and-color emoji language plus a required legend, and stays in house style (no em-dashes, no horizontal rules).
---

# Emoji eyeballing for tables and diagrams

Goal: every table cell and diagram node carries a leading emoji chosen so the COLUMN or CATEGORY is decodable by shape and color alone, then one legend line. Reuse one code across the whole document.

## The rule

- Put ONE emoji (two at most) at the **start** of each cell or node label, never trailing, so columns stay aligned.
- Give each COLUMN its own shape-and-color family; a reader decodes a column by glyph alone.
- Keep the mapping **consistent** across the document (same meaning, same emoji).
- Finish with a compact **legend** line decoding each family.
- For markdown tables this is gated by `check_md_tables.py` of research-skills:tables-md (a table with one bare cell fails); run it on every .md with a table before reporting it done.

## Palettes (reuse consistently)

- **Status or yes-no:** ✅ yes or done . 🟡 partial or warn . ❌ no or fail . ⬜ n/a . 🔵 running or info . ⏳ pending . 🚫 none
- **Job or lane status (one glyph per state, never shared):** ✅ done . 🏃 running (live right now) . ⏳ pending (not started) . ⛔ blocked (waits on a person or credential) . ❌ failed . ⏸️ parked (shelved on purpose). A running row and a not-started row never share a glyph.
- **Category:** 🟦 🟩 🟪 🟧 🟥 ⬛, one square per class, stable per class
- **Outcome or trend:** 📈 up . ➡️ flat . 📉 down . 🔵 baseline
- **Magnitude, cost or risk:** 🟥 high . 🟨 medium . 🟩 low . 💤 none
- **Rank:** 1️⃣ 2️⃣ 3️⃣ or 🥇 🥈 🥉
- **Row identity:** a unique thematic glyph per row (🏆 🎯 🧊 🎲 🤖 📚 🧪 📦 🚀) so rows scan too.

## Results tables: bold the winner per metric column (must)

- In a table comparing arms on numeric metrics, bold the best value in EACH metric column (`**26.15 ± 1.44**`), direction-aware: 📈 columns take the highest, 📉 columns the lowest; ties bold every tied cell.
- Every row with numbers competes, baseline and reference rows included; the legend says "bold = best per column".
- Re-bold whenever a row lands or changes; a script per table beats hand edits. A results table with no bold winners fails this skill.

## A check mark means done, with proof, never a forecast

✅ marks only finished work that has a proof link. A forecast cell uses 🟢 (the estimate lands before the deadline) or 🔴 (after it), and the column header says "estimate". An ETA is an estimate from measured rates, never a promise.

## Mermaid and other diagrams

- Prefix every node label with a state emoji (✅ 🔵 ⏳ ❌), at least one per node.
- Color with `classDef`, matching the emoji, e.g. `classDef ok fill:#10b981,color:#04121e;` then `class N ok;`.
- Shapes carry meaning: rectangle = process, diamond = decision, cylinder = data or store, stadium = start or end.

## House style (must)

- No em-dashes anywhere in the content; use `-`, `.`, or "to". YAML `---` and table separators `|---|` are fine.
- Prefer emoji headings and blockquotes over horizontal rules.
- Do not overload: 1 emoji per cell (2 max); the goal is scanning, not decoration.

## Tiny example

```
| # | 🌐 Env? | 🔮 Outcome | 💰 Cost |
|---|---|---|---|
| 1️⃣ | ✅ real | 📈 up | 🟥 high |
| 2️⃣ | ❌ none | ➡️ flat | 🟩 low |

Legend: 🌐 ✅ real / ❌ none . 🔮 📈 up / ➡️ flat . 💰 🟥 high / 🟩 low
```

Related: research-skills:tables-md (width budget, links, the gate), research-skills:tables-joined-words.
