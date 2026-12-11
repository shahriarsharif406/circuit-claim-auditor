"""Headless demo: runs the three ready-made investigations against the committed Relate store
and prints each result with the Cypher that produced it.   python demo.py"""
from auditor import Auditor

A = Auditor()
n, rel = A.counts()
print(f"Store: store/worm.rl | {n} neurons | {rel}\nDataset: {A.provenance['dataset']}\n")
for src, dst, rm in [("ASEL", "RMDDL", ["RIAR"]), ("PLML", "VA6", ["AVAL"]), ("ASHL", "DA3", ["AVAL", "AVAR"])]:
    res, cy = A.paths(src, dst, limit=3)
    out, cy_del, _ = A.audit(src, dst, rm)
    b, a = out["before"], out["after"]
    print(f"== {src} -> {dst}: {res['n_paths']} shortest paths, {res['hop_count']} hops")
    for p in res["paths"]:
        print("   ", " -> ".join(p["neurons"]), "|", ", ".join(p["hops"]))
    print(f"   remove {rm}: paths {b['n_paths']} -> {a['n_paths']}, fewest hops {b['hop_count']} -> {a['hop_count']}")
    print("   knockout cypher:", cy_del)
print("\nSimilar to AIBL (vector + graph, one statement):")
rows, cy = A.similar("AIBL", role="inter", top=3)
for r in rows: print("   ", r)
print(cy)
