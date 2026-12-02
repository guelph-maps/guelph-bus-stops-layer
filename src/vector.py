"""Build vector (MVT) tiles by driving tippecanoe inside WSL.

tippecanoe does not run natively on Windows, so this module shells out to
`wsl.exe`. See wsl-setup.md for the one-time WSL + tippecanoe install.

Only the big files cross the WSL boundary: tippecanoe runs on WSL's own disk
(layerkit.wsl.tippecanoe) and the one .mbtiles is exploded into the
``{z}/{x}/{y}.pbf`` tree on the Windows side (layerkit.mbtiles.explode).
Writing SQLite over the 9P share and copying every small tile across it with
``cp -r`` were what made this step slow.
"""

import os
import time

from layerkit import mbtiles, wsl

from src import config


def build_vector(slim_path=None):
    """Run tippecanoe and explode it into build/site/tiles/vector/{z}/{x}/{y}.pbf.

    Returns the number of .pbf files produced.
    """
    slim_path = slim_path or config.SLIM_PATH
    if not os.path.isfile(slim_path):
        raise RuntimeError(f"Slim GeoJSONL not found: {slim_path}. Run 'slim' first.")
    os.makedirs(config.BUILD_DIR, exist_ok=True)

    options = (
        f"-Z{config.VECTOR_MINZOOM} -z{config.VECTOR_MAXZOOM} -r1 "
        f"--no-tile-size-limit --no-feature-limit "
        f"-l {config.VECTOR_LAYER_NAME} -n 'Guelph Bus Stops' "
        f"-A '{config.ATTRIBUTION}' --force"
    )
    print("Running tippecanoe ...")
    started = time.perf_counter()
    stderr = wsl.tippecanoe(options, [slim_path], config.MBTILES_PATH,
                            config.WSL_DISTRO, "guelph-bus-stops")
    print(f"tippecanoe: {time.perf_counter() - started:.1f}s")
    dropped = [ln for ln in stderr.splitlines() if "dropping" in ln.lower()]
    if dropped:
        print("WARNING: tippecanoe reported dropped features:")
        for line in dropped:
            print(f"  {line}")

    print("Exploding mbtiles to a pbf directory ...")
    started = time.perf_counter()
    pbf_count, stale = mbtiles.explode(config.MBTILES_PATH, config.VECTOR_TILE_DIR)
    print(f"Vector tiles: {pbf_count:,} .pbf files in {config.VECTOR_TILE_DIR} "
          f"({time.perf_counter() - started:.1f}s)")
    if stale:
        print(f"Vector tiles: removed {stale:,} stale tiles an earlier build left behind")
    if pbf_count == 0:
        raise RuntimeError("tippecanoe produced no vector tiles.")
    return pbf_count
