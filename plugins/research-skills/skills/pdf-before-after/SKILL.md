---
name: pdf-before-after
description: Make side-by-side BEFORE / AFTER images of two versions of a paper PDF, cropped from the real PDFs so the owner can check every change visually instead of trusting a summary. Finds every changed text region automatically (word-level diff; deleted words highlighted red, inserted words green, text that only moved is skipped), or crops named spans, a figure or table by its caption, all pages as thumbnails, or two text files (a dataset card, a config) as a changed-lines image. Versions can be local PDFs or git commits. Use after any paper revision, before a re-upload, when a reviewer or checklist item must be shown as fixed, and when the owner says before and after, side by side, screenshot, show me the change, proof or visual diff.
argument-hint: <before.pdf | git:<commit>:<path>> <after.pdf | git:<commit>:<path>> [diff | figure | phrase | pages | text]
---

# /pdf-before-after: show every change, cropped from the real PDFs

Words are not proof; a crop of the real page is. Each image has the BEFORE crop on the left (red highlights on removed
words) and the AFTER crop on the right (green highlights on added words), each labelled with its version and page.

## Step 1: pick the two versions

- BEFORE is usually the submitted or last-shared PDF; AFTER is the current build.
- Either side can be a file or `git:<commit>:<path-in-repo>` (read with `git show`, never changes the repo).
- Label them so the owner knows what each is: `--label-before "BEFORE (submitted)" --label-after "AFTER (current, <sha>)"`.

## Step 2: run the mode that fits

```bash
S=${CLAUDE_PLUGIN_ROOT}/skills/pdf-before-after/before_after.py
python3 -I $S diff   BEFORE AFTER --out <dir>                       # every changed region, auto, + index.md
python3 -I $S figure BEFORE AFTER --out <dir> --caption "Figure 1"  # a figure or table by caption label
python3 -I $S phrase BEFORE AFTER --out <dir> --spec items.json     # named spans, one image per checklist item
python3 -I $S pages  BEFORE AFTER --out <dir>                       # all pages as thumbnails, page counts
python3 -I $S text   before.txt after.txt --out <dir> --name card   # text files: changed lines side by side
```

`items.json` for phrase mode: `[{"name": "5a_abstract", "title": "5. Abstract: judge polishes",
"before": ["For the larger", "has to learn."], "after": ["For the larger", "learn both."]}]`. Start and end are word
sequences from the PDF text (`pdftotext`); the end matches the first occurrence after the start, so pick an end that is
unique in the paragraph. Inside the span only the words that differ are highlighted.

Moves between versions (a table that starts on another page) still pair correctly in figure mode; in diff mode a block
that only moved is skipped, and renumbered labels ("Table 1" to "Table 2") show as small changes.

## Step 3: check before sending

Open every PNG at full size before it goes to the owner:

- the highlight sits on the words that really changed (a false hit on a word broken by a hyphen at a line end means the
  comparison key needs widening; hyphens are already ignored);
- the crop shows enough context to find the place in the paper;
- nothing private is in an image that will be committed: a text-mode image of a card that used to hold a name shows the
  name on the BEFORE side, so keep such images out of public repos and send them directly.

## Step 4: deliver

One image per changed item, grouped by the checklist or review item it answers, plus `pages_overview.png` when the page
count matters. Send the images to the owner (file cards), give the table of item, status and image name, and the
commit-pinned link of the AFTER PDF.

Requirements: poppler-utils (`pdftotext`, `pdftoppm`, `pdfinfo`) and Pillow.
