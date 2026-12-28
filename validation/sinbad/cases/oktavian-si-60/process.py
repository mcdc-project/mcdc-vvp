"""Process all available OKTAVIAN Si-60 neutron and gamma leakage results."""

import sys
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter
import numpy as np
from scipy.stats import t

from benchmark_data import (
    GAMMA,
    GAMMA_EDGES_MEV,
    GAMMA_FRONT,
    GAMMA_BACK,
    GAMMA_RADIUS,
    NEUTRON,
    NEUTRON_EDGES_MEV,
    NEUTRON_FRONT,
    NEUTRON_BACK,
    NEUTRON_RADIUS,
)

benchmark = Path(__file__).resolve().parent
sys.path.insert(0, str(benchmark.parents[1]))
from util import benchmark_outputs

# ======================================================================================
# Detector tallies and comparison plots
# ======================================================================================


def read_openmc(statepoint, particle, energy_edges):
    with h5py.File(statepoint, "r") as output:
        tally = output["tallies/tally 1"]
        if tally["name"][()].decode() != f"{particle}_detector_flux_energy":
            raise ValueError(f"Unexpected detector tally in {statepoint}")
        energy_filter = tally["filters"][1]
        edges = output[f"tallies/filters/filter {energy_filter}/bins"][:] * 1.0e-6
        if edges.shape != energy_edges.shape or not np.allclose(edges, energy_edges):
            raise ValueError("OpenMC tally grid does not match the experiment")
        batches = int(tally["n_realizations"][()])
        total, total_sq = tally["results"][:, 0, :].T
        mean = total / batches
        se = np.sqrt(np.maximum(total_sq / batches - mean**2, 0.0) / (batches - 1))
    return mean, se, batches, "tab:green", ":"


def plot_leakage(
    label, energy_edges, exp, exp_sdev, front, back, radius, results, figure
):
    # Convert cell-integrated track length to total-equivalent leakage per MeV
    # using the detector volume and the far-field area at its center.
    volume = np.pi * radius**2 * (back - front)
    distance = 0.5 * (front + back)
    normalization = volume * np.diff(energy_edges) / (4.0 * np.pi * distance**2)

    fig, (ax_spectrum, ax_ratio) = plt.subplots(
        2,
        1,
        figsize=(6, 5.5),
        sharex=True,
        gridspec_kw={"height_ratios": [2.2, 1.0]},
    )
    if label == "Neutron":
        ax_spectrum.set_yscale("log")

    ax_spectrum.stairs(
        exp,
        energy_edges,
        baseline=None,
        color="tab:red",
        linewidth=1.25,
        label=(
            "Experiment (1σ)" if label == "Neutron" else "Experiment (reported error)"
        ),
    )
    ax_spectrum.stairs(
        exp + exp_sdev,
        energy_edges,
        baseline=np.maximum(exp - exp_sdev, 0.0),
        fill=True,
        color="tab:red",
        alpha=0.17,
        linewidth=0.0,
    )
    exp_relative_sdev = exp_sdev / exp
    ax_ratio.stairs(
        1.0 + exp_relative_sdev,
        energy_edges,
        baseline=np.maximum(1.0 - exp_relative_sdev, 0.0),
        fill=True,
        color="tab:red",
        alpha=0.17,
        linewidth=0.0,
    )

    ratio_exponent = 1
    summaries = []
    for code, (mean, se, batches, color, style) in results.items():
        calculated = mean / normalization
        half_width = t.ppf(0.975, batches - 1) * se / normalization
        ratio = calculated / exp
        positive = np.isfinite(ratio) & (ratio > 0.0)
        if np.any(positive):
            geometric_mean = np.exp(np.mean(np.log(ratio[positive])))
            rms_relative_se = np.sqrt(np.mean((se[positive] / mean[positive]) ** 2))
            max_log_ratio = np.max(np.abs(np.log2(ratio[positive])))
            ratio_exponent = max(ratio_exponent, int(np.ceil(max_log_ratio)))

            summary = f"{code} {geometric_mean:.3f} ({rms_relative_se:.2%})"
            if not np.all(positive):
                summary += f" [{positive.sum()}/{ratio.size} bins]"
            summaries.append(summary)
        else:
            summaries.append(f"{code} no positive bins")
        # Leave gaps for zero scores on logarithmic axes.
        if label == "Neutron":
            calculated = np.where(calculated > 0.0, calculated, np.nan)
        ratio = np.where(positive, ratio, np.nan)
        for ax, values, error in (
            (ax_spectrum, calculated, half_width),
            (ax_ratio, ratio, half_width / exp),
        ):
            ax.stairs(
                values,
                energy_edges,
                baseline=None,
                color=color,
                linestyle=style,
                linewidth=1.25,
                label=f"{code} (95% CI)",
            )
            ax.stairs(
                values + error,
                energy_edges,
                baseline=np.maximum(values - error, 0.0),
                fill=True,
                color=color,
                alpha=0.17,
                linewidth=0.0,
            )

    ax_spectrum.set_ylabel("[MeV$^{-1}$ source neutron$^{-1}$]")
    ax_spectrum.set_title(f"OKTAVIAN Si-60 — {label} leakage")
    ax_spectrum.legend(loc="best", fontsize="x-small")

    ax_ratio.set_title(
        "Geometric mean C/E (RMS rel. SE)\n" + "    ".join(summaries), fontsize=8
    )
    ax_ratio.axhline(1.0, color="black", linewidth=0.85)
    ax_ratio.set_yscale("log", base=2)
    ax_ratio.set_ylabel("C/E")
    ax_ratio.set_xlabel(f"{label} energy [MeV]")
    ax_ratio.set_ylim(2.0**-ratio_exponent, 2.0**ratio_exponent)
    ax_ratio.set_yticks(2.0 ** np.arange(-ratio_exponent, ratio_exponent + 1))
    ax_ratio.yaxis.set_major_formatter(FormatStrFormatter("%g"))
    ax_ratio.set_xlim(energy_edges[0], energy_edges[-1])

    fig.tight_layout()
    fig.savefig(figure, dpi=300)
    plt.close(fig)


# ======================================================================================
# Neutron leakage
# ======================================================================================


def read_mcdc(output_file):
    # Older MC/DC outputs may cover a wider range than the validation bins.
    with h5py.File(output_file, "r") as output:
        tally = output["tallies/neutron_detector_flux_energy"]
        edges = tally["grid/energy"][:] * 1.0e-6
        start = np.flatnonzero(np.isclose(edges, NEUTRON_EDGES_MEV[0]))
        if not start.size:
            raise ValueError("Missing lower boundary of the neutron validation range")
        first = start[0]
        last = first + len(NEUTRON_EDGES_MEV) - 1
        if last >= len(edges) or not np.allclose(
            edges[first : last + 1], NEUTRON_EDGES_MEV
        ):
            raise ValueError("MC/DC tally grid does not match the experiment")
        mean = tally["flux/mean"][:].squeeze()[first:last]
        se = tally["flux/sdev"][:].squeeze()[first:last]
        batches = int(output["settings/N_batch"][()])

    return mean, se, batches, "tab:blue", "-"


def process_neutron(output_file, statepoint, comparison_dir):
    results = {}
    if output_file is not None:
        results["MC/DC"] = read_mcdc(output_file)
    if statepoint is not None:
        results["OpenMC"] = read_openmc(statepoint, "neutron", NEUTRON_EDGES_MEV)

    # Convert the reported leakage per unit lethargy to leakage per MeV.
    conversion = np.diff(np.log(NEUTRON_EDGES_MEV)) / np.diff(NEUTRON_EDGES_MEV)
    figure = (output_file or statepoint).parent / "neutron_leakage.png"
    if comparison_dir:
        figure = comparison_dir / f"{benchmark.name}_neutron_leakage.png"

    plot_leakage(
        "Neutron",
        NEUTRON_EDGES_MEV,
        NEUTRON[:, 2] * conversion,
        NEUTRON[:, 3] * conversion,
        NEUTRON_FRONT,
        NEUTRON_BACK,
        NEUTRON_RADIUS,
        results,
        figure,
    )


# ======================================================================================
# Gamma leakage
# ======================================================================================


def process_gamma(statepoint, comparison_dir):
    # The measured gamma spectrum is already per MeV.
    results = {"OpenMC": read_openmc(statepoint, "photon", GAMMA_EDGES_MEV)}
    figure = statepoint.parent.parent / "gamma_leakage.png"
    if comparison_dir:
        figure = comparison_dir / f"{benchmark.name}_gamma_leakage.png"

    plot_leakage(
        "Gamma",
        GAMMA_EDGES_MEV,
        GAMMA[:, 2],
        GAMMA[:, 3],
        GAMMA_FRONT,
        GAMMA_BACK,
        GAMMA_RADIUS,
        results,
        figure,
    )


if __name__ == "__main__":
    outputs, comparison_dir = benchmark_outputs(benchmark)
    if "neutron_leakage" in outputs:
        output_file, statepoint = outputs["neutron_leakage"]
        process_neutron(output_file, statepoint, comparison_dir)
    if "gamma_leakage" in outputs:
        _, statepoint = outputs["gamma_leakage"]
        process_gamma(statepoint, comparison_dir)
