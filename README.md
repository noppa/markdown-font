# markdown-font

Font with built-in markdown formatting. Set it as the `font-family` of a plain
`<textarea>` and `**bold**`, `*italic*` / `_italic_`, `` `code` `` and `# headings` are styled
as you type, without JavaScript. The markers stay visible, but dimmed.

![A plain textarea showing formatted markdown](screenshot.png)

Status: working prototype. Open `index.html` to try it. See [PLAN.md](PLAN.md)
for how it works, browser results and known limitations.

## Use

    @font-face { font-family: "Markdown Sans"; src: url(MarkdownSans.woff2); }
    textarea { font-family: "Markdown Sans", sans-serif; white-space: pre; }

`white-space: pre` turns off line wrapping and is recommended: in Chrome and
Safari, a bold or italic span that wraps loses its styling after the first line,
and in Chrome very long wrapped paragraphs are slow to type in. Firefox has
neither problem.

## Build

    pip install fonttools brotli uharfbuzz
    ./build.sh          # source font paths default to Arch's; see the script

`build.py` accepts any five static TTFs.

The code is MIT. The fonts in `dist/` are under the SIL Open Font License, see
`dist/OFL.txt`.
