"""고용24(구 워크넷) 채용정보 목록.

키 발급: 고용24 OpenAPI (work24.go.kr) → 채용정보 API 신청
환경변수: WORK24_KEY

⚠ 고용24 통합 이후 엔드포인트가 바뀌었을 수 있습니다.
   신청 후 받은 명세의 URL 을 sources.yaml 의 work24.endpoint 에 넣으세요.
   응답은 XML 이며, 필드명이 다르면 TAGS 만 고치면 됩니다.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..config import env
from ..models import Notice
from .base import Source, parse_date, register

DEFAULT_ENDPOINT = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo210L01.do"

TAGS = {
    "item": "wanted",
    "id": "wantedAuthNo",
    "company": "company",
    "title": "title",
    "region": "region",
    "salary": "sal",
    "career": "career",
    "edu": "minEdubg",
    "reg": "regDt",
    "close": "closeDt",
    "url": "wantedInfoUrl",
}


def _yymmdd(s: str):
    """'26-12-15', '마감일 26-12-15', '2026-12-15' → date. '채용시까지' 등은 None."""
    m = re.search(r"(\d{2,4})-(\d{2})-(\d{2})", s or "")
    if not m:
        return None
    y = m.group(1) if len(m.group(1)) == 4 else "20" + m.group(1)
    return parse_date(f"{y}-{m.group(2)}-{m.group(3)}")


@register("work24")
class Work24(Source):
    category = "job"

    def fetch(self) -> list[Notice]:
        params = {
            "authKey": env("WORK24_KEY"),
            "callTp": "L",
            "returnType": "XML",
            "startPage": 1,
            "display": self.options.get("count", 100),
        }
        # 검색 조건(지역코드, 직종코드, 키워드 등)은 sources.yaml 의 params 로 그대로 전달
        params.update(self.options.get("params") or {})
        r = self.http.get(self.options.get("endpoint", DEFAULT_ENDPOINT), params=params)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        return [self._to_notice(el) for el in root.iter(TAGS["item"])]

    def _to_notice(self, el: ET.Element) -> Notice:
        g = lambda k: (el.findtext(TAGS[k]) or "").strip()  # noqa: E731
        raw = {c.tag: (c.text or "").strip() for c in el}
        return Notice(
            source=self.name,
            external_id=g("id"),
            category=self.category,
            title=f"{g('company')} - {g('title')}",
            url=g("url"),
            region=g("region"),
            org=g("company"),
            start_date=_yymmdd(g("reg")),
            end_date=_yymmdd(g("close")),
            summary=f"급여 {g('salary')} / 경력 {g('career')} / 학력 {g('edu')}",
            raw=raw,
        )
