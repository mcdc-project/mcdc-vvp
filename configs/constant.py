"""Shared paths and execution settings for MC/DC-VVP."""

from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_DIR / "results"
RELEASE_DIR = REPO_DIR / "release"

TARGETS = ("cpu", "gpu")

# Global processing and cleanup visit every registered suite.
ALL_SUITES = (
    "verification/analytical/multigroup/fixed_source",
    "verification/analytical/multigroup/k_eigenvalue",
    "verification/code_to_code/multigroup/fixed_source",
    "validation/sinbad",
    "performance",
)
