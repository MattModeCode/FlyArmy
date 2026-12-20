# How many bits does it take to describe a fruit fly’s wiring?

The shortest file I found took **148.51 million bits** (18.56 MB). It restored all 139,255 neuron IDs, every one of the 15,091,983 directed connections and the exact counts of 54,492,922 synapses in the [FlyWire adult female brain](https://doi.org/10.1038/s41586-024-07558-y). This is the best of 9 tested descriptions. A better one could exist.

Imagine explaining the map by giving each neuron a number of incoming and outgoing connections, then describing how often different groups connect. Grouping by common cell type, side and the main brain region where each neuron sends or receives signals saved **32.61%** compared with treating every pair as equally likely. I kept even the connections with just one synapse.

The instructions cost **7.32 million bits**. The remaining **141.19 million bits** identify the neurons, specify exactly which partners they connect to and give the synapse counts. That detail may include patterns the models missed and errors in the reconstruction. The percentage saved measures predictability under these models. It cannot tell us what fraction of wiring is inherited or random.

When I hid connections and scored both present and absent pairs, the same grouping reduced prediction loss by **35.01%** relative to a uniform predictor. I used known cell labels, some of which researchers assigned with help from connectivity. The test covers hidden parts of the same brain. It leaves open whether these rules work in another fly.

Only the rules were compared with DNA. They are **2.55%** of a generous ceiling based on two bits per base of the [UCSC release 6 reference](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/). Most of the genome has nothing to do with wiring. The file contains statistical summaries of one fly, so its size cannot tell us how much DNA builds a brain.

## Résumé bullet

- Built and verified a lossless codec for 15,091,983 FlyWire connections covering 54,492,922 synapses, preserving every pair count while cutting file size by 32.61% and five-fold prediction loss by 35.01% versus uniform baselines.
