"""3D neuron view for the Circuit Claim Auditor.

Takes the path rows that came back from the Relate queries and turns them into a small
Three.js scene: every neuron is drawn as a cell (soma + branching dendrites), every
structural hop as a synapse tube. The scene is only a picture of the query result:
layout is computed here, no numbers are invented. Dendrite shapes are decorative and are
generated from the neuron's name, they are NOT reconstructed morphology.
"""
import json
import math
from pathlib import Path

THREE_URL = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"


def _layers(paths):
    layers = {}
    for p in paths:
        for i, n in enumerate(p["neurons"]):
            layers.setdefault(i, [])
            if n not in layers[i]:
                layers[i].append(n)
    return {i: sorted(v) for i, v in layers.items()}


def build_scene(paths, neurons, role_colors, removed=(), before_paths=None, src=None, dst=None):
    """paths: result rows to draw. before_paths: original rows, used to keep positions and to show removed neurons as ghosts."""
    layers = _layers(paths)
    n_layers = max(layers) + 1 if layers else 1
    shown = {n for p in paths for n in p["neurons"]}
    ghosts = set()
    for n in removed:
        for p in (before_paths or []):
            if n in p["neurons"]:
                i = min(max(p["neurons"].index(n), 1), max(n_layers - 2, 0)) if n_layers > 2 else 0
                if n not in layers.get(i, []):
                    layers.setdefault(i, []).append(n)
                    layers[i].sort()
                ghosts.add(n)
                break
    maxn = max((len(v) for v in layers.values()), default=1)
    dense = maxn > 6
    dy = 2.4 if not dense else max(1.15, 13.0 / maxn)
    height = (maxn - 1) * dy
    spacing = 5.2 if n_layers < 2 else max(5.2, min(15.0, 1.7 * height / (n_layers - 1)))
    zamp = 1.1 if not dense else 2.4
    nodes, pos = [], {}
    for i, ns in layers.items():
        n = len(ns)
        for j, name in enumerate(ns):
            x = (i - (n_layers - 1) / 2) * spacing
            y = -(j - (n - 1) / 2) * dy
            z = zamp * math.sin(j * 1.9 + i * 1.3)
            if name in pos:
                continue
            pos[name] = (x, y, z)
            if name in shown or name in ghosts:
                info = neurons.get(name, {})
                nodes.append({
                    "id": name, "p": [round(x, 3), round(y, 3), round(z, 3)],
                    "col": role_colors.get(info.get("role"), "#6B7280"),
                    "type": info.get("cell_type", ""), "desc": info.get("description", ""),
                    "ghost": name in ghosts and name not in shown,
                    "end": name in (src, dst),
                })
    edges, seen = [], set()
    for p in paths:
        for k in range(len(p["neurons"]) - 1):
            a, b = p["neurons"][k], p["neurons"][k + 1]
            kind, _, w = p["hops"][k].partition(" x")
            key = (a, b, kind)
            if key in seen:
                continue
            seen.add(key)
            edges.append({"a": a, "b": b, "kind": kind, "w": int(w or 1)})
    return {"nodes": nodes, "edges": edges, "dense": dense}


_TEMPLATE = (Path(__file__).parent / "viewer3d.html").read_text(encoding="utf-8")


def scene_html(scene, role_colors, three_url=THREE_URL, hero=None):
    """hero = (title_html, subtitle) renders the compact banner variant."""
    scene = dict(scene)
    if hero:
        scene.update(hero=True, title=hero[0], sub=hero[1])
    html = _TEMPLATE.replace("__THREE__", three_url)
    html = html.replace("__SENS__", role_colors["sensory"]).replace("__INT__", role_colors["inter"]).replace("__MOT__", role_colors["motor"])
    html = html.replace("__DATA__", json.dumps(scene))
    return html
