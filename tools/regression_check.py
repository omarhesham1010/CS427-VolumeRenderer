"""Tiny regression/sanity harness over the project's existing --snapshot
verification path.

What it does: runs the built .exe with each known --snapshot combination,
converts the resulting .ppm to a PNG, and compares it against the matching
checked-in confirmed_render_*.png reference with a pixel-diff (same method
already used throughout README.md). Fails (non-zero exit, printed FAIL
lines) if a render goes blank/black or diverges wildly from its reference --
this is a sanity net so a later change can't silently break iso-surface
mode, clipping, TF-shift, or an acceleration structure without someone
noticing, NOT a full test framework with per-pixel exactness (ray-march
jitter/dithering means a few percent of pixels differing slightly is
expected and fine; a render that is >90% different, or solid black, is not).

Usage (from the VolumeRenderer project root, next to Main.cpp):
    python tools\\regression_check.py [path\\to\\VolumeRenderer.exe]
Defaults to x64\\Release\\VolumeRenderer.exe next to this script's parent dir.

Requires numpy + Pillow (pip install pillow numpy).
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent

# (snapshot CLI args, reference PNG in REPO_ROOT, max allowed %-of-pixels
# differing by >15/255 before this is reported as a FAIL). The thresholds
# are deliberately loose -- this catches "broke it" (blank/inverted/totally
# different), not "changed a shading constant by 2%".
# NOTE: every one of these references was rendered against the SYNTHETIC
# phantom with the old always-on sphere skip (the project's default at the
# time). Since a later pass made the REAL dataset the default (see README.md
# "Real dataset swap-in"), each check must explicitly request
# --synthetic --skip-mode=sphere to reproduce the exact conditions those
# reference images were confirmed under -- otherwise every one of these
# would spuriously "FAIL" by comparing a real-head render against a
# synthetic-phantom reference, which is not a real regression.
_LEGACY_SYNTHETIC = ["--synthetic", "--skip-mode=sphere"]

CHECKS = [
    (_LEGACY_SYNTHETIC, "confirmed_render_baseline.png", 10.0),
    (_LEGACY_SYNTHETIC + ["--snapshot-mode=iso"], "confirmed_render_iso.png", 10.0),
    (_LEGACY_SYNTHETIC + ["--snapshot-clip"], "confirmed_render_clip.png", 10.0),
    (_LEGACY_SYNTHETIC + ["--snapshot-mode=iso", "--snapshot-clip"], "confirmed_render_iso_clip.png", 10.0),
    # Real dataset, default settings (none skip -- see README.md "Known
    # limitation" for why grid is not the quality default): same idea, new
    # references from the real-dataset pass.
    ([], "confirmed_render_real_none.png", 10.0),
]

# New combos that don't have a golden reference yet (added by the Phase 3
# acceleration-structure comparison) -- only checked for "not blank", not
# diffed against anything, since there's no prior-confirmed image for them.
SMOKE_ONLY = [
    _LEGACY_SYNTHETIC + ["--skip-mode=none"],
    _LEGACY_SYNTHETIC + ["--skip-mode=grid"],
    ["--skip-mode=sphere"],   # real dataset + sphere: should look ~correct here, see README
    ["--skip-mode=grid"],     # real dataset + grid: expect faint banding, see README
]


def read_ppm(path: Path) -> np.ndarray:
    with open(path, "rb") as f:
        assert f.readline().strip() == b"P6"
        w, h = map(int, f.readline().split())
        assert f.readline().strip() == b"255"
        data = np.frombuffer(f.read(), dtype=np.uint8)
    return data.reshape(h, w, 3)


def run_snapshot(exe: Path, work_dir: Path, args: list[str], out_name: str) -> Path:
    out_path = work_dir / out_name
    cmd = [str(exe), "--snapshot", f"--snapshot-out={out_name}"] + args
    result = subprocess.run(cmd, cwd=work_dir, capture_output=True, text=True, timeout=30)
    if result.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"run failed ({' '.join(args) or 'default'}): "
                            f"rc={result.returncode}\n{result.stdout}\n{result.stderr}")
    return out_path


def pct_diff(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape:
        return 100.0
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16))
    return 100.0 * np.count_nonzero(diff > 15) / diff.size


def is_blank(img: np.ndarray) -> bool:
    return bool(np.all(img < 3))  # near-black everywhere


def main():
    exe = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "x64" / "Release" / "VolumeRenderer.exe"
    if not exe.exists():
        print(f"ERROR: exe not found at {exe}")
        sys.exit(1)
    work_dir = exe.parent

    failures = 0

    for args, ref_name, max_pct in CHECKS:
        label = " ".join(args) or "(default)"
        try:
            out_ppm = run_snapshot(exe, work_dir, args, f"_regress_{ref_name}.ppm")
            rendered = read_ppm(out_ppm)
        except Exception as e:
            print(f"FAIL  {label:40s} crashed/did not render: {e}")
            failures += 1
            continue

        if is_blank(rendered):
            print(f"FAIL  {label:40s} render is blank/black")
            failures += 1
            continue

        ref_path = REPO_ROOT / ref_name
        if not ref_path.exists():
            print(f"WARN  {label:40s} no reference image {ref_name}, skipping diff")
            continue
        reference = np.array(Image.open(ref_path).convert("RGB"))
        diff_pct = pct_diff(reference, rendered)
        status = "FAIL" if diff_pct > max_pct else "ok"
        if status == "FAIL":
            failures += 1
        print(f"{status:4s}  {label:40s} {diff_pct:5.2f}% differs from {ref_name} (limit {max_pct:.0f}%)")

    for args in SMOKE_ONLY:
        label = " ".join(args)
        try:
            out_ppm = run_snapshot(exe, work_dir, args, "_regress_smoke.ppm")
            rendered = read_ppm(out_ppm)
        except Exception as e:
            print(f"FAIL  {label:40s} crashed/did not render: {e}")
            failures += 1
            continue
        if is_blank(rendered):
            print(f"FAIL  {label:40s} render is blank/black")
            failures += 1
        else:
            print(f"ok    {label:40s} renders, not blank (smoke-only, no golden reference)")

    print()
    if failures:
        print(f"{failures} check(s) FAILED")
        sys.exit(1)
    print("all checks passed")


if __name__ == "__main__":
    main()
