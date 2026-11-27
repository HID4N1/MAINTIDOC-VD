from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    root: Path = ROOT
    data_dir: Path = Path(os.getenv("MAINTIDOC_DATA_DIR", ROOT / "data"))
    manual_path: Path = Path(os.getenv("MAINTIDOC_MANUAL", ROOT / "source/Manuel_Maintenance_SAN_Projet_Integrateur.pdf"))
    ollama_url: str = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    vlm_model: str = os.getenv("MAINTIDOC_VLM_MODEL", "qwen3-vl:2b-instruct")
    text_model: str = os.getenv("MAINTIDOC_TEXT_MODEL", "BAAI/bge-m3")
    clip_model: str = os.getenv("MAINTIDOC_CLIP_MODEL", "sentence-transformers/clip-ViT-B-32")
    reranker_model: str = os.getenv("MAINTIDOC_RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
    ollama_num_ctx: int = int(os.getenv("MAINTIDOC_OLLAMA_NUM_CTX", "8192"))
    ollama_num_predict: int = int(os.getenv("MAINTIDOC_OLLAMA_NUM_PREDICT", "1024"))
    ollama_retry_num_predict: int = int(os.getenv("MAINTIDOC_OLLAMA_RETRY_NUM_PREDICT", "2048"))
    ollama_timeout_seconds: float = float(os.getenv("MAINTIDOC_OLLAMA_TIMEOUT_SECONDS", "300"))
    ollama_keep_alive: str = os.getenv("MAINTIDOC_OLLAMA_KEEP_ALIVE", "5m")
    ollama_think: bool = os.getenv("MAINTIDOC_OLLAMA_THINK", "false").lower() in {"1", "true", "yes", "on"}
    llm_temperature: float = float(os.getenv("MAINTIDOC_LLM_TEMPERATURE", "0"))
    llm_seed: int = int(os.getenv("MAINTIDOC_LLM_SEED", "42"))
    evidence_max_chars: int = int(os.getenv("MAINTIDOC_EVIDENCE_MAX_CHARS", "900"))
    evidence_total_chars: int = int(os.getenv("MAINTIDOC_EVIDENCE_TOTAL_CHARS", "5400"))
    api_url: str = os.getenv("MAINTIDOC_API_URL", "http://127.0.0.1:8000")
    actor: str = "local-demo-actor"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "maintidoc.sqlite3"

    @property
    def qdrant_path(self) -> Path:
        return self.data_dir / "qdrant"


settings = Settings()
