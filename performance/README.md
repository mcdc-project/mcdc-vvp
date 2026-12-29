# Performance

Compare transport methods and codes across workloads and node counts.

## Case layout

Each case under `cases/` contains a shared MC/DC model in `model.py` and one `<method>/input.py` per implementation.
The `basic/` method defines the transport techniques that comparison codes should match.

## Quick run

1. In [task.yaml](task.yaml), set `N_particle_base` for each method and platform. This is the number of particles per batch on one node.
2. From this directory, run `python launch.py --platform <platform> --N_node_max 2` for a one- and two-node study on a [configured platform](../README.md#quick-run-on-a-platform). Only methods with a baseline for that platform run.
3. After the jobs finish, run `python process.py`. Find CSV files and scaling plots under `results/<comparison>/`, where the comparison name defaults to the case name.

For a local CPU run, add a small `local` baseline and run `python launch.py`.

Each method stores its HDF5 outputs in `outputs/<platform>/`. Job workspaces and compilation caches stay under `workspaces/<platform>/` in this suite.
