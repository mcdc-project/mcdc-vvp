"""Reusable Dragon falling-slug transient.

This modified Dragon case uses 35% enrichment and two mirrored slug passes.
It is an exploratory model, without a demonstrated validation comparison.

Original input: Sam Pasmann, Ilham Variansyah, Joanna Morgan.
Geometry: Kimpland et al. (2021), Nuclear Technology 207(sup1), S81-S99,
https://doi.org/10.1080/00295450.2021.1927626, Sec. V.A.

Thermal feedback and material expansion are omitted.
Housing wall thickness, alloy, fuel placement, end closures, and cadmium face coverage
are modeling assumptions.
The fixed Dural guide rails are omitted because their cross sections/positions are
unspecified.
"""

import mcdc
import numpy as np


def build() -> mcdc.Simulation:
    """Return a fresh Dragon simulation with the default model and settings.

    Build the geometry, source, tallies, and slug-precursor motion without
    compiling the simulation, loading nuclear data, or running transport.
    Sampling settings and techniques may be adjusted before calling run().

    Examples
    --------
    From the mcdc-vvp repository root:

    >>> from benchmark import dragon
    >>> simulation = dragon.build()
    >>> simulation.settings.N_particle = 100_000
    >>> simulation.run()
    """
    simulation = mcdc.Simulation(name="Dragon transient")

    # =============================================================================
    # Materials
    # =============================================================================

    # Homogenized UC4H10, C/U = 4 and H/U = 10, rho = 3.9 g/cm^3.
    # Enrichment is U235 mass / total uranium mass, not an atomic fraction.
    # NIST isotope masses and representative natural H/C isotope fractions are used
    # (H2: 0.000115; C13: 0.0107). Minor U234/U236 isotopes are not represented.
    # These are nominal fuel compositions rather than complete historical assays.
    """
    # Nominal historical-enrichment option; disabled for now.
    fuel = mcdc.Material(
        name="UC4H10 (73% U235)",
        number_density={
            "U235": 5.85218564330e-03,
            "U238": 2.13716677788e-03,
            "C12": 3.16154654011e-02,
            "C13": 3.41944283627e-04,
            "H1": 7.98843364566e-02,
            "H2": 9.18775528437e-06,
        },
    )
    """

    # Lower-enrichment option, with the same chemistry and bulk density.
    fuel = mcdc.Material(
        name="UC4H10 (35% U235)",
        number_density={
            "U235": 2.80851683481e-03,
            "U238": 5.14993514472e-03,
            "C12": 3.14931861734e-02,
            "C13": 3.40621744724e-04,
            "H1": 7.95753675755e-02,
            "H2": 9.15221977646e-06,
        },
    )

    reflector = mcdc.Material(
        name="BeO",
        number_density={
            "Be9": 7.272571e-2,
            "O16": 7.269814e-2,
            "O17": 2.756304e-5,
        },
    )

    air = mcdc.Material(
        name="Air",
        number_density={
            "N14": 4.182256e-5,
            "N15": 1.537593e-7,
            "O16": 1.129530e-5,
            "O17": 4.282541e-9,
            "Ar36": 8.327407e-10,
            "Ar38": 1.570126e-10,
            "Ar40": 2.486328e-7,
        },
    )

    # The paper does not identify the housing alloy. Assume a simple carbon steel:
    # 99.8 wt% natural Fe + 0.2 wt% natural C, density 7.85 g/cm^3.
    steel = mcdc.Material(
        name="Steel housing (assumed alloy)",
        mass_fractions={"Fe": 0.998, "C": 0.002},
        density=7.85,
    )

    # Natural cadmium; density 8.65 g/cm^3 (NIST elemental density).
    cadmium = mcdc.Material(name="Cadmium", mass_density={"Cd": 8.65})

    # =============================================================================
    # Timing (s)
    # =============================================================================

    g = 980.665  # Acceleration magnitude (cm/s^2); reverse its sign for the upward fall.
    peak_separation = 1.0
    # Identical mirrored legs have the same time from release to alignment, so
    # their alignment-time separation equals one full leg duration.
    fall_time = peak_separation
    stop_time = 2.0 * fall_time
    n_segments = 128  # Per leg: 256 moving segments in total.
    peak_time_down = fall_time / np.sqrt(2.0)
    peak_time_up = fall_time + peak_time_down
    # Full alignment is taken as the nominal reactivity maximum for this symmetric
    # model; it is not a computed k-effective or fission-rate peak.
    # Maximum position interpolation error per leg: ~0.075 mm (< 0.1 mm).
    # Idealized hourglass turnaround: arrest the housing, reverse acceleration,
    # and release from rest immediately. Catching/rotation dynamics are not modeled.

    # =============================================================================
    # Dimensions (cm)
    # =============================================================================

    core_width = core_height = 16.5
    cavity_width = 5.715
    slug_width = 5.08
    slug_height = 16.5
    reflector_thickness = 15.24
    # Sec. V.A assumes a 1/16-inch Cd layer surrounding the core. Here it covers
    # all six external faces, excluding the through-cavity (coverage assumption).
    cadmium_thickness = 2.54 / 16.0
    cadmium_width = core_width + 2.0 * cadmium_thickness
    reflector_width = cadmium_width + 2.0 * reflector_thickness
    axial_reflector = 0.5
    # Preserve the full BeO thickness outside the added cadmium layer.
    reflector_height = core_height + 2.0 * (cadmium_thickness + axial_reflector)
    core_bottom = axial_reflector + cadmium_thickness
    core_top = core_bottom + core_height
    core_center = 0.5 * (core_bottom + core_top)
    source_standoff = 2.0  # Assumed D-T target distance outside the BeO side (cm).

    # The original experimental report (Description section) identifies a STEEL
    # BOX CONTAINING THE FALLING SLUG, with separate fixed Dural guide rails:
    # https://ncsp.llnl.gov/sites/ncsp/files/2021-11/080.ref_080.pdf
    # Treat 2.125 x 2.125 x 14 inches as the housing's outer dimensions.
    box_outer_width = 2.125 * 2.54
    box_height = 14.0 * 2.54
    box_wall = 2.54 / 32.0  # Assumed wall AND end-plate thickness.
    box_inner_width = box_outer_width - 2.0 * box_wall
    # Assume a closed housing and fuel centered inside it; neither detail is
    # established by the cited description. Interior space around the fuel is air.
    box_overhang = 0.5 * (box_height - slug_height)
    assert slug_width < box_inner_width < box_outer_width < cavity_width
    assert slug_height < box_height - 2.0 * box_wall

    # Derive symmetric endpoints from the requested 1 s alignment separation.
    # Keeping the old 250 cm clearance would require 1.04389 s per leg, already
    # longer than the requested separation. Keep g fixed and shorten the clearance.
    travel_distance = 0.5 * g * fall_time**2
    drop_clearance = 0.5 * (travel_distance - reflector_height - slug_height)
    assert drop_clearance > box_overhang  # Park the complete housing clear of the BeO.
    slug_initial_bottom = reflector_height + drop_clearance
    # Mirror the fuel center, and its centered housing, about the core midplane.
    slug_final_bottom = 2.0 * core_center - slug_initial_bottom - slug_height

    # =============================================================================
    # Surfaces
    # =============================================================================

    # Vacuum enclosure: a 4 cm air buffer around the full HOUSING trajectory.
    half_world = reflector_width / 2.0 + 4.0
    wx0 = mcdc.Surface.PlaneX(x=-half_world, boundary_condition="vacuum")
    wx1 = mcdc.Surface.PlaneX(x=half_world, boundary_condition="vacuum")
    wy0 = mcdc.Surface.PlaneY(y=-half_world, boundary_condition="vacuum")
    wy1 = mcdc.Surface.PlaneY(y=half_world, boundary_condition="vacuum")
    wz0 = mcdc.Surface.PlaneZ(
        z=slug_final_bottom - box_overhang - 4.0, boundary_condition="vacuum"
    )
    wz1 = mcdc.Surface.PlaneZ(
        z=slug_initial_bottom + slug_height + box_overhang + 4.0,
        boundary_condition="vacuum",
    )

    # Core.
    cx0 = mcdc.Surface.PlaneX(x=-core_width / 2.0)
    cx1 = mcdc.Surface.PlaneX(x=core_width / 2.0)
    cy0 = mcdc.Surface.PlaneY(y=-core_width / 2.0)
    cy1 = mcdc.Surface.PlaneY(y=core_width / 2.0)
    cz0 = mcdc.Surface.PlaneZ(z=core_bottom)
    cz1 = mcdc.Surface.PlaneZ(z=core_top)

    # BeO reflector.
    rx0 = mcdc.Surface.PlaneX(x=-reflector_width / 2.0)
    rx1 = mcdc.Surface.PlaneX(x=reflector_width / 2.0)
    ry0 = mcdc.Surface.PlaneY(y=-reflector_width / 2.0)
    ry1 = mcdc.Surface.PlaneY(y=reflector_width / 2.0)
    rz0 = mcdc.Surface.PlaneZ(z=0.0)
    rz1 = mcdc.Surface.PlaneZ(z=reflector_height)

    # Outer faces of the cadmium layer; the core surfaces form its inner faces.
    dx0 = mcdc.Surface.PlaneX(x=-cadmium_width / 2.0)
    dx1 = mcdc.Surface.PlaneX(x=cadmium_width / 2.0)
    dy0 = mcdc.Surface.PlaneY(y=-cadmium_width / 2.0)
    dy1 = mcdc.Surface.PlaneY(y=cadmium_width / 2.0)
    dz0 = mcdc.Surface.PlaneZ(z=core_bottom - cadmium_thickness)
    dz1 = mcdc.Surface.PlaneZ(z=core_top + cadmium_thickness)

    # Cavity: a square column extending through the axial reflector caps.
    hx0 = mcdc.Surface.PlaneX(x=-cavity_width / 2.0)
    hx1 = mcdc.Surface.PlaneX(x=cavity_width / 2.0)
    hy0 = mcdc.Surface.PlaneY(y=-cavity_width / 2.0)
    hy1 = mcdc.Surface.PlaneY(y=cavity_width / 2.0)

    # Moving steel housing, centered on the fuel slug.
    bx0 = mcdc.Surface.PlaneX(x=-box_outer_width / 2.0)
    bx1 = mcdc.Surface.PlaneX(x=box_outer_width / 2.0)
    by0 = mcdc.Surface.PlaneY(y=-box_outer_width / 2.0)
    by1 = mcdc.Surface.PlaneY(y=box_outer_width / 2.0)
    box_bottom = slug_initial_bottom - box_overhang
    bz0 = mcdc.Surface.PlaneZ(name="Housing bottom", z=box_bottom)
    bz1 = mcdc.Surface.PlaneZ(name="Housing top", z=box_bottom + box_height)
    ix0 = mcdc.Surface.PlaneX(x=-box_inner_width / 2.0)
    ix1 = mcdc.Surface.PlaneX(x=box_inner_width / 2.0)
    iy0 = mcdc.Surface.PlaneY(y=-box_inner_width / 2.0)
    iy1 = mcdc.Surface.PlaneY(y=box_inner_width / 2.0)
    iz0 = mcdc.Surface.PlaneZ(name="Housing inner bottom", z=box_bottom + box_wall)
    iz1 = mcdc.Surface.PlaneZ(
        name="Housing inner top", z=box_bottom + box_height - box_wall
    )

    # Slug.
    sx0 = mcdc.Surface.PlaneX(x=-slug_width / 2.0)
    sx1 = mcdc.Surface.PlaneX(x=slug_width / 2.0)
    sy0 = mcdc.Surface.PlaneY(y=-slug_width / 2.0)
    sy1 = mcdc.Surface.PlaneY(y=slug_width / 2.0)
    slug_bottom = slug_initial_bottom
    sz0 = mcdc.Surface.PlaneZ(name="Slug bottom", z=slug_bottom)
    sz1 = mcdc.Surface.PlaneZ(name="Slug top", z=slug_bottom + slug_height)

    # =============================================================================
    # Slug motion
    # =============================================================================

    # First leg: downward acceleration from rest. Second leg: the identical
    # displacement history reflected upward, after the idealized turnaround.
    # Piecewise constant velocities match each free-fall segment endpoint.
    t_edges = np.linspace(0.0, fall_time, n_segments + 1)
    z_edges = slug_initial_bottom - 0.5 * g * t_edges**2
    durations = np.tile(np.diff(t_edges), 2)
    velocities = np.zeros((2 * n_segments, 3))
    velocities[:n_segments, 2] = np.diff(z_edges) / durations[:n_segments]
    velocities[n_segments:, 2] = -velocities[:n_segments, 2]
    sz0.move(velocities, durations)
    sz1.move(velocities, durations)
    # The housing follows exactly the same prescribed motion as the fuel.
    # Pure z translation leaves the vertical x/y planes unchanged.
    bz0.move(velocities, durations)
    bz1.move(velocities, durations)
    iz0.move(velocities, durations)
    iz1.move(velocities, durations)

    # =============================================================================
    # Cells
    # =============================================================================

    world = +wx0 & -wx1 & +wy0 & -wy1 & +wz0 & -wz1
    core_box = +cx0 & -cx1 & +cy0 & -cy1 & +cz0 & -cz1
    reflector_box = +rx0 & -rx1 & +ry0 & -ry1 & +rz0 & -rz1
    cavity = +hx0 & -hx1 & +hy0 & -hy1
    cadmium_box = +dx0 & -dx1 & +dy0 & -dy1 & +dz0 & -dz1
    box_outer = +bx0 & -bx1 & +by0 & -by1 & +bz0 & -bz1
    box_inner = +ix0 & -ix1 & +iy0 & -iy1 & +iz0 & -iz1
    slug_box = +sx0 & -sx1 & +sy0 & -sy1 & +sz0 & -sz1

    core_region = world & core_box & ~cavity
    cadmium_region = world & cadmium_box & ~(core_box | cavity)
    reflector_region = world & reflector_box & ~(cadmium_box | cavity)
    steel_region = world & box_outer & ~box_inner
    slug_region = world & slug_box
    occupied = (
        core_region | reflector_region | cadmium_region | steel_region | slug_region
    )
    slug_cell = mcdc.Cell(slug_region, fuel, name="Slug")
    # Delayed-neutron precursors follow the same motion as the slug surfaces.
    slug_cell.move_product(velocities, durations)
    cells = [
        mcdc.Cell(core_region, fuel, name="Core"),
        mcdc.Cell(reflector_region, reflector, name="Reflector"),
        mcdc.Cell(cadmium_region, cadmium, name="Cadmium layer"),
        mcdc.Cell(steel_region, steel, name="Steel housing"),
        slug_cell,
        mcdc.Cell(world & ~occupied, air, name="Air"),
    ]
    simulation.set_model(cells)

    # =============================================================================
    # Source
    # =============================================================================

    # Idealized continuous D-T generator: monoenergetic 14.1 MeV and isotropic.
    # D-T target emission is approximately isotropic (LANL LA-UR-17-23592).
    # The assumed point target is outside the +x BeO face, at core mid-height.
    # Generator housing, finite target size, and angle-energy correlations are omitted.
    # Results remain normalized per source neutron; no physical source rate is set.
    source_position = [
        reflector_width / 2.0 + source_standoff,
        0.0,
        core_center,
    ]
    assert source_position[0] < half_world  # Keep the point inside the vacuum boundary.
    source = mcdc.Source(
        position=source_position,
        time=[0.0, stop_time],
        energy=14.1e6,
        isotropic=True,
    )
    simulation.set_sources([source])
    # Fission descendants retain the prompt/delayed spectra from the nuclear data.

    # =============================================================================
    # Tallies
    # =============================================================================

    # Edit Ny, Nz, and Nt to refine the mesh and transient time bins.
    # Cover both full legs with uniform 1 ms time bins.
    # Raw scores are not divided by spatial-bin volume or time-bin width, nor
    # scaled to a physical source strength. The named tally supports post-processing.
    Ny = 40
    Nz = 80
    Nt = 2000
    mesh = mcdc.MeshStructured(
        y=np.linspace(-core_width, core_width, Ny + 1),
        z=np.linspace(-50.0, 50.0, Nz + 1),
    )
    # Leaving x unfiltered gives an x-integrated y-z projection.
    tally = mcdc.Tally(
        name="dragon_mesh",
        mesh=mesh,
        scores=["flux", "fission"],
        time=np.linspace(0.0, stop_time, Nt + 1),
    )
    simulation.set_tallies([tally])

    # =============================================================================
    # Settings
    # =============================================================================

    # Initial exploration settings, not demonstrated converged calculations.
    simulation.settings.N_particle = 10_000
    simulation.settings.N_batch = 2
    simulation.settings.active_bank_buffer = 1000
    simulation.settings.time_boundary = stop_time

    return simulation
