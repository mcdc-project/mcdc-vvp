"""Run one point in a parallel-performance scaling matrix."""

import argparse
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[1]
if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from util import (
    performance_task,
    method_directory,
    output_name,
    output_directory,
    task_output_complete,
)
from configs.util import parse_launch_args, mcdc_flags

# ======================================================================================
# Command-line arguments
# ======================================================================================

parser = argparse.ArgumentParser()
parser.add_argument("--name", required=True)
parser.add_argument("--method", required=True)
parser.add_argument("--nodes", type=int, required=True)
parser.add_argument("--multiplier", type=int, required=True)
parser.add_argument("--N_particle_base", type=int, required=True)
parser.add_argument("--launcher", default="")
args, resources = parse_launch_args(parser)
platform_name = args.platform or "local"


# ======================================================================================
# Task and output paths
# ======================================================================================

suite_dir = Path(__file__).resolve().parent
task = performance_task(
    args.name,
    args.method,
    args.N_particle_base,
    args.nodes,
    args.multiplier,
    platform_name,
)
input_file = method_directory(suite_dir, task) / "input.py"
output = output_name(task, args.target)
output_dir = output_directory(suite_dir, task)

if not input_file.is_file():
    raise FileNotFoundError(input_file)

if task_output_complete(suite_dir, task, args.target):
    print(f"Skip complete task: {task['name']}")
    raise SystemExit(0)


# ======================================================================================
# Working directory and compilation cache
# ======================================================================================

# Keep each launch's caches separate, including retries of the same matrix point.
# Use the shared suite filesystem so every MPI rank can load rank zero's artifacts.
output_dir.mkdir(parents=True, exist_ok=True)
workspaces_dir = suite_dir / "workspaces" / platform_name
workspaces_dir.mkdir(parents=True, exist_ok=True)
work_dir = Path(tempfile.mkdtemp(prefix=f"{task['name']}_", dir=workspaces_dir))
env = os.environ.copy()
env["NUMBA_CACHE_DIR"] = str(work_dir / "__numba_cache__")


# ======================================================================================
# Run the scaling task
# ======================================================================================

command = [sys.executable, str(input_file), f"--N_particle={task['N_particle']}"]
if args.method == "openmc":
    # Generate the model once, then apply the MPI launcher to the OpenMC executable.
    if args.target != "cpu":
        parser.error("The OpenMC benchmark requires a CPU target.")
    ranks = task["N_node"] * resources["ranks_per_node"]
    command.append(f"--ranks={ranks}")
    if args.launcher:
        command.append(f"--launcher={args.launcher}")
else:
    launcher = [] if args.platform is None else shlex.split(args.launcher)
    command = [
        *launcher,
        *command,
        *mcdc_flags(args.target, caching=False),
        "--no-progress_bar",
    ]
print("=" * 80)
print(f"Task                : {task['name']}")
print(f"Platform / target   : {platform_name} / {args.target}")
print(f"Nodes               : {task['N_node']}")
print(f"Workload multiplier : {task['workload_multiplier']}")
print(f"Particles per batch : {task['N_particle']}")
print(f"Working directory   : {work_dir}")
print(f"Command             : {shlex.join(command)}")
print("=" * 80)
subprocess.run(command, cwd=work_dir, env=env, check=True)

# MC/DC stores the output name in 32 characters. Move the file after the run.
shutil.move(work_dir / "output.h5", output_dir / f"{output}.h5")
