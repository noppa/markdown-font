#!/usr/bin/env python3
"""Build a font that formats markdown by itself, using only OpenType GSUB.

Four static TTFs (regular/bold/italic/bold-italic) plus one for inline code are
packed into a single font. Generated contextual lookups then pick the right glyphs.
See PLAN.md for how the matching works.
"""
import argparse
from itertools import product

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.transform import Transform
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

CHARS = [
    *range(0x20, 0x7F), *range(0xA0, 0x180), 0x218, 0x219, 0x21A, 0x21B,
    *range(0x2010, 0x2015), *range(0x2018, 0x201F), 0x2020, 0x2021, 0x2022,
    0x2026, 0x2030, 0x2039, 0x203A, 0x20AC, 0x2122, 0x2190, 0x2191, 0x2192,
    0x2193, 0x2212, 0x2260, 0x2264, 0x2265,
]

# Display styles. Every glyph exists in each of these, plus an invisible-in-
# practice "marked" twin (.m) that is only used while the lookups are running
# and a grey "quoted" twin (.q) that is swapped in at the very end.
STYLES = ["r", "b", "i", "bi", "code"]
BOLD = {"r": "b", "b": "b", "i": "bi", "bi": "bi", "code": "code"}
ITALIC = {"r": "i", "i": "i", "b": "bi", "bi": "bi", "code": "code"}
CODE = {s: "code" for s in STYLES}

# Delimiter token kinds. S = single; A, B = first and second char of a double.
# o/c/x = can open / can close / can do either; O/C = resolved opener / closer.
PARTS = ["S", "A", "B"]
CAN = ["o", "c", "x"]
STAR, UNDER, TICK, HASH = 0x2A, 0x5F, 0x60, 0x23
KINDS = {
    STAR: [p + k for p in PARTS for k in CAN + ["O", "C"]] + ["L"],
    UNDER: [p + k for p in PARTS for k in CAN + ["O", "C"]],
    TICK: ["Sx", "SO", "SC"],
    HASH: ["L"],
    0x20: ["L"],            # line-start indentation
    0x2D: ["L"], 0x2B: ["L"], 0x3E: ["L"],  # - + >
}
RESOLVED = {"SO", "SC", "AO", "AC", "BO", "BC", "L"}

PALETTE = [
    (0.50, 0.53, 0.58, 1.0),   # 0: markers
    (0.50, 0.53, 0.58, 0.20),  # 1: code background
    (0.50, 0.53, 0.58, 1.0),   # 2: quoted text
]
FOREGROUND = 0xFFFF


def name(cp, style="r", kind="", marked=False, quoted=False):
    n = f"u{cp:04X}"
    if kind:
        n += "." + kind
    if style != "r":
        n += "." + style
    return n + (".m" if marked else "") + (".q" if quoted else "")


def cls(glyphs):
    glyphs = list(dict.fromkeys(glyphs))
    assert glyphs
    return "[" + " ".join(glyphs) + "]"


class Rules:
    """Generates the feature code."""

    def __init__(self, chars):
        self.chars = chars
        self.out = []
        self.passes = []
        # (cp, kind) for everything that can appear in text
        self.items = [(cp, k) for cp in chars for k in [""] + KINDS.get(cp, [])]

    def glyphs(self, items=None, styles=STYLES, marked=(False,)):
        return [name(cp, s, k, m) for cp, k in (items or self.items)
                for s in styles for m in marked]

    def single(self, lookup, mapping):
        self.out.append(f"lookup {lookup} {{")
        self.out.append(f"  sub {cls(mapping)} by [{' '.join(mapping.values())}];")
        self.out.append(f"}} {lookup};")
        return lookup

    def chain(self, lookup, rules):
        self.out.append(f"lookup {lookup} {{")
        self.out += ["  " + r for r in rules]
        self.out.append(f"}} {lookup};")
        self.passes.append(lookup)

    def to_kind(self, cp, kind, sources, styles=STYLES):
        """Single substitution setting a token kind, keeping the style."""
        return self.single(
            f"to_{cp:04X}_{kind}",
            {name(cp, s, k): name(cp, s, kind) for k in sources for s in styles})

    def line_starts(self):
        """Headings, list bullets, quotes. Runs first: everything is still .r"""
        any_ = cls(self.glyphs())
        space, indent = name(0x20), name(0x20, kind="L")
        to_indent = self.single("to_indent", {space: indent})
        self.chain("indent", [
            f"sub {indent} {space}' lookup {to_indent};",
            f"ignore sub {any_} {space}';",
            f"sub {space}' lookup {to_indent};",
        ])

        bullets = [name(c) for c in (STAR, 0x2D, 0x2B)]
        to_l = self.single("to_line_marker", {
            name(c): name(c, kind="L") for c in (STAR, 0x2D, 0x2B, 0x3E, HASH)})
        h, quote = name(HASH), name(0x3E)
        rules = []
        for ctx in (indent + " ", None):
            if ctx is None:
                rules.append(f"ignore sub {any_} {cls(bullets + [quote, h])}';")
            c = ctx or ""
            rules.append(f"sub {c}{cls(bullets)}' lookup {to_l} {space};")
            rules.append(f"sub {c}{quote}' lookup {to_l};")
            if ctx is None:
                for n in range(6, 0, -1):
                    rules.append("sub " + f"{h}' lookup {to_l} " * n + f"{space};")
        self.chain("line_markers", rules)

        # Heading text simply becomes bold, left to right.
        plain = [(cp, k) for cp, k in self.items if k != "L"]
        to_bold = self.single("heading_bold", {
            name(cp, "r", k): name(cp, "b", k) for cp, k in plain})
        self.chain("heading", [
            f"sub {cls([name(HASH, kind='L')] + self.glyphs(plain, ['b']))} "
            f"{cls(self.glyphs(plain, ['r']))}' lookup {to_bold};"])

    def tokenize_code(self):
        t = cls(name(TICK, s) for s in STYLES)
        to = self.to_kind(TICK, "Sx", [""])
        self.chain("tick_tokens", [
            f"ignore sub {t} {t}';",
            f"ignore sub {t}' {t};",
            f"ignore sub {name(0x5C)} {t}';",
            f"sub {t}' lookup {to};",
        ])

    def tokenize(self, cp):
        """Classify runs of * or _ by CommonMark's flanking rules."""
        styles = [s for s in STYLES if s != "code"]
        d = cls(name(cp, s) for s in styles)
        spaces = [(c, k) for c, k in self.items if c in (0x20, 0xA0)]
        alnum = [(c, k) for c, k in self.items if chr(c).isalnum()]
        punct = [i for i in self.items
                 if i not in spaces and i not in alnum and i != (cp, "")]
        groups = {"space": cls(self.glyphs(spaces)), "punct": cls(self.glyphs(punct)),
                  "alnum": cls(self.glyphs(alnum)), "edge": ""}
        to = {p + k: self.to_kind(cp, p + k, [""], styles) for p in PARTS for k in CAN}

        def can(prev, nxt):
            blank = ("space", "edge")
            left = nxt not in blank and (nxt != "punct" or prev != "alnum")
            right = prev not in blank and (prev != "punct" or nxt != "alnum")
            if cp == UNDER:
                left, right = (left and (not right or prev == "punct"),
                               right and (not left or nxt == "punct"))
            return {(1, 0): "o", (0, 1): "c", (1, 1): "x"}.get((left, right))

        bs = cls(name(0x5C, s) for s in styles)
        rules = [f"ignore sub {bs} {d}';", f"ignore sub {d} {d}';",
                 f"ignore sub {d}' {d}' {d}' {d}';"]
        # "edge" is the absence of context, so it must be tried last.
        order = ["space", "punct", "alnum", "edge"]
        for n in (3, 2, 1):
            for prev, nxt in product(order, order):
                k = can(prev, nxt)
                parts = {1: "S", 2: "AB", 3: "SAB" if k == "c" else "ABS"}[n]
                if k is None or (n == 3 and k == "x"):
                    rules.append(f"ignore sub {groups[prev]} {(d + chr(39) + ' ') * n}{groups[nxt]};")
                else:
                    rules.append(f"sub {groups[prev]} "
                                 + " ".join(f"{d}' lookup {to[p + k]}" for p in parts)
                                 + f" {groups[nxt]};")
        self.chain(f"tokens_{cp:04X}", rules)

    def span(self, tag, cp, double, style_map):
        """Match pairs of one delimiter at any distance and restyle between.

        1. right to left: mark all text that has a closer somewhere after it
        2. left to right: unmark it again unless an opener precedes it
        3. marked -> styled
        """
        first, last = ("A", "B") if double else ("S", "S")

        def tok(part, kinds):
            kinds = [part + k for k in kinds if part + k in KINDS[cp]]
            return self.glyphs([(cp, k) for k in kinds])

        own = {(cp, p + k) for p in {first, last} for k in CAN + ["O", "C"]}
        text = [i for i in self.items if i not in own]
        plain, marked = self.glyphs(text), self.glyphs(text, marked=(True,))
        m = cls(marked)

        self.chain(f"{tag}_mark", [
            f"rsub {cls(plain)}' {cls(tok(first, 'cx') + marked)} by {m};"])

        unmark = self.single(f"{tag}_to_plain", dict(zip(marked, plain)))
        to = {p + k: self.to_kind(cp, p + k, [p + c for c in CAN if p + c in KINDS[cp]])
              for p in {first, last} for k in "OC"}
        rules = [f"sub {m} {cls(tok(first, 'cx'))}' lookup {to[first + 'C']};"]
        if double:
            rules += [
                f"sub {cls(tok('A', 'ox'))}' lookup {to['AO']} {cls(tok('B', 'ox'))} {m};",
                f"sub {cls(tok('A', 'O'))} {cls(tok('B', 'ox'))}' lookup {to['BO']};",
                f"sub {cls(tok('A', 'C'))} {cls(tok('B', 'cx'))}' lookup {to['BC']};"]
        else:
            rules.append(f"sub {cls(tok('S', 'ox'))}' lookup {to['SO']} {m};")
        rules += [f"ignore sub {cls(tok(last, 'O') + marked)} {m}';",
                  f"sub {m}' lookup {unmark};"]
        self.chain(f"{tag}_match", rules)

        self.passes.append(self.single(f"{tag}_apply", {
            name(c, s, k, True): name(c, style_map[s], k)
            for c, k in text for s in STYLES}))

    def quote(self):
        """Grey out the rest of a quote line. Runs last, on the final styles."""
        grey = {name(c, s, k): name(c, s, k, quoted=True)
                for c, k in self.items if (c, k) != (0x3E, "L") for s in STYLES}
        to_grey = self.single("to_quoted", grey)
        self.chain("quote", [
            f"sub {cls([name(0x3E, kind='L'), *grey.values()])} "
            f"{cls(grey)}' lookup {to_grey};"])

    def build(self):
        self.line_starts()
        self.tokenize_code()
        self.span("code", TICK, False, CODE)
        self.tokenize(STAR)
        self.tokenize(UNDER)
        self.span("star2", STAR, True, BOLD)
        self.span("under2", UNDER, True, BOLD)
        self.span("star1", STAR, False, ITALIC)
        self.span("under1", UNDER, False, ITALIC)
        self.quote()
        feature = "\n".join(f"  lookup {p};" for p in self.passes)
        return ("languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
                + "\n".join(self.out)
                # rclt as well, because Chromium turns calt off when CSS
                # letter-spacing is set. Shared lookups still only run once.
                + "".join(f"\nfeature {t} {{\n{feature}\n}} {t};\n"
                          for t in ("calt", "rclt")))


def load(path, upem):
    """Return cp -> (glyph, advance), scaled to upem and without components."""
    font = TTFont(path)
    scale = upem / font["head"].unitsPerEm
    glyph_set, cmap = font.getGlyphSet(), font.getBestCmap()

    def get(cp):
        g = glyph_set[cmap[cp]]
        rec = DecomposingRecordingPen(glyph_set)
        g.draw(rec)
        pen = TTGlyphPen(None)
        rec.replay(TransformPen(pen, Transform(scale, 0, 0, scale, 0, 0)))
        return pen.glyph(), round(g.width * scale)
    return font, cmap, get


def box(x0, y0, x1, y1):
    pen = TTGlyphPen(None)
    pen.moveTo((x0, y0))
    for p in ((x0, y1), (x1, y1), (x1, y0)):
        pen.lineTo(p)
    pen.closePath()
    return pen.glyph()


def build(args):
    regular = TTFont(args.regular)
    upem = regular["head"].unitsPerEm
    sources = {s: load(p, upem) for s, p in zip(
        STYLES, [args.regular, args.bold, args.italic, args.bolditalic, args.code])}
    chars = [c for c in CHARS if all(c in cmap for _, cmap, _ in sources.values())]
    missing = {STAR, UNDER, TICK, HASH, 0x20, 0x5C} - set(chars)
    assert not missing, f"source fonts lack {missing}"

    rules = Rules(chars)
    empty = TTGlyphPen(None).glyph()
    glyphs, widths, colr = {".notdef": empty}, {".notdef": upem // 2}, {}
    ascent, descent = regular["hhea"].ascent, regular["hhea"].descent

    for style, cp in product(STYLES, chars):
        glyph, width = sources[style][2](cp)
        base = name(cp, style)
        bg = None
        if style == "code":
            bg = f"bg{width}"
            glyphs.setdefault(bg, box(0, round(descent * .85), width, round(ascent * .9)))
            widths[bg] = width
        for kind in [""] + KINDS.get(cp, []):
            n = name(cp, style, kind)
            glyphs[n], widths[n] = glyph, width
            # Transient only, never displayed; blank keeps them nearly free.
            t = name(cp, style, kind, True)
            glyphs[t], widths[t] = empty, width
            q = name(cp, style, kind, quoted=True)
            glyphs[q], widths[q] = glyph, width
            if kind in RESOLVED and cp != 0x20:
                # Layers must not be colour glyphs themselves, so use a copy.
                ink = f"ink.{base}"
                glyphs[ink], widths[ink] = glyph, width
                colr[n] = colr[q] = [(ink, 0)]
            elif bg:
                ink = f"ink.{base}"
                glyphs[ink], widths[ink] = glyph, width
                colr[n] = [(bg, 1), (ink, FOREGROUND)]
                colr[q] = [(bg, 1), (ink, 2)]
            elif cp not in (0x20, 0xA0):
                colr[q] = [(base, 2)]

    assert len(glyphs) < 65536
    fb = FontBuilder(upem, isTTF=True)
    fb.setupGlyphOrder(list(glyphs))
    fb.setupCharacterMap({cp: name(cp) for cp in chars})
    fb.setupGlyf(glyphs)
    glyf = fb.font["glyf"]
    fb.setupHorizontalMetrics({
        g: (w, getattr(glyf[g], "xMin", 0) or 0) for g, w in widths.items()})
    fb.setupHorizontalHeader(ascent=ascent, descent=descent)
    fb.setupNameTable({"familyName": args.name, "styleName": "Regular",
                       "uniqueFontIdentifier": args.name, "fullName": args.name,
                       "psName": args.name.replace(" ", ""),
                       "licenseDescription": regular["name"].getDebugName(13) or "",
                       "licenseInfoURL": regular["name"].getDebugName(14) or ""})
    fb.setupOS2(sTypoAscender=ascent, sTypoDescender=descent, sTypoLineGap=0,
                usWinAscent=ascent, usWinDescent=-descent)
    fb.setupPost(keepGlyphNames=not args.output.endswith(".woff2"))
    fb.font["COLR"] = buildCOLR(colr, version=0)
    fb.font["CPAL"] = buildCPAL([PALETTE])

    fea = rules.build()
    if args.fea:
        open(args.fea, "w").write(fea)
    addOpenTypeFeaturesFromString(fb.font, fea)
    fb.font.flavor = "woff2" if args.output.endswith(".woff2") else None
    fb.save(args.output)
    print(f"{args.output}: {len(chars)} characters, {len(glyphs)} glyphs")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for s in ("regular", "bold", "italic", "bolditalic", "code"):
        p.add_argument("--" + s, required=True, help=f"static TTF for {s}")
    p.add_argument("--name", default="Markdown Font")
    p.add_argument("--fea", help="also write the generated feature code here")
    p.add_argument("-o", "--output", required=True)
    build(p.parse_args())
