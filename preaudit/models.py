"""Shared data contracts for every stage of the pipeline.

FROZEN at tag `contracts-v1`. Keeper: Kallel. Change only with team agreement
(post a [REQUEST] on Kallel's PR, see TASKS.md §3.7).
Source: ARCHITECTURE.md §7 + TASKS.md §2.4.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any

import networkx as nx
from pydantic import BaseModel, Field

if TYPE_CHECKING:  # avoid a runtime import cycle
    from preaudit.config import Settings


# ---------- Evidence & facts ----------
class Evidence(BaseModel):
    file: str  # path relative to target root, POSIX style
    line: int  # 1-based
    snippet: str  # the exact line text, AFTER redaction


class FactKind(str, Enum):
    SERVICE = "service"
    PORT_PUBLISHED = "port_published"
    NETWORK = "network"
    SERVICE_NETWORK = "service_network"
    DEPENDS_ON = "depends_on"
    IMAGE = "image"
    USER = "user"
    PRIVILEGED = "privileged"
    VOLUME = "volume"
    ENV_VAR = "env_var"
    RESOURCE_LIMITS = "resource_limits"
    RESTART_POLICY = "restart_policy"
    HEALTHCHECK = "healthcheck"
    LOGGING = "logging"
    PROXY_PASS = "proxy_pass"
    LISTEN = "listen"
    TLS = "tls"
    DEPENDENCY = "dependency"
    ROUTE = "route"
    SQL_CONCAT = "sql_concat"
    DANGEROUS_CALL = "dangerous_call"
    WEAK_HASH = "weak_hash"
    DEBUG_FLAG = "debug_flag"
    SECRET = "secret"
    BACKUP_JOB = "backup_job"
    POLICY_CHUNK = "policy_chunk"


class Fact(BaseModel):
    kind: FactKind
    subject: str  # e.g. "svc:db", "dep:pypi/flask", "route:GET /orders/<id>"
    attrs: dict[str, Any] = {}
    evidence: Evidence


# ---------- Graph ----------
class NodeType(str, Enum):
    INTERNET = "internet"
    SERVICE = "service"
    DATASTORE = "datastore"
    NETWORK = "network"
    PORT = "port"
    DEPENDENCY = "dependency"
    ROUTE = "route"
    SECRET = "secret"
    POLICY = "policy"
    HANDLER = "handler"


class EdgeType(str, Enum):
    EXPOSES = "EXPOSES"
    ROUTES_TO = "ROUTES_TO"
    CONNECTS = "CONNECTS"
    DEPENDS_ON = "DEPENDS_ON"
    READS_SECRET = "READS_SECRET"
    SHARES_NET = "SHARES_NET"
    COVERED_BY_POLICY = "COVERED_BY_POLICY"
    USES_LIB = "USES_LIB"
    HANDLED_BY = "HANDLED_BY"
    CALLS = "CALLS"


class AttackPath(BaseModel):
    path_id: str  # "P-01"
    nodes: list[str]  # ["internet", "svc:nginx", "net:default", "svc:db"]
    target_type: NodeType


# ---------- Detection ----------
class CandidateFinding(BaseModel):
    candidate_id: str  # "C-0007"
    detector_id: str  # "D-NET-01"
    node_id: str  # "svc:db"
    title: str
    candidate_controls: list[str]  # ["8.20", "8.22"], must exist in KB
    severity_band: tuple[int, int]  # (80, 95)
    evidence: list[Evidence]
    reachable_from_internet: bool
    attack_path_ids: list[str] = []
    remediation_hint: str
    fingerprint: str  # sha1(detector_id + node_id + normalized key), no line numbers


# ---------- RAG ----------
class ControlRecord(BaseModel):
    id: str  # "8.22"
    title: str
    domain: str  # "8. Mesures technologiques"
    description: str
    verifications: list[str]
    moyens: list[str]
    preuves: list[str]
    source_pages: list[int] = []


class RetrievedContext(BaseModel):
    role: str  # "auditor" | "defender" | "judge"
    controls: list[ControlRecord]
    scales: dict[str, Any] = {}
    policy_chunks: list[Evidence] = []
    sources: list[dict[str, Any]] = []  # [{"control":"8.22","section":"verifications"}]


# ---------- Council outputs (passed to Ollama as JSON Schema) ----------
class AuditorOutput(BaseModel):
    ancs_control: str
    failed_verification: str
    evidence: list[Evidence]
    argument: str = Field(max_length=900)
    rag_sources: list[dict[str, Any]] = []


class DefenderQueries(BaseModel):
    queries: list[dict[str, Any]] = Field(default_factory=list, max_length=4)


class DefenderOutput(BaseModel):
    concedes: bool
    defender_evidence: list[Evidence] = []
    mitigation_claim: str = ""
    argument: str = Field(max_length=900)
    rag_sources: list[dict[str, Any]] = []


class Factors(BaseModel):
    S: int
    S_reason: str
    W: float
    W_reason: str
    M: float
    M_reason: str
    C: float
    C_reason: str


class Remediation(BaseModel):
    summary: str
    proposed_patch: str = ""  # unified diff TEXT, never applied
    priority: str = "P2"  # "P1" | "P2" | "P3"
    effort_hj: float = 0.5


class JudgeOutput(BaseModel):
    verdict: str  # advisory only; code re-derives it (ARCHITECTURE §9.8)
    ancs_control: str
    factors: Factors
    maturity_estimate: int | None = None
    judge_summary_fr: str
    judge_summary_en: str
    remediation: Remediation
    rag_sources: list[dict[str, Any]] = []


# ---------- Final ----------
class Finding(BaseModel):
    finding_id: str
    fingerprint: str
    detector_id: str
    node_id: str
    title: str
    ancs_control: str
    ancs_control_title: str
    ancs_domain: str
    failed_verification: str
    verdict: str  # CONFIRMED | DOWNGRADED | DISMISSED
    factors: Factors
    risk_score: float
    criticality: str  # Critique | Élevée | Moyenne | Faible
    maturity_estimate: int | None = None
    evidence: list[Evidence]
    defender_evidence: list[Evidence] = []
    attack_path: list[str] = []
    auditor_argument: str = ""
    defender_argument: str = ""
    judge_summary_fr: str = ""
    judge_summary_en: str = ""
    remediation: Remediation
    rag_sources: list[dict[str, Any]] = []
    verified: bool = True
    verifier_notes: list[str] = []
    reviewed_by_council: bool = False
    model_profile: str = ""


class RunManifest(BaseModel):
    run_id: str
    product: str
    target_root: str
    git_remote: str | None = None
    git_commit: str | None = None
    attested_by_user: bool
    profile: str
    mode: str = "council"
    models: dict[str, str] = {}
    kb_version: str = ""
    offline: bool = False
    timings_s: dict[str, float] = {}
    llm_calls: int = 0
    cache_hits: int = 0


# ---------- Stage results (TASKS.md §2.4) ----------
class DiscoveryResult(BaseModel):
    root: str
    files: list[str]  # relative POSIX paths scanned
    facts: list[Fact]
    raw_lines: dict[str, list[str]]  # RAW text, dropped right after redaction
    warnings: list[str] = []


class RedactionResult(BaseModel):
    files: dict[str, list[str]]  # REDACTED lines: the only text later stages read
    facts: list[Fact]  # snippets redacted + SECRET facts
    secrets_found: int = 0


@dataclass
class AuditContext:
    """Everything a stage may read. Dataclass because it holds a NetworkX graph."""

    settings: "Settings"
    root: str
    files: dict[str, list[str]]
    facts: list[Fact]
    graph: nx.DiGraph
    paths: list[AttackPath]
    vulns: dict[str, list[dict]] = field(default_factory=dict)  # "pypi/flask@2.0.1" -> OSV vulns
    tools: Any = None  # graph.tools.GraphTools
    retriever: Any = None  # rag.retriever.Retriever


class CouncilRecord(BaseModel):
    candidate: CandidateFinding
    auditor: AuditorOutput | None = None
    defender_queries: DefenderQueries | None = None
    tool_results: list[dict[str, Any]] = []
    defender: DefenderOutput | None = None
    judge: JudgeOutput | None = None
    contexts: dict[str, RetrievedContext] = {}
    reviewed_by_council: bool = False
    error: str | None = None
    llm_calls: int = 0
    cache_hits: int = 0
    latency_s: float = 0.0


class ScoreBoard(BaseModel):
    readiness_pct: float = 0.0
    readiness_by_domain: dict[str, float] = {}
    maturity: dict[str, int | None] = {}
    maturity_notes: dict[str, str] = {}
    coverage: dict[str, str] = {}  # id -> assessed_code | assessed_policy | requires_onsite
    counts: dict[str, int] = {}


class RunResult(BaseModel):
    manifest: RunManifest
    findings: list[Finding]
    scoreboard: ScoreBoard
    graph: dict[str, Any]  # nx.node_link_data(graph) + colours
    attack_paths: list[AttackPath] = []
    transcripts: dict[str, dict[str, Any]] = {}


class CompareResult(BaseModel):
    run_a: str
    run_b: str
    closed: list[Finding] = []
    new: list[Finding] = []
    persisting: list[tuple[Finding, Finding]] = []
    readiness_a: float = 0.0
    readiness_b: float = 0.0


class DoctorReport(BaseModel):
    gpu_name: str | None = None
    vram_gb: float | None = None
    ram_gb: float = 0.0
    ollama_ok: bool = False
    models_pulled: list[str] = []
    missing_models: list[str] = []
    recommended_profile: str = "lite"
    notes: list[str] = []
