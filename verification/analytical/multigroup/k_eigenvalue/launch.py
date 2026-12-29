"""Build and launch the analytical k-eigenvalue verification study."""

import argparse
import sys
from pathlib import Path

import numpy as np
import yaml

# ======================================================================================
# Shared configuration and suite imports
# ======================================================================================

REPO_DIR = Path(__file__).resolve().parents[4]

# Add the repository root so this launcher can import the shared configs.
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from configs.platform_config import PLATFORMS
from configs.util import (
    parse_launch_args,
    resolve_task_resources,
    get_batch_config,
    case_outputs_complete,
    get_case_walltime,
    maestro_resources,
    run_study,
    allocation_metadata,
)

# ======================================================================================
# Command-line arguments
# ======================================================================================

parser = argparse.ArgumentParser(
    description="Launch the MC/DC VVP analytical multigroup k-eigenvalue suite."
)
parser.add_argument(
    "--N_node",
    type=int,
    default=None,
    help="Set the number of compute nodes.",
)
parser.add_argument(
    "--walltime",
    type=float,
    default=None,
    help="Override every case job walltime uniformly, in hours.",
)
args, resources = parse_launch_args(parser)
run_local = args.platform is None
platform = PLATFORMS.get(args.platform)
platform_name = args.platform or "local"

# ======================================================================================
# Paths
# ======================================================================================

suite_dir = Path(__file__).resolve().parent
run_case = suite_dir / "run_case.py"
study_file = suite_dir / "study.yaml"


# ======================================================================================
# Suite tasks and batch settings
# ======================================================================================

with (suite_dir / "task.yaml").open() as stream:
    tasks = yaml.safe_load(stream)
if not tasks:
    print("No tasks configured for this suite.")
    raise SystemExit(0)

resolve_task_resources(tasks, platform, args.N_node)
if not run_local:
    batch = get_batch_config(args.platform)


# ======================================================================================
# Build Maestro study
# ======================================================================================

# Convert each configured case into one independent Maestro step.
steps = []
case_walltimes = {}
case_nodes = {}
skipped_cases = []

for case_name, task in tasks.items():
    nodes = task["N_node"]
    case_dir = suite_dir / "cases" / case_name
    counts = np.rint(
        np.geomspace(
            task["N_active_min"],
            task["N_active_max"],
            task["N_task"],
        )
    ).astype(int)

    # Do not allocate a Maestro step when every sampling level is already present.
    if case_outputs_complete(case_dir, counts, args.target):
        skipped_cases.append(case_name)
        print(f"Skip complete case: {case_name}")
        continue

    # Normalize case names into stable Maestro step identifiers.
    safe_case_name = case_name.replace("-", "_")
    command = f"{sys.executable} {run_case} --target {args.target} --name {case_name}"

    # Maestro replaces LAUNCHER with the scheduler-specific process launcher.
    if not run_local:
        command += ' --launcher "$(LAUNCHER)"'

    case_nodes[case_name] = nodes
    run = {"cmd": command}

    # Scheduled studies require explicit resources; local studies run directly.
    if not run_local:
        walltime = get_case_walltime(task, platform, args.walltime)
        run.update(maestro_resources(platform, resources, nodes))
        run["walltime"] = walltime
        case_walltimes[case_name] = walltime

    steps.append(
        {
            "name": safe_case_name,
            "description": f"Run case: {case_name}",
            "run": run,
        }
    )

if not steps:
    print("All configured cases are complete; nothing to launch.")
    raise SystemExit(0)

# Assemble the complete Maestro study from the generated case steps.
study = {
    "description": {
        "name": "maestro_run",
        "description": "MC/DC verification - analytical multigroup - k-eigenvalue suite",
    },
    "env": {"variables": {}},
    "study": steps,
}

if not run_local:
    study["batch"] = batch


# ======================================================================================
# Write and launch Maestro study
# ======================================================================================

launch_config = {
    "platform": platform_name,
    "scheduler": "local" if run_local else platform["scheduler"],
    **resources,
    **allocation_metadata(case_nodes, resources["ranks_per_node"]),
    "walltime": None if run_local else args.walltime,
    "case_walltimes": case_walltimes,
}
run_study(study_file, study, launch_config, tasks)


# ======================================================================================
# Summary
# ======================================================================================

print(f"Platform : {platform_name}")
print(f"Target   : {args.target}")
print(f"Nodes    : {launch_config['N_node'] or case_nodes}")
print(f"Python   : {sys.executable}")
print(f"Study    : {study_file}")

if not run_local:
    print(f"Scheduler: {batch['type']}")
    print(f"Account  : {batch['bank']}")
    print(f"Queue    : {batch.get('queue')}")
    print("Walltimes:")
    for case_name, walltime in case_walltimes.items():
        print(f"  {case_name}: {walltime}")


print(f"Cases    : {len(steps)}")
print(f"Skipped  : {len(skipped_cases)}")
