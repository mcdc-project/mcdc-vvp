# SINBAD Validation

Run from this directory with your [MC/DC environment](../../README.md#quick-local-example) active and `MCDC_LIB` set to your nuclear data directory.

## Import reference data

For each selected benchmark, run `python cases/<benchmark>/import_reference.py --reference /path/to/sinbad`.
All cases under that benchmark share the local `benchmark_data_reference.npz` file.

## Quick run

1. Select benchmarks and cases in [task.yaml](task.yaml) and set `N_particle` per batch. For scheduled runs, also set `N_node` and specify `walltime` in hours.
2. Run `python launch.py` locally or `python launch.py --platform <platform>` on a [configured platform](../../README.md#quick-run-on-a-platform).
3. After the runs finish, run `python process.py`. Find the comparison plots in `results/comparison/`.

For an optional OpenMC comparison, set `OPENMC_CROSS_SECTIONS` and run `python input.py && openmc` in `cases/<benchmark>/cases/<case>/openmc_/` before processing.
The processor includes available OpenMC statepoints even without a matching MC/DC run.
