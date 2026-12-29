"""Launch the configured MC/DC VVP suites."""

import argparse
import subprocess
import sys

from configs.constant import REPO_DIR
from configs.util import parse_launch_args

# ======================================================================================
# Command-line arguments
# ======================================================================================

parser = argparse.ArgumentParser(description="Launch enabled MC/DC VVP suites.")
args, _ = parse_launch_args(parser)
run_local = args.platform is None


# ======================================================================================
# Select suites
# ======================================================================================

from configs.launch_config import SUITES

if not SUITES:
    parser.error("No suites are enabled in the launch configuration.")


# ======================================================================================
# Launch enabled suites
# ======================================================================================

for suite in SUITES:
    suite_dir = REPO_DIR / suite
    launcher = suite_dir / "launch.py"

    if not suite_dir.is_dir():
        raise FileNotFoundError(f"Suite directory not found: {suite_dir}")

    if not launcher.is_file():
        raise FileNotFoundError(f"Suite launcher not found: {launcher}")

    # Reuse the active interpreter so suite launchers inherit this environment.
    command = [sys.executable, str(launcher), "--target", args.target]
    if not run_local:
        command.extend(["--platform", args.platform])

    print("=" * 80)
    print(f"Launching suite: {suite}")
    print("Command:", " ".join(command))
    print("=" * 80)

    subprocess.run(command, cwd=suite_dir, check=True)


# ======================================================================================
# Summary
# ======================================================================================

print()
print("Launch complete.")
