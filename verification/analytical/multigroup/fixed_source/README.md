# Analytical Multigroup Fixed-Source Verification

The [suite guide](https://mcdc.readthedocs.io/en/dev/project/vvp/verification/analytical/multigroup/fixed_source/index.html) describes the fixed-source cases and how their MC/DC results compare with analytical solutions.

## Quick local example

Run the commands from this suite directory with your [MC/DC environment](../../../../README.md#quick-local-example) active.
Launching here runs only this suite, regardless of the top-level `SUITES` list.

Set [task.yaml](task.yaml) to run the Absorbium slab at three particle counts between 1,000 and 10,000.

```yaml
slab_absorbium:
  logN_min: 3
  logN_max: 4
  N_task: 3
```

Launch the study locally with one CPU process.

```bash
python launch.py
```

After the study finishes, run `python process.py`.
Find the convergence plots in `results/convergence/` and the comparisons with the analytical solution in `results/comparison/`.

## Quick run on a platform

To run the same example on a [configured platform](../../../../README.md#quick-run-on-a-platform), add `N_node` and `walltime` (hours) to the case in `task.yaml`.
For example, request one node and 30 minutes with `N_node: 1` and `walltime: 0.5`.

```bash
python launch.py --platform dane
```

To run on GPUs, use `python launch.py --platform tuolumne`.
The launcher skips completed cases. Move existing case outputs aside before rerunning on a different platform or target.

See [Verification Workflows](https://mcdc.readthedocs.io/en/dev/project/vvp/campaigns/verification.html) for more launch and processing options.
