"""Shared definitions for parallel-performance tasks."""

import sys
from itertools import product
from pathlib import Path

import h5py

# Make shared performance helpers available when launching from this suite.
REPO_DIR = Path(__file__).resolve().parents[1]
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from performance.metrics import output_complete, tally_score_paths
from configs.util import platform_resources

NODE_COUNTS = (1, 2, 4, 8, 16, 32, 64, 128)
WORKLOAD_MULTIPLIERS = (1, 2, 4, 8, 16)
DEFAULT_WALLTIMES = {m: 1.5 * m for m in WORKLOAD_MULTIPLIERS}


# ======================================================================================
# Scaling study and task completion
# ======================================================================================


def performance_tasks(config, N_node_max=NODE_COUNTS[-1], platform=None):
    """Expand one platform for launch or all configured platforms for processing."""
    tasks = []
    for case_name, settings in config.items():
        if Path(case_name).name != case_name or case_name in ("", ".", ".."):
            raise ValueError(f"Case must be a simple directory name: {case_name!r}.")
        limit = min(settings.get("N_node", N_node_max), N_node_max)
        nodes = [n for n in NODE_COUNTS if n <= limit]
        walltimes = settings.get("walltime", DEFAULT_WALLTIMES)

        for method, baselines in settings["N_particle_base"].items():
            if (
                not isinstance(method, str)
                or Path(method).name != method
                or method in ("", ".", "..")
            ):
                raise ValueError(f"{case_name}: invalid method name {method!r}.")
            if not isinstance(baselines, dict):
                raise ValueError(
                    f"{case_name}/{method}: expected baselines by platform."
                )

            for machine, baseline in baselines.items():
                if platform is not None and machine != platform:
                    continue
                if type(baseline) is not int or baseline <= 0:
                    raise ValueError(
                        f"{case_name}/{method}/{machine}: expected a positive particle count."
                    )
                counts = [1] if machine == "local" else nodes
                for N_node, multiplier in product(counts, WORKLOAD_MULTIPLIERS):
                    task = performance_task(
                        case_name, method, baseline, N_node, multiplier, machine
                    )
                    task["walltime"] = (
                        None if machine == "local" else walltimes[multiplier]
                    )
                    task["comparison"] = settings.get("comparison", case_name)
                    tasks.append(task)
    return tasks


def performance_task(case_name, method, N_particle_base, N_node, multiplier, platform):
    """Create one task dictionary for a performance matrix point."""
    if platform == "local":
        N_node = 1
    return {
        "case": case_name,
        "method": method,
        "platform": platform,
        "N_particle_base": N_particle_base,
        "N_node": N_node,
        "workload_multiplier": multiplier,
        "N_particle": N_particle_base * N_node * multiplier,
        "total_multiplier": N_node * multiplier,
        "name": (
            f"{case_name.replace('-', '_')}__{method}_{platform}"
            f"_n{N_node:03d}_m{multiplier:02d}"
        ),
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
def method_directory(suite_directory, task):
    """Return the input directory for one method of a benchmark."""
    return Path(suite_directory) / "cases" / task["case"] / task["method"]


def output_directory(suite_directory, task):
    """Keep each platform's results separate from inputs and other platforms."""
    return method_directory(suite_directory, task) / "outputs" / task["platform"]


def output_name(task, target):
    """Return the unique case-local output name for one matrix point."""
    return (
        f"output_{task['platform']}_{target}"
        f"_n{task['N_node']:03d}_m{task['workload_multiplier']:02d}"
    )
