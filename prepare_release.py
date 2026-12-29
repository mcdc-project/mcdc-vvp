"""Prepare flat GitHub release assets from collected VVP results."""

import shutil

from configs.constant import RESULTS_DIR, RELEASE_DIR

# ======================================================================================
# Discover result figures
# ======================================================================================

if not RESULTS_DIR.is_dir():
    raise FileNotFoundError(f"Results directory not found: {RESULTS_DIR}")

figures = sorted(
    path
    for path in RESULTS_DIR.rglob("*")
    if path.is_file() and path.suffix.lower() in {".png", ".gif"}
)

if not figures:
    raise FileNotFoundError(f"No PNG or GIF results found in {RESULTS_DIR}")


# ======================================================================================
# Prepare flat release assets
# ======================================================================================

# Check all names before replacing a previous release. A copied campaign may
# already contain figures named for upload in their original subdirectories.
assets = {}
for source in figures:
    relative_path = source.relative_to(RESULTS_DIR)
    prefix = "".join(f"{part}--" for part in relative_path.parent.parts)
    asset_name = prefix + source.name.removeprefix(prefix)
    if asset_name in assets:
        raise FileExistsError(
            f"Both {assets[asset_name]} and {source} map to {asset_name}"
        )
    assets[asset_name] = source

if RELEASE_DIR.is_dir():
    shutil.rmtree(RELEASE_DIR)
RELEASE_DIR.mkdir()

total_size = 0
for asset_name, source in assets.items():
    shutil.copy2(source, RELEASE_DIR / asset_name)
    total_size += source.stat().st_size
    print(f"{source.relative_to(RESULTS_DIR)} -> {asset_name}")


# ======================================================================================
# Summary
# ======================================================================================

print()
print(f"Assets: {len(figures)}")
print(f"Size  : {total_size / 1024**2:.1f} MiB")
print(f"Release directory: {RELEASE_DIR}")
