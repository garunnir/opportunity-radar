"""Claude Agent SDK 로 공고를 내 프로필과 비교해 판단합니다.

- 판단 기준은 prompts/judge.md 에 있습니다 (코드 수정 없이 문구만 바꾸면 됨).
- 결과는 JSON 스키마로 강제해서 받습니다 (output_format).
- 에이전트가 쓸 수 있는 도구:
    get_notice_raw  : DB 에 저장된 API 원본 전체 보기 (커스텀 툴)
    WebFetch        : 공고 상세 페이지 읽기 (agent.yaml 의 allow_web_fetch 로 켜고 끔)
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

import yaml
from claude_agent_sdk import (
    ClaudeAgentOptions,
    ResultMessage,
    create_sdk_mcp_server,
    query,
    tool,
)

from .config import load_prompt
from .models import Judgment, Notice
from .store import Store

RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "judgments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "notice_id": {"type": "string"},
                    "score": {"type": "integer", "minimum": 0, "maximum": 100},
                    "eligible": {"type": "string", "enum": ["yes", "maybe", "no"]},
                    "reason": {"type": "string"},
                    "actions": {"type": "array", "items": {"type": "string"}},
                    "deadline": {"type": ["string", "null"]},
                },
                "required": ["notice_id", "score", "eligible", "reason", "actions"],
            },
        }
    },
    "required": ["judgments"],
}


def prompt_version(text: str) -> str:
    """프롬프트 내용 해시. 프롬프트를 바꾸면 버전이 바뀌어 판단 이력 비교가 쉬워집니다."""
    return hashlib.sha1(text.encode()).hexdigest()[:8]


def _build_tools(store: Store):
    @tool(
        "get_notice_raw",
        "공고 ID 로 공공 API 원본 데이터 전체(JSON)를 조회합니다. 요약에 없는 세부 조건을 확인할 때 사용.",
        {"notice_id": str},
    )
    async def get_notice_raw(args: dict[str, Any]) -> dict[str, Any]:
        n = store.get(args["notice_id"])
        text = json.dumps(n.raw, ensure_ascii=False) if n else "해당 ID 없음"
        return {"content": [{"type": "text", "text": text[:8000]}]}

    return create_sdk_mcp_server(name="alrimi", tools=[get_notice_raw])


async def judge(
    notices: list[Notice],
    profile: dict[str, Any],
    store: Store,
    agent_cfg: dict[str, Any],
) -> tuple[list[Judgment], str]:
    if not notices:
        return [], ""

    system = load_prompt("judge.md")
    version = prompt_version(system)

    builtin = ["WebFetch"] if agent_cfg.get("allow_web_fetch", False) else []
    allowed = ["mcp__alrimi__get_notice_raw", *builtin]

    options = ClaudeAgentOptions(
        system_prompt=system,
        model=agent_cfg.get("model"),
        mcp_servers={"alrimi": _build_tools(store)},
        tools=builtin,              # 기본 내장 도구는 WebFetch 만 (파일/쉘 접근 없음)
        allowed_tools=allowed,      # 승인 없이 사용 허용
        max_turns=int(agent_cfg.get("max_turns", 15)),
        max_budget_usd=agent_cfg.get("max_budget_usd"),
        output_format={"type": "json_schema", "schema": RESULT_SCHEMA},
        setting_sources=[],         # 로컬 Claude Code 설정을 읽지 않음
    )

    batch_size = int(agent_cfg.get("batch_size", 20))
    results: list[Judgment] = []
    for i in range(0, len(notices), batch_size):
        batch = notices[i : i + batch_size]
        user_msg = (
            "## 내 프로필\n```yaml\n"
            + yaml.safe_dump(profile, allow_unicode=True, sort_keys=False)
            + "```\n\n## 새 공고 목록\n```json\n"
            + json.dumps([n.brief() for n in batch], ensure_ascii=False, indent=1)
            + "\n```\n\n각 공고를 판단해서 지정된 JSON 형식으로 답하세요."
        )
        async for msg in query(prompt=user_msg, options=options):
            if isinstance(msg, ResultMessage):
                if msg.is_error or not msg.structured_output:
                    raise RuntimeError(f"에이전트 판단 실패: {msg.subtype} {msg.errors}")
                for j in msg.structured_output["judgments"]:
                    results.append(
                        Judgment(
                            notice_id=j["notice_id"], score=int(j["score"]),
                            eligible=j["eligible"], reason=j["reason"],
                            actions=j.get("actions", []), deadline=j.get("deadline"),
                        )
                    )
    return results, version
