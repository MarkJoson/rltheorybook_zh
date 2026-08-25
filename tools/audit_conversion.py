#!/usr/bin/env python3
"""Release gate for the six-volume Chinese conversion.

The audit layer is deliberately separate from the reader-facing TeX/PDF.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from analyze_proof_coverage import chinese_proofs, source_proofs

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "audit/source_manifest.json"
BLOCK_DIR = ROOT / "audit/blocks"
REPORT = ROOT / "audit/release_report.json"
SOURCE_BLOCKS = ROOT / "audit/source_blocks.jsonl"
SOURCE_ERRATA = ROOT / "audit/source_errata.json"

FORBIDDEN = (
    "RLTA", "交叉引用：", "原页证据", "PDF物理页", "PDF 物理页",
    "原文页", "原页截图", "页面图片", "terra新增", "<terra",
    "TBD", "TODO", "PLACEHOLDER", "待补", "未解析",
)

EXPECTED_5_8 = {
    "Algorithm 3", "Algorithm 4", "Algorithm 5", "Algorithm 6", "Algorithm 7", "Algorithm 8",
    "Proposition 5.1", "Theorem 5.2", "Lemma 5.3", "Theorem 5.4", "Theorem 5.5",
    "Corollary 5.6", "Proposition 5.7", "Proposition 5.8", "Lemma 5.9", "Lemma 5.10",
    "Lemma 5.11", "Lemma 5.12", "Theorem 6.1", "Lemma 6.2", "Lemma 6.3", "Lemma 6.4",
    "Lemma 6.5", "Lemma 6.6", "Theorem 6.7", "Lemma 6.8", "Lemma 6.9", "Lemma 6.10",
    "Lemma 6.11", "Assumption 7.1", "Lemma 7.2", "Theorem 7.3", "Proposition 7.4",
    "Lemma 7.5", "Lemma 7.6", "Definition 8.1", "Definition 8.2", "Proposition 8.3",
    "Proposition 8.4", "Assumption 8.5", "Theorem 8.6", "Corollary 8.7", "Corollary 8.8",
    "Proposition 8.9", "Proposition 8.10", "Proposition 8.11", "Proposition 8.12",
    "Corollary 8.13", "Lemma 8.14", "Lemma 8.15", "Lemma 8.16",
}

EXPECTED_9_12 = {
    "Example 9.1", "Example 9.2", "Example 9.3", "Theorem 9.4", "Lemma 9.5",
    "Lemma 9.6", "Proposition 9.7", "Lemma 9.8", "Lemma 9.9",
    "Proposition 10.1", "Lemma 10.2", "Theorem 10.3", "Theorem 10.4",
    "Corollary 10.5", "Lemma 10.6", "Lemma 10.7", "Theorem 10.8",
    "Lemma 11.1", "Lemma 11.2", "Lemma 11.3", "Assumption 11.4",
    "Assumption 11.5", "Theorem 11.6", "Algorithm 9", "Lemma 12.1",
    "Theorem 12.2", "Theorem 12.3", "Theorem 12.4", "Lemma 12.5",
    "Fact 12.6", "Lemma 12.7", "Theorem 12.8", "Fact 12.9", "Lemma 12.10",
    "Lemma 12.11", "Fact 12.12", "Lemma 12.13",
}

EXPECTED_13_14 = {
    "Assumption 13.1", "Theorem 13.2", "Theorem 13.3", "Theorem 13.4",
    "Theorem 13.5", "Algorithm 10", "Algorithm 11", "Theorem 13.6",
    "Theorem 14.1", "Theorem 14.2", "Lemma 14.3", "Lemma 14.4",
    "Theorem 14.5", "Lemma 14.6", "Corollary 14.7", "Lemma 14.8",
    "Lemma 14.9", "Claim 14.10", "Claim 14.11",
}

EXPECTED_APPENDICES = {
    "Lemma A.1", "Definition A.2", "Theorem A.3", "Lemma A.4",
    "Theorem A.5", "Lemma A.6", "Lemma A.7", "Proposition A.8",
    "Lemma A.9", "Theorem A.10", "Lemma A.11", "Definition A.12",
    "Lemma A.13", "Lemma A.14", "Lemma A.15", "Lemma A.16",
    "Corollary A.17", "Lemma A.18", "Lemma A.19", "Lemma A.20",
    "Theorem B.1", "Lemma B.2", "Lemma B.3", "Lemma B.4",
}

TEX_OBJECT_RE = re.compile(
    r"\\begin\{bookobject\}\{(Algorithm|Theorem|Lemma|Proposition|Corollary|Assumption|Definition|Example|Fact|Claim)\}"
    r"\{((?:(?:[1-9]|1[0-4])(?:\.[0-9]+)?|[AB]\.[0-9]+))\}"
)
SOURCE_FORMAL_RE = re.compile(
    r"(?m)^ *(?:(Theorem|Lemma|Proposition|Corollary|Assumption|Definition|Example|Fact|Claim) +"
    r"((?:[0-9]+|[AB])\.[0-9]+)(?= +\(|\.)|Algorithm +([0-9]+)\b)"
)
ZH_FORMAL_RE = re.compile(
    r"(?m)^\s*(?:\\textbf\{)?"
    r"(定理|引理|命题|推论|假设|定义|示例|事实|断言)\s*"
    r"([0-9]+\.[0-9]+|[AB]\.[0-9]+)(?:（[^）]*）)?[。：]"
)
ZH_PARAGRAPH_FORMAL_RE = re.compile(
    r"\\paragraph\{(定理|引理|命题|推论|假设|定义|示例|事实|断言)\s*"
    r"([0-9]+\.[0-9]+|[AB]\.[0-9]+)(?:（[^）]*）)?\}"
)
ZH_KIND = {
    "定理": "Theorem", "引理": "Lemma", "命题": "Proposition",
    "推论": "Corollary", "假设": "Assumption", "定义": "Definition",
    "示例": "Example", "事实": "Fact", "断言": "Claim",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_blocks() -> list[dict]:
    records: list[dict] = []
    for path in sorted(BLOCK_DIR.glob("*.jsonl")):
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            record = json.loads(line)
            record["_file"] = str(path.relative_to(ROOT))
            record["_line"] = line_number
            records.append(record)
    return records


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    source = ROOT / manifest["source"]["path"]
    tex_paths = [ROOT / item for item in manifest["release"]["canonical_tex"]]
    tex_paths.append(ROOT / "appendices/bibliography-content.tex")
    pdf_paths = [ROOT / item for item in manifest["release"]["canonical_pdf"]]
    if manifest["release"].get("aggregate_tex"):
        tex_paths.append(ROOT / manifest["release"]["aggregate_tex"])
    if manifest["release"].get("aggregate_pdf"):
        pdf_paths.append(ROOT / manifest["release"]["aggregate_pdf"])
    blocks = load_blocks()
    source_blocks = load_jsonl(SOURCE_BLOCKS)

    errors: list[str] = []
    warnings: list[str] = []
    if sha256(source) != manifest["source"]["sha256"]:
        errors.append("source_hash_mismatch")

    ids = [record.get("block_id") for record in blocks]
    anchors = [record.get("output_anchor") for record in blocks if record.get("block_type") != "intentional_empty"]
    duplicate_ids = [key for key, value in Counter(ids).items() if key and value > 1]
    duplicate_anchors = [key for key, value in Counter(anchors).items() if key and value > 1]
    if duplicate_ids:
        errors.append(f"duplicate_block_ids:{duplicate_ids}")
    if duplicate_anchors:
        errors.append(f"duplicate_output_anchors:{duplicate_anchors}")

    unclassified = sum(record.get("block_type") in (None, "", "unclassified") for record in blocks)
    missing_translation = sum(record.get("status") != "verified" for record in blocks if record.get("block_type") != "intentional_empty")
    orphan_output = sum(not record.get("output_anchor") for record in blocks if record.get("block_type") != "intentional_empty")
    if unclassified:
        errors.append(f"unclassified:{unclassified}")
    if missing_translation:
        errors.append(f"missing_translation:{missing_translation}")
    if orphan_output:
        errors.append(f"orphan_output:{orphan_output}")

    source_ids = [record.get("block_id") for record in source_blocks]
    duplicate_source_ids = [key for key, value in Counter(source_ids).items() if key and value > 1]
    source_unclassified = sum(record.get("block_type") in (None, "", "unclassified") for record in source_blocks)
    source_missing_translation = sum(
        record.get("status") not in ("mapped", "verified")
        for record in source_blocks
        if record.get("block_type") != "intentional_empty"
    )
    source_orphan_output = sum(
        not record.get("output_anchor")
        for record in source_blocks
        if record.get("block_type") != "intentional_empty"
    )
    if duplicate_source_ids:
        errors.append(f"duplicate_source_block_ids:{duplicate_source_ids[:20]}")
    if source_unclassified:
        errors.append(f"source_unclassified:{source_unclassified}")
    if source_missing_translation:
        errors.append(f"source_missing_translation:{source_missing_translation}")
    if source_orphan_output:
        errors.append(f"source_orphan_output:{source_orphan_output}")

    tex_text = "\n".join(path.read_text(encoding="utf-8") for path in tex_paths)
    for token in FORBIDDEN:
        if token in tex_text:
            errors.append(f"forbidden_tex_token:{token}")
    if "\\includegraphics" in tex_text:
        errors.append("reader_tex_references_raster_image")

    object_ids = {f"{kind} {number}" for kind, number in TEX_OBJECT_RE.findall(tex_text)}
    formal_block_count = len(TEX_OBJECT_RE.findall(tex_text))
    formal_block_end_count = tex_text.count("\\end{bookobject}")
    if "\\BookObject" in tex_text:
        errors.append("legacy_book_object_macro")
    if formal_block_count != formal_block_end_count:
        errors.append(
            f"formal_block_unbalanced:{formal_block_count}!={formal_block_end_count}"
        )
    if formal_block_count != len(object_ids):
        errors.append("duplicate_formal_block_object_id")
    unboxed_formal_objects = {
        f"{ZH_KIND[kind]} {number}" for kind, number in ZH_FORMAL_RE.findall(tex_text)
    }
    unboxed_formal_objects.update(
        f"{ZH_KIND[kind]} {number}"
        for kind, number in ZH_PARAGRAPH_FORMAL_RE.findall(tex_text)
    )
    unboxed_formal_objects.update(
        f"Algorithm {number}"
        for number in re.findall(r"(?m)^算法\s*([0-9]+)[：.]", tex_text)
    )
    if unboxed_formal_objects:
        errors.append(f"unboxed_formal_objects:{sorted(unboxed_formal_objects)}")
    chinese_formal_objects = set(object_ids)
    chinese_formal_objects.update(
        f"{ZH_KIND[kind]} {number}" for kind, number in ZH_FORMAL_RE.findall(tex_text)
    )
    chinese_formal_objects.update(
        f"{ZH_KIND[kind]} {number}" for kind, number in ZH_PARAGRAPH_FORMAL_RE.findall(tex_text)
    )
    chinese_formal_objects.update(
        f"Algorithm {number}" for number in re.findall(r"(?m)^算法\s*([0-9]+)[：.]", tex_text)
    )
    source_formal_text = subprocess.run(
        ["pdftotext", "-f", "15", "-l", "218", "-layout", str(source), "-"],
        check=True, text=True, stdout=subprocess.PIPE,
    ).stdout.replace("\f", "\n")
    source_formal_objects = {
        f"{match.group(1)} {match.group(2)}" if match.group(1)
        else f"Algorithm {match.group(3)}"
        for match in SOURCE_FORMAL_RE.finditer(source_formal_text)
    }
    missing_all_formal_objects = sorted(source_formal_objects - chinese_formal_objects)
    if missing_all_formal_objects:
        errors.append(f"missing_formal_objects_all:{missing_all_formal_objects}")
    missing_objects = sorted(EXPECTED_5_8 - object_ids)
    if missing_objects:
        errors.append(f"missing_formal_objects:{missing_objects}")
    missing_objects_9_12 = sorted(EXPECTED_9_12 - object_ids)
    if missing_objects_9_12:
        errors.append(f"missing_formal_objects_9_12:{missing_objects_9_12}")
    missing_objects_13_14 = sorted(EXPECTED_13_14 - object_ids)
    if missing_objects_13_14:
        errors.append(f"missing_formal_objects_13_14:{missing_objects_13_14}")
    missing_objects_appendices = sorted(EXPECTED_APPENDICES - object_ids)
    if missing_objects_appendices:
        errors.append(f"missing_formal_objects_appendices:{missing_objects_appendices}")

    expected_figure_anchors = {"src-c09-fig0901", "src-c10-fig1001"}

    anchor_names = set(re.findall(r"\\SourceAnchor\{([^}]+)\}", tex_text))
    missing_anchors = sorted({anchor for anchor in anchors if anchor} - anchor_names)
    if missing_anchors:
        errors.append(f"missing_tex_anchors:{missing_anchors[:20]}")
    missing_figure_anchors = sorted(expected_figure_anchors - anchor_names)
    if missing_figure_anchors:
        errors.append(f"missing_figure_anchors:{missing_figure_anchors}")
    missing_source_anchors = sorted({
        record["output_anchor"] for record in source_blocks
        if record.get("output_anchor") and record["output_anchor"] not in anchor_names
    })
    if missing_source_anchors:
        errors.append(f"missing_source_ledger_anchors:{missing_source_anchors[:20]}")

    source_footnotes = sum(record.get("block_type") == "footnote" for record in source_blocks)
    tex_footnotes = tex_text.count("\\footnote{")
    if source_footnotes != 6:
        errors.append(f"source_footnote_extraction_count:{source_footnotes}:expected_6")
    if tex_footnotes != source_footnotes:
        errors.append(f"footnote_count_mismatch:source={source_footnotes}:tex={tex_footnotes}")

    source_proof_objects = source_proofs()
    translated_proof_objects = chinese_proofs(source_proof_objects)
    missing_proof_objects = sorted(source_proof_objects - translated_proof_objects)
    if missing_proof_objects:
        errors.append(f"missing_proof_objects:{missing_proof_objects}")

    errata = json.loads(SOURCE_ERRATA.read_text(encoding="utf-8"))
    if len(errata) != 4:
        errors.append(f"source_errata_count:{len(errata)}:expected_4")
    wrong_public_refs = {
        "引理 1.15": r"引理\s*1\.15",
        "定理 3.1": r"定理\s*3\.1(?!\d)",
        "引理 14.7": r"引理\s*14\.7",
        "定理 A.9": r"定理\s*A\.9",
    }
    for label, pattern in wrong_public_refs.items():
        if re.search(pattern, tex_text):
            errors.append(f"uncorrected_source_erratum:{label}")

    expected_new_equation_anchors = {
        *(f"src-c13-eq13{number:02d}" for number in range(1, 9)),
        *(f"src-c14-eq14{number:02d}" for number in range(1, 11)),
        *(f"src-appA-eqA{number:02d}" for number in range(1, 4)),
    }
    missing_new_equation_anchors = sorted(expected_new_equation_anchors - anchor_names)
    if missing_new_equation_anchors:
        errors.append(f"missing_new_equation_anchors:{missing_new_equation_anchors}")
    expected_bibliography_anchors = {
        *(f"src-bib-entry-{number:03d}" for number in range(1, 161)),
        "src-bibliography-chapter",
    }
    missing_bibliography_anchors = sorted(expected_bibliography_anchors - anchor_names)
    if missing_bibliography_anchors:
        errors.append(f"missing_bibliography_anchors:{missing_bibliography_anchors[:20]}")

    for path in pdf_paths:
        if not path.exists():
            errors.append(f"missing_pdf:{path.relative_to(ROOT)}")
            continue
        result = subprocess.run(
            ["pdftotext", str(path), "-"], check=False, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        if result.returncode:
            errors.append(f"pdftotext_failed:{path.relative_to(ROOT)}")
        for token in FORBIDDEN:
            if token in result.stdout:
                errors.append(f"forbidden_pdf_token:{path.relative_to(ROOT)}:{token}")

    log_paths = [path.with_suffix(".log") for path in tex_paths if path.name != "bibliography-content.tex"]
    log_failures: list[str] = []
    for path in log_paths:
        if not path.exists():
            log_failures.append(f"missing_log:{path.relative_to(ROOT)}")
            continue
        log_text = path.read_text(encoding="utf-8", errors="replace")
        for marker in (
            "There were undefined references",
            "multiply defined",
            "destination with the same identifier",
            "Overfull \\hbox",
            "Overfull \\vbox",
            "Rerun to get cross-references right",
        ):
            if marker in log_text:
                log_failures.append(f"{path.relative_to(ROOT)}:{marker}")
    if log_failures:
        errors.append(f"latex_log_failures:{log_failures}")

    report = {
        "source_sha256": sha256(source),
        "blocks": len(blocks),
        "unclassified": unclassified,
        "missing_translation": missing_translation,
        "orphan_output": orphan_output,
        "source_blocks": len(source_blocks),
        "source_unclassified": source_unclassified,
        "source_missing_translation": source_missing_translation,
        "source_orphan_output": source_orphan_output,
        "source_footnotes": source_footnotes,
        "tex_footnotes": tex_footnotes,
        "source_proof_objects": len(source_proof_objects),
        "translated_proof_objects": len(translated_proof_objects & source_proof_objects),
        "missing_proof_objects": missing_proof_objects,
        "source_errata": len(errata),
        "source_formal_objects_all": len(source_formal_objects),
        "translated_formal_objects_all": len(source_formal_objects & chinese_formal_objects),
        "missing_formal_objects_all": missing_all_formal_objects,
        "formal_block_count": formal_block_count,
        "formal_block_end_count": formal_block_end_count,
        "additional_formal_objects": sorted(object_ids - source_formal_objects),
        "unboxed_formal_objects": sorted(unboxed_formal_objects),
        "latex_log_failures": log_failures,
        "formal_objects_5_8": len(object_ids & EXPECTED_5_8),
        "expected_formal_objects_5_8": len(EXPECTED_5_8),
        "formal_objects_9_12": len(object_ids & EXPECTED_9_12),
        "expected_formal_objects_9_12": len(EXPECTED_9_12),
        "formal_objects_13_14": len(object_ids & EXPECTED_13_14),
        "expected_formal_objects_13_14": len(EXPECTED_13_14),
        "formal_objects_appendices": len(object_ids & EXPECTED_APPENDICES),
        "expected_formal_objects_appendices": len(EXPECTED_APPENDICES),
        "bibliography_entries": len((expected_bibliography_anchors - {"src-bibliography-chapter"}) & anchor_names),
        "expected_bibliography_entries": 160,
        "errors": errors,
        "warnings": warnings,
        "passed": not errors,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
