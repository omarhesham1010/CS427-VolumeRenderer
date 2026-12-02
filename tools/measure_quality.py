"""Quality-vs-performance metric: PSNR + SSIM between two rendered PPM/PNG
snapshots of the same frame at different ray-march step counts.

Usage (from the .exe's own folder, e.g. x64\\Release):
    VolumeRenderer.exe --snapshot --snapshot-steps=32  --skip-mode=sphere --snapshot-out=low.ppm
    VolumeRenderer.exe --snapshot --snapshot-steps=256 --skip-mode=sphere --snapshot-out=high.ppm
    python ..\\..\\tools\\measure_quality.py high.ppm low.ppm

Requires numpy + scikit-image (pip install scikit-image). This is the exact
method behind the PSNR/SSIM numbers quoted in README.md -- re-run it after
any change that could affect render quality (new skip technique, retuned
transfer function, a new dataset) rather than reusing old numbers.
"""
import sys
import numpy as np
from skimage.metrics import structural_similarity as ssim, peak_signal_noise_ratio as psnr


def read_image(path):
    if path.lower().endswith(".ppm"):
        with open(path, "rb") as f:
            assert f.readline().strip() == b"P6"
            w, h = map(int, f.readline().split())
            assert f.readline().strip() == b"255"
            data = np.frombuffer(f.read(), dtype=np.uint8)
        return data.reshape(h, w, 3)
    else:
        from PIL import Image
        return np.array(Image.open(path).convert("RGB"))


def main():
    if len(sys.argv) != 3:
        print("usage: measure_quality.py <reference.ppm> <test.ppm>")
        sys.exit(1)

    ref = read_image(sys.argv[1])
    test = read_image(sys.argv[2])
    if ref.shape != test.shape:
        print(f"shape mismatch: {sys.argv[1]}={ref.shape} vs {sys.argv[2]}={test.shape}")
        sys.exit(1)

    mse = float(np.mean((ref.astype(np.float64) - test.astype(np.float64)) ** 2))
    psnr_val = float(psnr(ref, test, data_range=255))
    ssim_val = float(ssim(ref, test, channel_axis=2, data_range=255))

    print(f"MSE={mse:.2f}  PSNR={psnr_val:.2f} dB  SSIM={ssim_val:.4f}")


if __name__ == "__main__":
    main()
