# Analytical Multigroup k-Eigenvalue Verification

The [suite guide](https://mcdc.readthedocs.io/en/dev/project/vvp/verification/analytical/multigroup/k_eigenvalue/index.html) describes the analytical multiplication factors and flux shapes used to verify MC/DC.

## Quick local example

Run the commands from this suite directory with your [MC/DC environment](../../../../README.md#quick-local-example) active.
Launching here runs only this suite, regardless of the top-level `SUITES` list.

Set [task.yaml](task.yaml) to run the one-group slab with 5, 10, and 20 active cycles.
The [case input](cases/one_group_slab/input.py) sets the particles per cycle and the number of inactive cycles.

```yaml
one_group_slab:
  N_active_min: 5
  N_active_max: 20
  N_task: 3
```

Launch the study locally with one CPU process.

```bash
python launch.py
```

After the study finishes, run `python process.py`.
Find the convergence plots in `results/convergence/` and the flux shapes and cycle histories in `results/comparison/`.

## Quick run on a platform

To run the same example on a [configured platform](../../../../README.md#quick-run-on-a-platform), add `N_node` and `walltime` (hours) to the case in `task.yaml`.
For example, request one node and 30 minutes with `N_node: 1` and `walltime: 0.5`.

```bash
python launch.py --platform dane
```

To run on GPUs, use `python launch.py --platform tuolumne`.
The launcher skips completed cases. Move existing case outputs aside before rerunning on a different platform or target.

See [Verification Workflows](https://mcdc.readthedocs.io/en/dev/project/vvp/campaigns/verification.html) for more launch and processing options.
