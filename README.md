# 🧪 Circuit Claim Auditor

**Test a claim about the *C. elegans* wiring diagram — with an embedded Relate graph store and a Cypher query behind every number.**

Built for the Relate by Neo4j Hackathon (started Dec 11 2026, inside the contest window).

> Question it answers: *"Is this neuron really a structural bottleneck between a sensory neuron and a motor neuron?"*
> You pick a pair, see the fewest-hop structural routes, remove the suspected neuron on a throw-away copy of the graph, and read a before/after report. The Cypher for each step is one click away.

**This is a structural analysis, not a simulation.** A path in a connectome does not prove that a signal travels along it, and removing a node is not a lesion experiment. The UI says so wherever it matters.

## Run it (3 commands, no API keys)

```bash
python -m venv .venv && source .venv/bin/activate      # Python 3.9+
pip install -r requirements.txt                       # pins relate-db==1.6.0
streamlit run app.py                                  # or: python demo.py   (headless)
```

Check it yourself: `python tests/verify.py` recomputes 159 path/knockout cases with an independent breadth-first search over `data/edges.csv` and compares them with Relate's answers (expected: `mismatches: 0`).

## Storage mode (and why)

| | |
|---|---|
| **Mode** | **Single-file persistent store**, `store/worm.rl`, opened embedded in the Python process |
| **Why** | The store is committed to the repo so judges can open it with any Relate client (`relate` CLI, Python, MCP) without running my code. ~1.2 MB, whole graph in RAM, one process, no server. |
| **Working copies** | Relate allows one writer per store and connections are thread-affine, so every query runs on its own throw-away copy of the committed file (≈10 ms). This also makes knockouts safe: `DETACH DELETE` happens on the copy; `store/worm.rl` stays byte-identical. |
| **Not used** | `:memory:` (nothing to inspect) and browser WASM (a single `.rl` file cannot be opened there; judged path is native Python). |

Open the store directly:

```bash
python -c "import relate; db=relate.Database('store/worm.rl'); print(db.execute('MATCH (n:Neuron) RETURN count(n) AS neurons').data)"
```
(Work on a copy if you want to write to it.)

## Graph model

```
(:Neuron {name, cell_type, role, description, profile})   302 nodes
(:Neuron)-[:CHEMICAL {synapses}]->(:Neuron)               3,709 directed edges
(:Neuron)-[:GAP {synapses}]->(:Neuron)                    2,196 edges (gap junctions, stored in both directions)
(:Provenance {dataset, obtained_via, note})               1 node
VECTOR INDEX neuron_profile ON :Neuron(profile)           16-dim, cosine
```
Chemical and gap-junction synapses are separate relationship types, so they are never silently merged. `profile` is the neuron's connectivity row (who it receives from / sends to, per synapse type, log-scaled) reduced to 16 dimensions with SVD (`build_store.py`).

## Relate capabilities used

| Capability | Where |
|---|---|
| Embedded Cypher on a persistent single-file store | everywhere; `store/worm.rl` |
| Variable-length traversal and `allShortestPaths` | ① Investigate |
| Path functions + list comprehension + `reduce` | synapse counts shown per hop and in total |
| Aggregation over paths (`UNWIND nodes(p)[1..-1]` + `count`) | most-shared middle neuron |
| `DETACH DELETE` on a working copy | ② Challenge a neuron |
| **Vector index + graph expansion in one statement** | ③ Similar profiles: `db.index.vector.queryNodes` then `OPTIONAL MATCH` shared partners |
| Property indexes / provenance node | data traceability |

The one-statement vector + graph query (tab ③):

```cypher
MATCH (m:Neuron {name:'AIBL'})
CALL db.index.vector.queryNodes('neuron_profile', 30, m.profile) YIELD node, score
WHERE node.name <> m.name AND node.role = 'inter'
OPTIONAL MATCH (m)-[:CHEMICAL|GAP]-(x:Neuron)-[:CHEMICAL|GAP]-(node)
RETURN node.name AS neuron, round(score*1000)/1000 AS profile_similarity, count(DISTINCT x) AS shared_partners
ORDER BY profile_similarity DESC LIMIT 8
```

## Honest design decisions

- **Hops, not weights.** `allShortestPaths` minimises the number of hops. Synapse counts are displayed (and used only to sort rows for reading); the app never claims a weighted shortest path. A route that exists as both a chemical synapse and a gap junction counts as two paths.
- **Structural language.** "Structural path exists", "high-connectivity", "similar connectivity profile" — never "signal travels", "control centre" or "similar function".
- **One reconstruction.** Cook et al. 2019 hermaphrodite only (302 neurons). Datasets are not mixed. See `DATA_NOTICE.md`.
- **`role` is coarse.** sensory / inter / motor / other is derived from the published cell-type label (e.g. "Ventral cord motor neuron"); some neurons are labelled differently in other papers.
- **Prior art.** Hubs, shortest paths, node removal and motifs on this connectome have been studied before (e.g. Towlson et al. 2013, rich club). The point here is a reproducible, inspectable, query-transparent workflow on an embedded graph store, not a new neuroscience result.

## Files

```
app.py            Streamlit UI (4 tabs)
auditor.py        query layer: every method returns (results, cypher)
build_store.py    builds store/worm.rl from data/*.csv (deterministic, ~3 s)
demo.py           headless run of three ready-made investigations
tests/verify.py   independent BFS cross-check
data/             edges.csv, neurons.csv (+ DATA_NOTICE.md)
store/worm.rl     the committed Relate store
tools_export_data.py  maintainer-only export from the OpenWorm Connectome Toolbox
```

## Third-party tools and AI disclosure

- **Relate** (relate-db 1.6.0, Apache-2.0) — the only database. **Streamlit**, **Plotly**, **NumPy** (SVD for profile vectors).
- **Data:** Cook et al. 2019 via the OpenWorm Connectome Toolbox (`cect` 0.3.5, used once to export the CSVs).
- **AI tools used:** Claude (Anthropic) wrote most of the code and this README with the author directing and reviewing; ChatGPT and Gemini were used to critique the project idea before building. No LLM is called at runtime and no API keys are needed.
- No sensitive or personal data. MIT licence for code; see `DATA_NOTICE.md` for the data.
