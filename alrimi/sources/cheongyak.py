"""청약홈 분양정보 (한국부동산원, 공공데이터포털 odcloud API).

활용신청: data.go.kr 에서 '한국부동산원_청약홈 분양정보 조회 서비스' 검색 → 활용신청
환경변수: DATA_GO_KR_KEY (일반 인증키, Decoding 값)

※ 필드명은 API 명세 기준이며, 명세가 바뀌면 FIELD_MAP 만 고치면 됩니다.
"""
from __future__ import annotations

from datetime import date, timedelta

from ..config import env
from ..models import Notice
from .base import Source, parse_date, register

BASE = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1"

# 분양 유형별 엔드포인트. sources.yaml 의 kinds 로 켜고 끕니다.
KINDS = {
    "apt": "getAPTLttotPblancDetail",               # APT 분양
    "remain": "getRemndrLttotPblancDetail",         # 무순위/잔여세대
    "officetel": "getUrbtyOfctlLttotPblancDetail",  # 오피스텔/도시형/민간임대
    "public_rent": "getPblPvtRentLttotPblancDetail",  # 공공지원 민간임대
}

FIELD_MAP = {
    "id": "PBLANC_NO",
    "title": "HOUSE_NM",
    "region": "SUBSCRPT_AREA_CODE_NM",
    "address": "HSSPLY_ADRES",
    "org": "BSNS_MBY_NM",
    "announce": "RCRIT_PBLANC_DE",
    "start": "RCEPT_BGNDE",   # 일부 유형은 SUBSCRPT_RCEPT_BGNDE
    "end": "RCEPT_ENDDE",     # 일부 유형은 SUBSCRPT_RCEPT_ENDDE
    "url": "PBLANC_URL",
    "households": "TOT_SUPLY_HSHLDCO",
    "kind_name": "HOUSE_SECD_NM",
}


def _first(row: dict, *keys: str) -> str:
    for k in keys:
        if row.get(k):
            return str(row[k])
    return ""


@register("cheongyak")
class Cheongyak(Source):
    category = "housing"

    def fetch(self) -> list[Notice]:
        key = env("DATA_GO_KR_KEY")
        lookback = int(self.options.get("lookback_days", 14))
        since = (date.today() - timedelta(days=lookback)).isoformat()
        kinds = self.options.get("kinds") or ["apt", "remain"]

        out: list[Notice] = []
        for kind in kinds:
            page = 1
            while True:
                r = self.http.get(
                    f"{BASE}/{KINDS[kind]}",
                    params={
                        "serviceKey": key,
                        "page": page,
                        "perPage": 100,
                        "cond[RCRIT_PBLANC_DE::GTE]": since,
                    },
                )
                r.raise_for_status()
                body = r.json()
                rows = body.get("data", [])
                out += [self._to_notice(row, kind) for row in rows]
                if page * 100 >= int(body.get("matchCount", 0)) or not rows:
                    break
                page += 1
        return out

    def _to_notice(self, row: dict, kind: str) -> Notice:
        f = FIELD_MAP
        address = row.get(f["address"], "")
        households = row.get(f["households"], "")
        return Notice(
            source=self.name,
            external_id=f"{kind}-{row.get(f['id'], '')}",
            category=self.category,
            title=f"[{row.get(f['kind_name']) or kind}] {row.get(f['title'], '')}",
            url=row.get(f["url"], "") or "https://www.applyhome.co.kr",
            region=f"{row.get(f['region'], '')} {address}".strip(),
            org=row.get(f["org"], ""),
            start_date=parse_date(_first(row, f["start"], "SUBSCRPT_RCEPT_BGNDE", "GNRL_RNK1_CRSPAREA_RCPTDE")),
            end_date=parse_date(_first(row, f["end"], "SUBSCRPT_RCEPT_ENDDE", "GNRL_RNK2_ETC_AREA_ENDDE")),
            summary=f"공고일 {row.get(f['announce'], '')}, 공급 {households}세대, {address}",
            raw=row,
        )
