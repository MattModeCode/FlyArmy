# How many bits does it take to describe a fruit fly’s wiring?

The shortest file I found took **{file_mbits:.2f} million bits** ({file_mb:.2f} MB). It restored all {nodes:,} neuron IDs, every one of the {pairs:,} directed connections and the exact counts of {synapses:,} synapses in the [FlyWire adult female brain](https://doi.org/10.1038/s41586-024-07558-y). This is the best of {models} tested descriptions. A better one could exist.

Imagine explaining the map by giving each neuron a number of incoming and outgoing connections, then describing how often different groups connect. Grouping by common cell type, side and the main brain region where each neuron sends or receives signals saved **{saved_pct:.2f}%** compared with treating every pair as equally likely. I kept even the connections with just one synapse.

The instructions cost **{rule_mbits:.2f} million bits**. The remaining **{residual_mbits:.2f} million bits** identify the neurons, specify exactly which partners they connect to and give the synapse counts. That detail may include patterns the models missed and errors in the reconstruction. The percentage saved measures predictability under these models. It cannot tell us what fraction of wiring is inherited or random.

When I hid connections and scored both present and absent pairs, the same grouping reduced prediction loss by **{cv_improvement:.2f}%** relative to a uniform predictor. I used known cell labels, some of which researchers assigned with help from connectivity. This first test covers hidden parts of the same brain.

**I also tested a second fly.** I kept the female rules fixed and tested them on {male_pairs:,} connections and all the missing pairs in {n_roi} matching brain regions of a [male fly](https://doi.org/10.1016/j.cell.2026.08.015). I left out the nerve cord. Using the published cell matches, prediction loss was **{transfer_change}** than with all pairs treated alike. The rules predicted too few connections. For pairs that did connect, the cost of predicting synapse counts was only {weight_change} than with a simple fixed reference distribution.

The researchers who matched cell types across flies used wiring as one clue. With just broad cell groups and side, prediction loss was **{broad_change}** than with all pairs treated alike. These are prediction scores. I measured actual compressed file sizes only for the female. Two flies cannot tell us which differences are due to sex.

Only the rules were compared with DNA. They are **{rules_pct_dm6:.2f}%** of a generous ceiling based on two bits per base of the [UCSC release 6 reference](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/). Most of the genome has nothing to do with wiring. The file contains statistical summaries of one fly, so its size cannot tell us how much DNA builds a brain.

## Résumé bullet

- Built and verified a lossless codec for {pairs:,} FlyWire connections covering {synapses:,} synapses, cutting file size by {saved_pct:.2f}% versus uniform. Transferred the model without refitting to {n_roi} shared male brain regions using published cell matches, with {transfer_change} prediction loss than uniform.
