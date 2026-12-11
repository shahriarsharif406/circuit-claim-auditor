# Data notice

`data/edges.csv` and `data/neurons.csv` are a plain-CSV export of the *C. elegans* hermaphrodite connectome:

- **Source publication:** Cook SJ, et al. "Whole-animal connectomes of both *Caenorhabditis elegans* sexes." *Nature* 571, 63-71 (2019). Supplementary Information 5, adjacency matrices (corrected July 2020).
- **Obtained through:** the OpenWorm Connectome Toolbox (`cect` 0.3.5 on PyPI, MIT-licensed code, https://github.com/openworm/ConnectomeToolbox), which redistributes the supplementary tables. Neuron cell-type labels come from the same toolbox.
- Only the facts of connectivity (who connects to whom, synapse counts) and neuron names/labels are used. The original publication terms apply to the source tables; please cite Cook et al. 2019 and the OpenWorm Connectome Toolbox when reusing the data. The repository's MIT licence covers the code, not the underlying published dataset.
- One reconstruction only. Datasets are never mixed.
