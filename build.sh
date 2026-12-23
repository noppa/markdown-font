#!/bin/sh
# Builds the demo fonts from fonts installed on the system (paths are Arch's).
# Usage: PYTHON=path/to/python ./build.sh   (needs: pip install fonttools brotli)
set -e
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
NOTO=${NOTO:-/usr/share/fonts/noto}
ADW=${ADW:-/usr/share/fonts/Adwaita}
mkdir -p dist

sans() {
  "$PY" build.py --regular "$NOTO/NotoSans-Regular.ttf" --bold "$NOTO/NotoSans-Bold.ttf" \
    --italic "$NOTO/NotoSans-Italic.ttf" --bolditalic "$NOTO/NotoSans-BoldItalic.ttf" \
    --code "$NOTO/NotoSansMono-Regular.ttf" "$@"
}
mono() {
  "$PY" build.py --regular "$ADW/AdwaitaMono-Regular.ttf" --bold "$ADW/AdwaitaMono-Bold.ttf" \
    --italic "$ADW/AdwaitaMono-Italic.ttf" --bolditalic "$ADW/AdwaitaMono-BoldItalic.ttf" \
    --code "$ADW/AdwaitaMono-Regular.ttf" "$@"
}
sans --name "Markdown Sans" -o dist/MarkdownSans.woff2
sans --name "Markdown Sans CommonMark" --star italic -o dist/MarkdownSans-CommonMark.woff2
mono --name "Markdown Mono" -o dist/MarkdownMono.woff2
mono --name "Markdown Mono CommonMark" --star italic -o dist/MarkdownMono-CommonMark.woff2
