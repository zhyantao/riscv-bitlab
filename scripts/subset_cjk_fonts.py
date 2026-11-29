#!/usr/bin/env python3
"""Rebuild the subsetted Source Han Serif SC webfonts for this site.

The full Noto Serif SC / Source Han Serif SC is ~11 MB per weight. Instead of
shipping it whole, this script subsets it to exactly the CJK characters that
appear in the site's HTML pages and JS sources (both may contain user-facing
Chinese strings), and writes a compact woff2 per weight to
fonts/source-han-serif-sc/.

Latin glyphs are deliberately excluded: Latin text renders in ET Book, and the
@font-face rules in tufte.css claim only the CJK Unicode blocks.

Usage:
    python3 subset_cjk_fonts.py \
        --regular /path/to/NotoSerifSC-Regular.otf \
        --semibold /path/to/NotoSerifSC-SemiBold.otf

Requires fonttools + brotli (pip install fonttools brotli).
"""

import argparse
import html
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "fonts" / "source-han-serif-sc"

# Unicode blocks the @font-face rules claim (see tufte.css).
CJK_RANGES = (
    (0x3000, 0x303F),  # CJK symbols & punctuation
    (0x3400, 0x4DBF),  # CJK Extension A
    (0x4E00, 0x9FFF),  # CJK Unified Ideographs
    (0xF900, 0xFAFF),  # CJK Compatibility Ideographs
    (0xFF00, 0xFFEF),  # Halfwidth & fullwidth forms
)

SUFFIXES = {".html", ".js", ".cjs", ".json"}
SKIP_DIRS = {"fonts", ".git", "node_modules"}


def in_cjk(char: str) -> bool:
    return any(lo <= ord(char) <= hi for lo, hi in CJK_RANGES)


def collect(root: pathlib.Path) -> set[str]:
    chars: set[str] = set()
    for f in root.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in SUFFIXES:
            continue
        if any(part in SKIP_DIRS for part in f.parts):
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        # Strip markup so we only subset what is rendered.
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        for c in html.unescape(text):
            if in_cjk(c):
                chars.add(c)
    return chars


def subset(otf: pathlib.Path, chars: str, out: pathlib.Path) -> None:
    text_file = out.with_suffix(".chars.txt")
    text_file.write_text(chars, encoding="utf-8")
    subprocess.run(
        [
            sys.executable, "-m", "fontTools.subset",
            str(otf),
            f"--text-file={text_file}",
            "--layout-features=*",
            "--flavor=woff2",
            f"--output-file={out}",
        ],
        check=True,
    )
    text_file.unlink()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--regular", required=True, type=pathlib.Path)
    ap.add_argument("--semibold", required=True, type=pathlib.Path)
    args = ap.parse_args()

    chars = set(sorted(collect(REPO)))
    text = "".join(chars)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, otf in {"regular": args.regular, "semibold": args.semibold}.items():
        out = OUT_DIR / f"source-han-serif-sc-{name}.woff2"
        subset(otf, text, out)
        print(f"{out.relative_to(REPO)}  ({out.stat().st_size / 1024:.0f} KiB)")

    print(f"\n{len(chars)} unique CJK characters")


if __name__ == "__main__":
    main()
