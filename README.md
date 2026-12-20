# How many bits describe a fruit fly’s wiring?

**148,512,368 bits** was the shortest of nine tested files for FlyWire FAFB v783. It reconstructs 139,255 root IDs and the exact weights on 15,091,983 directed connections. Those weights sum to 54,492,922 synapses. The winning file uses 7,321,040 rule bits and 141,191,328 residual bits. It saves 32.61% over the uniform baseline. A shorter code could exist.

[Paper (PDF)](output/pdf/flywire.pdf) · [Accessible text and figures](results/paper.md) · [Plain-language summary and résumé bullet](results/summary.md) · [Results CSV](results/results.csv)

![Stacked bars showing a drop from 220.37 to 148.51 million bits as the encoder adds degrees, cell type, side and region.](results/lengths.png)

## Reproduce

From the repository root on Linux or macOS, run

```bash
bash reproduce.sh
```

The script uses Python 3.11 to 3.13 with pip, a C++17 compiler, Bash, curl and cmp. It installs packages under `work/`, verifies or downloads the pinned files, compiles the two programs, runs tests, writes and independently decodes all nine archives, checks every ID and weighted pair, verifies the full regional supplement, scores all five folds and rebuilds the table, figures, summary and paper. It stops on a hash mismatch, changed schema, invalid count or failed comparison. The first run requires network access. Keep space for the input files, a disk sort, temporary TSVs and all nine binary archives.

For **Google Colab**, upload [FlyWire.ipynb](FlyWire.ipynb) and choose **Run all**. It contains readable copies of the sources and runs the same command from a fresh directory. No GitHub token or Drive mount is required. All computation uses the CPU, including on a GPU runtime. DuckDB is limited to two threads and a 3 GB buffer budget. Other allocations can push process memory above that budget. The analysis uses observed pairs, occupied block counts and per-neuron region counts. Only tests on tiny graphs enumerate all pairs. The notebook and shell command were tested locally. Hosted Colab was not tested.

`work/runtime.json` records elapsed analysis time and the largest child process’s resident memory on the current machine. Computation runs in serial stages. These machine-specific values exclude initial package installation. Binary archives and raw data stay local. Rebuild the notebook with `python3 colab.py` after editing the included sources.

## Interpret the results

* [Exact sizes and archive hashes](results/archives.csv) include header, framing, padding, all model inputs required for decoding and the complete ID list. The residual is the cost of partner choices, counts and IDs. The code for counts is held fixed. Only model bits are compared with [UCSC dm6](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/). Most of the genome has nothing to do with wiring.
* [Fold scores](results/heldout.csv) use a smoothed predictor with parameters learned from training pairs. The main predictor reduced aggregate log loss by 35.01% versus uniform. These scores include absent pairs and exclude transmission costs. Regions are recomputed after masking. Public cell labels can contain connectivity evidence. The test concerns missing pairs in this brain and cannot establish transfer across flies.
* The model key is `(level, cutoff)`. Levels 0 through 4 mean uniform, degrees, then cumulative type, side and region refinements. Cutoff 16 groups uncommon or missing primary types by class. Cutoff 1 keeps all named types. Cutoff 0 is a degree and region control that uses no type, class or side labels.
* The [optional supplement](results/supplement.json) adds 74,700,176 bits to restore the original 16,847,997 connection rows with their neuropil, count and predicted transmitter in sorted order. It brings the complete five-column table to 223,212,544 bits. That target differs from the weighted graph. Neither includes synapse coordinates or the original CSV ordering.

![Scores on held-out connections and absences. The best model with pooled type, side and region costs 9.40 bits per observed pair.](results/prediction.png)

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
