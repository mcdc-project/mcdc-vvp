# Analytical Multigroup Fixed-Source Verification

Compare MC/DC tallies with analytical solutions as the number of particles per batch increases.

In [task.yaml](task.yaml), set `logN_min` and `logN_max` to the base-10 logarithms of the smallest and largest particle counts.
Set `N_task` to the number of logarithmically spaced counts. Each case’s `input.py` sets the batch count.

Follow the [verification quick run](../../../README.md#quick-run) from this directory.
