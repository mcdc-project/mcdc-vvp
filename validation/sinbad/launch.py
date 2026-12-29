"""Build and launch the SINBAD validation study with Maestro."""

import argparse
import sys
from pathlib import Path

# ======================================================================================
# Shared configuration and suite imports
# ======================================================================================

REPO_DIR = Path(__file__).resolve().parents[2]

if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from configs.platform_config import PLATFORMS
from configs.util import (
    parse_launch_args,
    resolve_task_resources,
    get_batch_config,
    existing_output,
    get_case_walltime,
    maestro_resources,
    run_study,
    allocation_metadata,
)
from util import load_tasks, require_reference, case_directory, output_file

# ======================================================================================
# Command-line arguments
# ======================================================================================

parser = argparse.ArgumentParser(description="Launch the MC/DC VVP SINBAD suite.")
parser.add_argument("--N_node", type=int, default=None, help="Set the number of nodes.")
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
task_file = suite_dir / "task.yaml"
run_case = suite_dir / "run_case.py"
study_file = suite_dir / "study.yaml"


# ======================================================================================
# Suite tasks and batch settings
# ======================================================================================

task_config, tasks = load_tasks(task_file)
require_reference(suite_dir, task_config)
for cases in task_config.values():
    resolve_task_resources(cases, platform, args.N_node)
if not run_local:
    batch = get_batch_config(args.platform)


# ======================================================================================
# Build Maestro study
# ======================================================================================

steps = []
case_walltimes = {}
case_nodes = {}
skipped_cases = []

for benchmark, case, task in tasks:
    name = f"{benchmark}/{case}"
    case_dir = case_directory(suite_dir, benchmark, case)
    nodes = task["N_node"]
    input_file = case_dir / "input.py"
    N_particle = task["N_particle"]

    if not input_file.is_file():
        raise FileNotFoundError(f"Case input not found: {input_file}")

    if existing_output(output_file(case_dir, N_particle), args.target):
        skipped_cases.append(name)
        print(f"Skip complete case: {name}")
        continue

    safe_name = name.replace("-", "_").replace("/", "__")
    command = f"{sys.executable} {run_case} --target {args.target} --benchmark {benchmark} --case {case}"
    if not run_local:
        command += ' --launcher "$(LAUNCHER)"'

    case_nodes[name] = nodes
    run = {"cmd": command}
    if not run_local:
        walltime = get_case_walltime(task, platform, args.walltime)
        case_walltimes[name] = walltime
        run.update(maestro_resources(platform, resources, nodes))
        run["walltime"] = walltime

    steps.append(
        {
            "name": safe_name,
            "description": f"Run SINBAD case: {name}",
            "run": run,
        }
    )

if not steps:
    print("All configured cases are complete; nothing to launch.")
    raise SystemExit(0)

study = {
    "description": {
        "name": "maestro_run",
        "description": "MC/DC validation - SINBAD suite",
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
run_study(study_file, study, launch_config, task_config)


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
    for name, walltime in case_walltimes.items():
        print(f"  {name}: {walltime}")

print(f"Cases    : {len(steps)}")
print(f"Skipped  : {len(skipped_cases)}")
