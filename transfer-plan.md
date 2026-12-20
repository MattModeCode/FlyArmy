# Female to male transfer protocol

## Locked choices

The primary score is total negative log probability in bits over all eligible, non-self male dyads in the union of the listed brain neuropils. Contrast the female regional model against a female uniform baseline. Report the increment over the side model even if it is negative. Report the optic and other brain unions, each individual neuropil, and pairs between matched neurons as secondary analyses. No selection of rows or models by male performance. No correction of male density, strengths, degree distribution, side, ROI preference or subtype frequencies from the male edge list.

Use the original female rules from the v783 archives. For each region or union, count distinct directed female pairs within each block and fit the original smoothed weight histogram to their regional weights. Preserve full-brain female degrees, block memberships, degree smoothing and mixture. Each regional count amounts to multiplying the original block intensity by the fraction of that block's pairs present in the region. A pair in two regions contributes once with its summed weight to their union. An individual region is a separate binary prediction task with a positive count mark. Never add the regional losses to obtain the union.

Match only identical primary brain labels after changing side punctuation. Combine the bilateral accessory medulla, lamina, medulla, lobula and lobula plate as the optic panel. The other panel contains all remaining exact matches. Omit unmatched or differently subdivided areas, the ventral nerve cord, nerves and unspecified locations. Names can agree even when spatial boundaries differ. Use the annotation-only list of traced brain-associated superclasses, including ascending and descending neurons. The test includes neurons with no observed connections in the scored regions. Restrict male synapses by the postsynaptic region and both endpoints. Use the released FlyWire neuropil assignments, which follow the presynaptic location [as described in Methods](https://doi.org/10.1038/s41586-024-07558-y). Boundary assignments can therefore differ. Exclude autapses. Keep all positive counts.

## Projection and baselines

A male cell's donors are all female neurons with its exact, single published FlyWire type and side (soma, then root side for afferents). No match means the uniform prediction for dyads involving that neuron. Average female intensities independently over the two donor sets, with replacement, then turn the result into a presence probability. Do not copy a single best match or inspect the male's wiring. As a separate control, fit only coarse superclass and side, without using type matches. Coarse predictions with unavailable coarse labels fall back to uniform. Score the same test dyads at every level. The primary baseline uses the female uniform density.

No claim of blind cross-animal inference from anatomy alone. The released type correspondence was constructed partly with connectivity. No hypothesis test treats pairs as independent sampled flies.

## Additional diagnostic after scoring

For positive synapse counts alone, compare the frozen female histogram with the fixed smoothing distribution 1/[w(w+1)]. This exploratory comparison was added after the primary scoring run and changes none of the predictions or model comparisons.
