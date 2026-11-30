"""수집기 모듈을 import 하면 REGISTRY 에 자동 등록됩니다.
새 수집기 파일을 만들면 아래 import 에 한 줄 추가하세요."""
from . import bizinfo, cheongyak, work24  # noqa: F401
from .base import REGISTRY, Source

__all__ = ["REGISTRY", "Source"]
