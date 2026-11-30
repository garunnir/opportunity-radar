"""수집기 공통 인터페이스와 등록소.

새 출처 추가 방법:
  1. sources/ 에 파일을 만들고 Source 를 상속
  2. 클래스에 @register("이름") 붙이기
  3. config/sources.yaml 에 같은 이름으로 enabled: true 추가
"""
from __future__ import annotations

import abc
from datetime import date, datetime
from typing import Any, Callable

import httpx

from ..models import Notice

REGISTRY: dict[str, type["Source"]] = {}


def register(name: str) -> Callable[[type["Source"]], type["Source"]]:
    def deco(cls: type["Source"]) -> type["Source"]:
        cls.name = name
        REGISTRY[name] = cls
        return cls
    return deco


class Source(abc.ABC):
    name: str = ""
    category: str = ""

    def __init__(self, options: dict[str, Any] | None = None):
        self.options = options or {}
        self.http = httpx.Client(timeout=30, headers={"User-Agent": "alrimi/0.1 (personal)"})

    @abc.abstractmethod
    def fetch(self) -> list[Notice]:
        """새 공고 목록을 표준 Notice 형식으로 돌려줍니다."""


def parse_date(s: Any) -> date | None:
    """'2026-11-30', '20261130', '2026.11.30' 등을 date 로."""
    if not s:
        return None
    s = str(s).strip()[:10].replace(".", "-").replace("/", "-")
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return datetime.strptime(s if "-" in s else s[:8], fmt).date()
        except ValueError:
            continue
    return None
