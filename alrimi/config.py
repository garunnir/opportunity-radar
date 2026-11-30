"""config/ 아래 YAML 설정을 읽습니다.

profile.yaml 이 없으면 profile.example.yaml 을 대신 씁니다
(개인정보가 담긴 profile.yaml 은 .gitignore 처리되어 있음).
환경변수 ALRIMI_PROFILE 에 YAML 문자열을 넣으면 그것을 우선합니다
(GitHub Actions 에서 Secret 으로 넘길 때 사용).
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.environ.get("ALRIMI_CONFIG_DIR", ROOT / "config"))
PROMPT_DIR = ROOT / "prompts"


def _load(name: str, fallback: str | None = None) -> dict[str, Any]:
    path = CONFIG_DIR / name
    if not path.exists() and fallback:
        path = CONFIG_DIR / fallback
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


@dataclass
class Settings:
    profile: dict[str, Any]
    rules: dict[str, Any]
    sources: dict[str, Any]
    notify: dict[str, Any]
    agent: dict[str, Any]

    @classmethod
    def load(cls) -> "Settings":
        env_profile = os.environ.get("ALRIMI_PROFILE")
        profile = (
            yaml.safe_load(env_profile)
            if env_profile
            else _load("profile.yaml", "profile.example.yaml")
        )
        return cls(
            profile=profile or {},
            rules=_load("rules.yaml"),
            sources=_load("sources.yaml"),
            notify=_load("notify.yaml"),
            agent=_load("agent.yaml"),
        )


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


def env(name: str, required: bool = True) -> str:
    v = os.environ.get(name, "")
    if required and not v:
        raise RuntimeError(f"환경변수 {name} 이(가) 비어 있습니다. .env 를 확인하세요.")
    return v
