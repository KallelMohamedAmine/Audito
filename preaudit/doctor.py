"""Hardware + Ollama check and model-profile recommendation (`preaudit doctor`).

Owner: Kallel (TASKS.md §5.3 step 9).
Rules: VRAM >= 16 GB -> council+ ; VRAM >= 8 GB, or RAM >= 16 GB with the 9B model pulled -> standard ;
otherwise lite. A model larger than the VRAM still runs, partly on the CPU (slower): we say so.
"""
from __future__ import annotations

import ctypes
import os
import platform
import shutil
import subprocess

import httpx

from preaudit.config import PROFILES, Settings
from preaudit.models import DoctorReport

MODEL_SIZE_GB = {"qwen3.5:9b": 6.6, "qwen3.5:4b": 3.4, "gpt-oss:20b": 14.0, "bge-m3": 1.2}


def gpu_info() -> tuple[str | None, float | None]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None, None
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout.strip().splitlines()
        if not out:
            return None, None
        name, mem = [x.strip() for x in out[0].split(",")[:2]]
        return name, round(float(mem) / 1024, 1)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None, None


def ram_gb() -> float:
    try:
        if platform.system() == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return round(stat.ullTotalPhys / 1024**3, 1)
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3, 1)
    except (OSError, ValueError, AttributeError):
        return 0.0


def ollama_models(host: str) -> tuple[bool, list[str]]:
    try:
        r = httpx.get(host.rstrip("/") + "/api/tags", timeout=5)
        r.raise_for_status()
        return True, sorted(m["name"] for m in r.json().get("models", []))
    except (httpx.HTTPError, ValueError, KeyError):
        return False, []


def _has(pulled: list[str], tag: str) -> bool:
    return tag in pulled or (":" not in tag and f"{tag}:latest" in pulled)


def recommend(vram: float | None, ram: float, pulled: list[str]) -> str:
    vram = vram or 0.0
    if vram >= 16:
        return "council+"
    if vram >= 8:
        return "standard"
    # A GPU too small for the standard model pushes most of it onto the CPU: measured 28/11 on a
    # 4 GB RTX 3050, qwen3.5:9b ran at 4.2 tok/s (73% CPU) vs 16.6 tok/s for the lite 4B model.
    # Only CPU-only machines with plenty of RAM fall back to the standard profile.
    if not vram and ram >= 16 and _has(pulled, PROFILES["standard"]["judge"]):
        return "standard"
    return "lite"


def diagnose(settings: Settings | None = None) -> DoctorReport:
    host = settings.ollama_host if settings else "http://127.0.0.1:11434"
    gpu, vram = gpu_info()
    ram = ram_gb()
    ok, pulled = ollama_models(host)
    profile = recommend(vram, ram, pulled)
    needed = sorted(set(PROFILES[profile].values()))
    missing = [m for m in needed if not _has(pulled, m)]
    notes: list[str] = []
    if not ok:
        notes.append(f"Ollama is not reachable at {host}: start the Ollama app, or run with --no-llm.")
    for m in needed:
        size = MODEL_SIZE_GB.get(m)
        if size and vram and size > vram:
            notes.append(f"{m} (~{size} GB) is larger than the {vram} GB of VRAM: it will run partly on the CPU (slower).")
    if missing:
        notes.append("Pull the missing models: " + " ; ".join(f"ollama pull {m}" for m in missing))
    if not gpu:
        notes.append("No NVIDIA GPU detected: models run on the CPU (use the lite profile).")
    return DoctorReport(gpu_name=gpu, vram_gb=vram, ram_gb=ram, ollama_ok=ok, models_pulled=pulled,
                        missing_models=missing, recommended_profile=profile, notes=notes)
