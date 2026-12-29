#!/usr/bin/env python3
"""WhipDagger's own sounds, synthesized (numpy; no recording, no game sound), 44.1 kHz mono 16 bit, to build/sounds/:

hiss.wav   the cord's breath through the air: band-passed noise with a slow swish, 1.0 s, seamless loop (WW_Rope plays it at
           the tip, volume and pitch by the tip's speed)
crack.wav  the crack: the supersonic N-wave of the tip (a sharp double edge), a short bright noise burst, a little room
click.wav  the dagger's mechanism: the trigger's tick, a spring snap and the metal ring of the blade locking in
Usage: python3 tools/sound/whip_sounds.py [out dir]"""
import sys, wave
from pathlib import Path
import numpy as np

RATE = 44100


def bandpass(x, lo, hi):
    """Band-pass by FFT mask (soft edges); periodic, so a looped signal stays seamless."""
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    m = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * m, len(x))


def norm(x, peak=0.9): return x / (np.abs(x).max() + 1e-9) * peak


def save(path, x):
    d = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(d.tobytes())


def hiss(rng):
    n = RATE
    x = bandpass(rng.standard_normal(n), 900, 5200)
    t = np.arange(n) / n
    swish = 0.75 + 0.25 * np.sin(2 * np.pi * 3 * t) * np.sin(2 * np.pi * 1 * t + 0.6)   # periodic over the loop
    return norm(x * swish, 0.7)


def crack(rng):
    n = int(0.45 * RATE); t = np.arange(n) / RATE; x = np.zeros(n)
    # N-wave: up, linear down through zero, sharp return (about 0.6 ms), then the second edge
    w = int(0.0006 * RATE); i0 = int(0.004 * RATE)
    x[i0:i0 + w] = np.linspace(1.0, -1.0, w); x[i0 + w:i0 + w + 3] = np.linspace(-1.0, 0.0, 3)
    burst = bandpass(rng.standard_normal(n), 1500, 12000) * np.exp(-np.maximum(t - 0.004, 0) / 0.012) * (t >= 0.004)
    body = bandpass(rng.standard_normal(n), 300, 2500) * np.exp(-np.maximum(t - 0.004, 0) / 0.03) * (t >= 0.004) * 0.4
    room = bandpass(rng.standard_normal(n), 200, 4000) * np.exp(-t / 0.12) * 0.12 * (t >= 0.01)
    y = x * 1.0 + burst * 0.55 + body + room
    return norm(y, 0.95)


def click(rng):
    n = int(0.16 * RATE); t = np.arange(n) / RATE
    tick = bandpass(rng.standard_normal(n), 2500, 9000) * np.exp(-t / 0.002) * 0.6
    snap_t = t - 0.03
    snap = bandpass(rng.standard_normal(n), 1500, 10000) * np.exp(-np.maximum(snap_t, 0) / 0.004) * (snap_t >= 0)
    ring = sum(a * np.sin(2 * np.pi * f * snap_t) for f, a in ((3150, 0.5), (4870, 0.3), (7420, 0.2))) * np.exp(-np.maximum(snap_t, 0) / 0.05) * (snap_t >= 0)
    return norm(tick + snap + ring * 0.35, 0.85)


def main(out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True); rng = np.random.default_rng(1227)
    for name, f in (("hiss", hiss), ("crack", crack), ("click", click)):
        x = f(rng); save(out / (name + ".wav"), x); print("SOUND %s %.2f s" % (name, len(x) / RATE))
    print("SOUNDS OK")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[2] / "build" / "sounds"))
