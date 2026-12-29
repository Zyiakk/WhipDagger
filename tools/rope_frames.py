"""Frames of the rope simulation for the Blender preview: lash (pitch 0) and throw + wrap at a distance.
python3 tools/rope_frames.py lash|wrap [dist] > build/rope/<name>.json"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scripts.whip import values as V, rope as R

HAND = (45.0, 25.0, 118.0)
FRAME = 1.0 / 30.0


def settled():
    r = R.Rope(HAND, ground_z=0.0)
    for _ in range(240):
        r.step(V.SUBSTEP, HAND, 0.0)
    r.q = list(r.p)
    return r


def frames(kind, dist=300.0):
    r, out, t, next_frame = settled(), [], 0.0, 0.0
    neck = (dist, HAND[1], 150.0)
    L = R.Lash(r, (1.0, 0.0, -0.12) if kind == "lash" else R.sub(neck, HAND))
    w, cracked = None, False
    while t < 1.2:
        if kind == "wrap" and w is None and L.phase() == "free":
            w = R.Wrap(r, neck, (0.0, 0.0, 1.0))
        if w is not None:
            w.step(V.SUBSTEP, HAND, neck, (0.0, 0.0, 1.0), 0.0)
        else:
            L.step(V.SUBSTEP, HAND, 0.0)
        t += V.SUBSTEP
        crack_now = L.crack and not cracked
        cracked = cracked or crack_now
        if t >= next_frame or crack_now:
            out.append({"t": round(t, 4), "points": [list(p) for p in r.p], "crack": crack_now,
                        "neck": list(neck) if kind == "wrap" else None, "fixed": sorted(r.fixed)})
            next_frame += FRAME
    return out


if __name__ == "__main__":
    kind = sys.argv[1]
    json.dump(frames(kind, float(sys.argv[2]) if len(sys.argv) > 2 else 300.0), sys.stdout)
