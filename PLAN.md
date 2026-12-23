# Plan and experiment log

Goal: a font that formats markdown on its own, so that a plain web text field
gets live formatting from `font-family` alone. Markers stay visible.
Inspiration: [FontWithASyntaxHighlighter](https://github.com/hlotvonen/FontWithASyntaxHighlighter).

**Verdict (2026-12-23): feasible.** One real limitation: in Chromium, a span
that soft-wraps loses its styling after the first line. Safari has it too.

## How it works

The font holds every character in five styles (regular, bold, italic, bold
italic, code). Generated GSUB lookups swap between them:

1. Line starts: `#` headings, `-` `*` `+` bullets, `>` quotes, indentation.
2. Backticks. Code is resolved first, so markers inside it are inert.
3. Runs of `*` and `_` are classified as can-open / can-close using
   CommonMark's flanking rules (simplified). This leaves `snake_case` and
   `2 * 3` alone.
4. For each of `**`, `__`, `*`, `_`:
   - right to left (reverse chaining, GSUB type 8): mark all text that has a
     closer after it
   - left to right (chaining context): unmark it unless an opener precedes it
   - swap marked glyphs to the new style
5. Quotes: everything after a line-start `>` turns grey, keeping its style. This
   runs last, so it only needs one extra copy of each finished glyph.

The two passes match pairs at any distance, so there is no length limit and
unclosed markers do nothing. Dimmed markers and the code background are COLR v0
layers; the colours can be changed with CSS `@font-palette-values`.

About 350 characters become about 6200 glyphs (the limit is 65535), at under
75 kB per woff2. Grey quotes (2026-12-24) added 15 kB of that, and 5-12% to
layout time in Chromium in a before/after run. The timings below predate them.

## Results

Tested with HarfBuzz 15.0, Chromium 159 and Firefox 162 on Linux. Oskari tested
Safari by hand: styling works, and soft wraps have the same problem as in
Chromium. `white-space: pre` and typing speed were not checked separately there.

| | Chromium | Firefox |
|---|---|---|
| Styling in a `<textarea>` | works | works |
| Span across soft wraps | **lost after the first line** | works |
| Same with `white-space: pre` | works | works |
| With `letter-spacing` | works (needs `rclt`, not only `calt`) | works |
| Span containing an emoji | not styled | not styled |

Time per typed character, including layout:

| Document | Chromium | Firefox |
|---|---|---|
| 100 paragraphs of 500 characters | 5 ms | 24 ms |
| 1000 lines of 63 characters | 1.2 ms | 30 ms |
| one 5000-character paragraph | **300 ms** | 9 ms |
| the same, `white-space: pre` | 8 ms | 9 ms |

Why Chromium differs: after choosing a line break it shapes the new line again,
and the font then sees neither the opener before it nor, on a middle line, the
closer after it. HarfBuzz flags nearly every position as unsafe to break, which
is what triggers this. Repeated shaping probably also explains the slow long
paragraph, but that has not been traced.

Experiment (2026-12-24, not kept): treat an unmatched `*` or `_` closer as if its
span began at the start of the shaped text. In Chromium this restored the last
line of a wrapped span, but not the middle lines, which contain no marker at all.
It also styles everything before a stray closer (`A stray closer* here`), in
Firefox too, and cannot work for backticks, which look the same on both ends.

With the proportional font a wrapped bold line can also overflow the field
slightly in Chromium. Not seen with the monospace font, where all styles have
equal widths.

## Limitations that come with the approach

- Formatting cannot cross a line break, so no fenced code blocks.
- Characters missing from the font fall back to another font, which ends the
  shaping run and with it the span.
- Headings can be bold but not taller, as the font does not control line height.

## Not done yet

- Kerning, combining marks and the source fonts' own features are dropped.
- Latin only.
- No strikethrough, links or `***` that is both opener and closer.

## Decisions

- `*single*` is italic, as in CommonMark (decided 2026-12-23). A variant where
  it was bold existed in the first prototype and has been removed.
- Soft wraps: recommend `white-space: pre` and leave it at that. The line is
  shaped again without its context, which a font can only partly work around
  (see the experiment above). The demo has wrapping off.

## Possible next steps

1. Strikethrough and links.
2. Restore kerning for the proportional font.
