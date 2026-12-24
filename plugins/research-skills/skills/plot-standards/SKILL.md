---
name: plot-standards
description: Mandatory rules for EVERY figure in a research repo (matplotlib or otherwise). Use before writing or modifying any plot script, and before calling any figure done. Covers bar sorting, color assignment, overlap audit, output formats, CI whiskers, portrait layout, typography, versioned filenames, runbook sync and the paper page-limit rule (trim text, never shrink figures).
---

# /plot-standards: non-negotiable figure rules

A figure violating any rule below gets rejected and redone, so check the list BEFORE rendering, and view the image AFTER rendering to
confirm.

**Project facts** live in the project's `.claude/skill-profiles/plot-standards.md`, one ```json block (unknown keys refused; defaults below
when there is no profile). Keys: `figures_root` (default `figures`), `figures_layout` (default `<study>/{qualitative,quantitative}`),
`legacy_dir` (default `figures/legacy`), `palette_file` (the one entity-to-colour file), `rcparams_file` (the shared typography block),
`plot_scripts` (the scripts the rules apply to), `one_plot_per_page_script` (turns a multi-panel PDF into one plot per page), `runbooks_dir`,
`collage_script`, `notes`.

**One home for every figure:** the shared plugin also has `research-skills:knowledge-base` (one folder holds the only copy of every figure,
table and number a project publishes, and a script checks that drafts and sites use it). Use it for where a finished figure lives and
who may read it; this skill covers how the figure is drawn.

## Rules

1. **Sort bars per panel, best value always rightmost**: ascending when higher is better, descending when lower is better. Every bar
   plotter takes a `--sort-by-metric` flag. **Comparison bar figures carry direction-aware delta remarks against the named baseline** (green
   percent and check for improvement, red percent and cross for regression): `--annotate-delta-vs "<baseline label>"`. A two-arm comparison
   without colored delta remarks is a FAIL. **Before-and-after (paired-arm) figures use per-pair deltas, never one global baseline**:
   `--annotate-delta-pair "VARIANT|BASELINE"`, one per pair, so each after-bar reads against its own before-bar.
2. **Different color for different compared items.** Color follows the entity being compared in THIS figure. Keep one palette file per
   project that binds each entity (frozen model, each rank, each learning rate, each arm) to a hex and a hatch; never reassign a binding.
   AFTER rendering, verify the bars actually differ in color: labels sharing a prefix can silently collapse to one hue through prefix
   matching, which is a FAIL. A new entity gets a NEW hue, validated with a palette checker in light and dark modes. Secondary encoding on
   top of hue (hatch `///` = baseline or original data, dotted = the variant) stays. **When one entity appears as two arms, the reference
   arm MUST be hatched, not just labeled**: `--hatch-baselines "label1,label2"` forces the hatch on arms whose label carries no baseline
   keyword, and the legend then shows "baseline arm".
3. **No overlaps, and audit by VIEWING**: after every render, read the image and check legend-vs-data collisions, clipped labels, title
   wrapping. Legends go BELOW the axes (`fig.legend(loc="lower center")` with a reserved `tight_layout` band), never inside crowded axes.
4. **Every figure gets a .pdf twin, no exceptions**: matplotlib plots save .png (300 dpi, `bbox_inches="tight"`, white background) plus
   .pdf; raster collages save .jpg plus .pdf. An image on disk without its sibling .pdf is a FAIL (the PDF is the shareable artifact).
5. **95% CI whiskers on per-sample metrics** (1.96 * std(ddof=1) / sqrt(n)); a single aggregate score has no CI, and the panel title must
   say so. **Multi-series line charts: whiskers must not occlude the lines**: dodge each series by a small horizontal offset inside its x
   slot; draw error lines and caps at about 35% alpha and thinner via the errorbar return values; keep trend lines, markers and best-point
   stars full-strength. Rejected alternatives, do not reach for them first: shaded confidence bands (overlapping fills blend into mud) and
   small multiples (unreadable at paper scale).
6. **Panel layout by count**: 1 to 4 panels stack vertically (portrait, they go into a paper); 5 to 6 panels use a 2-column grid with any
   spare cell hidden. Wider layouts only when the user asks.
7. **Typography**: everything at least 12 pt bold (one shared rcParams block, referenced by every plot script).
8. **Layout rule for outputs**: figures live under the profile's `figures_layout` (default `figures/<study>/{qualitative,quantitative}/`),
   one folder per study named in the project checklist. Superseded versions move to the legacy folder.
9. **Runbook sync**: every figure script gets a copy-pasteable regeneration command (with a timestamped tee log) in the relevant runbook
   in the same change.
10. **Consistency across figures**: the same entity keeps its hex, its hatch semantics and its label wording in every figure it appears in;
    when a scheme changes, update ALL figures showing that entity in the same pass.
11. **Version-PREFIX filenames**: inside each figures sub-folder, every figure filename starts with `v<i>_` where i is unique within that
    sub-folder and assigned in creation order (`ls -tr` the folder, take the next unused number). Prefix, never suffix, so file browsers
    sort by version. The image and its pdf twin share the number; sidecar data files carry none. A renamed figure keeps its number for
    life, and every reference (runbooks, tracker, script defaults, watcher scripts) updates in the same pass. **No gaps:** the numbers in a
    sub-folder run 1, 2, 3 without holes. When a figure moves to the legacy folder, the later ones shift down in the same pass (files,
    every reference, and any version text drawn inside the picture, such as a viewer's card title), because a missing v2 sent the reader
    looking for it. A figure with several panels also gets a one-plot-per-page PDF (the profile's `one_plot_per_page_script`).

## Paper page limit: trim text, never shrink figures

When a new figure (a first-page teaser, a results plot) pushes a paper past its page limit, tighten the TEXT (wordy sentences, repeated
claims, short trailing lines, caption prose) and keep every figure, the new one included, at its full size. Never drop a claim, number,
table or figure; list each text cut (file, before and after, words saved).

## Qualitative collage convention

One reference collage script (profile key `collage_script`) builds portrait grids: scenes as the COLUMNS, rows stacked in a fixed order
(input, condition, ground truth, then each model variant). Every model cell carries an eyeballed verdict caption: green "PASS" or red
"FAIL" plus a short reason, judged against the ground-truth column, stored in a verdict JSON next to the figure. New qualitative
comparisons reuse this shape; extending variants means new ROWS, never new columns.

## Example

```
python scripts/plot_comparison.py \
    --variant "label:per_sample.jsonl:aggregate.json" ... \
    --sort-by-metric --output-stem fig_x --output_dir figures/<study>/quantitative
```
Then: read the image, check rules 1 to 8 visually, fix and re-render until clean.
