#!/usr/bin/env python3
"""Shape strings with HarfBuzz and compare the style each character ends up in.

Usage: test_shaping.py FONT.ttf {bold|italic}   (needs: pip install uharfbuzz)
Expected strings use one letter per character: . regular, b bold, i italic,
z bold italic, c code, and # for a resolved (dimmed) marker.
"""
import sys

import uharfbuzz as hb

RESOLVED = {"SO", "SC", "AO", "AC", "BO", "BC", "L"}
CODES = {"r": ".", "b": "b", "i": "i", "bi": "z", "code": "c"}

COMMON = [
    ("plain text", ".........."),
    ("a **b c** d", "..##bbb##.."),
    ("_a b_ c", "#iii#.."),
    ("__a__ b", "##b##.."),
    ("**a _b_ c**", "##bb#z#bb##"),
    ("_a **b** c_", "#ii##z##ii#"),
    ("**a** b **c**", "##b##...##b##"),
    ("**unclosed", ".........."),
    ("unopened** a", "............"),
    ("snake_case_name", "..............."),
    ("2 * 3 * 4", "........."),
    ("a ** b ** c", "..........."),
    (r"\*a\* b", "......."),
    ("****", "...."),
    ("`a *b* c` d", "#ccccccc#.."),
    ("**a `b` c**", "##bb#c#bb##"),
    ("**a `b** c`", "....#ccccc#"),
    ("# Hi _x_ y", "#bbbb#z#bb"),
    ("### Hi", "###bbb"),
    ("#tag", "...."),
    ("a # b", "....."),
    ("- a", "#.."),
    ("  - a", "###.."),
    ("a - b", "....."),
    ("> q **b**", "#...##b##"),
    ("(**a**), b", ".##b##...."),
    ("**a**, **b**.", "##b##..##b##."),
    ("**" + "x " * 300 + "x**", "##" + "b" * 601 + "##"),
]
STAR = {
    "bold": [("*a* b", "#b#.."), ("***a***", "###b###"),
             ("* a *b*", "#...#b#"), ("*a _b_*", "#bb#z##"), ("a*b*c", ".#b#.")],
    "italic": [("*a* b", "#i#.."), ("***a***", "###z###"),
               ("* a *b*", "#...#i#"), ("**a *b* c**", "##bb#z#bb##"),
               ("*a **b** c*", "#ii##z##ii#")],
}


def main(path, star):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    failed = 0
    for text, want in COMMON + STAR[star]:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)
        assert len(buf.glyph_infos) == len(text)
        got = ""
        for info in buf.glyph_infos:
            parts = font.glyph_to_string(info.codepoint).split(".")[1:]
            if "m" in parts:
                got += "!"
            elif RESOLVED & set(parts):
                got += "#"
            else:
                got += next((CODES[p] for p in parts if p in CODES), ".")
        if got != want:
            failed += 1
            print(f"FAIL {text[:60]!r}\n  want {want[:60]}\n  got  {got[:60]}")
    print(f"{path}: {len(COMMON + STAR[star]) - failed} passed, {failed} failed")
    return failed


if __name__ == "__main__":
    sys.exit(bool(main(*sys.argv[1:])))
