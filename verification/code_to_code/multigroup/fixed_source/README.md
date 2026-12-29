# Code-to-Code Multigroup Fixed-Source Verification

Compare MC/DC with OpenMC at matched particle counts.

Select cases in [task.yaml](task.yaml). Keep the particle counts and batch settings consistent with the OpenMC reference runs.
For each selected case, run `python cases/<case>/reference.py` from this directory to download and verify the reference files.

Follow the [verification quick run](../../../README.md#quick-run) from this directory.
Processing also writes reference figures and animations to `results/reference/`.
