"""rules.yaml 기반 1차 필터. LLM 을 쓰지 않으므로 비용 0.

rules.yaml 구조:
  global:   모든 공고에 적용
  housing / job / support ...: 카테고리별 규칙 (global 에 덧붙음)

지원 규칙:
  regions:           이 중 하나라도 region/제목에 포함돼야 통과 (비우면 전체)
  include_keywords:  이 중 하나라도 제목/요약에 있어야 통과 (비우면 전체)
  exclude_keywords:  하나라도 있으면 탈락
  min_days_left:     마감까지 남은 일수가 이보다 적으면 탈락
"""
from __future__ import annotations

from datetime import date
from typing import Any

from .models import Notice


def _merged(rules: dict[str, Any], category: str) -> dict[str, Any]:
    g = rules.get("global", {}) or {}
    c = rules.get(category, {}) or {}
    out: dict[str, Any] = {}
    for key in ("regions", "include_keywords", "exclude_keywords"):
        out[key] = list(g.get(key) or []) + list(c.get(key) or [])
    out["min_days_left"] = c.get("min_days_left", g.get("min_days_left"))
    return out


def passes(n: Notice, rules: dict[str, Any], today: date | None = None) -> tuple[bool, str]:
    r = _merged(rules, n.category)
    text = f"{n.title} {n.summary}"
    where = f"{n.region} {n.title}"

    if r["regions"] and not any(x in where for x in r["regions"]):
        return False, "지역 불일치"
    if r["include_keywords"] and not any(k in text for k in r["include_keywords"]):
        return False, "포함 키워드 없음"
    if hit := next((k for k in r["exclude_keywords"] if k in text), None):
        return False, f"제외 키워드: {hit}"
    left = n.days_left(today)
    if r["min_days_left"] is not None and left is not None and left < r["min_days_left"]:
        return False, f"마감 임박/지남 ({left}일)"
    return True, ""


def apply(notices: list[Notice], rules: dict[str, Any], today: date | None = None) -> list[Notice]:
    return [n for n in notices if passes(n, rules, today)[0]]
