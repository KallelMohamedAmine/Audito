"""Settings, profiles and shared constants.

Keeper: Louay (after M0). Source: ARCHITECTURE.md §14.2, TASKS.md §2.5.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel

PRODUCT_NAME = "Audito"  # rename the product here only

# ANCS regulatory weight per MVP control (FINAL_IDEA.md §6.1). Our documented choice.
W_TABLE: dict[str, float] = {
    "8.2": 1.2, "8.5": 1.2, "8.8": 1.2, "8.12": 1.2, "8.13": 1.2,
    "8.20": 1.2, "8.22": 1.2, "8.24": 1.2, "8.28": 1.2,
    "8.6": 1.0, "8.9": 1.0, "8.14": 1.0, "8.15": 1.0, "8.31": 1.0,
}
MVP_CONTROLS: list[str] = list(W_TABLE)

# Criticality thresholds on the risk score (FINAL_IDEA.md §6.2)
CRITICALITY_THRESHOLDS = [(75, "Critique"), (50, "Élevée"), (25, "Moyenne"), (0, "Faible")]
UNREACHABLE_S_CAP = 40
SEVERITY_TOLERANCE = 15
CRITICAL_LEVELS = ("Critique", "Élevée")  # what blocks readiness and fails --ci
WATERMARK_FR = "Pré-audit — ne remplace pas l'audit réglementaire"
WATERMARK_EN = "Pre-audit — does not replace the regulatory audit"

# All 93 Référentiel 3.1 control ids (37 / 8 / 14 / 34). Used for the coverage map when the KB is absent.
ALL_CONTROL_IDS: list[str] = (
    [f"5.{i}" for i in range(1, 38)] + [f"6.{i}" for i in range(1, 9)]
    + [f"7.{i}" for i in range(1, 15)] + [f"8.{i}" for i in range(1, 35)]
)
# Fallback domain labels when the KB is absent or a record has a bare domain number.
# All four are copied from kb/controls.json (Référentiel 3.1 domain names).
DOMAIN_NAMES: dict[str, str] = {
    "5": "5. Contrôles de sécurité organisationnels",
    "6": "6. Contrôles de sécurité applicables aux personnes",
    "7": "7. Contrôles de sécurité physique",
    "8": "8. Contrôles de sécurité technologiques",
}

# Model profiles (FINAL_IDEA.md §5.1). Kallel fills the exact tags after measuring (TASKS.md §5.3 step 0).
PROFILES: dict[str, dict[str, str]] = {
    "lite": {"auditor": "qwen3.5:4b", "defender": "qwen3.5:4b", "judge": "qwen3.5:4b", "embed": "bge-m3"},
    "standard": {"auditor": "qwen3.5:9b", "defender": "qwen3.5:9b", "judge": "qwen3.5:9b", "embed": "bge-m3"},
    "council+": {"auditor": "foundation-sec-8b-reasoning", "defender": "qwen3.5:9b", "judge": "gpt-oss:20b", "embed": "bge-m3"},
}

REPO_ROOT = Path(__file__).resolve().parents[1]
KB_DIR = REPO_ROOT / "kb"
CACHE_DIR = Path.home() / ".audito-cache"

# Legacy names (before the rename to Audito) keep working so older scripts do not break.
LEGACY_CONFIG_FILE = Path("preaudit.toml")
ENV_PREFIXES = ("AUDITO_", "PREAUDIT_")


def env_value(name: str, default: str = "") -> str:
    """Read AUDITO_<name>, falling back to the legacy PREAUDIT_<name>."""
    for prefix in ENV_PREFIXES:
        value = os.environ.get(prefix + name)
        if value is not None:
            return value
    return default


def env_flag(name: str) -> bool:
    return env_value(name).strip().lower() in ("1", "true", "yes")


class Settings(BaseModel):
    target: Path
    out_dir: Path = Path("audito-out")
    profile: str = "standard"
    mode: str = "council"  # detectors | graph | single | council (ablation)
    no_llm: bool = False  # deterministic-only run (M1)
    offline: bool = False
    i_own_this: bool = False
    policy: Path | None = None
    code_graph: bool = False
    ci: bool = False
    max_council_findings: int = 15
    council_min_severity: int = 30
    ollama_host: str = "http://127.0.0.1:11434"
    think: bool = False
    languages: list[str] = ["fr", "en"]

    def model_for(self, role: str) -> str:
        return PROFILES[self.profile][role]


def load_settings(config_file: Path | None = None, **flags: Any) -> Settings:
    """Read audito.toml (if present), then apply CLI flags (flags win)."""
    values: dict[str, Any] = {}
    path = config_file or Path("audito.toml")
    if config_file is None and not path.exists() and LEGACY_CONFIG_FILE.exists():
        path = LEGACY_CONFIG_FILE
    if path.exists():
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))  # utf-8-sig: PowerShell 5.1 writes a BOM
        values.update(data.get("run", {}))
        models = data.get("models", {})
        for key in ("profile", "ollama_host", "think"):
            if key in models:
                values[key] = models[key]
    values.update({k: v for k, v in flags.items() if v is not None})
    return Settings(**values)
