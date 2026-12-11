import streamlit as st
import plotly.graph_objects as go
import streamlit.components.v1 as components
from auditor import Auditor
import neuron3d

st.set_page_config(page_title="Circuit Claim Auditor", page_icon="🧪", layout="wide")

st.markdown("""
<style>
.stApp{background:linear-gradient(135deg,#FFE066 0%,#9EE8C4 55%,#7FD8F0 100%);}
.block-container{padding-top:4rem;max-width:1250px}
h1,h2,h3{letter-spacing:-.02em}
.hero{background:#10231C;color:#FFE066;border-radius:22px;padding:22px 28px;margin-bottom:14px;box-shadow:0 8px 0 #FF4F2E}
.hero h1{color:#FFE066;margin:0;font-size:2.1rem}
.hero p{color:#BFF0DC;margin:.3rem 0 0;font-size:1.02rem}
.card{border-radius:18px;padding:14px 18px;border:3px solid #10231C;margin-bottom:10px}
.c1{background:#FFB5A0}.c2{background:#B7F2D2}.c3{background:#FFF0A0}.c4{background:#A8E6FF}
.big{font-size:2.3rem;font-weight:800;line-height:1}
.small{font-size:.85rem;font-weight:600}
.warn{background:#10231C;color:#FFE066;border-radius:14px;padding:10px 16px;font-size:.9rem}
div[data-testid="stTabs"] button{font-weight:700}
</style>""", unsafe_allow_html=True)

@st.cache_resource
def get_auditor():
    return Auditor()

A = get_auditor()
names = sorted(A.neurons)
ROLE_COL = {"sensory": "#FF4F2E", "inter": "#1B9AAA", "motor": "#7B2CBF", "other": "#6B7280"}

PRESETS = {
    "Salt neuron → head motor": ("ASEL", "RMDDL", ["RIAR"]),
    "Touch neuron → ventral-cord motor": ("PLML", "VA6", ["AVAL"]),
    "Nociceptor → ventral-cord motor": ("ASHL", "DA3", ["AVAL", "AVAR"]),
}

def card(cls, big, small):
    st.markdown(f'<div class="card {cls}"><div class="big">{big}</div><div class="small">{small}</div></div>', unsafe_allow_html=True)

def draw3d_map(paths, removed=(), before=None):
    """The original layered map (one column per hop), as an interactive 3D Plotly scene."""
    import math
    layers = {}
    for p in paths:
        for i, n in enumerate(p["neurons"]):
            layers.setdefault(i, [])
            if n not in layers[i]: layers[i].append(n)
    ghosts = []
    nl = max(layers) + 1
    for n in removed:
        for p in (before or []):
            if n in p["neurons"]:
                i = min(max(p["neurons"].index(n), 1), max(nl - 2, 0)) if nl > 2 else 0
                if n not in layers.get(i, []): layers.setdefault(i, []).append(n)
                ghosts.append(n); break
    pos = {}
    for i, ns in layers.items():
        ns.sort()
        for j, n in enumerate(ns):
            pos[(i, n)] = (i, 0.9 * math.sin(j * 1.9 + i * 1.3), -(j - (len(ns) - 1) / 2))
    fig = go.Figure()
    seen = set()
    ex, ey, ez = [], [], []
    for p in paths:
        for i in range(len(p["neurons"]) - 1):
            a, b = (i, p["neurons"][i]), (i + 1, p["neurons"][i + 1])
            if (a, b) in seen: continue
            seen.add((a, b))
            ex += [pos[a][0], pos[b][0], None]; ey += [pos[a][1], pos[b][1], None]; ez += [pos[a][2], pos[b][2], None]
    fig.add_trace(go.Scatter3d(x=ex, y=ey, z=ez, mode="lines", line=dict(width=4, color="#10231C"), hoverinfo="skip", showlegend=False))
    live = [(k, v) for k, v in pos.items() if k[1] not in ghosts or any(k[1] in p["neurons"] for p in paths)]
    fig.add_trace(go.Scatter3d(
        x=[v[0] for k, v in live], y=[v[1] for k, v in live], z=[v[2] for k, v in live], mode="markers+text",
        text=[k[1] for k, v in live], textposition="top center", textfont=dict(size=13, color="#10231C"),
        marker=dict(size=11, color=[ROLE_COL.get(A.neurons[k[1]]["role"], "#6B7280") for k, v in live], line=dict(width=3, color="#10231C")),
        hovertext=[f"{A.neurons[k[1]]['cell_type']}<br>{A.neurons[k[1]]['description']}" for k, v in live], hoverinfo="text", showlegend=False))
    gh = [(k, v) for k, v in pos.items() if k[1] in ghosts and not any(k[1] in p["neurons"] for p in paths)]
    if gh:
        fig.add_trace(go.Scatter3d(x=[v[0] for k, v in gh], y=[v[1] for k, v in gh], z=[v[2] for k, v in gh], mode="markers+text",
            text=[k[1] + " ✕ removed" for k, v in gh], textposition="top center", textfont=dict(size=12, color="#C62F12"),
            marker=dict(size=11, color="rgba(255,79,46,.25)", symbol="circle", line=dict(width=3, color="#FF4F2E")), hoverinfo="skip", showlegend=False))
    ax = dict(visible=False, showbackground=False)
    fig.update_layout(height=600, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      scene=dict(xaxis=ax, yaxis=ax, zaxis=ax, bgcolor="rgba(255,255,255,0)", aspectmode="manual",
                                 aspectratio=dict(x=max(2.2, 1.5 * nl), y=0.9, z=1.5),
                                 camera=dict(eye=dict(x=0.55, y=-2.4, z=0.45), center=dict(x=0, y=0, z=0))))
    st.plotly_chart(fig, width="stretch")
    st.caption("Same map as before, now in 3D: drag to rotate. Columns = hops. Colour = coarse role: 🟠 sensory  🔵 interneuron  🟣 motor.")

def draw(paths, removed=(), title="", before=None, src=None, dst=None, key="v"):
    """Draw the Relate result rows: as 3D neurons (default) or a flat layered map."""
    view = st.radio("View", ["3D map", "3D neuron cells", "Flat map"], horizontal=True, key="view_" + key, label_visibility="collapsed")
    if view == "3D map":
        draw3d_map(paths, removed, before)
        return
    if view == "3D neuron cells":
        scene = neuron3d.build_scene(paths, A.neurons, ROLE_COL, removed=removed, before_paths=before, src=src, dst=dst)
        page = neuron3d.scene_html(scene, ROLE_COL).strip()
        if hasattr(st, "iframe"):
            st.iframe(page, height=580)
        else:
            components.html(page, height=580)
        st.caption("Each cell is drawn as a neuron (soma + branches); the branch shapes are decorative, not real morphology. "
                   "Tubes are the structural hops returned by Relate: amber with arrowhead = chemical synapse, green with ring = gap junction. "
                   "Colour = coarse role: sensory, interneuron, motor.")
        return
    fig = go.Figure()
    layers = {}
    for p in paths:
        for i, n in enumerate(p["neurons"]):
            layers.setdefault(i, [])
            if n not in layers[i]: layers[i].append(n)
    pos = {}
    for i, ns in layers.items():
        for j, n in enumerate(sorted(ns)):
            pos[(i, n)] = (i, -(j - (len(ns) - 1) / 2))
    seen = set()
    for p in paths:
        for i in range(len(p["neurons"]) - 1):
            a, b = (i, p["neurons"][i]), (i + 1, p["neurons"][i + 1])
            if (a, b) in seen: continue
            seen.add((a, b))
            fig.add_trace(go.Scatter(x=[pos[a][0], pos[b][0]], y=[pos[a][1], pos[b][1]], mode="lines",
                                     line=dict(width=2.5, color="#10231C"), hoverinfo="skip", showlegend=False))
    xs, ys, txt, cols = [], [], [], []
    for (i, n), (x, y) in pos.items():
        xs.append(x); ys.append(y); txt.append(n)
        cols.append(ROLE_COL.get(A.neurons[n]["role"], "#6B7280"))
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=txt, textposition="top center",
                             marker=dict(size=26, color=cols, line=dict(width=3, color="#10231C")),
                             textfont=dict(size=13, color="#10231C"),
                             hovertext=[f"{A.neurons[t]['cell_type']}<br>{A.neurons[t]['description']}" for t in txt],
                             hoverinfo="text", showlegend=False))
    fig.update_layout(height=max(300, 90 * max(len(v) for v in layers.values()) + 120), margin=dict(l=10, r=10, t=30, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,.55)",
                      xaxis=dict(visible=False), yaxis=dict(visible=False), title=title)
    st.plotly_chart(fig, width="stretch")
    st.caption("Colour = coarse role from the cell-type label:  🟠 sensory  🔵 interneuron  🟣 motor.  Columns = hops.")

st.markdown("""<div class="hero"><h1>🧪 Circuit Claim Auditor</h1>
<p>Test a claim about the <i>C. elegans</i> wiring diagram. Structural paths only — every number comes from a Cypher query on an embedded Relate store, and you can read the query.</p></div>""", unsafe_allow_html=True)

n_nodes, rel = A.counts()
with st.sidebar:
    st.header("Dataset")
    st.write(A.provenance["dataset"])
    st.write(f"**{n_nodes}** neurons · **{rel.get('CHEMICAL',0)}** chemical · **{rel.get('GAP',0)}** gap-junction edges")
    st.caption(A.provenance["note"])
    st.markdown('<div class="warn">This is a structural wiring diagram. A path here does <b>not</b> prove a signal travels that way, and removing a node is <b>not</b> a lesion experiment.</div>', unsafe_allow_html=True)

preset = st.radio("Start from a ready-made investigation", ["(choose neurons below)"] + list(PRESETS), horizontal=True)
default = PRESETS.get(preset, ("ASEL", "RMDDL", ["RIAR"]))
c1, c2 = st.columns(2)
src = c1.selectbox("From neuron", names, index=names.index(default[0]))
dst = c2.selectbox("To neuron", names, index=names.index(default[1]))

tab1, tab2, tab3, tab4 = st.tabs(["① Investigate", "② Challenge a neuron", "③ Similar profiles", "④ Method & limits"])

with tab1:
    res, cy = A.paths(src, dst, limit=25)
    if not res["n_paths"]:
        st.warning(f"No directed structural path from {src} to {dst} in this dataset.")
    else:
        b, cyb = A.bottlenecks(src, dst)
        k1, k2, k3 = st.columns(3)
        with k1: card("c1", res["hop_count"], "fewest hops")
        with k2: card("c2", res["n_paths"], f"shortest paths (showing {len(res['paths'])})")
        with k3: card("c3", b[0]["neuron"] if b else "—", f"most-shared middle neuron ({b[0]['paths_through']} of {res['n_paths']} paths)" if b else "direct connection")
        draw(res["paths"], title=f"{src} → {dst}", src=src, dst=dst, key="t1")
        st.dataframe([{"path": " → ".join(p["neurons"]), "synapses per hop": " · ".join(p["hops"]), "total synapses": p["total_synapses"]} for p in res["paths"]], width="stretch", hide_index=True)
        st.caption("Paths are ranked by total synapse count for reading only; Relate's shortest-path search minimises hops, not synapse weight. A route that exists both as a chemical synapse and as a gap junction is counted as two paths.")
        with st.expander("Show the Cypher"):
            st.code(cy, language="cypher"); st.code(cyb, language="cypher")

with tab2:
    st.write("**Claim:** “these neurons carry the structural connection from the source to the target.” Remove them on a throw-away copy of the store and see what is left.")
    b, _ = A.bottlenecks(src, dst, top=8)
    options = [x["neuron"] for x in b]
    pick = st.multiselect("Neurons to remove", sorted(set(names) - {src, dst}), default=[d for d in default[2] if d in names and d not in (src, dst)] if preset != "(choose neurons below)" else options[:1])
    if pick:
        out, cyd, cy2 = A.audit(src, dst, pick)
        B, Af = out["before"], out["after"]
        k1, k2, k3 = st.columns(3)
        same = Af["n_paths"] if (Af["n_paths"] and Af["hop_count"] == B["hop_count"]) else 0
        with k1: card("c4", f"{B['n_paths']} → {same}", f"routes at the original {B['hop_count']} hops, before → after")
        with k2: card("c3", f"{B['hop_count']} → {Af['hop_count'] if Af['n_paths'] else '∞'}", "fewest hops before → after")
        with k3: card("c1", out["edges_removed"], "edges touching removed neurons")
        if not Af["n_paths"]:
            st.error(f"After removing {', '.join(pick)}, no directed structural path remains from {src} to {dst}.")
        else:
            draw(Af["paths"], removed=pick, before=A.paths(src, dst, limit=25)[0]["paths"], src=src, dst=dst, title=f"Remaining paths after removing {', '.join(pick)}", key="t2")
        st.markdown("**Investigation report**")
        verdict = ("no structural path remains" if not Af["n_paths"] else
                   f"{Af['n_paths']} of {B['n_paths']} shortest paths remain at {Af['hop_count']} hops" if Af["hop_count"] == B["hop_count"] else
                   f"the shortest route becomes {Af['hop_count']} hops (was {B['hop_count']}), {Af['n_paths']} paths")
        st.code(f"Dataset: {A.provenance['dataset']}\nModel: directed structural paths (chemical + gap junction)\n"
                f"Query: {src} -> {dst}, removed: {', '.join(pick)}\nBefore: {B['n_paths']} shortest paths, {B['hop_count']} hops\n"
                f"After: {verdict}\nCaveat: structural graph only; not a measure of neural activity or behaviour.", language="text")
        with st.expander("Show the Cypher"):
            st.code(cyd + "\n\n// then the path query from tab 1 on the same copy:\n" + cy2, language="cypher")
            st.caption("The knockout runs on a copy; the committed store/worm.rl is never modified. Then the same path query from ① runs on the copy.")

with tab3:
    st.write("Neurons whose **connectivity profile** (who they receive from and send to) resembles a chosen neuron. Similar wiring ≠ similar function.")
    who = st.selectbox("Neuron", names, index=names.index(src), key="sim")
    role = st.selectbox("Only show role", ["any", "sensory", "inter", "motor"])
    rows, cys = A.similar(who, role=None if role == "any" else role)
    st.dataframe(rows, width="stretch", hide_index=True)
    st.caption("`shared_partners` = neurons connected to both (graph filter). Vector search and graph expansion run in one Cypher statement.")
    with st.expander("Show the Cypher"):
        st.code(cys, language="cypher")

with tab4:
    st.markdown(f"""
**Store:** `store/worm.rl` — a single-file Relate store, opened embedded in this Python process (no server). Committed to the repo so you can open it yourself: `python -c "import relate; print(relate.Database('store/worm.rl').execute('MATCH (n:Neuron) RETURN count(n)').data)"`.

**Graph model:** `(:Neuron {{name, cell_type, role, description, profile}})`, `[:CHEMICAL {{synapses}}]` (directed), `[:GAP {{synapses}}]` (stored in both directions). Neuron `profile` is a 16-dimensional vector (SVD of the log-scaled connectivity row) with a Relate vector index.

**Data:** {A.provenance['dataset']}, obtained through {A.provenance['via']}.

**What this is not:** not a simulation, not functional connectivity, not evidence of behaviour. `role` is a coarse label derived from the published cell-type name. Shortest paths minimise hop count; synapse counts are displayed, not optimised.

**Verification:** `python tests/verify.py` recomputes path counts and knockout results with an independent BFS on `data/edges.csv` and compares with Relate.
""")
