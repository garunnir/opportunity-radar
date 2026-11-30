"""모든 수집기가 돌려주는 표준 공고 형식.

새 분야(공공임대, 장학금 등)를 추가해도 이 형식만 맞추면
필터 · 에이전트 · 알림 쪽은 손대지 않아도 됩니다.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date
from typing import Any


@dataclass
class Notice:
    source: str                 # 수집기 이름 (sources.yaml 의 키)
    external_id: str            # 출처 내부 고유번호
    category: str               # housing | job | support ...
    title: str
    url: str = ""
    region: str = ""
    org: str = ""               # 시행사/회사/소관기관
    start_date: date | None = None
    end_date: date | None = None
    summary: str = ""           # 짧은 설명 (에이전트 입력용)
    raw: dict[str, Any] = field(default_factory=dict)  # API 원본 (재판단용으로 보관)

    @property
    def id(self) -> str:
        return f"{self.source}:{self.external_id}"

    def days_left(self, today: date | None = None) -> int | None:
        if not self.end_date:
            return None
        return (self.end_date - (today or date.today())).days

    def brief(self) -> dict[str, Any]:
        """에이전트에게 넘길 요약본 (raw 제외 → 토큰 절약)."""
        d = asdict(self)
        d.pop("raw")
        d["id"] = self.id
        for k in ("start_date", "end_date"):
            d[k] = d[k].isoformat() if d[k] else None
        return d


@dataclass
class Judgment:
    notice_id: str
    score: int              # 0~100 적합도
    eligible: str           # yes | maybe | no
    reason: str
    actions: list[str]      # 해야 할 일 (서류 준비 등)
    deadline: str | None = None
