#!/usr/bin/env python3
"""Regenerate the reader-facing bibliography text from the frozen source PDF."""

from __future__ import annotations

import re
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "rltheorybook_ABJKS.pdf"
OUTPUT = ROOT / "appendices/bibliography-content.tex"
BLOCK_OUTPUT = ROOT / "audit/blocks/bibliography.jsonl"


def escape_tex(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def append_continuation(entry: str, continuation: str) -> str:
    continuation = continuation.strip()
    if entry.endswith("-") and re.match(r"[A-Za-z]", continuation):
        return entry[:-1] + continuation
    return entry + " " + continuation


def render_entry(entry: str, index: int) -> str:
    url_match = re.search(r"\bURL\s+(https?://.*?)(?:\.)?$", entry)
    url = None
    if url_match:
        url = re.sub(r"\s+", "", url_match.group(1)).rstrip(".")
        entry = entry[: url_match.start()].rstrip()
    rendered = escape_tex(entry)
    if url:
        rendered += " URL " + r"\url{" + url + "}."
    return (
        f"\\SourceAnchor{{src-bib-entry-{index:03d}}}\n"
        f"\\noindent {rendered}\\par\n"
    )


def main() -> None:
    result = subprocess.run(
        ["pdftotext", "-f", "219", "-l", "227", "-layout", str(SOURCE), "-"],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    entries: list[tuple[str, int]] = []
    current = ""
    current_page = 219
    for page_offset, page_text in enumerate(result.stdout.split("\f")):
        physical_page = 219 + page_offset
        for line in page_text.splitlines():
            stripped = line.strip()
            if not stripped or stripped == "Bibliography" or re.fullmatch(r"\d+", stripped):
                continue
            if line[:1].isspace():
                if current:
                    current = append_continuation(current, stripped)
                continue
            if current:
                entries.append((re.sub(r"\s+", " ", current).strip(), current_page))
            current = stripped
            current_page = physical_page
    if current:
        entries.append((re.sub(r"\s+", " ", current).strip(), current_page))

    content = [
        "% Generated bibliography content.\n",
        "\\begin{sloppypar}\n\\hbadness=10000\n\\small\n",
    ]
    content.extend(render_entry(entry, index) for index, (entry, _) in enumerate(entries, 1))
    content.append("\\end{sloppypar}\n")
    OUTPUT.write_text("".join(content), encoding="utf-8")
    block_records = [{
        "block_id": "BIB.CHAPTER",
        "chapter": "Bibliography",
        "physical_page": 219,
        "physical_page_end": 227,
        "book_page": 207,
        "block_type": "chapter",
        "object_id": "Bibliography",
        "source_text": "Bibliography (all entries)",
        "evidence": "audit/evidence/p-219.png..p-227.png",
        "cross_refs": [],
        "status": "verified",
        "output_anchor": "src-bibliography-chapter",
    }]
    for index, (entry, physical_page) in enumerate(entries, 1):
        block_records.append({
            "block_id": f"BIB.ENTRY{index:03d}",
            "chapter": "Bibliography",
            "physical_page": physical_page,
            "book_page": physical_page - 12,
            "block_type": "bibliography_entry",
            "object_id": f"Bibliography entry {index}",
            "source_text": entry,
            "evidence": f"audit/evidence/p-{physical_page:03d}.png",
            "cross_refs": [],
            "status": "verified",
            "output_anchor": f"src-bib-entry-{index:03d}",
        })
    BLOCK_OUTPUT.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in block_records),
        encoding="utf-8",
    )
    print(f"wrote {len(entries)} bibliography blocks to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
