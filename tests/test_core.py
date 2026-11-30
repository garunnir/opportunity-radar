from datetime import date

from alrimi import prefilter
from alrimi.models import Judgment, Notice
from alrimi.notify import format_digest
from alrimi.sources.base import parse_date
from alrimi.sources.work24 import _yymmdd
from alrimi.store import Store

TODAY = date(2026, 12, 1)


def n(**kw) -> Notice:
    base = dict(source="t", external_id="1", category="housing", title="서울 래미안",
                region="서울 강남구", end_date=date(2026, 12, 10))
    base.update(kw)
    return Notice(**base)


RULES = {
    "global": {"exclude_keywords": ["당첨자"], "min_days_left": 1},
    "housing": {"regions": ["서울", "경기"]},
    "job": {"include_keywords": ["백엔드"]},
}


def test_prefilter_region():
    assert prefilter.passes(n(), RULES, TODAY)[0]
    assert not prefilter.passes(n(region="부산 해운대구", title="부산 자이"), RULES, TODAY)[0]


def test_prefilter_exclude_and_deadline():
    assert not prefilter.passes(n(title="서울 래미안 당첨자 발표"), RULES, TODAY)[0]
    assert not prefilter.passes(n(end_date=date(2026, 11, 30)), RULES, TODAY)[0]


def test_prefilter_category_specific():
    assert prefilter.passes(n(category="job", title="백엔드 개발자", region=""), RULES, TODAY)[0]
    assert not prefilter.passes(n(category="job", title="영업직", region=""), RULES, TODAY)[0]


def test_store_dedup_and_roundtrip(tmp_path):
    s = Store(tmp_path / "t.db")
    a = n(raw={"HOUSE_NM": "래미안"})
    assert len(s.add_new([a])) == 1
    assert len(s.add_new([a])) == 0          # 두 번째는 중복
    got = s.get(a.id)
    assert got.raw["HOUSE_NM"] == "래미안" and got.end_date == a.end_date
    s.save_judgments([Judgment(a.id, 80, "yes", "ok", [])], "v1")


def test_date_parsing():
    assert parse_date("20261215") == date(2026, 12, 15)
    assert parse_date("2026.12.15") == date(2026, 12, 15)
    assert _yymmdd("마감일 26-12-15") == date(2026, 12, 15)
    assert _yymmdd("채용시까지") is None


def test_digest_format():
    text = format_digest([(n(url="https://x"), Judgment("t:1", 85, "yes", "무주택 조건 충족", ["서류"]))])
    assert "85점" in text and "청약" in text
