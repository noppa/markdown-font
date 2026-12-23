#!/usr/bin/env python3
"""Shape strings with HarfBuzz and compare the style each character ends up in.

Usage: test_shaping.py FONT.ttf   (needs: pip install uharfbuzz)
Expected strings use one letter per character: . regular, b bold, i italic,
z bold italic, c code, and # for a resolved (dimmed) marker. In a quote (grey)
they are q, B, I, Z, C and #.
"""
import sys

import uharfbuzz as hb

RESOLVED = {"SO", "SC", "AO", "AC", "BO", "BC", "L"}
CODES = {"r": ".", "b": "b", "i": "i", "bi": "z", "code": "c"}

CASES = [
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
    ("> q **b**", "#qqq##B##"),
    ("> *i* `c` **_z_**", "#q#I#q#C#q###Z###"),
    ("  > q * r", "###qqqqqq"),
    (">q", "#q"),
    ("a > b", "....."),
    ("- a > b", "#......"),
    ("> " + "x " * 300, "#" + "q" * 601),
    ("(**a**), b", ".##b##...."),
    ("**a**, **b**.", "##b##..##b##."),
    ("*a* b", "#i#.."),
    ("***a***", "###z###"),
    ("* a *b*", "#...#i#"),
    ("a*b*c", ".#i#."),
    ("**a *b* c**", "##bb#z#bb##"),
    ("*a **b** c*", "#ii##z##ii#"),
    ("**" + "x " * 300 + "x**", "##" + "b" * 601 + "##"),
]


def main(path):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
    failed = 0
    for text, want in CASES:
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
                code = next((CODES[p] for p in parts if p in CODES), ".")
                got += code.upper().replace(".", "q") if "q" in parts else code
        if got != want:
            failed += 1
            print(f"FAIL {text[:60]!r}\n  want {want[:60]}\n  got  {got[:60]}")
    print(f"{path}: {len(CASES) - failed} passed, {failed} failed")
    return failed


if __name__ == "__main__":
    sys.exit(bool(main(sys.argv[1])))
