"""Run in Blender after export (tools/build_model.sh). Re-imports every SM_WW_*.fbx and checks the real FBX triangles per shell
(vertices welded by position, since hard edges are exported split): a closed shell must have a positive signed volume, an open
one (cord tubes, fibres) normals pointing away from its own axis on average. Writes build/winding.ok. (After HellsingJackal's.)"""
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OK = ROOT / "build" / "winding.ok"
NAMES = ["SM_WW_Handle", "SM_WW_Cord", "SM_WW_Cracker", "SM_WW_Dagger", "SM_WW_Coiled"]


def verify(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    obj, = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    mesh = obj.data
    co = np.array([(obj.matrix_world @ v.co)[:] for v in mesh.vertices])
    _, weld = np.unique(np.round(co * 1e6).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel(); parent = list(range(weld.max() + 1))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    mesh.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in mesh.loop_triangles])
    for a, b, c in weld[tris]:
        parent[root(a)] = root(b); parent[root(b)] = root(c)
    groups = {}
    for t in tris: groups.setdefault(root(weld[t[0]]), []).append(t)
    bad = []
    for g in groups.values():
        idx = np.array(g); w = weld[idx]
        edges = {}
        for a, b, c in w:
            for e in ((a, b), (b, c), (c, a)): edges[tuple(sorted(e))] = edges.get(tuple(sorted(e)), 0) + 1
        closed = all(v == 2 for v in edges.values())
        pts = co[np.unique(idx)]; c0 = pts.mean(axis=0)
        if closed:
            score = np.linalg.det(co[idx] - c0).sum()
        else:                                    # open tube: normal against the direction from the shell's axis (PCA line)
            u, s_, vt = np.linalg.svd(pts - c0); ax = vt[0]
            tri = co[idx]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); m = tri.mean(axis=1) - c0
            radial = m - np.outer(m @ ax, ax)
            score = np.einsum("ij,ij->i", n, radial).sum()
        if score <= 0: bad.append((np.round(c0 * 100, 1), len(g), "closed" if closed else "open"))
    print("WINDING %-14s %4d shells, %d inside out" % (path.stem, len(groups), len(bad)), *bad[:5])
    return not bad


OK.unlink(missing_ok=True)
results = [verify(ROOT / "build" / (n + ".fbx")) for n in NAMES]
if all(results):
    OK.write_text("ok\n"); print("WINDING OK")
else:
    print("WINDING FAILED")
