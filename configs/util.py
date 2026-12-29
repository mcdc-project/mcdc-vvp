"""Read and resolve platform, user, and launch settings for VVP campaigns."""

import math
import subprocess
from pathlib import Path

import yaml

from configs.constant import TARGETS
from configs.platform_config import PLATFORMS

# ======================================================================================
# Launch arguments
# ======================================================================================


def parse_launch_args(parser):
    """Parse the suite options and resolve the requested hardware before submission."""
    parser.add_argument("--platform", choices=PLATFORMS)
    parser.add_argument(
        "--target", choices=TARGETS, help="Must match the platform target when set."
    )
    args = parser.parse_args()
    fixed_target = PLATFORMS[args.platform].get("target") if args.platform else "cpu"
    if fixed_target and args.target and args.target != fixed_target:
        parser.error(f"{args.platform or 'local'} requires --target {fixed_target}.")
    resources = platform_resources(args.platform, args.target)
    args.target = resources["target"]
    return args, resources


def platform_resources(platform_name, target=None):
    """Resolve node resources for a new launch or a recorded output target."""
    platform_name = platform_name or "local"
    if platform_name == "local":
        target = target or "cpu"
        cores, gpus = 1, 0
    else:
        platform = PLATFORMS[platform_name]
        target = target or platform.get("target", "cpu")
        cores = platform["cpu_cores_per_node"]
        gpus = platform["gpus_per_node"] if target == "gpu" else 0
    if target == "gpu" and not gpus:
        raise ValueError(f"Platform '{platform_name}' has no configured GPUs.")
    return {
        "target": target,
        "ranks_per_node": gpus or cores,
        "gpus_per_node": gpus,
    }


# ======================================================================================
# Suite tasks and batch settings
# ======================================================================================


def resolve_task_resources(
    tasks, platform, N_node=None, *, default_nodes=1, max_nodes=None
):
    """Apply node overrides and limits to one group of tasks in place."""
    if platform is None:
        for task in tasks.values():
            task["N_node"] = 1
            task.pop("walltime", None)
        return

    limit = platform["max_nodes"] if max_nodes is None else max_nodes
    for case, task in tasks.items():
        nodes = task.get("N_node", default_nodes) if N_node is None else N_node
        if nodes > limit:
            raise ValueError(f"{case}: N_node={nodes} exceeds the {limit}-node limit.")
        task["N_node"] = nodes


def get_batch_config(platform_name):
    """Build the Maestro batch settings from the platform and user configuration."""
    from configs.user_config import USER_CONFIG

    platform = PLATFORMS[platform_name]
    user = USER_CONFIG[platform_name]
    batch = {
        "type": platform["scheduler"],
        "host": platform["host"],
        "bank": user["account"],
    }
    if user.get("queue") is not None:
        batch["queue"] = user["queue"]
    return batch


# ======================================================================================
# Maestro study steps and allocation metadata
# ======================================================================================


def existing_output(path, target):
    """Prevent a resumed study from reusing results from the other target."""
    if not path.is_file():
        return False

    import h5py

    with h5py.File(path, "r") as output:
        # Verification and validation outputs predating target metadata ran on CPU.
        saved = (
            output["performance/target"].asstr()[()]
            if "performance/target" in output
            else "cpu"
        )
    if saved != target:
        raise ValueError(
            f"{path} was generated on {saved}. Move it aside before launching on {target}."
        )
    return True


def case_outputs_complete(case_dir, sample_counts, target="cpu"):
    """Return whether every expected sample output exists for a case."""
    case_dir = Path(case_dir)
    # Check every sample for target mismatches before submitting a partial case.
    complete = [
        existing_output(case_dir / f"output_{int(count)}.h5", target)
        for count in sample_counts
    ]
    return all(complete)


def get_case_walltime(task, platform, walltime_override=None):
    """Round the requested hours up to the scheduler resolution and cap the job."""
    hours = task["walltime"] if walltime_override is None else walltime_override
    resolution = platform["walltime_resolution_seconds"]
    requested = math.ceil(hours * 3600 / resolution)
    limit = math.floor(platform["max_walltime_hours"] * 3600 / resolution)
    walltime_seconds = min(requested, limit) * resolution

    # Convert seconds into the scheduler-specific walltime syntax.
    hours, remainder = divmod(walltime_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return platform["walltime_format"].format(
        hours=hours,
        minutes=minutes,
        seconds=seconds,
    )


def maestro_resources(platform, resources, nodes):
    """Request exclusive nodes and bind one MPI rank to each selected device."""
    ranks = resources["ranks_per_node"]
    run = {"nodes": nodes, "procs": nodes * ranks, "exclusive": True}
    if resources["target"] == "gpu":
        run["gpus"] = 1
        if platform["scheduler"] == "flux":
            # An exclusive inner Flux launcher would drop the -g 1 binding.
            run["exclusive"] = {"allocation": True, "launcher": False}
    if platform["scheduler"] == "lsf":
        run.update({"rs per node": ranks, "tasks per rs": 1, "cpus per rs": 1})
    return run


def allocation_metadata(case_nodes, ranks_per_node):
    """Record scheduled case allocations and suite totals when uniform."""
    counts = set(case_nodes.values())
    uniform = counts.pop() if len(counts) == 1 else None
    return {
        "case_nodes": case_nodes,
        "case_processes": {
            case: nodes * ranks_per_node for case, nodes in case_nodes.items()
        },
        "N_node": uniform,
        "N_process": uniform * ranks_per_node if uniform else None,
    }


def run_study(study_file, study, launch_config, tasks):
    """Submit a Maestro study and save its effective settings in the new run."""
    suite_dir = study_file.parent
    pattern = f"{study['description']['name']}_*"
    with study_file.open("w") as stream:
        yaml.safe_dump(study, stream, sort_keys=False)

    previous = set(suite_dir.glob(pattern))
    subprocess.run(["maestro", "run", study_file.name], cwd=suite_dir, check=True)
    runs = [p for p in suite_dir.glob(pattern) if p.is_dir() and p not in previous]
    if len(runs) != 1:
        raise RuntimeError(
            f"Expected one new Maestro run in {suite_dir}, found {len(runs)}. "
            "Check the submitted study before relaunching."
        )

    with (runs[0] / "launch_config.yaml").open("w") as stream:
        yaml.safe_dump(launch_config, stream, sort_keys=False)
    with (runs[0] / "task.yaml").open("w") as stream:
        yaml.safe_dump(tasks, stream, sort_keys=False)


# ======================================================================================
# Helpers
# ======================================================================================


# MC/DC case execution
def mcdc_flags(target, caching=True):
    """Build MC/DC execution flags for a compiled case."""
    flags = ["--mode=numba", f"--target={target}"]
    if target == "gpu":
        flags.extend(["--gpu_state_storage=united", "--clear_cache"])
    if caching or target == "gpu":
        flags.append("--caching")
    return flags
