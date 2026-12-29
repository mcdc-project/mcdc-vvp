# MC/DC-VVP

![MC/DC logo](https://raw.githubusercontent.com/mcdc-project/mcdc/main/assets/mcdc-logo.svg)

MC/DC-VVP organizes and runs verification, validation, and performance campaigns for [MC/DC](https://github.com/mcdc-project/mcdc), orchestrated with [Maestro](https://github.com/LLNL/maestrowf).

The MC/DC documentation describes the VVP suites and how to run campaigns or contribute new cases.

- [VVP overview and suites](https://mcdc.readthedocs.io/en/dev/project/vvp/index.html): verification, validation, performance, and their evidence.
- [Operating campaigns](https://mcdc.readthedocs.io/en/dev/project/vvp/campaigns/index.html): setup, HPC execution, resuming, processing, cleanup, and publication.
- [Contributing cases and suites](https://mcdc.readthedocs.io/en/dev/project/vvp/contributing.html).

## Quick local example

Without `--platform`, VVP runs each task locally in one CPU process.

Start in this repository root with an MC/DC environment and the [campaign dependencies](https://mcdc.readthedocs.io/en/dev/project/vvp/campaigns/setup.html) installed.

On a fresh checkout, copy the launch and user configuration templates before editing your settings.

```bash
cp -n configs/templates/*.py configs/
```

Across VVP, each benchmark that requires licensed reference data provides an `import_reference.py` script.
Before the first launch in each checkout, run `python import_reference.py --reference /path/to/data` from that benchmark’s directory.
The imported data stay local and are excluded from Git. See the [SINBAD example](validation/sinbad/README.md#import-reference-data).

For a small fixed-source verification demonstration, set `configs/launch_config.py` to:

```python
SUITES = [
    "verification/analytical/multigroup/fixed_source",
]
```

Set `verification/analytical/multigroup/fixed_source/task.yaml` to:

```yaml
slab_absorbium:
  logN_min: 3
  logN_max: 4
  N_task: 3
```

Launch the three sampling tasks:

```bash
python launch.py
```

After the jobs finish, process and collect the results:

```bash
python process.py
```

Find the plots and a copy of `task.yaml` in `results/verification/analytical/multigroup/fixed_source/`.
Run `python prepare_release.py` to collect the PNG figures and GIF animations in `release/`.
These files are ready to attach to an MC/DC release, where the documentation links to them directly.

## Quick run on a platform

On your chosen platform, activate your MC/DC environment and enable the fixed-source suite in `configs/launch_config.py` as in the [quick local example](#quick-local-example).
Check for your platform in the `PLATFORMS` dictionary in [configs/platform_config.py](configs/platform_config.py).
If it is missing, copy an entry for a system with the same scheduler, give it your platform’s name, and update the host, launch commands, node resources, and job limits to match your system.
Use that same platform name in `configs/user_config.py` and with `--platform`.
For example, a Dane user with access to the `pbatch` queue could use the following settings.

```python
USER_CONFIG = {
    "dane": {"account": "your_account", "queue": "pbatch"},
}
```

For the same three sampling points, set `verification/analytical/multigroup/fixed_source/task.yaml` to request one node and 30 minutes for the case.

```yaml
slab_absorbium:
  logN_min: 3
  logN_max: 4
  N_task: 3
  N_node: 1
  walltime: 0.5  # Hours for the whole case.
```

From the repository root, launch with your platform name (shown here for Dane).

```bash
python launch.py --platform dane
```

Verification, validation, and performance share the same platform settings.
Scheduled jobs reserve entire nodes for exclusive use.
The task settings determine the workload, node count, and walltime, while the platform configuration sets the execution mode.

- On CPU-based platforms, jobs use all available cores with one MPI rank per core. [Dane](https://hpc.llnl.gov/hardware/compute-platforms/dane), for example, runs 112 ranks per node.
- On GPU-dominated platforms, jobs use all GPUs with one MPI rank per GPU. [Tuolumne](https://hpc.llnl.gov/hardware/compute-platforms/tuolumne), for example, runs only in GPU mode with four ranks per node.
