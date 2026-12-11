"""Build the persistent Relate store (store/worm.rl) from data/*.csv.
Run once:  python build_store.py   (deterministic; judges can also just use the committed store)"""
import csv, os, sys
import numpy as np
import relate

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "store", "worm.rl")
DIMS = 16

def q(v):  # cypher string literal
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"

def main():
    neurons = list(csv.DictReader(open(os.path.join(HERE, "data", "neurons.csv"))))
    edges = list(csv.DictReader(open(os.path.join(HERE, "data", "edges.csv"))))
    names = [n["name"] for n in neurons]
    idx = {n: i for i, n in enumerate(names)}
    N = len(names)
    # connectivity profile = [out-chem | in-chem | out-gap | in-gap] rows, log-scaled, reduced by SVD
    M = np.zeros((N, 4 * N))
    for e in edges:
        a, b, w = idx[e["pre"]], idx[e["post"]], float(e["synapses"])
        off = 0 if e["kind"] == "chemical" else 2 * N
        M[a, off + b] += w
        M[b, off + N + a] += w
    M = np.log1p(M)
    U, S, _ = np.linalg.svd(M, full_matrices=False)
    V = U[:, :DIMS] * S[:DIMS]
    V /= np.linalg.norm(V, axis=1, keepdims=True) + 1e-12
    if os.path.exists(STORE):
        os.remove(STORE)
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    db = relate.Database(STORE)
    db.execute("CREATE INDEX neuron_name IF NOT EXISTS FOR (n:Neuron) ON (n.name)")
    for n, v in zip(neurons, V):
        vec = "[" + ",".join(f"{x:.6f}" for x in v) + "]"
        db.execute(f"CREATE (:Neuron {{name:{q(n['name'])}, cell_type:{q(n['cell_type'])}, role:{q(n['role'])}, "
                   f"description:{q(n['description'])}, profile:{vec}}})")
    for e in edges:
        rel = "CHEMICAL" if e["kind"] == "chemical" else "GAP"
        db.execute(f"MATCH (a:Neuron {{name:{q(e['pre'])}}}),(b:Neuron {{name:{q(e['post'])}}}) "
                   f"CREATE (a)-[:{rel} {{synapses:{int(e['synapses'])}}}]->(b)")
    db.execute("CREATE (:Provenance {dataset:'Cook et al. 2019, Nature 571:63-71 (hermaphrodite, chemical + gap-junction adjacency matrices, SI 5, corrected July 2020)', "
               "obtained_via:'OpenWorm Connectome Toolbox (cect 0.3.5, MIT)', neurons:302, note:'Structural wiring only. Gap-junction pairs stored in both directions.'})")
    db.execute(f"CREATE VECTOR INDEX neuron_profile IF NOT EXISTS FOR (n:Neuron) ON (n.profile) "
               f"OPTIONS {{indexConfig:{{`vector.dimensions`:{DIMS},`vector.similarity_function`:'cosine'}}}}")
    r = db.execute("MATCH (n:Neuron) RETURN count(n) AS n")
    r2 = db.execute("MATCH ()-[r]->() RETURN count(r) AS e")
    print("store:", STORE, r.data, r2.data, os.path.getsize(STORE), "bytes")

if __name__ == "__main__":
    main()
