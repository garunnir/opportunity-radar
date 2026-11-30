"""실행 진입점.

  python -m alrimi.main                 # 수집 → 필터 → 판단 → 알림
  python -m alrimi.main --dry-run       # 수집 + 필터까지만 (API 비용 0, 알림 없음)
  python -m alrimi.main --only cheongyak
  python -m alrimi.main --rejudge       # 조건/프롬프트 변경 후, 마감 전 공고 전체를 다시 판단
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys

from . import agent, notify, prefilter
from .config import ROOT, Settings
from .models import Notice
from .sources import REGISTRY
from .store import Store

log = logging.getLogger("alrimi")


def _load_dotenv() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def collect(settings: Settings, only: list[str] | None) -> list[Notice]:
    notices: list[Notice] = []
    for name, opts in (settings.sources or {}).items():
        opts = opts or {}
        if only and name not in only:
            continue
        if not only and not opts.get("enabled", False):
            continue
        if name not in REGISTRY:
            log.warning("등록되지 않은 수집기: %s", name)
            continue
        try:
            got = REGISTRY[name](opts).fetch()
            log.info("[%s] %d건 수집", name, len(got))
            notices += got
        except Exception as e:  # 한 출처가 실패해도 나머지는 계속
            log.error("[%s] 수집 실패: %s", name, e)
    return notices


async def run(args: argparse.Namespace) -> int:
    settings = Settings.load()
    store = Store(ROOT / settings.agent.get("db_path", "data/alrimi.db"))

    if args.rejudge:
        candidates = store.all_open()
        log.info("재판단 대상: %d건", len(candidates))
    else:
        fetched = collect(settings, args.only)
        new = store.add_new(fetched)
        log.info("새 공고: %d건 / 전체 %d건", len(new), len(fetched))
        candidates = new

    passed = prefilter.apply(candidates, settings.rules)
    log.info("1차 필터 통과: %d건", len(passed))

    if args.dry_run:
        for n in passed:
            print(f"- [{n.category}] {n.title} (마감 {n.end_date}) {n.url}")
        return 0

    judgments, version = await agent.judge(passed, settings.profile, store, settings.agent)
    store.save_judgments(judgments, version)

    min_score = int(settings.notify.get("min_score", 60))
    by_id = {n.id: n for n in passed}
    picks = [
        (by_id[j.notice_id], j)
        for j in judgments
        if j.notice_id in by_id and j.score >= min_score and j.eligible != "no"
    ]
    picks = picks[: int(settings.notify.get("max_items", 15))]

    if picks or settings.notify.get("send_when_empty", False):
        notify.send(notify.format_digest(picks), settings.notify)
        store.mark_notified([n.id for n, _ in picks])
    log.info("알림 %d건 전송", len(picks))
    return 0


def main() -> None:
    p = argparse.ArgumentParser(prog="alrimi")
    p.add_argument("--dry-run", action="store_true", help="수집+필터까지만 실행")
    p.add_argument("--only", nargs="*", help="특정 수집기만 실행 (enabled 무시)")
    p.add_argument("--rejudge", action="store_true", help="마감 전 공고 전체 재판단")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    _load_dotenv()
    sys.exit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
