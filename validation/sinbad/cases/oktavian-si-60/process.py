"""Process all available OKTAVIAN Si-60 neutron and gamma leakage results."""

import sys
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter
import numpy as np
from scipy.special import ndtr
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
    NEUTRON_TOF_EDGES,
)

benchmark = Path(__file__).resolve().parent
sys.path.insert(0, str(benchmark.parents[1]))
from util import benchmark_outputs

# ======================================================================================
# Detector tallies and comparison plots
# ======================================================================================


def read_openmc(statepoint, name, expected):
    with h5py.File(statepoint, "r") as output:
        for key, tally in output["tallies"].items():
            if key.startswith("tally ") and tally["name"][()].decode() == name:
                break
        else:
            if name == "neutron_detector_flux_time":
                return None
            raise ValueError(f"Missing {name} in {statepoint}")
        filter_id = tally["filters"][1]
        edges = output[f"tallies/filters/filter {filter_id}/bins"][:]
        if edges.shape != expected.shape or not np.allclose(edges, expected, atol=0.0):
            raise ValueError(f"Unexpected {name} grid in {statepoint}")
        batches = int(tally["n_realizations"][()])
        total, total_sq = tally["results"][:, 0, :].T
        mean = total / batches
        se = np.sqrt(np.maximum(total_sq / batches - mean**2, 0.0) / (batches - 1))
    return mean, se, batches, "tab:green", ":"


def plot_leakage(
    label,
    energy_edges,
    exp,
    exp_sdev,
    front,
    back,
    radius,
    results,
    figure,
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
    tof = label == "Neutron"
    # The final three neutron measurements are each consistent with zero at 2σ.
    n_summary = exp.size - 3 if tof else exp.size
    if tof:
        ax_spectrum.set_yscale("log")

    ax_spectrum.stairs(
        exp,
        energy_edges,
        baseline=None,
        color="tab:red",
        linewidth=1.25,
        label=("Experiment (1σ)" if tof else "Experiment (reported error)"),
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

    interval = "95% CI bound" if tof else "95% CI"
    ratio_exponent = 1
    summaries = []
    for code, (mean, se, batches, color, style) in results.items():
        calculated = mean / normalization
        half_width = t.ppf(0.975, batches - 1) * se / normalization
        ratio = calculated / exp
        positive = np.isfinite(ratio) & (ratio > 0.0)
        included = positive.copy()
        included[n_summary:] = False
        if np.any(included):
            geometric_mean = np.exp(np.mean(np.log(ratio[included])))
            rms_relative_se = np.sqrt(np.mean((se[included] / mean[included]) ** 2))
            max_log_ratio = np.max(np.abs(np.log2(ratio[included])))
            ratio_exponent = max(ratio_exponent, int(np.ceil(max_log_ratio)))

            summary = f"{code} {geometric_mean:.3f} ({rms_relative_se:.2%})"
            if not np.all(included):
                summary += f" [{included.sum()}/{ratio.size} bins]"
            summaries.append(summary)
        else:
            summaries.append(f"{code} no positive bins")
        # Leave gaps for zero scores on logarithmic axes.
        if tof:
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
                label=f"{code} ({interval})",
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
    title = f"OKTAVIAN Si-60 — {label} leakage"
    if tof:
        title += " from TOF"
        ax_spectrum.set_ylim(bottom=0.8 * exp[n_summary])
        for ax in (ax_spectrum, ax_ratio):
            ax.axvspan(
                energy_edges[n_summary],
                energy_edges[-1],
                color="0.9",
                zorder=0,
                label="Excluded from summaries",
            )
    ax_spectrum.set_title(title)
    ax_spectrum.legend(loc="best", fontsize="x-small")

    precision = "RMS rel. SE upper bound" if tof else "RMS rel. SE"
    ax_ratio.set_title(
        f"Geometric mean C/E ({precision})\n" + "    ".join(summaries), fontsize=8
    )
    ax_ratio.axhline(1.0, color="black", linewidth=0.85)
    ax_ratio.set_ylabel("C/E")
    ax_ratio.set_xlabel(f"{label} energy [MeV]")
    ax_ratio.set_ylim(2.0**-ratio_exponent, 2.0**ratio_exponent)
    if not tof or ratio_exponent <= 4:
        ax_ratio.set_yscale("log", base=2)
        ax_ratio.set_yticks(2.0 ** np.arange(-ratio_exponent, ratio_exponent + 1))
        ax_ratio.yaxis.set_major_formatter(FormatStrFormatter("%g"))
    else:
        ax_ratio.set_yscale("log")
    ax_ratio.set_xlim(energy_edges[0], energy_edges[-1])

    fig.tight_layout()
    fig.savefig(figure, dpi=300)
    plt.close(fig)


# ======================================================================================
# Neutron leakage
# ======================================================================================


def read_mcdc(output_file):
    with h5py.File(output_file, "r") as output:
        name = "neutron_detector_flux_time"
        if name not in output["tallies"]:
            return None
        tally = output[f"tallies/{name}"]
        edges = tally["grid/time"][:]
        if edges.shape != NEUTRON_TOF_EDGES.shape or not np.allclose(
            edges, NEUTRON_TOF_EDGES, atol=0.0
        ):
            raise ValueError(f"Unexpected TOF grid in {output_file}")
        mean = tally["flux/mean"][:].squeeze()
        se = tally["flux/sdev"][:].squeeze()
        batches = int(output["settings/N_batch"][()])
    return mean, se, batches, "tab:blue", "-"


def tof_response():
    """Map time-bin integrals to reconstructed energy-bin integrals."""
    # Use the detector center and the relativistic neutron speed in cm/s.
    distance = 0.5 * (NEUTRON_FRONT + NEUTRON_BACK)
    mass = 939.565413  # MeV/c²
    energy = NEUTRON_EDGES_MEV[::-1]
    speed = 2.99792458e10 * np.sqrt(energy * (energy + 2 * mass)) / (energy + mass)
    time_edges = distance / speed

    # Shift each raw time-bin center, then integrate the Gaussian response
    # between consecutive TOF boundaries. Shorter times mean higher energies.
    shift = -2.0e-9
    sigma = 3.5e-9
    centers = 0.5 * (NEUTRON_TOF_EDGES[1:] + NEUTRON_TOF_EDGES[:-1])
    cdf = ndtr((time_edges[:, None] - (centers + shift)) / sigma)
    return np.diff(cdf, axis=0)[::-1]


def process_neutron(output_file, statepoint, comparison_dir):
    tallies = {}
    if output_file is not None:
        tallies["MC/DC"] = read_mcdc(output_file)
    if statepoint is not None:
        tallies["OpenMC"] = read_openmc(
            statepoint, "neutron_detector_flux_time", NEUTRON_TOF_EDGES
        )

    response = tof_response()
    results = {}
    for code, tally in tallies.items():
        if tally is None:
            print(f"Skipping {code} neutron leakage: rerun with the TOF tally.")
            continue
        mean, se, batches, color, style = tally
        # Neither output stores time-bin covariances. The weighted sum of
        # standard errors bounds the SE for any correlation between bins.
        results[code] = (response @ mean, response @ se, batches, color, style)
    if not results:
        return

    # Convert the reported leakage per unit lethargy to leakage per MeV.
    conversion = np.diff(np.log(NEUTRON_EDGES_MEV)) / np.diff(NEUTRON_EDGES_MEV)
    source = output_file if "MC/DC" in results else statepoint
    figure = source.parent / "neutron_leakage.png"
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
    results = {
        "OpenMC": read_openmc(
            statepoint, "photon_detector_flux_energy", GAMMA_EDGES_MEV * 1.0e6
        )
    }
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
