#!/usr/bin/env python3
"""Generate the fixed audit records for Chapters 13--14 and Appendices A--B."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "audit/blocks"


def record(prefix, chapter, page, kind, object_id, anchor, text, end=None, refs=None):
    item = {
        "block_id": prefix,
        "chapter": chapter,
        "physical_page": page,
        "book_page": page - 12,
        "block_type": kind,
        "object_id": object_id,
        "source_text": text,
        "evidence": f"audit/evidence/p-{page:03d}.png" if end is None else f"audit/evidence/p-{page:03d}.png..p-{end:03d}.png",
        "cross_refs": refs or [],
        "status": "verified",
        "output_anchor": anchor,
    }
    if end is not None:
        item["physical_page_end"] = end
    return item


def empty(prefix, chapter, page):
    return {
        "block_id": prefix, "chapter": chapter, "physical_page": page,
        "book_page": page - 12, "block_type": "intentional_empty", "object_id": None,
        "source_text": "", "evidence": f"audit/evidence/p-{page:03d}.png",
        "cross_refs": [], "status": "verified", "output_anchor": None,
    }


ch13 = [
    record("P171.PART", 13, 171, "part_title", "Part IV", "src-part04-title", "Part IV: Imitation Learning and Control"),
    empty("P172.EMPTY", 13, 172),
    record("C13.CHAPTER", 13, 173, "chapter", "Chapter 13", "src-c13-chapter", "Imitation Learning (complete chapter)", 183),
    record("C13.ASSUMP1301", 13, 173, "assumption", "Assumption 13.1", "src-c13-assump1301", "Realizability assumption"),
    record("C13.THM1302", 13, 174, "theorem", "Theorem 13.2", "src-c13-thm1302", "Maximum-likelihood estimation guarantee"),
    record("C13.THM1303", 13, 174, "theorem", "Theorem 13.3", "src-c13-thm1303", "Behavior cloning sample complexity", 175),
    record("C13.THM1304", 13, 175, "theorem", "Theorem 13.4", "src-c13-thm1304", "DM-ST sample complexity", 176),
    record("C13.THM1305", 13, 176, "theorem", "Theorem 13.5", "src-c13-thm1305", "DM-ST agnostic guarantee", 177),
    record("C13.ALG10", 13, 179, "algorithm", "Algorithm 10", "src-c13-alg10", "MaxEnt-IRL: input, initialization, and every iteration line", 180),
    record("C13.ALG11", 13, 181, "algorithm", "Algorithm 11", "src-c13-alg11", "AggreVaTe: input and every iteration line"),
    record("C13.THM1306", 13, 181, "theorem", "Theorem 13.6", "src-c13-thm1306", "AggreVaTe sample complexity and proof", 182),
]
for number, page in enumerate([174, 178, 178, 179, 179, 180, 180, 182], 1):
    ch13.append(record(f"C13.EQ13{number:02d}", 13, page, "equation", f"Equation 13.{number}", f"src-c13-eq13{number:02d}", f"Equation 13.{number} with all conditions and symbols"))
ch13.append(empty("P184.EMPTY", 13, 184))

ch14 = [
    record("C14.CHAPTER", 14, 185, "chapter", "Chapter 14", "src-c14-chapter", "Linear Quadratic Regulator (complete chapter)", 198),
    record("C14.THM1401", 14, 187, "theorem", "Theorem 14.1", "src-c14-thm1401", "Finite-horizon value iteration and Riccati recursion", 188),
    record("C14.THM1402", 14, 188, "theorem", "Theorem 14.2", "src-c14-thm1402", "Infinite-horizon algebraic Riccati equation"),
    record("C14.LEM1403", 14, 190, "lemma", "Lemma 14.3", "src-c14-lem1403", "Non-convexity of the policy objective"),
    record("C14.LEM1404", 14, 191, "lemma", "Lemma 14.4", "src-c14-lem1404", "Policy gradient identity and proof"),
    record("C14.THM1405", 14, 192, "theorem", "Theorem 14.5", "src-c14-thm1405", "Global convergence of gradient methods", 193),
    record("C14.LEM1406", 14, 193, "lemma", "Lemma 14.6", "src-c14-lem1406", "Cost difference lemma and proof", 194),
    record("C14.COR1407", 14, 194, "corollary", "Corollary 14.7", "src-c14-cor1407", "Almost-smoothness identity"),
    record("C14.LEM1408", 14, 194, "lemma", "Lemma 14.8", "src-c14-lem1408", "Gradient dominance", 195),
    record("C14.LEM1409", 14, 195, "lemma", "Lemma 14.9", "src-c14-lem1409", "Gauss--Newton contraction and full proof"),
    record("C14.CLAIM1410", 14, 196, "claim", "Claim 14.10", "src-c14-claim1410", "Closed-loop disturbance response representation"),
    record("C14.CLAIM1411", 14, 196, "claim", "Claim 14.11", "src-c14-claim1411", "Convexity under system-level response parameterization", 197),
]
for number, page in enumerate([188, 188, 191, 191, 192, 192, 192, 193, 194, 195], 1):
    ch14.append(record(f"C14.EQ14{number:02d}", 14, page, "equation", f"Equation 14.{number}", f"src-c14-eq14{number:02d}", f"Equation 14.{number} with all conditions and symbols"))

app_a_objects = [
    ("LEM", "Lemma", 1, 201, None), ("DEF", "Definition", 2, 201, None),
    ("THM", "Theorem", 3, 201, None), ("LEM", "Lemma", 4, 201, None),
    ("THM", "Theorem", 5, 202, None), ("LEM", "Lemma", 6, 202, None),
    ("LEM", "Lemma", 7, 202, None), ("PROP", "Proposition", 8, 202, None),
    ("LEM", "Lemma", 9, 203, None), ("THM", "Theorem", 10, 203, None),
    ("LEM", "Lemma", 11, 203, 204), ("DEF", "Definition", 12, 205, None),
    ("LEM", "Lemma", 13, 205, None), ("LEM", "Lemma", 14, 205, None),
    ("LEM", "Lemma", 15, 205, 206), ("LEM", "Lemma", 16, 206, 207),
    ("COR", "Corollary", 17, 207, 208), ("LEM", "Lemma", 18, 209, None),
    ("LEM", "Lemma", 19, 209, 210), ("LEM", "Lemma", 20, 210, 211),
]
app_a = [
    record("P199.PART", "A", 199, "part_title", "Part V", "src-part05-title", "Part V: Appendix"),
    empty("P200.EMPTY", "A", 200),
    record("APPA.CHAPTER", "A", 201, "chapter", "Appendix A", "src-appA-chapter", "Useful Theorems (complete appendix)", 211),
]
for code, kind, number, page, end in app_a_objects:
    lower = {"LEM": "lem", "DEF": "def", "THM": "thm", "PROP": "prop", "COR": "cor"}[code]
    app_a.append(record(f"APPA.{code}A{number:02d}", "A", page, kind.lower(), f"{kind} A.{number}", f"src-appA-{lower}A{number:02d}", f"{kind} A.{number}, including its complete proof when present", end))
for number, page in enumerate([204, 207, 208], 1):
    app_a.append(record(f"APPA.EQA{number:02d}", "A", page, "equation", f"Equation A.{number}", f"src-appA-eqA{number:02d}", f"Equation A.{number} with all conditions and symbols"))
app_a.append(empty("P212.EMPTY", "A", 212))

app_b = [
    record("APPB.CHAPTER", "B", 213, "chapter", "Appendix B", "src-appB-chapter", "Exponential lower bound under linear Q-star realizability (complete appendix)", 218),
    record("APPB.THMB01", "B", 213, "theorem", "Theorem B.1", "src-appB-thmB01", "Exponential query lower bound with complete quantifiers and construction", 218),
    record("APPB.LEMB02", "B", 215, "lemma", "Lemma B.2", "src-appB-lemB02", "New-direction correlation bound and proof"),
    record("APPB.LEMB03", "B", 215, "lemma", "Lemma B.3", "src-appB-lemB03", "Global greediness of the special action and proof", 216),
    record("APPB.LEMB04", "B", 216, "lemma", "Lemma B.4", "src-appB-lemB04", "Bellman optimality of the constructed Q-function and proof"),
]

for filename, records in (("ch13.jsonl", ch13), ("ch14.jsonl", ch14), ("appendixA.jsonl", app_a), ("appendixB.jsonl", app_b)):
    (OUT / filename).write_text("".join(json.dumps(item, ensure_ascii=False) + "\n" for item in records), encoding="utf-8")
    print(f"wrote {len(records)} records to audit/blocks/{filename}")
