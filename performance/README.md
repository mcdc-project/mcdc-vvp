# Performance

This suite compares MC/DC and OpenMC performance across workloads and node counts.
To launch it from the repository root, enable `"performance"` in `configs/launch_config.py`.

## Cases and methods

MC/DC methods share a model in `cases/<case>/model.py`.
Each method has its own `<method>/input.py` that builds the model and selects the transport techniques.
For example, `kobayashi-detector` provides `analog` and `implicit_capture`.

OpenMC cases use `openmc/input.py` and require the OpenMC Python package and an MPI-enabled `openmc` executable on the compute nodes.
The runner builds the OpenMC model once per job, runs one thread per MPI rank, and converts the final statepoint to the common performance output format.
The `mcnp/` and `geant4/` directories are reserved for future models.

In [task.yaml](task.yaml), set the baseline particles per batch for one node under each method and platform.
For example, the following provisional counts enable three methods on Dane and two on Tuolumne.

```yaml
kobayashi-detector:
  N_particle_base:
    analog:
      dane: 30_000_000
      tuolumne: 30_000_000
    implicit_capture:
      dane: 30_000_000
      tuolumne: 30_000_000
    openmc:
      dane: 30_000_000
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

## Local run

Add a small `local` baseline under each method you want to run locally.
Running `python launch.py` without `--platform` executes the five workloads for those methods using one CPU process per task.
