"""기업마당 지원사업 공고.

키 발급: bizinfo.go.kr → 정책정보 → 지원사업 API 신청
환경변수: BIZINFO_KEY

※ 응답 필드는 기업마당 API 명세 기준. 바뀌면 _to_notice 만 고치면 됩니다.
"""
from __future__ import annotations

from ..config import env
from ..models import Notice
from .base import Source, parse_date, register

API = "https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do"
SITE = "https://www.bizinfo.go.kr"


@register("bizinfo")
class Bizinfo(Source):
    category = "support"

    def fetch(self) -> list[Notice]:
        params = {
            "crtfcKey": env("BIZINFO_KEY"),
            "dataType": "json",
            "searchCnt": self.options.get("count", 100),
        }
        if self.options.get("hashtags"):
            params["hashtags"] = ",".join(self.options["hashtags"])
        r = self.http.get(API, params=params)
        r.raise_for_status()
        items = r.json().get("jsonArray", [])
        return [self._to_notice(it) for it in items]

    def _to_notice(self, it: dict) -> Notice:
        period = it.get("reqstBeginEndDe", "")  # 예: "20261201 ~ 20261215"
        start, _, end = period.partition("~")
        url = it.get("pblancUrl", "")
        if url.startswith("/"):
            url = SITE + url
        return Notice(
            source=self.name,
            external_id=it.get("pblancId", "") or it.get("pblancNm", ""),
            category=self.category,
            title=it.get("pblancNm", ""),
            url=url,
            region=it.get("hashtags", ""),
            org=it.get("jrsdInsttNm", ""),
            start_date=parse_date(start),
            end_date=parse_date(end),
            summary=(it.get("bsnsSumryCn", "") or "")[:400],
            raw=it,
        )
