from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


SIMULATION_ROOT = Path(__file__).resolve().parents[2]


def _load_local_env() -> None:
    env_file = SIMULATION_ROOT / "service" / ".env"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


_load_local_env()


@dataclass(frozen=True)
class Settings:
    ollama_url: str = os.getenv("NQ_OLLAMA_URL", "http://127.0.0.1:11434")
    model: str = os.getenv("NQ_OLLAMA_MODEL", "qwen3:4b")
    llm_mode: str = os.getenv("NQ_LLM_MODE", "ollama")
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    google_model: str = os.getenv("NQ_GOOGLE_MODEL", "gemini-3.6-flash")
    request_timeout_seconds: float = float(os.getenv("NQ_LLM_TIMEOUT", "650"))
    case_id: str = "ahmed_appeal"
    packet_dir: Path = SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal"
    prompt_dir: Path = SIMULATION_ROOT / "service" / "prompts"
    config_dir: Path = SIMULATION_ROOT / "service" / "config"

    def __post_init__(self) -> None:
        if self.llm_mode not in {"ollama", "google", "scripted"}:
            raise ValueError("NQ_LLM_MODE must be 'ollama', 'google', or 'scripted'")
        if self.llm_mode == "google" and not self.google_api_key:
            raise ValueError("GOOGLE_API_KEY is required when NQ_LLM_MODE=google")
