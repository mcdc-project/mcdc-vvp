"""Build and launch the MC/DC parallel-performance study with Maestro."""

import argparse
import shlex
import subprocess
import sys
from pathlib import Path

import yaml

# ======================================================================================
# Shared configuration and suite imports
# ======================================================================================

REPO_DIR = Path(__file__).resolve().parents[1]
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from configs.platform_config import PLATFORMS
from configs.util import (
    parse_launch_args,
    resolve_task_resources,
    get_batch_config,
    get_case_walltime,
    maestro_resources,
)
from util import (
    NODE_COUNTS,
    performance_tasks,
    method_directory,
    task_output_complete,
)

# ======================================================================================
# Command-line arguments
# ======================================================================================

parser = argparse.ArgumentParser(
    description="Launch the MC/DC parallel-performance suite."
)
parser.add_argument(
    "--N_node_max",
    "--N_node",
    type=int,
    default=None,
    help="Largest power-of-two node count to include.",
)
parser.add_argument(
    "--walltime",
    type=float,
    default=None,
    help="Override every matrix job walltime uniformly, in hours.",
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
study_name = f"{platform_name}_{args.target}"
study_file = suite_dir / f"study_{study_name}.yaml"


# ======================================================================================
# Suite tasks and batch settings
# ======================================================================================

with (suite_dir / "task.yaml").open() as stream:
    task_config = yaml.safe_load(stream)
if not task_config:
    print("No tasks configured for this suite.")
    raise SystemExit(0)

resolve_task_resources(
    task_config, platform, args.N_node_max, default_nodes=NODE_COUNTS[-1]
)

# Expand the scaling study
tasks = performance_tasks(task_config, platform=platform_name)
if not tasks:
    print(f"No performance tasks configured for {platform_name}.")
    raise SystemExit(0)

args.N_node_max = max(task["N_node"] for task in tasks)
if not run_local:
    batch = get_batch_config(args.platform)


# ======================================================================================
# Build Maestro study
# ======================================================================================

# Each case or matrix point becomes one independent Maestro step.
steps = []
skipped_tasks = []
case_walltimes = {}
scheduler = "local" if run_local else platform["scheduler"]
platform_arg = "" if run_local else f"--platform {args.platform} "

for task in tasks:
    input_file = method_directory(suite_dir, task) / "input.py"
    if not input_file.is_file():
        raise FileNotFoundError(f"Performance input not found: {input_file}")
    if task_output_complete(suite_dir, task, args.target):
        skipped_tasks.append(task["name"])
        print(f"Skip complete task: {task['name']}")
        continue

    command = (
        f"{shlex.quote(sys.executable)} {shlex.quote(str(run_case))} "
        f"--name {shlex.quote(task['case'])} "
        f"--method {shlex.quote(task['method'])} "
        f"{platform_arg}--target {args.target} "
        f"--nodes {task['N_node']} "
        f"--multiplier {task['workload_multiplier']} "
        f"--N_particle_base {task['N_particle_base']}"
    )
    run = {"cmd": command}
    if not run_local:
        walltime = get_case_walltime(task, platform, args.walltime)
        case_walltimes[task["name"]] = walltime
        # OpenMC builds its own srun command from the allocated rank count.
        if task["method"] != "openmc" or scheduler != "slurm":
            run["cmd"] += ' --launcher "$(LAUNCHER)"'
        run.update(
            walltime=walltime,
            **maestro_resources(platform, resources, task["N_node"]),
        )
    steps.append(
        {
            "name": task["name"],
            "description": (
                f"{task['case']} ({task['method']}): {task['N_node']} nodes, "
                f"workload multiplier {task['workload_multiplier']}"
            ),
            "run": run,
        }
    )

study = {
    "description": {
        "name": f"maestro_run_{study_name}",
        "description": "MC/DC parallel-performance scaling study",
    },
    "env": {"variables": {}},
    "study": steps,
}
if not run_local:
    study["batch"] = batch

# ======================================================================================
# Write and launch Maestro study
# ======================================================================================

with study_file.open("w") as stream:
    yaml.dump(study, stream, sort_keys=False)

# Study summary
print(f"Platform : {platform_name}")
print(f"Nodes    : 1 through {args.N_node_max} (powers of two)")
print(f"Target   : {resources['target']}")
print(f"Procs    : {resources['ranks_per_node']} per node")
print(f"GPUs     : {resources['gpus_per_node']} per node")
print(f"Tasks    : {len(steps)}")
print(f"Skipped  : {len(skipped_tasks)}")
print(f"Study    : {study_file}")
print(f"Python   : {sys.executable}")
print(f"Scheduler: {scheduler}")
if not run_local:
    print(f"Account  : {batch['bank']}")
    print(f"Queue    : {batch.get('queue')}")
    print("Exclusive: True")
    print("Walltimes:")
    for task_name, walltime in case_walltimes.items():
        print(f"  {task_name}: {walltime}")

if not steps:
    raise SystemExit(0)

subprocess.run(["maestro", "run", study_file.name], cwd=suite_dir, check=True)

# ======================================================================================
# Store launch metadata
# ======================================================================================

# Save the effective configuration alongside the generated Maestro run.
maestro_runs = sorted(
    suite_dir.glob(f"maestro_run_{study_name}_*"),
    key=lambda path: path.stat().st_mtime,
)
if not maestro_runs:
    raise RuntimeError("Maestro did not create a maestro_run_* directory.")

launch_config = {
    "platform": platform_name,
    "scheduler": scheduler,
    "N_node_max": args.N_node_max,
    "cpu_cores_per_node": 1 if run_local else platform["cpu_cores_per_node"],
    **resources,
    "output_layout": 4,
    "walltime": None if run_local else args.walltime,
    "task_walltimes": case_walltimes,
}
latest_run = maestro_runs[-1]
with (latest_run / "launch_config.yaml").open("w") as stream:
    yaml.dump(launch_config, stream, sort_keys=False)
with (latest_run / "task.yaml").open("w") as stream:
    yaml.dump(task_config, stream, sort_keys=False)
