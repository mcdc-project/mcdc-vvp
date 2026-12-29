# Performance

This suite compares MC/DC and OpenMC performance across workloads and node counts.
To launch it from the repository root, enable `"performance"` in `configs/launch_config.py`.

## Cases and methods

Each case defines its basic set of transport techniques in `cases/<case>/basic/input.py`.
Choose the techniques appropriate for that benchmark and use the same set in the comparison codes.
Additional MC/DC methods share `cases/<case>/model.py` and select their techniques in separate `<method>/input.py` files.

For example, `kobayashi-detector` uses implicit capture in `basic`.
OpenMC uses survival biasing with a negligible weight cutoff to match MC/DC's treatment of low-weight particles.

OpenMC cases use `openmc/input.py` and require the OpenMC Python package and an MPI-enabled `openmc` executable on the compute nodes.
The runner builds the OpenMC model once per job, runs one thread per MPI rank, and converts the final statepoint to the common performance output format.
The `mcnp/` and `geant4/` directories are reserved for future models.

In [task.yaml](task.yaml), set the baseline particles per batch for one node under each method and platform.
For example, the following counts enable `basic` on both platforms and OpenMC on Dane.

```yaml
kobayashi-detector:
  N_particle_base:
    basic:
      dane: 30_000_000
      tuolumne: 57_500_000
    openmc:
      dane: 160_000_000
```

The launcher skips methods without an entry for the selected platform.
Dane uses CPU baselines and Tuolumne uses GPU baselines.

## Quick run on a platform

Run the commands from this suite directory on a [configured platform](../README.md#quick-run-on-a-platform).
Launching here runs only this suite, regardless of the top-level `SUITES` list.

Submit a one- and two-node CPU study on Dane.

```bash
python launch.py --platform dane --N_node_max 2
```

Each method runs five workloads per node count at 1, 2, 4, 8, and 16 times the baseline particles per node.
The command submits up to 10 jobs per enabled method.
Use `python launch.py --platform tuolumne --N_node_max 2` for a GPU study.
Each method stores files in `cases/<case>/<method>/outputs/<platform>/`.

After the jobs finish, run `python process.py` to compare available outputs matching `task.yaml` across methods, platforms, and targets.
Find `records.csv` and the scaling plots in `results/kobayashi-detector/`.

## Interactive OpenMC calibration

Inside a one-node Dane allocation, run this command from the case's `openmc/` directory.

```bash
python input.py --N_particle 10000000 --N_batch 2 --ranks 112
```

The script writes the model, runs `srun -n 112 openmc` with one thread per rank, and converts the statepoint to `output.h5`.
For production runs, the suite calculates the total rank count from the node count and the same ranks per node used by MC/DC.

## Local run

Add a small `local` baseline under each method you want to run locally.
Running `python launch.py` without `--platform` executes the five workloads for those methods using one CPU process per task.
