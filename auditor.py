"""Circuit Claim Auditor - query layer. Every public method returns (results, cypher) so the UI can
show the exact statement that produced each number. Pure Relate (embedded, Cypher).

Relate connections are thread-affine and a store file has one writer, so every call works on its own
throw-away copy of the committed store (about 10 ms). The committed store/worm.rl is never modified."""
import contextlib, os, shutil, tempfile
import relate

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(HERE, "store", "worm.rl")
REL = "[:CHEMICAL|GAP*]"   # directed traversal; gap junctions are stored in both directions


class Auditor:
    def __init__(self, store=STORE):
        self._store = store
        self._tmp = tempfile.mkdtemp(prefix="worm_")
        self._k = 0
        with self._session() as db:
            rows = db.execute("MATCH (n:Neuron) RETURN n.name AS name, n.role AS role, n.cell_type AS cell_type, "
                              "n.description AS description ORDER BY name").data
            self.provenance = db.execute("MATCH (p:Provenance) RETURN p.dataset AS dataset, p.obtained_via AS via, "
                                         "p.note AS note").data[0]
        self.neurons = {r["name"]: r for r in rows}

    @contextlib.contextmanager
    def _session(self, removed=()):
        """Open a private copy of the store; optionally delete neurons from the copy first."""
        self._k += 1
        path = os.path.join(self._tmp, f"s{self._k}_{os.getpid()}.rl")
        shutil.copy(self._store, path)
        db = relate.Database(path)
        try:
            if removed:
                db.execute(self.delete_cypher(removed))
            yield db
        finally:
            try: db.close()
            finally:
                try: os.remove(path)
                except OSError: pass

    @staticmethod
    def delete_cypher(removed):
        names = "[" + ",".join(f"'{r}'" for r in removed) + "]"
        return f"MATCH (n:Neuron) WHERE n.name IN {names} DETACH DELETE n"

    def _check(self, *names):
        for n in names:
            if n not in self.neurons:
                raise ValueError(f"unknown neuron {n!r}")

    def counts(self):
        with self._session() as db:
            n = db.execute("MATCH (n:Neuron) RETURN count(n) AS c").data[0]["c"]
            e = db.execute("MATCH ()-[r]->() RETURN type(r) AS t, count(r) AS c ORDER BY t").data
        return n, {r["t"]: r["c"] for r in e}

    # -- 1. structural paths (fewest hops); synapse counts shown per edge, never used as shortest-path weight
    def paths(self, src, dst, limit=25, removed=()):
        self._check(src, dst, *removed)
        base = f"MATCH p = allShortestPaths((a:Neuron {{name:'{src}'}})-{REL}->(b:Neuron {{name:'{dst}'}}))"
        cy_list = (base + " RETURN [n IN nodes(p) | n.name] AS neurons, "
                   "[r IN relationships(p) | type(r) + ' x' + toString(r.synapses)] AS hops, "
                   "length(p) AS hop_count, reduce(s = 0, r IN relationships(p) | s + r.synapses) AS total_synapses "
                   f"ORDER BY total_synapses DESC LIMIT {int(limit)}")
        cy_count = base + " RETURN count(p) AS n_paths, min(length(p)) AS hop_count"
        with self._session(removed) as db:
            c = db.execute(cy_count).data[0]
            rows = db.execute(cy_list).data if c["n_paths"] else []
        return {"n_paths": c["n_paths"], "hop_count": c["hop_count"], "paths": rows}, cy_list + "\n\n// total count:\n" + cy_count

    # -- 2. which intermediate neurons sit on the largest share of the shortest paths
    def bottlenecks(self, src, dst, top=10):
        self._check(src, dst)
        cy = (f"MATCH p = allShortestPaths((a:Neuron {{name:'{src}'}})-{REL}->(b:Neuron {{name:'{dst}'}}))\n"
              "UNWIND nodes(p)[1..-1] AS n\n"
              f"RETURN n.name AS neuron, n.role AS role, count(*) AS paths_through ORDER BY paths_through DESC, neuron LIMIT {int(top)}")
        with self._session() as db:
            return db.execute(cy).data, cy

    # -- 3. knockout: delete neurons on a throw-away copy, then rerun the same path query on that copy
    def audit(self, src, dst, removed):
        before, _ = self.paths(src, dst, limit=1)
        after, cy_paths = self.paths(src, dst, limit=25, removed=removed)
        with self._session() as db:
            n_edges = db.execute("MATCH (n:Neuron)-[x]-() WHERE n.name IN [" + ",".join(f"'{r}'" for r in removed)
                                 + "] RETURN count(DISTINCT x) AS c").data[0]["c"]
        return {"before": before, "after": after, "removed": list(removed), "edges_removed": n_edges}, self.delete_cypher(removed), cy_paths

    # -- 4. vector search + graph expansion in ONE statement
    def similar(self, name, k=30, role=None, top=8):
        self._check(name)
        rf = f" AND node.role = '{role}'" if role else ""
        cy = (f"MATCH (m:Neuron {{name:'{name}'}})\n"
              f"CALL db.index.vector.queryNodes('neuron_profile', {int(k)}, m.profile) YIELD node, score\n"
              f"WHERE node.name <> m.name{rf}\n"
              "OPTIONAL MATCH (m)-[:CHEMICAL|GAP]-(x:Neuron)-[:CHEMICAL|GAP]-(node)\n"
              "RETURN node.name AS neuron, node.role AS role, round(score * 1000) / 1000 AS profile_similarity, "
              f"count(DISTINCT x) AS shared_partners ORDER BY profile_similarity DESC LIMIT {int(top)}")
        with self._session() as db:
            return db.execute(cy).data, cy
