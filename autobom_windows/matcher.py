"""离线匹配：按制造商 PN 精确 / 别名、描述关键词与封装给本地物料库里的候选打分（离线模式，不依赖服务端）。"""
from __future__ import annotations

from dataclasses import dataclass

from .store import LocalStore


@dataclass
class MatchResult:
    row_id: int
    candidate_code: str
    score: float
    status: str


def _norm(text: str) -> str:
    return "".join(ch for ch in str(text or "").lower() if ch.isalnum())


def score_row(row: dict, material: dict) -> float | None:
    """返回 0–100 分；低于 40 不算候选（离线基础规则，可在后续接入 Web 端规则版本）。"""
    mpn = _norm(row.get("manufacturerPN") or row.get("manufacturer_pn") or "")
    cpn = _norm(row.get("customerPN") or row.get("customer_pn") or "")
    desc = _norm(row.get("description") or "")
    pkg = _norm(row.get("package") or "")
    code = _norm(material.get("material_code") or "")
    m_mpn = _norm(material.get("manufacturer_pn") or "")
    m_name = _norm(material.get("name") or "")
    m_pkg = _norm(material.get("package") or "")
    score = 0.0
    if mpn and (mpn == m_mpn or mpn == code):
        score += 90
    elif cpn and (cpn == code or cpn == m_mpn):
        score += 80
    if desc and m_name and (desc == m_name or desc in m_name or m_name in desc):
        score += 50
    if pkg and pkg == m_pkg:
        score += 10
    if score < 40:
        return None
    return min(score, 99.0)


def match_bom(store: LocalStore, bom_id: int, library_id: int | None = None) -> list[MatchResult]:
    materials = [dict(row) for row in store.materials(library_id)]
    results: list[MatchResult] = []
    for row in store.bom_rows(bom_id):
        row_dict = dict(row)
        best: tuple[float, str] | None = None
        for material in materials:
            value = score_row(row_dict, material)
            if value is not None and (best is None or value > best[0]):
                best = (value, material["material_code"])
        if best is None:
            store.set_match(int(row["id"]), "", None, "unmatched")
            results.append(MatchResult(int(row["id"]), "", 0.0, "unmatched"))
        else:
            status = "matched" if best[0] >= 70 else "review"
            store.set_match(int(row["id"]), best[1], best[0], status)
            results.append(MatchResult(int(row["id"]), best[1], best[0], status))
    store.record_matching_run(bom_id, results)
    return results


def candidates_for_row(row: dict, materials: list[dict], limit: int = 5) -> list[tuple[float, str]]:
    """给一行列出得分最高的前几个候选（复核时手工改绑用）。"""
    scored: list[tuple[float, str]] = []
    for material in materials:
        value = score_row(row, material)
        if value is not None:
            scored.append((value, material["material_code"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return scored[:limit]
