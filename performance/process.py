"""Compare parallel performance across available platforms and targets."""

import argparse
import csv
import math
import shutil
from collections import defaultdict
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import numpy as np
import yaml

from util import performance_tasks, output_name, tally_score_paths
from configs.constant import TARGETS
from configs.util import platform_resources
from performance.metrics import output_directories, maximum_relative_variance
from plotting import grouped_curves, performance_figures, scaling_summary

# ======================================================================================
# Process parallel studies
# ======================================================================================


def main():
    """Process available measurements into detailed curves and a common-workload summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workload_factor",
        type=float,
        default=4.0,
        help="Right-wing reduction factor (default: 4).",
    )
    parser.add_argument(
        "--workload_steps",
        type=int,
        default=4,
        help="Maximum number of right-wing bars (default: 4).",
    )
    args = parser.parse_args()
    if not math.isfinite(args.workload_factor) or args.workload_factor <= 1:
        parser.error("--workload_factor must be finite and greater than one.")
    if args.workload_steps < 0:
        parser.error("--workload_steps must be nonnegative.")

    suite_dir = Path(__file__).resolve().parent
    task_file = suite_dir / "task.yaml"
    with task_file.open() as stream:
        tasks = yaml.safe_load(stream)
    records = collect_records(suite_dir, tasks)
    if not records:
        print("No configured parallel performance outputs found.")
        return

    groups = defaultdict(list)
    for record in records:
        comparison = record["comparison"]
        if (
            not isinstance(comparison, str)
            or Path(comparison).name != comparison
            or comparison in (".", "..")
        ):
            raise ValueError(
                f"Comparison must be a simple directory name: {comparison!r}."
            )
        groups[comparison].append(record)

    # Validate all tallies before replacing any processed results.
    for group in groups.values():
        add_precision(suite_dir, group)
        grouped_curves(group)

    results_dir = suite_dir / "results"
    if results_dir.is_dir():
        shutil.rmtree(results_dir)
    results_dir.mkdir()
    shutil.copy2(task_file, results_dir)

    # Export measurements and matched-workload summaries.
    for comparison, group in sorted(groups.items()):
        group.sort(
            key=lambda r: (
                r["platform"],
                r["target"],
                r["method"],
                r["N_node"],
                r["N_history"],
            )
        )
        destination = results_dir / comparison
        destination.mkdir()
        write_records(destination / "records.csv", group)
        performance_figures(group, comparison, destination)
        summary = scaling_summary(
            group, comparison, destination, args.workload_factor, args.workload_steps
        )
        if summary:
            write_records(destination / "scaling_summary.csv", summary)
    print(f"Processed {len(records)} tasks into {results_dir}")


# ======================================================================================
# Measurements
# ======================================================================================


def collect_records(suite_dir, tasks):
    """Match each configured workload to available platform and target files."""
    points = []
    for case, settings, output_dir in output_directories(suite_dir, tasks):
        platform = output_dir.name
        baseline = settings["N_particle_base"]
        if isinstance(baseline, dict) and platform not in baseline:
            continue
        for task in performance_tasks({case: settings}, platform=platform):
            for target in TARGETS:
                output_file = output_dir / f"{output_name(task, target)}.h5"
                if output_file.is_file():
                    points.append((task, target, output_file))

    records = []
    for task, target, output_file in points:
        platform = task["platform"]
        # Read the recorded workload and runtime breakdown.
        with h5py.File(output_file, "r") as output:
            tally_score_paths(output)
            performance = output["performance"]
            if "target" in performance and performance["target"].asstr()[()] != target:
                raise ValueError(f"Target mismatch in {output_file}.")
            if int(output["settings/N_particle"][()].item()) != task["N_particle"]:
                raise ValueError(f"Particle count mismatch in {output_file}.")
            record = {key: value for key, value in task.items() if key != "name"}
            record.update(
                target=target,
                output_file=str(output_file.relative_to(suite_dir)),
                N_batch=int(output["settings/N_batch"][()].item()),
                N_history=int(performance["N_history"][()].item()),
                N_rank=int(performance["N_rank"][()].item()),
                effective_variance=float(performance["effective_variance"][()].item()),
                runtime_total=float(performance["runtime"][()].item()),
            )
            for name in (
                "preparation",
                "simulation",
                "output",
                "bank_management",
            ):
                path = f"runtime/{name}"
                record[f"runtime_{name}"] = (
                    float(output[path][()].item()) if path in output else float("nan")
                )
        if not math.isfinite(record["runtime_total"]) or record["runtime_total"] <= 0:
            raise ValueError(f"Invalid total runtime in {output_file}.")
        if record["N_history"] <= 0 or record["N_batch"] <= 0:
            raise ValueError(f"Invalid history or batch count in {output_file}.")

        # Check the allocation before computing tracking rates.
        ranks_per_node = platform_resources(platform, target)["ranks_per_node"]
        if record["N_rank"] != task["N_node"] * ranks_per_node:
            raise ValueError(
                f"Rank count does not match the platform and target in {output_file}."
            )
        record["histories_per_node"] = record["N_history"] / record["N_node"]
        record["tracking_rate"] = record["N_history"] / record["runtime_total"]
        record["tracking_rate_per_node"] = record["tracking_rate"] / record["N_node"]
        records.append(record)
    return records


# Precision and figure of merit
def add_precision(suite_dir, records):
    """Use one reference and fixed nonzero-bin mask across all compared groups."""
    if len({record["N_batch"] for record in records}) != 1:
        raise ValueError(
            "Batch counts must match across compared platforms and methods."
        )
    reference = max(
        records,
        key=lambda r: (
            r["N_history"],
            -r["N_node"],
            r["platform"],
            r["target"],
            r["method"],
            r["case"],
        ),
    )
    reference_file = suite_dir / reference["output_file"]
    print(f"Reference for {reference['comparison']}: {reference_file}")
    for record in records:
        variance, count = maximum_relative_variance(
            suite_dir / record["output_file"], reference_file
        )
        precision = (
            1.0e-4 / variance
            if np.isfinite(variance) and variance > 0
            else float("nan")
        )
        record.update(
            reference_file=reference["output_file"],
            reference_platform=reference["platform"],
            reference_target=reference["target"],
            reference_method=reference["method"],
            reference_case=reference["case"],
            reference_N_node=reference["N_node"],
            reference_workload_multiplier=reference["workload_multiplier"],
            reference_N_particle=reference["N_particle"],
            reference_N_history=reference["N_history"],
            N_reference_nonzero_bin=count,
            max_relative_variance=variance,
            precision=precision,
            precision_rate=precision / record["N_history"],
            fom=precision / record["runtime_total"],
            fom_per_node=precision / (record["runtime_total"] * record["N_node"]),
        )
        if not np.isfinite(precision):
            print(f"Omit invalid precision metrics: {record['output_file']}")


# ======================================================================================
# Helpers
# ======================================================================================


# CSV output
def write_records(path, records):
    """Export measured or interpolated records with their provenance."""
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    main()
