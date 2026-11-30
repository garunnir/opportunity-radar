"""알림 채널. notify.yaml 의 channels 에 적힌 것만 보냅니다.
새 채널(이메일, 디스코드 등)은 CHANNELS 에 함수 하나 추가하면 됩니다."""
from __future__ import annotations

import html
from typing import Any, Callable

import httpx

from .config import env
from .models import Judgment, Notice

CATEGORY_LABEL = {"housing": "🏠 청약", "job": "💼 채용", "support": "📋 지원사업"}
ELIGIBLE_LABEL = {"yes": "자격 충족", "maybe": "확인 필요", "no": "해당 없음"}


def format_digest(items: list[tuple[Notice, Judgment]]) -> str:
    if not items:
        return "오늘은 조건에 맞는 새 공고가 없어요."
    lines = [f"<b>오늘의 추천 공고 {len(items)}건</b>"]
    by_cat: dict[str, list[tuple[Notice, Judgment]]] = {}
    for n, j in items:
        by_cat.setdefault(n.category, []).append((n, j))
    for cat, rows in by_cat.items():
        lines.append(f"\n<b>{CATEGORY_LABEL.get(cat, cat)}</b>")
        for n, j in sorted(rows, key=lambda x: -x[1].score):
            dl = j.deadline or (n.end_date.isoformat() if n.end_date else "미정")
            lines.append(
                f"• <a href=\"{html.escape(n.url)}\">{html.escape(n.title)}</a>\n"
                f"  {j.score}점 · {ELIGIBLE_LABEL.get(j.eligible, j.eligible)} · 마감 {dl}\n"
                f"  {html.escape(j.reason)}"
            )
            if j.actions:
                lines.append("  할 일: " + html.escape(", ".join(j.actions)))
    return "\n".join(lines)


def _chunks(text: str, size: int = 3900) -> list[str]:
    out, buf = [], ""
    for line in text.split("\n"):
        if len(buf) + len(line) + 1 > size:
            out.append(buf)
            buf = ""
        buf += line + "\n"
    return out + [buf] if buf else out


def send_telegram(text: str, cfg: dict[str, Any]) -> None:
    token = env("TELEGRAM_BOT_TOKEN")
    chat_id = env("TELEGRAM_CHAT_ID")
    for part in _chunks(text):
        r = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": part, "parse_mode": "HTML",
                  "disable_web_page_preview": True},
            timeout=30,
        )
        r.raise_for_status()


def send_stdout(text: str, cfg: dict[str, Any]) -> None:
    print(text)


CHANNELS: dict[str, Callable[[str, dict[str, Any]], None]] = {
    "telegram": send_telegram,
    "stdout": send_stdout,
}


def send(text: str, notify_cfg: dict[str, Any]) -> None:
    for name in notify_cfg.get("channels", ["stdout"]):
        CHANNELS[name](text, notify_cfg.get(name, {}) or {})
