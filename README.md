# markdown-font

Font with built-in markdown formatting. Set it as the `font-family` of a plain
`<textarea>` and `**bold**`, `_italic_`, `` `code` `` and `# headings` are styled
as you type, without JavaScript. The markers stay visible, but dimmed.

Status: working prototype. Open `index.html` to try it. See [PLAN.md](PLAN.md)
for how it works, browser results and known limitations.

## Build

    pip install fonttools brotli uharfbuzz
    ./build.sh          # source font paths default to Arch's; see the script

`build.py` accepts any five static TTFs. `--star italic` gives CommonMark
meaning to `*single*` asterisks; by default they are bold.

The code is MIT. The fonts in `dist/` are under the SIL Open Font License, see
`dist/OFL.txt`.
