#!/usr/bin/env python3
"""Extract a PDF-denominator source-block ledger for the conversion audit.

The reader-facing TeX deliberately contains no page/evidence metadata.  This
script keeps that information in the audit sidecar and maps every extracted
source block to the nearest preserved output anchor.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "audit/source_manifest.json"
OLD_BLOCKS = ROOT / "audit/blocks"
OUT = ROOT / "audit/source_blocks.jsonl"
PDF = ROOT / "rltheorybook_ABJKS.pdf"

FORMAL_RE = re.compile(
    r"^(Theorem|Lemma|Proposition|Corollary|Assumption|Definition|Example|Fact|Claim)\s+"
    r"((?:\d+|[AB])\.\d+)\b"
)
ALGORITHM_RE = re.compile(r"^Algorithm\s+(\d+)\b")
SECTION_RE = re.compile(r"^(?:(?:\d+|[AB])(?:\.\d+){0,3})\s+\S")
REF_RE = re.compile(
    r"\b(?:Theorem|Lemma|Proposition|Corollary|Assumption|Definition|Example|Fact|Claim|"
    r"Algorithm|Figure|Table|Equation|Section|Chapter|Appendix)\s+"
    r"(?:\d+|[AB])(?:\.\d+)*\b"
)

FOOTNOTE_PHRASES = (
    "Equivalently, one can state bounds that scale polynomially",
    "The strongly polynomial runtime stated in Table 1.1",
    "Allowing stochastic rewards with bounded support",
    "See Definition A.2",
    "Extending to an initial distribution",
    "Technically one cannot use one query",
)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_anchor_map() -> dict[str, str]:
    result: dict[str, str] = {}
    for path in sorted(OLD_BLOCKS.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            object_id = item.get("object_id")
            anchor = item.get("output_anchor")
            if object_id and anchor:
                result.setdefault(object_id, anchor)
    return result


def ranges(manifest: dict) -> list[tuple[int, int, str, str]]:
    result: list[tuple[int, int, str, str]] = []
    for item in manifest["chapters"]:
        result.append((item["physical_start"], item["physical_end"], str(item["chapter"]), item["volume"]))
    for item in manifest["appendices"]:
        result.append((item["physical_start"], item["physical_end"], str(item["appendix"]), item["volume"]))
    return result


def page_owner(page: int, page_ranges: list[tuple[int, int, str, str]]) -> tuple[str, str] | None:
    for start, end, chapter, volume in page_ranges:
        if start <= page <= end:
            return chapter, volume
    return None


def chapter_anchor(chapter: str, anchors: dict[str, str]) -> str | None:
    key = f"Chapter {chapter}" if chapter.isdigit() else (
        "Bibliography" if chapter == "Bibliography" else f"Appendix {chapter}"
    )
    return anchors.get(key)


def clean_page(text: str, page: int) -> str:
    lines = text.replace("\u0003", "").replace("\f", "").splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    # Printed folio is physical page minus twelve.  Remove only a stand-alone
    # first/last folio, never a number embedded in source content.
    folio = str(page - 12)
    if lines and lines[0].strip() == folio:
        lines.pop(0)
    if lines and lines[-1].strip() == folio:
        lines.pop()
    return "\n".join(lines).strip()


def split_blocks(text: str) -> list[str]:
    chunks = re.split(r"\n\s*\n+", text)
    result: list[str] = []
    boundary = re.compile(
        r"(?<=[.!?])\s+(?="
        r"(?:Theorem|Lemma|Proposition|Corollary|Assumption|Definition|Example|Fact|Claim)\s+"
        r"(?:\d+|[AB])\.\d+(?:\s*\(|\.)|Algorithm\s+\d+\b|Proof(?:\s+sketch)?\.)"
    )
    for chunk in chunks:
        flat = re.sub(r"[ \t]+", " ", chunk.replace("\n", " ")).strip()
        if not flat:
            continue
        result.extend(piece.strip() for piece in boundary.split(flat) if piece.strip())
    return result


def classify(text: str) -> str:
    if any(phrase.lower() in text.lower() for phrase in FOOTNOTE_PHRASES):
        return "footnote"
    if FORMAL_RE.match(text):
        return FORMAL_RE.match(text).group(1).lower()  # type: ignore[union-attr]
    if ALGORITHM_RE.match(text):
        return "algorithm"
    if text.startswith("Proof"):
        return "proof"
    if re.match(r"^(Figure|Table)\s+\d", text):
        return "figure_caption" if text.startswith("Figure") else "table_caption"
    if SECTION_RE.match(text) or re.match(r"^(Chapter|Appendix|Part)\b", text):
        return "heading"
    letters = len(re.findall(r"[A-Za-z]", text))
    mathish = len(re.findall(r"[=≤≥∑√⊤∥∆δγλϵεµπφθΛΣΩ]|\^|_", text))
    if mathish >= 3 and letters < max(20, len(text) // 4):
        return "equation"
    return "prose"


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    anchors = load_anchor_map()
    page_ranges = ranges(manifest)
    nonchapter = {item["physical_page"]: item for item in manifest["nonchapter_pages"]}
    records: list[dict] = []
    current_anchor: str | None = None
    current_object: str | None = None

    for page in range(15, 228):
        owner = page_owner(page, page_ranges)
        special = nonchapter.get(page)
        if owner is None:
            if special and special["type"] == "intentional_empty":
                records.append({
                    "block_id": f"SRC.P{page:03d}.B001",
                    "physical_page": page,
                    "book_page": page - 12,
                    "chapter": None,
                    "block_type": "intentional_empty",
                    "source_text": "",
                    "source_sha256": digest(""),
                    "cross_refs": [],
                    "evidence": f"audit/evidence/p-{page:03d}.png",
                    "status": "verified",
                    "output_anchor": None,
                    "output_file": None,
                })
                continue
            chapter, volume = "frontmatter", ""
        else:
            chapter, volume = owner

        raw = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(PDF), "-"],
            check=True, text=True, stdout=subprocess.PIPE,
        ).stdout
        blocks = split_blocks(clean_page(raw, page))
        if owner is not None and (current_anchor is None or (blocks and re.match(r"^Chapter\b|^Appendix\b|^Bibliography\b", blocks[0]))):
            current_anchor = chapter_anchor(chapter, anchors)
            current_object = None

        for index, text in enumerate(blocks, 1):
            kind = classify(text)
            object_id = None
            formal = FORMAL_RE.match(text)
            algorithm = ALGORITHM_RE.match(text)
            if formal:
                object_id = f"{formal.group(1)} {formal.group(2)}"
            elif algorithm:
                object_id = f"Algorithm {algorithm.group(1)}"
            if object_id:
                current_object = object_id
                current_anchor = anchors.get(object_id, current_anchor)
            elif kind == "heading" and owner is not None:
                current_object = None
                current_anchor = chapter_anchor(chapter, anchors)

            mapped = bool(current_anchor) or kind == "intentional_empty"
            records.append({
                "block_id": f"SRC.P{page:03d}.B{index:03d}",
                "physical_page": page,
                "book_page": page - 12,
                "chapter": chapter,
                "block_type": kind,
                "object_id": object_id or current_object,
                "source_text": text,
                "source_sha256": digest(text),
                "cross_refs": sorted(set(REF_RE.findall(text))),
                "evidence": f"audit/evidence/p-{page:03d}.png",
                "status": "mapped" if mapped else "missing_translation",
                "output_anchor": current_anchor,
                "output_file": f"{volume}/{volume}.tex" if volume and volume != "appendices" else (
                    "appendices/appendices.tex" if volume == "appendices" else None
                ),
            })

    OUT.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in records), encoding="utf-8")
    counts: dict[str, int] = {}
    for item in records:
        counts[item["block_type"]] = counts.get(item["block_type"], 0) + 1
    missing = sum(item["status"] == "missing_translation" for item in records)
    print(json.dumps({"records": len(records), "types": counts, "missing_translation": missing}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
