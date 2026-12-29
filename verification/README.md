# Verification

Choose a suite and follow its guide to configure the cases.

- [Analytical multigroup fixed source](analytical/multigroup/fixed_source/README.md) varies the number of particles per batch.
- [Analytical multigroup k-eigenvalue](analytical/multigroup/k_eigenvalue/README.md) varies the number of active cycles.
- [Code-to-code multigroup fixed source](code_to_code/multigroup/fixed_source/README.md) compares MC/DC and OpenMC at matched particle counts.

## Quick run

Activate your [MC/DC environment](../README.md#quick-local-example) and work from the selected suite directory.

1. Select cases in `task.yaml`. For scheduled runs, set `N_node` and specify `walltime` in hours for the entire case.
2. Run `python launch.py` locally or `python launch.py --platform <platform>` on a [configured platform](../README.md#quick-run-on-a-platform).
3. Once all sampling points for a case finish, run `python process.py`. Find convergence plots in `results/convergence/` and comparisons at the largest sample size in `results/comparison/`.

Relaunching skips existing outputs. Move them aside before changing models or platforms.
