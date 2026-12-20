# How many bits describe a fruit fly’s wiring?

**148,512,368 bits** was the shortest of nine tested files for FlyWire FAFB v783. It reconstructs 139,255 root IDs and the exact weights on 15,091,983 directed connections. Those weights sum to 54,492,922 synapses. The winning file uses 7,321,040 rule bits and 141,191,328 residual bits. It saves 32.61% over the uniform baseline. A shorter code could exist.

**Female to male transfer.** The female model reduced prediction loss by **27.28%** against a female uniform baseline and by **5.46%** against the model with types and side. The test covered 20,232,960 connections and all absences across 63 shared brain regions in MaleCNS v1.0. No male connectivity parameters were fitted. The transfer score assumes published cell matches, which draw on wiring evidence.

[Paper (PDF)](output/pdf/flywire.pdf) · [Accessible text and figures](results/paper.md) · [Plain-language summary and résumé bullet](results/summary.md) · [Female results](results/results.csv) · [Transfer by region](results/transfer.csv)

![Stacked bars showing a drop from 220.37 to 148.51 million bits as the encoder adds degrees, cell type, side and region.](results/lengths.png)

## Reproduce

From the repository root on Linux or macOS, run

```bash
bash reproduce.sh
```

The script uses Python 3.11 to 3.13 with pip, a C++17 compiler, Bash, curl and cmp. It installs packages under `work/`, verifies or downloads the pinned files, compiles the C++ programs, runs tests, writes and independently decodes all nine archives, checks every ID and weighted pair, verifies the full regional supplement, scores all five female folds, freezes the female predictors, scores the male holdout and rebuilds the tables, figures, summary and paper. It stops on a hash mismatch, changed schema, invalid count or failed comparison. The first run requires network access. Keep space for the 3.20 GB of input files, a disk sort, temporary TSVs and all nine binary archives.

For **Google Colab**, upload [FlyWire.ipynb](FlyWire.ipynb) and choose **Run all**. It contains readable copies of the sources and runs the same command from a fresh directory. No GitHub token or Drive mount is required. All computation uses the CPU, including on a GPU runtime. DuckDB is limited to two threads and a 3 GB buffer budget. Other allocations can push process memory above that budget. The analysis uses observed pairs, occupied block counts and per-neuron region counts. Only tests on tiny graphs enumerate all pairs. The notebook and shell command were tested locally. Hosted Colab was not tested.

`work/runtime.json` records elapsed analysis time and the largest child process’s resident memory on the current machine. Computation runs in serial stages. These machine-specific values exclude initial package installation. Binary archives and raw data stay local. Rebuild the notebook with `python3 colab.py` after editing the included sources.

## Interpret the results

* [Exact sizes and archive hashes](results/archives.csv) include header, framing, padding, all model inputs required for decoding and the complete ID list. The residual is the cost of partner choices, counts and IDs. The code for counts is held fixed. Only model bits are compared with [UCSC dm6](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/). Most of the genome has nothing to do with wiring.
* [Fold scores](results/heldout.csv) use a smoothed predictor with parameters learned from training pairs. The main predictor reduced aggregate log loss by 35.01% versus uniform. These scores include absent pairs and exclude transmission costs. Regions are recomputed after masking. Public cell labels can contain connectivity evidence. Use the separate transfer test below for evidence across flies.
* The model key is `(level, cutoff)`. Levels 0 through 4 mean uniform, degrees, then cumulative type, side and region refinements. Cutoff 16 groups uncommon or missing primary types by class. Cutoff 1 keeps all named types. Cutoff 0 is a degree and region control that uses no type, class or side labels.
* The [optional supplement](results/supplement.json) adds 74,700,176 bits to restore the original 16,847,997 connection rows with their neuropil, count and predicted transmitter in sorted order. It brings the complete five-column table to 223,212,544 bits. That target differs from the weighted graph. Neither includes synapse coordinates or the original CSV ordering.

![Scores on held-out connections and absences. The best model with pooled type, side and region costs 9.40 bits per observed pair.](results/prediction.png)

## Transfer to the male brain

![Loss on the male brain falls from 296.85 to 215.88 million bits. Every model uses the same distribution for positive synapse counts.](results/transfer.png)

The [analysis plan](transfer-plan.md) defines the primary comparison. The test covers the union of 63 matching brain labels, excluding the ventral nerve cord and regions with different naming or subdivisions. FlyWire assigns regions at the presynaptic site, while the male partner file labels the postsynaptic site. Contacts near borders can change labels. Brain-associated neurons stay eligible even when they have no connections in the panel. The [manifest](results/transfer_data.json) includes the label crosswalk, exclusions, source schemas and hashes.

* The fitter reads the original female degree and membership frames. It estimates regional block counts and weight frequencies on the female alone. It writes `work/frozen.tsv` before reading male outcomes. The scorer has no training step.
* To project these rules, each male neuron uses all female donors of its published FlyWire type and side. The degree row also uses these correspondences. Unmatched pairs receive the female uniform rate. A separate control uses only superclass and side and reduces loss by 11.41%. The [source study](https://doi.org/10.1016/j.cell.2026.08.015) used connectivity to help identify corresponding types. One animal per sex cannot isolate a sex effect.
* [Transfer results](results/transfer.csv) give both populations (`all` and `matched`) for the union, the optic and remaining brain panels and each individual region. Every panel includes absences. Pairs can span regions, so aggregate synaptic contacts before scoring a union. The [full scores](results/transfer_raw.csv) include the rate sums and separate losses for connectivity and positive weights. These are predictive losses in bits. Only the female study measures file sizes.
* The regional model predicted at least 13.8% too few connections. A separate exploratory check compared the female positive-weight distribution with the fixed smoothing distribution. The gain was only 0.52%. The main model comparisons therefore measure partner prediction with the cost of weights held constant.

![The regional model reduced loss across all 63 labels, with gains from 15.49% to 56.68%.](results/regions.png)

## Decode independently

After reproduction, the graph decoder needs only the compiled program and a single archive. To rebuild the original five-column table as well, decompress the supplement first. These commands write headerless tab-separated files.

```bash
work/codec decode work/archives/m4.fly work/root_ids.tsv work/weighted_pairs.tsv
bzip2 -dc work/archives/extra.bin.bz2 > work/regional.bin
work/codec decode work/archives/m4.fly work/root_ids.tsv work/weighted_pairs.tsv work/regional.bin work/connections.tsv
```

Compare their SHA-256 digests with `canonical_sha256` in [the data manifest](results/data.json), in the order `ids`, `pairs`, `original`. The decoder is a research tool for these trusted, hash-checked archives. It does not authenticate arbitrary inputs.

## Data and credit

[FlyWire Consortium and contributors](https://home.flywire.ai/guidelines), adult female brain v783, [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). See [Dorkenwald et al.](https://doi.org/10.1038/s41586-024-07558-y), [Schlegel et al.](https://doi.org/10.1038/s41586-024-07686-5) and the [paper](results/paper.md) for reconstruction, synapse detection, cell typing and transmitter credits. This study aggregates regional rows, groups annotations and losslessly encodes the resulting graph. The original four Codex objects and reference sizes are pinned by generation where available and by SHA-256 in [sources.tsv](sources.tsv). Use the matching originals if a pinned object becomes unavailable. Replacing one with a newer product changes the study.

[MaleCNS v1.0](https://male-cns.janelia.org/download/), FlyEM at HHMI Janelia, University of Cambridge, MRC Laboratory of Molecular Biology and Google Research, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [Berg, Beckett et al.](https://doi.org/10.1016/j.cell.2026.08.015). This analysis filters traced bodies and partners, aligns labels and aggregates synapses by directed pair and region. [Pinned sources](male-sources.tsv) specify the exact minconf 0.5 Feather objects.
