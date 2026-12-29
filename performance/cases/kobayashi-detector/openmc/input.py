"""One-group OpenMC model for the pulsed Kobayashi detector benchmark."""

import argparse
import re
import shlex
import subprocess

import h5py
import numpy as np
import openmc
import openmc.mgxs

TIME = np.linspace(0.0, 500.0, 501)


def build_model(particles):
    groups = openmc.mgxs.EnergyGroups(group_edges=[0.0, 2.0])
    library = openmc.MGXSLibrary(groups)

    def material(name, scatter, capture=0.0, fission=0.0):
        xs = openmc.XSdata(name, groups)
        xs.order = 0
        xs.set_total([scatter + capture + fission])
        xs.set_absorption([capture + fission])
        xs.set_scatter_matrix(np.array([[[scatter]]]))
        # MC/DC uses a unit group speed in this problem.
        xs.set_inverse_velocity([1.0])
        if fission:
            xs.set_fission([fission])
            xs.set_nu_fission([2.5 * fission])
            xs.set_chi([1.0])
        library.add_xsdata(xs)
        mat = openmc.Material(name=name)
        mat.set_density("macro", 1.0)
        mat.add_macroscopic(name)
        return mat

    shield = material("shield", scatter=0.05, capture=0.05)
    void = material("channel", scatter=5e-5, capture=5e-5)
    fuel = material("fuel", scatter=0.05, fission=0.05)
    library.export_to_hdf5("mgxs.h5")
    materials = openmc.Materials([shield, void, fuel])
    materials.cross_sections = "mgxs.h5"

    # Use the same cell partition as the MC/DC model.
    x0 = openmc.XPlane(0, boundary_type="reflective")
    y0 = openmc.YPlane(0, boundary_type="reflective")
    z0 = openmc.ZPlane(0, boundary_type="reflective")
    x60 = openmc.XPlane(60, boundary_type="vacuum")
    y100 = openmc.YPlane(100, boundary_type="vacuum")
    z60 = openmc.ZPlane(60, boundary_type="vacuum")
    x10, x30, x40 = (openmc.XPlane(x) for x in (10, 30, 40))
    y10, y50, y60, y90 = (openmc.YPlane(y) for y in (10, 50, 60, 90))
    z10, z30, z40 = (openmc.ZPlane(z) for z in (10, 30, 40))

    box = +x0 & -x60 & +y0 & -y100 & +z0 & -z60
    source = +x0 & -x10 & +y0 & -y10 & +z0 & -z10
    channel = (
        (+x0 & -x10 & +y10 & -y50 & +z0 & -z10)
        | (+x0 & -x30 & +y50 & -y60 & +z0 & -z10)
        | (+x30 & -x40 & +y50 & -y60 & +z10 & -z30)
        | (+x30 & -x40 & +y50 & -y90 & +z30 & -z40)
    )
    fissile = +x30 & -x40 & +y50 & -y60 & +z0 & -z10
    detector = +x30 & -x40 & +y90 & -y100 & +z30 & -z40
    detector_cell = openmc.Cell(region=detector, fill=shield)
    geometry = openmc.Geometry(
        [
            openmc.Cell(region=source, fill=shield),
            openmc.Cell(region=channel, fill=void),
            openmc.Cell(region=fissile, fill=fuel),
            detector_cell,
            openmc.Cell(
                region=box & ~source & ~channel & ~fissile & ~detector, fill=shield
            ),
        ]
    )

    settings = openmc.Settings()
    settings.run_mode = "fixed source"
    settings.energy_mode = "multi-group"
    settings.batches = 30
    settings.particles = particles
    # Match the basic MC/DC input's implicit capture without weight roulette.
    # OpenMC requires a positive cutoff, so use the smallest normal float.
    settings.survival_biasing = True
    settings.cutoff = {"time_neutron": TIME[-1], "weight": np.finfo(float).tiny}
    settings.create_fission_neutrons = True
    settings.source = openmc.IndependentSource(
        space=openmc.stats.Box((0, 0, 0), (10, 10, 10)),
        time=openmc.stats.Uniform(0.0, 50.0),
        energy=openmc.stats.Discrete([1.0], [1.0]),
    )
    settings.output = {"summary": False, "tallies": False}

    tally = openmc.Tally(name="detector")
    tally.filters = [openmc.CellFilter(detector_cell), openmc.TimeFilter(TIME)]
    tally.estimator = "tracklength"
    # All absorption in the nonfissile detector is capture.
    tally.scores = ["absorption"]
    return openmc.Model(geometry, materials, settings, [tally])


def write_output(statepoint, ranks):
    """Store the OpenMC measurement in the format used by the performance suite."""
    with openmc.StatePoint(statepoint, autolink=False) as sp:
        tally = sp.get_tally(name="detector", scores=["absorption"])
        mean = tally.mean.ravel()
        sdev = tally.std_dev.ravel()
        nonzero = mean != 0.0
        variance = (
            np.mean((sdev[nonzero] / mean[nonzero]) ** 2) if nonzero.any() else np.nan
        )

        with h5py.File("output.h5", "w") as out:
            out["settings/N_particle"] = sp.n_particles
            out["settings/N_batch"] = sp.n_batches
            out["performance/N_history"] = int(sp.n_particles) * int(sp.n_batches)
            out["performance/N_rank"] = ranks
            out["performance/target"] = "cpu"
            out["performance/effective_variance"] = variance
            out["performance/runtime"] = sp.runtime["total"]
            out["runtime/preparation"] = sp.runtime["total initialization"]
            out["runtime/simulation"] = sp.runtime["simulation"]
            out["runtime/output"] = sp.runtime["writing statepoints"]

            # Match MC/DC's unfiltered angle and energy bins.
            grid = out.create_group("tallies/detector/grid")
            grid["mu"] = [-1.0, 1.0]
            grid["azi"] = [-np.pi, np.pi]
            grid["energy"] = [-1.0, 1.0e10]
            grid["time"] = tally.find_filter(openmc.TimeFilter).values
            out["tallies/detector/capture/mean"] = mean
            out["tallies/detector/capture/sdev"] = sdev


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--N_particle", type=int, default=100)
    parser.add_argument("--launcher", default="")
    parser.add_argument("--ranks", type=int, default=1)
    args = parser.parse_args()

    if args.ranks > 1:
        info = subprocess.check_output(["openmc", "--version"], text=True)
        if not re.search(r"MPI enabled:\s+yes", info):
            raise RuntimeError(
                "Parallel performance runs require an MPI build of OpenMC."
            )

    model = build_model(args.N_particle)
    model.export_to_model_xml()
    command = [*shlex.split(args.launcher), "openmc"]
    run = subprocess.run(command, stdout=subprocess.PIPE, text=True)
    print(run.stdout)
    run.check_returncode()
    match = re.search(r"MPI Processes\s*\|\s*(\d+)", run.stdout)
    ranks = int(match.group(1)) if match else 1
    if ranks != args.ranks:
        raise RuntimeError(f"Expected {args.ranks} MPI ranks, got {ranks}.")
    write_output(f"statepoint.{model.settings.batches}.h5", ranks)
