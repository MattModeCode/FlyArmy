# How many bits does it take to describe a fruit fly’s wiring?

The shortest file I found took **{file_mbits:.2f} million bits** ({file_mb:.2f} MB). It restored all {nodes:,} neuron IDs, every one of the {pairs:,} directed connections and the exact counts of {synapses:,} synapses in the [FlyWire adult female brain](https://doi.org/10.1038/s41586-024-07558-y). This is the best of {models} tested descriptions. A better one could exist.

Imagine explaining the map by giving each neuron a number of incoming and outgoing connections, then describing how often different groups connect. Grouping by common cell type, side and the main brain region where each neuron sends or receives signals saved **{saved_pct:.2f}%** compared with treating every pair as equally likely. I kept even the connections with just one synapse.

The instructions cost **{rule_mbits:.2f} million bits**. The remaining **{residual_mbits:.2f} million bits** identify the neurons, specify exactly which partners they connect to and give the synapse counts. That detail may include patterns the models missed and errors in the reconstruction. The percentage saved measures predictability under these models. It cannot tell us what fraction of wiring is inherited or random.

When I hid connections and scored both present and absent pairs, the same grouping reduced prediction loss by **{cv_improvement:.2f}%** relative to a uniform predictor. I used known cell labels, some of which researchers assigned with help from connectivity. The test covers hidden parts of the same brain. It leaves open whether these rules work in another fly.

Only the rules were compared with DNA. They are **{rules_pct_dm6:.2f}%** of a generous ceiling based on two bits per base of the [UCSC release 6 reference](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/). Most of the genome has nothing to do with wiring. The file contains statistical summaries of one fly, so its size cannot tell us how much DNA builds a brain.

## Résumé bullet

- Built and verified a lossless codec for {pairs:,} FlyWire connections covering {synapses:,} synapses, preserving every pair count while cutting file size by {saved_pct:.2f}% and five-fold prediction loss by {cv_improvement:.2f}% versus uniform baselines.
