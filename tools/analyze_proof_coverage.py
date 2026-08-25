#!/usr/bin/env python3
"""Report likely source proof objects that lack a corresponding Chinese proof marker."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "rltheorybook_ABJKS.pdf"
TEX_FILES = [
    ROOT / "chapter1/chapter1.tex",
    ROOT / "chapters2-4/chapters2-4.tex",
    ROOT / "chapters5-8/chapters5-8.tex",
    ROOT / "chapters9-12/chapters9-12.tex",
    ROOT / "chapters13-14/chapters13-14.tex",
    ROOT / "appendices/appendices.tex",
]

KINDS = r"Theorem|Lemma|Proposition|Corollary|Assumption|Definition|Example|Fact|Claim"
SOURCE_OBJECT = re.compile(rf"^\s*({KINDS})\s+((?:\d+|[AB])\.\d+)\b")
SOURCE_NAMED_PROOF = re.compile(rf"^\s*Proof(?: sketch)? of (?:the )?({KINDS})\s+((?:\d+|[AB])\.\d+)", re.I)
SOURCE_PROOF = re.compile(r"^\s*Proof\.")

ZH_KIND = {
    "定理": "Theorem", "引理": "Lemma", "命题": "Proposition",
    "推论": "Corollary", "假设": "Assumption", "定义": "Definition",
    "示例": "Example", "事实": "Fact", "断言": "Claim",
}
ZH_OBJECT = re.compile(
    r"^\s*(?:\\textbf\{)?"
    r"(定理|引理|命题|推论|假设|定义|示例|事实|断言)\s*"
    r"((?:\d+|[AB])\.\d+)(?:（[^）]*）)?[。：]"
)
BOOK_OBJECT = re.compile(
    r"\\begin\{bookobject\}\{(" + KINDS + r")\}\{((?:\d+|[AB])\.\d+)\}"
)
ZH_NAMED_PROOF = re.compile(
    r"(?:定理|引理|命题|推论)\s*((?:\d+|[AB])\.\d+)\s*的(?:完整)?证明"
    r"|证明(?:定理|引理|命题|推论)\s*((?:\d+|[AB])\.\d+)"
)
ZH_PROOF = re.compile(
    r"\\textbf\{证明(?:（[^）]*）)?[。：]\}"
    r"|^\s*证明(?:（[^）]*）)?[。：]"
)


def source_proofs() -> set[str]:
    text = subprocess.run(
        ["pdftotext", "-f", "15", "-l", "218", "-layout", str(SOURCE), "-"],
        check=True, text=True, stdout=subprocess.PIPE,
    ).stdout
    current = None
    found: set[str] = set()
    for line in text.splitlines():
        obj = SOURCE_OBJECT.match(line)
        if obj:
            current = f"{obj.group(1)} {obj.group(2)}"
        named = SOURCE_NAMED_PROOF.match(line)
        if named:
            found.add(f"{named.group(1).title()} {named.group(2)}")
        elif SOURCE_PROOF.match(line) and current:
            found.add(current)
    return found


def chinese_proofs(source: set[str]) -> set[str]:
    found: set[str] = set()
    for path in TEX_FILES:
        current = None
        for line in path.read_text(encoding="utf-8").splitlines():
            book = BOOK_OBJECT.search(line)
            if book:
                current = f"{book.group(1)} {book.group(2)}"
            else:
                obj = ZH_OBJECT.search(line)
                if obj:
                    current = f"{ZH_KIND[obj.group(1)]} {obj.group(2)}"
            named = ZH_NAMED_PROOF.search(line)
            if named:
                number = named.group(1) or named.group(2)
                candidates = [item for item in source if item.endswith(" " + number)]
                if len(candidates) == 1:
                    found.add(candidates[0])
            elif ZH_PROOF.search(line) and current:
                found.add(current)
    return found


def main() -> None:
    source = source_proofs()
    translated = chinese_proofs(source)
    print(f"source proof objects: {len(source)}")
    print(f"Chinese proof objects with markers: {len(translated)}")
    print("likely missing or unassociated:")
    for item in sorted(source - translated):
        print(item)


if __name__ == "__main__":
    main()
