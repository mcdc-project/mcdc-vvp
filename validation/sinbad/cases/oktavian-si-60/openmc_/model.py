"""Build OpenMC fixed-source models for OKTAVIAN Si-60."""

from pathlib import Path
import subprocess

import numpy as np
import openmc

from benchmark_data import (
    ENERGY_MEV,
    GAMMA_EDGES_MEV,
    INTENSITY,
    MU,
    NEUTRON_TOF_EDGES,
    SOURCE_HALF_WIDTH,
    TARGET_THICKNESS,
)
from geometry import build_geometry


def build_model(gamma=False):
    geometry, detector = build_geometry(gamma)
    settings = openmc.Settings()
    settings.run_mode = "fixed source"
    settings.particles = 1_000_000_000
    settings.batches = 30
    settings.photon_transport = gamma

    # Pass the spot dimensions and (cosine, yield, energy in eV) to source.cpp.
    curve = np.column_stack((MU, INTENSITY, ENERGY_MEV * 1.0e6))
    parameters = [SOURCE_HALF_WIDTH, TARGET_THICKNESS, *curve.ravel()]
    settings.source = openmc.CompiledSource(
        "build/oktavian_source.so", parameters=" ".join(map(str, parameters))
    )

    cell = openmc.CellFilter(detector)
    if gamma:
        flux = openmc.Tally(name="photon_detector_flux_energy")
        flux.filters = [
            cell,
            openmc.EnergyFilter(GAMMA_EDGES_MEV * 1.0e6),
            openmc.ParticleFilter(["photon"]),
        ]
    else:
        flux = openmc.Tally(name="neutron_detector_flux_time")
        flux.filters = [cell, openmc.TimeFilter(NEUTRON_TOF_EDGES)]
        settings.cutoff = {"time_neutron": NEUTRON_TOF_EDGES[-1]}
    flux.scores = ["flux"]
    flux.estimator = "tracklength"

    return openmc.Model(geometry=geometry, settings=settings, tallies=[flux])


def export_inputs(model):
    subprocess.run(["cmake", "-S", Path(__file__).parent, "-B", "build"], check=True)
    subprocess.run(["cmake", "--build", "build"], check=True)
    model.export_to_xml()
