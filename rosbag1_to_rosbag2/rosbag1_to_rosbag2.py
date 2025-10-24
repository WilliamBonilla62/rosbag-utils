#!/usr/bin/env python3
"""
ROS1 -> MCAP/ROS2 batch converter (force overwrite)
Author: William Bonilla (Apr 2025)

- Scans /rosbags1 recursively for *.bag
- For each bag:
    /rosbags1/<PARENT>/<BAG>.bag
  -> /rosbags2/<PARENT>/<BAG>/   (ALWAYS overwritten if exists)
- Logs to /rosbags2/conversion-log.txt
- Shows a simple overall progress bar
"""

import glob
import os
import shutil
import time
import logging
import traceback
from pathlib import Path

from rosbags import convert  # rosbags.convert.convert(src: Path, dst: Path)

# ----------------------------
# Config
# ----------------------------
SRC_GLOB = "/rosbags1/**/*.bag"
DST_ROOT = Path("/rosbags2")
LOG_PATH = DST_ROOT / "conversion-log.txt"
FORCE_OVERWRITE = True  # always delete existing output dirs

# ----------------------------
# Logging
# ----------------------------
DST_ROOT.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=str(LOG_PATH),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logging.info("=== Starting batch conversion ===")

# ----------------------------
# Helpers
# ----------------------------
def human_mb(nbytes: int) -> str:
    return f"{nbytes >> 20} MB"

def progress_bar(i: int, total: int, width: int = 40) -> None:
    filled = int(width * i / total) if total else 0
    bar = "█" * filled + "-" * (width - filled)
    print(f"\r[{bar}] {i}/{total} ({(100*i/total if total else 0):.1f}%)", end="", flush=True)

def is_subpath(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except Exception:
        return False

# ----------------------------
# Discover & sort by size
# ----------------------------
all_paths = sorted(glob.glob(SRC_GLOB, recursive=True), key=os.path.getsize)
total = len(all_paths)

if total == 0:
    msg = f"No .bag files found under {SRC_GLOB}"
    print(msg)
    logging.warning(msg)
    raise SystemExit(0)

print(f"Found {total} bag(s). Starting conversion...\n")
logging.info(f"Found {total} bag(s) to convert.")

successes = 0
failures = 0

for idx, src in enumerate(all_paths, start=1):
    src_path = Path(src)
    size_bytes = os.path.getsize(src_path)
    start_time = time.time()

    parent_name = src_path.parent.name          # e.g., 00002_20210224
    bag_stem = src_path.stem                    # e.g., 20200215_hill_1
    dest_dir = DST_ROOT / parent_name / bag_stem

    # Make sure parent exists
    dest_dir.parent.mkdir(parents=True, exist_ok=True)

    # Force overwrite if output dir exists
    if dest_dir.exists():
        if not is_subpath(dest_dir, DST_ROOT):
            raise RuntimeError(f"Refusing to delete outside DST_ROOT: {dest_dir}")
        try:
            shutil.rmtree(dest_dir)
            logging.info(f"Removed existing output dir: {dest_dir}")
        except Exception as e:
            failures += 1
            logging.error(f"Failed removing {dest_dir}: {e}")
            logging.error(traceback.format_exc())
            print(f"\n[{idx}/{total}] {src_path} -> {dest_dir}")
            print(f"  ✖ Failed removing existing dir: {e}")
            progress_bar(idx, total)
            continue  # skip conversion for this file

    logging.info(f"Converting: {src_path} ({human_mb(size_bytes)}) -> {dest_dir}")
    print(f"\n[{idx}/{total}] {src_path} -> {dest_dir}")

    try:
        convert.convert(src_path, dest_dir)
    except Exception as e:
        failures += 1
        logging.error(f"Failed converting {src_path}: {e}")
        logging.error(traceback.format_exc())
        print(f"  ✖ Failed: {e}")
    else:
        elapsed = time.time() - start_time
        successes += 1
        logging.info(f"OK: {src_path.name} | {human_mb(size_bytes)} in {elapsed:.1f}s -> {dest_dir}")
        print(f"  ✓ Done in {elapsed:.1f}s")

    progress_bar(idx, total)

# Final summary
processed = successes + failures
print("\n\nConversion complete.")
print(f"Success: {successes}/{processed} | Failed: {failures}")
logging.info(f"=== Finished: Success {successes}/{processed}, Failed {failures} ===")
