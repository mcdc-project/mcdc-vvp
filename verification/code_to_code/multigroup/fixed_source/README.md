# Code-to-Code Multigroup Fixed-Source Verification

The [suite guide](https://mcdc.readthedocs.io/en/dev/project/vvp/verification/code_to_code/multigroup/fixed_source/index.html) describes the C5G7 and Kobayashi comparisons between MC/DC and OpenMC.

## Quick run on a platform

Run the commands from this suite directory on a [configured platform](../../../../README.md#quick-run-on-a-platform).
Launching here runs only this suite, regardless of the top-level `SUITES` list.

For a C5G7 run, keep only the `c5g7-4phase` entry in [task.yaml](task.yaml).
Use its five particle counts and the case input’s 30 batches to match the OpenMC reference data.
Adjust `N_node` and `walltime` (hours) for your platform.

Download the C5G7 reference files and launch the CPU study on Dane.

```bash
python cases/c5g7-4phase/reference.py
python launch.py --platform dane
```

To run on GPUs, use `python launch.py --platform tuolumne`.
Move existing case outputs aside before switching targets.

After the study finishes, run `python process.py` to write plots and animations under `results/`.
The processor reads the downloaded files from each case’s `reference/` directory.
If you include Kobayashi, run `python cases/kobayashi/reference.py` before processing.

See [Verification Workflows](https://mcdc.readthedocs.io/en/dev/project/vvp/campaigns/verification.html) for more launch and processing options.
