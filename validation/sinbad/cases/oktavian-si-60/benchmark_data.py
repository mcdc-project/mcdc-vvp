"""OKTAVIAN Si-60 source, detectors, tally grids and materials for both codes."""

from pathlib import Path

import numpy as np

with np.load(Path(__file__).with_name("benchmark_data_reference.npz")) as data:
    MU = data["mu"]
    INTENSITY = data["intensity"]
    ENERGY_MEV = data["energy_mev"]
    NEUTRON = data["neutron"]
    GAMMA = data["gamma"]

# Equal-area square for a 0.3 cm radius spot across the full Ti-T foil.
SOURCE_HALF_WIDTH = 0.5 * np.sqrt(np.pi) * 0.3
TARGET_THICKNESS = 0.0011
ROOM_TEMPERATURE = 293.6

# NE-218 and NaI dimensions along the detector axis, in cm.
NEUTRON_FRONT, NEUTRON_BACK, NEUTRON_RADIUS = 1094.9, 1100.0, 6.35
GAMMA_FRONT, GAMMA_BACK, GAMMA_RADIUS = 580.0, 587.1, 3.81

# Keep all complete neutron bins above 3 MeV, including the D-T peak. Adjacent
# endpoints can disagree in the last digit, so use the lower boundaries.
NEUTRON = NEUTRON[NEUTRON[:, 0] >= 3.0]
NEUTRON_EDGES_MEV = np.append(NEUTRON[:, 0], NEUTRON[-1, 1])
GAMMA_EDGES_MEV = np.append(GAMMA[:, 0], GAMMA[-1, 1])

# Raw detector flight times in seconds. The 0.25 ns grid resolves the 3.5 ns
# response and extends past the slowest experimental bin to allow for smearing.
NEUTRON_TOF_EDGES = np.linspace(0.0, 500.0e-9, 2001)


# ======================================================================================
# Materials (atomic number densities in atom/b-cm)
# ======================================================================================


def split_natural_element(total_density, abundances):
    """Expand one natural-element density using explicit atom fractions."""
    return {
        nuclide: total_density * fraction for nuclide, fraction in abundances.items()
    }


def build_materials(material, gamma):
    """Construct the materials using the selected code's material constructor."""
    materials = {}
    # Expand natural carbon and argon into isotopes by atom fraction.
    carbon_abundances = {"C12": 0.9894, "C13": 0.0106}
    argon_abundances = {"Ar36": 0.003336, "Ar38": 0.000629, "Ar40": 0.996035}

    materials["tritium_titanium"] = material(
        "Ti-T target",
        {
            "H3": 1.0076e-1,
            "Ti46": 4.1572e-3,
            "Ti47": 3.7490e-3,
            "Ti48": 3.7148e-2,
            "Ti49": 2.7261e-3,
            "Ti50": 2.6102e-3,
        },
    )
    materials["copper"] = material(
        "Copper target backing", {"Cu63": 5.8732e-2, "Cu65": 2.6178e-2}
    )
    materials["stainless_steel"] = material(
        "SUS-304 stainless steel",
        {
            "Cr50": 7.5725e-4,
            "Cr52": 1.4603e-2,
            "Cr53": 1.6558e-3,
            "Cr54": 4.1217e-4,
            "Fe54": 3.4694e-3,
            "Fe56": 5.4462e-2,
            "Fe57": 1.2578e-3,
            "Fe58": 1.6738e-4,
            "Ni58": 5.2553e-3,
            "Ni60": 2.0243e-3,
            "Ni61": 8.7997e-5,
            "Ni62": 2.8057e-4,
            "Ni64": 7.1454e-5,
            "Mn55": 1.7363e-3,
        },
    )
    air_composition = {
        "N14": 4.3248e-5,
        "N15": 1.5974e-7,
        "O16": 1.0170e-5,
        "O17": 3.8739e-9,
    }
    air_composition.update(split_natural_element(1.8876e-7, argon_abundances))
    materials["air"] = material("Standard air", air_composition)
    iron_composition = {
        "Si28": 3.5705e-4,
        "Si29": 1.8130e-5,
        "Si30": 1.1951e-5,
        "P31": 3.0524e-5,
        "S32": 1.3995e-5,
        "S33": 1.1205e-7,
        "S34": 6.3246e-7,
        "S36": 2.9486e-9,
        "Mn55": 7.6582e-4,
        "Fe54": 4.8830e-3,
        "Fe56": 7.6652e-2,
        "Fe57": 1.7702e-3,
        "Fe58": 2.3559e-4,
    }
    iron_composition.update(split_natural_element(6.2974e-4, carbon_abundances))
    materials["iron"] = material("Collimator iron", iron_composition)
    paraffin_composition = {"H1": 8.2558e-2, "H2": 9.4952e-6}
    paraffin_composition.update(split_natural_element(3.9700e-2, carbon_abundances))
    materials["paraffin"] = material("C25H52 paraffin", paraffin_composition)
    if gamma:
        polyethylene_composition = {"H1": 8.0704e-2}
        polyethylene_composition.update(
            split_natural_element(4.0358e-2, carbon_abundances)
        )
        materials["polyethylene"] = material(
            "Gamma-collimator polyethylene", polyethylene_composition
        )
    materials["heavy_concrete"] = material(
        "Heavy concrete",
        {
            "H1": 8.8413e-3,
            "H2": 1.0169e-6,
            "O16": 4.7929e-2,
            "O17": 1.1675e-4,
            "Mg24": 1.3758e-3,
            "Mg25": 1.7418e-4,
            "Mg26": 1.9177e-4,
            "Al27": 8.2580e-4,
            "Si28": 5.0487e-3,
            "Si29": 2.5636e-4,
            "Si30": 1.6900e-4,
            "Ca40": 2.5870e-3,
            "Ca42": 1.7266e-5,
            "Ca43": 3.6026e-6,
            "Ca44": 5.5667e-5,
            "Ca46": 1.0674e-7,
            "Ca48": 4.9903e-6,
            "Fe54": 1.1777e-3,
            "Fe56": 1.8487e-2,
            "Fe57": 4.2695e-4,
            "Fe58": 5.6820e-5,
        },
    )
    materials["ordinary_concrete"] = material(
        "Ordinary concrete",
        {
            "H1": 6.0889e-3,
            "H2": 7.0030e-7,
            "O16": 4.3305e-2,
            "O17": 1.6496e-5,
            "Na23": 8.9997e-4,
            "Al27": 1.7852e-3,
            "Si28": 1.6034e-2,
            "Si29": 8.1418e-4,
            "Si30": 5.3671e-4,
            "Ca40": 1.8979e-3,
            "Ca42": 1.2667e-5,
            "Ca43": 2.6430e-6,
            "Ca44": 4.0840e-5,
            "Ca46": 7.8312e-8,
            "Ca48": 3.6611e-6,
            "Fe54": 1.9542e-5,
            "Fe56": 3.0677e-4,
            "Fe57": 7.0847e-6,
            "Fe58": 9.4284e-7,
        },
    )
    if gamma:
        materials["lead"] = material(
            "Gamma-collimator lead",
            {
                "Pb204": 4.6142e-4,
                "Pb206": 7.9429e-3,
                "Pb207": 7.2838e-3,
                "Pb208": 1.7270e-2,
            },
        )
        materials["stainless_steel_316"] = material(
            "Gamma-collimator SUS-316 stainless steel",
            {
                "Si28": 1.5662e-3,
                "Si29": 7.9529e-5,
                "Si30": 5.2426e-5,
                "Cr50": 6.7754e-4,
                "Cr52": 1.3066e-2,
                "Cr53": 1.4815e-3,
                "Cr54": 3.6879e-4,
                "Mn55": 1.7363e-3,
                "Fe54": 3.2697e-3,
                "Fe56": 5.1327e-2,
                "Fe57": 1.1854e-3,
                "Fe58": 1.5775e-4,
                "Ni58": 6.6383e-3,
                "Ni60": 2.5571e-3,
                "Ni61": 1.1115e-4,
                "Ni62": 3.5441e-4,
                "Ni64": 9.0257e-5,
                "Mo92": 1.8443e-4,
                "Mo94": 1.1496e-4,
                "Mo95": 1.9786e-4,
                "Mo96": 2.0730e-4,
                "Mo97": 1.1869e-4,
                "Mo98": 2.9989e-4,
                "Mo100": 1.1968e-4,
            },
        )
    detector_composition = {"H1": 4.5042e-2, "H2": 5.1805e-6}
    detector_composition.update(split_natural_element(5.7890e-2, carbon_abundances))
    materials["ne218"] = material("NE-218 liquid scintillator", detector_composition)
    if gamma:
        materials["nai"] = material(
            "NaI gamma detector crystal",
            {"Na23": 1.474435e-2, "I127": 1.474435e-2},
        )
    materials["silicon"] = material(
        "Granular silicon",
        {"Si28": 2.5511e-2, "Si29": 1.2954e-3, "Si30": 8.5391e-4},
    )

    return materials
