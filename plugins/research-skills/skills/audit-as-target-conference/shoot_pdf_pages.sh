#!/usr/bin/env bash
# shoot_pdf_pages.sh <file.pdf> <out_folder> [dpi]
# Render every page of a PDF to <out_folder>/<pdfname>-NN.png at 96 dpi (= 100% zoom in a browser viewer,
# US-letter page = 816 x 1056 px). Prints the page count and the file list with pixel sizes.
# Why: the conference-reviewer audit must see the page the way a reviewer sees it at 100% zoom,
# so text that is unreadable at that size is caught before submission. Old shots of the same PDF are removed first,
# so a stale page can never be read after a shorter recompile.
set -euo pipefail
pdf="${1:-}"; out="${2:-}"; dpi="${3:-96}"
if [ -z "$pdf" ] || [ -z "$out" ]; then echo "usage: shoot_pdf_pages.sh <file.pdf> <out_folder> [dpi=96]" >&2; exit 2; fi
if [ ! -f "$pdf" ]; then echo "FAIL: no such pdf: $pdf" >&2; exit 2; fi
command -v pdftoppm >/dev/null || { echo "FAIL: pdftoppm missing (apt install poppler-utils)" >&2; exit 2; }
name="$(basename "$pdf" .pdf)"
mkdir -p "$out"
rm -f "$out/$name"-*.png
pdftoppm -r "$dpi" -png "$pdf" "$out/$name"
pages="$(pdfinfo "$pdf" 2>/dev/null | awk '/^Pages:/{print $2}')"
n="$(ls "$out/$name"-*.png 2>/dev/null | wc -l)"
echo "pdf: $pdf  dpi: $dpi  pages: $pages  png: $n  folder: $out"
if [ "$n" != "$pages" ]; then echo "FAIL: page count $pages != png count $n" >&2; exit 1; fi
for f in "$out/$name"-*.png; do
  printf '%s  %s\n' "$f" "$(file -b "$f" | grep -o '[0-9]* x [0-9]*' | head -1)"
done
