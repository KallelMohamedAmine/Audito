"""Stage ⑤: deterministic detectors -> CandidateFindings. Owner: Swizzy."""
from preaudit.detectors.base import REGISTRY, run_detectors

# Import rule modules so their @register decorators run.
from preaudit.detectors import network, privilege, secrets, auth, config_env, deps, resilience, code  # noqa: E402,F401

__all__ = ["REGISTRY", "run_detectors"]
