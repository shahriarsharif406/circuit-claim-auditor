"""Independent check: every number Relate returns must equal a plain-Python BFS over data/edges.csv.
Run:  python tests/verify.py    (exit code 0 = all match)"""
import csv, os, random, sys
from collections import deque, defaultdict
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auditor import Auditor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
edges = list(csv.DictReader(open(os.path.join(HERE, "data", "edges.csv"))))
neurons = list(csv.DictReader(open(os.path.join(HERE, "data", "neurons.csv"))))
role = {n["name"]: n["role"] for n in neurons}

def bfs_count(src, dst, removed=()):
    adj = defaultdict(set)
    for e in edges:
        if e["pre"] in removed or e["post"] in removed: continue
        adj[e["pre"]].add(e["post"])
    dist = {src: 0}; cnt = {src: 1}; dq = deque([src])
    while dq:
        u = dq.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1; cnt[v] = cnt[u]; dq.append(v)
            elif dist[v] == dist[u] + 1:
                cnt[v] += cnt[u]
    return (cnt[dst], dist[dst]) if dst in dist else (0, None)

# NB: Relate's relationship-unique matching and simple graph semantics: parallel CHEMICAL+GAP edges between
# the same pair count as separate relationships. Count those multiplicities in the reference too.
mult = defaultdict(int)
for e in edges: mult[(e["pre"], e["post"])] += 1
def bfs_count_multi(src, dst, removed=()):
    adj = defaultdict(list)
    for (a, b), m in mult.items():
        if a in removed or b in removed: continue
        adj[a].append((b, m))
    dist = {src: 0}; cnt = {src: 1}; dq = deque([src])
    while dq:
        u = dq.popleft()
        for v, m in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1; cnt[v] = cnt[u] * m; dq.append(v)
            elif dist[v] == dist[u] + 1:
                cnt[v] += cnt[u] * m
    return (cnt[dst], dist[dst]) if dst in dist else (0, None)

random.seed(7)
a = Auditor()
n, rel = a.counts()
assert n == 302 and rel == {"CHEMICAL": 3709, "GAP": 2196}, (n, rel)
sens = [x for x in role if role[x] == "sensory"]; mot = [x for x in role if role[x] == "motor"]
bad = 0; checked = 0
for _ in range(120):
    s, t = random.choice(sens), random.choice(mot)
    r, _ = a.paths(s, t, limit=1)
    ref = bfs_count_multi(s, t)
    got = (r["n_paths"], r["hop_count"])
    if r["n_paths"] == 0: got = (0, None)
    checked += 1
    if got != ref:
        bad += 1; print("MISMATCH paths", s, t, got, ref)
for _ in range(40):
    s, t = random.choice(sens), random.choice(mot)
    r, _ = a.paths(s, t, limit=1)
    if not r["n_paths"]: continue
    mids = [x["neuron"] for x in a.bottlenecks(s, t)[0]]
    if not mids: continue
    k = random.choice(mids)
    res, _, _ = a.audit(s, t, [k])
    ref = bfs_count_multi(s, t, removed=(k,))
    got = (res["after"]["n_paths"], res["after"]["hop_count"]) if res["after"]["n_paths"] else (0, None)
    checked += 1
    if got != ref:
        bad += 1; print("MISMATCH knockout", s, t, k, got, ref)
print(f"checked {checked} cases, mismatches: {bad}")
sys.exit(1 if bad else 0)
