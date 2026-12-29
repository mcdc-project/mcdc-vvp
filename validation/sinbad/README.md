# SINBAD Validation

This suite compares MC/DC results with [SINBAD shielding measurements](https://mcdc.readthedocs.io/en/dev/project/vvp/validation/sinbad.html).
Run the commands from this directory with your [MC/DC environment](../../README.md#quick-local-example) active and `MCDC_LIB` set to your nuclear-data directory.

## Import reference data

Run `python cases/<benchmark>/import_reference.py --reference /path/to/sinbad` for each selected benchmark. Replace `<benchmark>` with its directory name under `cases/`.
All cases in a benchmark share the resulting `benchmark_data_reference.npz`. Repeat the import only when the reference data change or you start a new checkout.

## Run and process

1. In [task.yaml](task.yaml), select the benchmarks and cases and set `N_particle` per batch.
2. Run `python launch.py` for a local CPU run.
3. Optionally, run OpenMC in `cases/<benchmark>/cases/<case>/openmc_/` for supported cases before processing.
4. After the runs finish, run `python process.py` from this suite directory. It automatically compares each available calculation with experiment and writes plots to `results/comparison/`. MC/DC outputs must match `task.yaml`. OpenMC statepoints are processed independently, even when no MC/DC output is available.

To process and collect all suites instead, run `python process.py` from the repository root. Find the SINBAD plots in `results/validation/sinbad/comparison/`.

## Optional runs

- **Cluster** — For a [configured platform](../../README.md#quick-run-on-a-platform), add `N_node` and `walltime` (hours) to each case. Run `python launch.py --platform dane` for CPUs or `python launch.py --platform tuolumne` for GPUs. Move existing outputs aside before switching platforms or targets.
- **OpenMC** — Install OpenMC with its development files, CMake 3.22 or newer, and a C++17 compiler. Set `OPENMC_CROSS_SECTIONS` to your library’s `cross_sections.xml`. Run `python input.py && openmc` from the case’s `openmc_/` directory.

## Local example

To run FNG/TUD SiC P1 with 100,000 particles per batch, use this [task.yaml](task.yaml).

```yaml
fng-tud-sic:
  p1:
    N_particle: 100_000
```

```bash
python cases/fng-tud-sic/import_reference.py --reference /path/to/sinbad
python launch.py
python process.py
```
