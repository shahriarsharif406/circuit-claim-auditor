"""One-off export (maintainer only): dump Cook et al. 2019 hermaphrodite connectome from the
OpenWorm Connectome Toolbox (pip install cect, MIT code) into plain CSVs under data/.
Judges do NOT need to run this: data/*.csv are committed."""
import csv, sys
from cect.readers.Cook2019DataReader import Cook2019DataReader, HERMAPHRODITE
import cect, os
cells, conns = Cook2019DataReader(HERMAPHRODITE).read_data()
info = {r[0]: r for r in csv.reader(open(os.path.join(os.path.dirname(cect.__file__), 'data', 'all_cell_info.csv')))}
def role(t):
    tl = t.lower()
    if 'motor' in tl: return 'motor'
    if 'interneuron' in tl: return 'inter'
    if tl in ('linker to pharynx', 'canal neuron'): return 'other'
    return 'sensory'
with open('data/neurons.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['name', 'cell_type', 'role', 'description'])
    for c in sorted(cells):
        r = info[c]; w.writerow([c, r[1], role(r[1]), r[2]])
with open('data/edges.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['pre', 'post', 'synapses', 'kind'])
    for c in conns:
        w.writerow([c.pre_cell, c.post_cell, int(c.number), 'chemical' if c.syntype == 'Chemical' else 'gap'])
print(len(cells), len(conns))
