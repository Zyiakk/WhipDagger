#!/usr/bin/env python3
"""WhipDagger's own textures (procedural, fixed seed; no photo, no scan), written to build/:

T_WW_Plait_{D,N,M}.png  PLAIT x PLAIT, tiles both ways: an 8-strand diamond plait (two strand families on the diagonals,
                        two over, two under), PLAIT_AROUND diamonds across the tile's v and the same number along u, so a
                        tile u-length equal to the circumference gives square diamonds. D is a near-grey leather (the
                        material tints it: black on the cord, dark brown on the grip), N DirectX (green down), M: R AO
                        (grooves between the strands), G roughness, B metal 0.
T_WW_Metal_{D,N,M}.png  METAL x METAL: aged steel for cap, rings and lever (fine brushing, scratches, darker spots).

Usage: python3 tools/textures.py [build dir]"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image

PLAIT = 1024
PLAIT_AROUND = 4          # diamonds across the tile (around the cord for 8 strands: 4 of each family)
METAL = 512


def normal_from_height(h, strength):
    """DirectX normal map (G = -dY) from a tiling height field."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(h)], -1)                   # DirectX: +G points down the image
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).round().astype(np.uint8)


def tile_noise(n, cells, rng):
    """Smooth tiling value noise: random grid of cells x cells, bicubic-ish (smoothstep) interpolation."""
    g = rng.standard_normal((cells, cells))
    x = np.arange(n) * cells / n; i = x.astype(int); t = x - i; t = t * t * (3 - 2 * t)
    i1 = (i + 1) % cells
    a = g[i][:, i] * (1 - t)[None, :] + g[i][:, i1] * t[None, :]
    b = g[i1][:, i] * (1 - t)[None, :] + g[i1][:, i1] * t[None, :]
    return a * (1 - t)[:, None] + b * t[:, None]


def blur_noise(n, sigma_px, rng):
    """Tiling gaussian-blurred white noise (FFT), unit variance: fine leather grain without blocks."""
    w = rng.standard_normal((n, n))
    f = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None, :] ** 2
    out = np.real(np.fft.ifft2(np.fft.fft2(w) * np.exp(-2 * (np.pi * sigma_px) ** 2 * f)))
    return out / (out.std() + 1e-9)


def plait(build):
    n, k = PLAIT, PLAIT_AROUND
    rng = np.random.default_rng(2712)
    v, u = np.mgrid[0:n, 0:n] / n                                   # v rows (around), u columns (along)
    a, b = (u + v) * k, (u - v) * k                                 # strand coordinates of the two families
    ia, fa = np.floor(a), a - np.floor(a)
    ib, fb = np.floor(b), b - np.floor(b)
    phase = (ia + ib) % 4
    a_top = phase < 2                                               # two over, two under
    # across the visible strand: rounded (f = 0..1 over its width); along it: it runs over two crossings (s = 0..1) and dives
    # under at both ends
    across = np.where(a_top, fa, fb)
    s = np.where(a_top, (phase + fb) / 2.0, ((phase - 2) + fa) / 2.0)
    round_ = np.sin(np.pi * across) ** 0.5
    dive = np.sin(np.pi * np.clip(s, 0, 1)) ** 0.45
    h = round_ * (0.35 + 0.65 * dive)
    grain = blur_noise(n, 1.2, rng) * 0.012 + blur_noise(n, 6, rng) * 0.02
    hh = h + grain
    # colour: crowns lighter, edges and the dives darker, a little mottling (the material tints it)
    shade = 0.36 + 0.42 * (round_ * dive) ** 0.8 + blur_noise(n, 24, rng) * 0.035 + grain * 1.5
    d = np.clip(shade, 0, 1)
    D = (np.stack([d, d * 0.98, d * 0.96], -1) * 255).round().astype(np.uint8)
    N = normal_from_height(hh, strength=n / k * 0.035)
    ao = np.clip(0.3 + 0.7 * (round_ * (0.4 + 0.6 * dive)) ** 0.6, 0, 1)
    rough = np.clip(0.66 - 0.22 * round_ * dive + blur_noise(n, 16, rng) * 0.03, 0.3, 0.9)
    M = (np.stack([ao, rough, np.zeros_like(ao)], -1) * 255).round().astype(np.uint8)
    for name, arr in (("D", D), ("N", N), ("M", M)):
        Image.fromarray(arr).save(Path(build) / ("T_WW_Plait_%s.png" % name))
    print("TEXTURE plait %d px, %d diamonds around" % (n, k))


def metal(build):
    n = METAL; rng = np.random.default_rng(1227)
    brush = np.repeat(rng.standard_normal((n, 1)), n, 1) * 0.03 + tile_noise(n, 64, rng) * 0.02
    spots = np.clip(tile_noise(n, 8, rng), 0, None) * 0.18
    scratches = np.zeros((n, n))
    for _ in range(120):                                            # short straight scratches
        x0, y0 = rng.integers(0, n, 2); ang = rng.uniform(0, np.pi); ln = rng.integers(10, 60)
        t = np.arange(ln); xs = (x0 + t * np.cos(ang)).astype(int) % n; ys = (y0 + t * np.sin(ang)).astype(int) % n
        scratches[ys, xs] = rng.uniform(0.1, 0.35)
    base = np.clip(0.42 + brush - spots + scratches * 0.6, 0, 1)
    D = (np.stack([base, base * 0.98, base * 0.95], -1) * 255).round().astype(np.uint8)
    N = normal_from_height(-scratches * 0.5 + brush, strength=6.0)
    ao = np.clip(1.0 - spots * 1.2, 0, 1)
    rough = np.clip(0.38 + spots * 1.4 - scratches * 0.3 + brush, 0.15, 0.9)
    M = (np.stack([ao, rough, np.full_like(ao, 1.0)], -1) * 255).round().astype(np.uint8)
    for name, arr in (("D", D), ("N", N), ("M", M)):
        Image.fromarray(arr).save(Path(build) / ("T_WW_Metal_%s.png" % name))
    print("TEXTURE metal %d px" % n)


def main(build):
    Path(build).mkdir(parents=True, exist_ok=True)
    plait(build); metal(build)
    print("TEXTURES OK")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[1] / "build"))
