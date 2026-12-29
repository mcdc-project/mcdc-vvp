"""Shared definitions for parallel-performance tasks."""

from pathlib import Path
import sys

import h5py

# Make shared performance helpers available when launching from this suite.
REPO_DIR = Path(__file__).resolve().parents[1]
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from performance.metrics import output_complete, tally_score_paths
from configs.util import platform_resources

NODE_COUNTS = (1, 2, 4, 8, 16, 32, 64, 128)
WORKLOAD_MULTIPLIERS = (1, 2, 4, 8, 16)


# ======================================================================================
# Scaling study and task completion
# ======================================================================================


def performance_tasks(config, N_node_max=128, platform="dane"):
    """Expand task.yaml into the node/workload matrix."""
    local = platform == "local"

    tasks = []
    for case_name, settings in config.items():
        if Path(case_name).name != case_name or case_name in ("", ".", ".."):
            raise ValueError(f"Case must be a simple directory name: {case_name!r}.")

        # A case can use one particle count or a separate baseline per platform.
        N_particle_base = settings["N_particle_base"]
        if isinstance(N_particle_base, dict):
            N_particle_base = N_particle_base[platform]

        # Run every workload at each power of two up to the case and study limits.
        case_limit = min(settings.get("N_node", N_node_max), N_node_max)
        if local:
            case_limit = 1
        for N_node in NODE_COUNTS:
            if N_node > case_limit:
                break
            for multiplier in WORKLOAD_MULTIPLIERS:
                task = performance_task(
                    case_name, N_particle_base, N_node, multiplier, platform
                )
                task["walltime"] = None if local else settings["walltime"][multiplier]
                task["comparison"] = settings.get("comparison", case_name)
                task["method"] = settings.get("method", "Numba")
                tasks.append(task)
    return tasks


def performance_task(case_name, N_particle_base, N_node, multiplier, platform="dane"):
    """Create one task dictionary for a performance matrix point."""
    if platform == "local":
        N_node = 1
    return {
        "case": case_name,
        "platform": platform,
        "N_particle_base": N_particle_base,
        "N_node": N_node,
        "workload_multiplier": multiplier,
        "N_particle": N_particle_base * N_node * multiplier,
        "total_multiplier": N_node * multiplier,
        "name": f"{case_name.replace('-', '_')}_{platform}_n{N_node:03d}_m{multiplier:02d}",
    }


def task_output_complete(suite_directory, task, target="cpu"):
    """Skip matching outputs but reject files from a different calibration."""
    path = output_directory(suite_directory, task) / f"{output_name(task, target)}.h5"
    if not output_complete(path):
        return False
    with h5py.File(path, "r") as output:
        ranks = (
            task["N_node"]
            * platform_resources(task["platform"], target)["ranks_per_node"]
        )
        if (
            int(output["settings/N_particle"][()].item()) != task["N_particle"]
            or int(output["performance/N_rank"][()].item()) != ranks
            or (
                "performance/target" in output
                and output["performance/target"].asstr()[()] != target
            )
        ):
            raise ValueError(
                f"Existing output uses different launch settings: {path}. Move it aside before relaunching."
            )
    return True


# ======================================================================================
# Helpers
# ======================================================================================


# Case and output paths
def case_directory(suite_directory, task):
    """Return the case directory shared by all its matrix points."""
    return Path(suite_directory) / "cases" / task["case"]


def output_directory(suite_directory, task):
    """Keep each platform's results separate from inputs and other platforms."""
    return case_directory(suite_directory, task) / "outputs" / task["platform"]


def output_name(task, target):
    """Return the unique case-local output name for one matrix point."""
    return (
        f"output_{task['platform']}_{target}"
        f"_n{task['N_node']:03d}_m{task['workload_multiplier']:02d}"
    )
