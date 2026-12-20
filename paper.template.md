# How many bits describe a fruit fly’s wiring?

**Abstract.** The shortest of {models} lossless descriptions of the FlyWire adult female brain took **{total_bits:,} bits** ({bits_per_pair:.2f} bits per directed connection). It used {rule_bits:,} bits for fitted rules and {residual_bits:,} for the remaining detail. The file was {saved_pct:.2f}% smaller than a uniform model. Relative to uniform, predictive loss was {cv_improvement:.2f}% lower on hidden female pairs and **{transfer_change}** on a male brain across {n_roi} matching regions. Transfer used connectivity-informed cell matches [11] and no male refitting. The file sets an achievable size for the female graph. A shorter code could exist.

## What has to survive compression?

The target is a sorted list of {nodes:,} FlyWire root IDs and a directed graph with {pairs:,} distinct pairs. Each pair carries a positive integer count, totalling {synapses:,} chemical synapses. The decoder must reconstruct all IDs, including those with no partners, and every pair and count. No neuron table, ordering key or atlas is supplied to the decoder.

![File size falls at every step as the model gains information.](lengths.png)

**Figure 1.** Each row adds information to the row above. Orange shows the cost of the model. Green includes partner choices, weights and root IDs. Numbers at right include both parts. The small uniform-model header and weight histogram fall below the display resolution.

## What did the rules buy?

The richer model saved {direct_gain:,} residual bits at a cost of {new_rules:,} extra rule bits. That leaves a net saving of **{reduction:,} bits**. Even after paying for degrees, adding types, side and region cut file size by another {degree_saving:.2f}% relative to the degree model. Most of the winning file ({residual_pct:.2f}%) still records details the model must specify.

<!-- page -->

# The price of a more detailed rule

**Table 1.** All columns use millions of bits. File is the measured sum of rules and residual before rounding. Test is the aggregate predictive log loss on held-out pairs and absences. Smaller is better within each column. The first five rows form the main sequence.

{table}

## Pooling rare types matters

Of {types:,} named primary types, {retained_types:,} had at least 16 neurons, covering {retained_neurons:,} cells. The main series gives each such type its own group and pools other neurons by class, including {missing_type:,} without a primary type. Type and fallback groups use separate identifiers. This yields {main_classes:,} groups before side and region. Missing side ({missing_side:,} cells) and missing class have explicit categories.

The “All types” rows add every named type to degrees, with class fallback for missing names. Keeping the finer types with side and region saved {fine_gain:,} residual bits but cost {rule_increase:,} extra model bits, making the file **{fine_cost:,} bits larger**. Before adding side or region, fine types did beat pooled types. Pooling became valuable as the partitions grew more specific.

## What is in the winning file?

**Rules.** Degrees cost {degree_bits:,} bits, memberships {label_bits:,} and the sparse mixing table {block_bits:,}. The weight histogram cost {histogram_bits:,}, plus {header_bits:,} for the header and frame lengths. The table has {source_groups:,} source groups, {target_groups:,} target groups and {occupied_blocks:,} occupied cells.

**Residual.** Partners cost {topology_bits:,} bits, counts {weight_bits:,} and exact IDs {id_bits:,}. Every model uses the same global count histogram, so all gains here come from predicting partners. A separate {bits:,}-bit supplement preserves region-level counts and transmitter tags.

<!-- page -->

# Do the patterns predict hidden pairs?

**Yes, within this brain.** Test loss fell at every step of the main series in {wins} of 5 folds. Total test loss fell from {cv_null:.2f} to {cv_main:.2f} million bits. Region alone, added to degrees, cut loss from {cv_deg:.2f} to {cv_control:.2f} million without any curated type, class or side labels. With all types unpooled, adding region made predictions worse.

![Held-out scores per observed pair for the main models, finer types and regional control.](prediction.png)

**Figure 2.** The numerator covers every possible directed pair, including zeros. Division by the number of observed connections gives a common scale. Lower scores mean better predictions. All predictors share {cv_weight:.3f} million bits of held-out weight loss.

## Mask before fitting

Each root ID seeds one SplitMix64 output, reduced modulo 5. The sum of endpoint colours modulo 5 assigns a pair to a fold. Both directions, all regional rows and the full weight stay together. Across folds every one of the {dyads:,} possible pairs, including self-pairs, is scored once. Held-out cells are masked, never treated as training observations of absence.

Degrees, region preferences, block counts and weight frequencies are refitted on the training graph. The exact fixed-margin code has no room for unseen blocks, so prediction uses a smoothed alternative with the same features. Test loss excludes model transmission. The two metrics answer different questions.

**Scope.** Published types can incorporate connectivity evidence [2]. This test conditions on those annotations. The region control avoids them. The folds share neurons and overlapping training sets. Agreement across folds cannot establish transfer to another animal.

<!-- page -->

# Do the rules transfer to a male brain?

**Given published cell labels, male prediction loss was {transfer_change} than for the female uniform baseline.** The frozen regional model cost {transfer_mbit:.2f} million bits compared with {transfer_null:.2f} million for uniform. Its loss was {side_change} than for the model with type and side. These scores measure prediction. No male graph file or model transmission cost is included.

The test covered {male_dyads:,} possible directed pairs of distinct neurons in the shared brain territory. There were {male_pairs:,} observed connections carrying {male_synapses:,} synapses. Including the costs of absences, loss per observed connection was {transfer_null_bpp:.2f} bits for uniform and {transfer_bpp:.2f} for the regional model.

![Male prediction loss for the uniform and coarse controls and each projected female model.](transfer.png)

**Figure 3.** Lower is better. Below the dotted line, each step refines the female model while keeping the same correspondence between animals. The separate coarse control uses superclass and side alone. Every row uses the same female distribution for positive counts.

## Which partners and how many contacts?

Only the cost of predicting which pairs connect varies across models. The sum of regional-model rates was {male_rate:.2f} million. Since 1 − exp(−rate) cannot exceed the rate, {calibration}. I made no adjustment for male density.

**Synapse counts.** In an exploratory check, I compared the shared female count distribution with the fixed distribution 1/[w(w+1)] for positive integer counts w. Loss with the female histogram was {weight_change} ({transfer_weight:.3f} versus {prior_weight:.3f} million bits). The female distribution helped in {better_weight} of {n_roi} individual regions. The models make no pair-specific predictions about the strength of a connection once it exists.

<!-- page -->

# Where did the rules transfer?

**Table 2.** Male prediction loss in millions of bits for the uniform and regional models. The first row is the primary test. The last restricts it to pairs with female matches at both ends. Each row is scored separately, including its own absent pairs.

{transfer_table}

The {n_optic} optic regions cover the accessory medulla, lamina, medulla, lobula and lobula plate on both sides. The other panel combines the remaining {n_other} shared brain labels. A pair can cross both panels. The union counts it once and sums its synapses, so neither pair counts nor prediction losses add across rows.

![Reduction in male prediction loss for each shared region, with the two sides shown separately.](regions.png)

**Figure 4.** Each point scores one named region across the same male neurons. Gains over uniform range from {weak_gain:.2f}% ({weakest}) to {strong_gain:.2f}% ({strongest}). Lines join left and right labels. Region names follow the FlyWire release. These tests share cells, so they give no independent replication across animals.

The regional model beat uniform in {better_uniform} of {n_roi} regions and beat the type-and-side model in {better_side}. With just superclass and side, pooled loss was {broad_change} than uniform. This simpler control beat the regional model in {coarse_wins}.

<!-- page -->

# How the transfer test was kept separate

## Define the common territory

I used the [MaleCNS v1.0 download](https://male-cns.janelia.org/download/) [11], specifically the minconf 0.5 body annotations and traced-only synaptic partners. I matched {n_roi} of {female_regions} FlyWire neuropil labels to primary_post, changing only side punctuation. I excluded the ventral nerve cord, nerves, unspecified areas and structures with differing names or subdivisions, including the mushroom body. FlyWire assigns regions by presynaptic location [1]. MaleCNS supplies the postsynaptic label. Matching names approximate the same territory, but contacts near a border can switch labels. Detection and tracing also differ.

I retained {male_nodes:,} traced male neurons in brain-associated superclasses, including ascending and descending neurons, whether or not they had a connection in the panel. For each region or union R, I summed contacts for each ordered pair with both endpoints eligible, excluding self-connections. The male source had {male_raw_contacts:,} contacts, of which {male_self_contacts:,} were self-contacts within the selected panel and population. The female union had {train_pairs:,} pairs and {train_synapses:,} synapses. The manifest results/transfer_data.json records the exact crosswalk, exclusions, schemas and hashes.

## Freeze on the female

The fitter reads full-brain degrees and memberships from the female archives. For each R, it counts distinct female pairs mR, the pairs eR(a,b) in each block, and a histogram of positive weights in R. Dominant regions stay fixed at their full-brain values. No male counts, degrees, preferred regions or outcomes enter the fit. The frozen file is hashed before the male data are read and checked again after preparation.

For female donor neurons i,j, let x = out-degree(i)+1, y = in-degree(j)+1, and A, B be their respective group sums of these adjusted degrees. Use the full female graph size m and neuron count n. The uniform rate is mR/n². The degree rate is D = mR xy/(m+n)². The grouped rate is **0.05 D + 0.95 eR(a,b) xy/(AB)**. The coarse control uses 5% uniform plus 95% of the female superclass-by-side block count divided by the product of its group sizes.

## Project without refitting

I matched each single male flywireType to all female neurons with the same primary_type and side (somaSide, then rootSide). This covered {male_fine:,} neurons ({matched_pct:.2f}%) in {donor_sets:,} sets. Even projected degrees use these matches. Rare types retain their pooled female model assignments. The coarse control uses superclass and side alone, covering {male_coarse:,} neurons. Missing matches at either end give the uniform rate.

I averaged rates over independent donor draws with replacement, then applied 1 − exp(−rate). Sparse block sums over donor frequencies, less the male diagonal, give the cost of all absences before correcting observed pairs. Weight smoothing uses the same formula as in the female folds, with mR training pairs. The full female fit needs no fold correction. An exhaustive small example checks the scores and a change to the male edges leaves the summed rates unchanged.

<!-- page -->

# How the files were encoded

## Data and target

I used the [FlyWire Codex](https://codex.flywire.ai/faq) FAFB v783 release, specifically connections_no_threshold.csv.gz, the pre-July 2025 connection product, plus neurons, classification and consolidated_cell_types. The release and annotation vintages differ. Object generations, URLs, schemas and SHA-256 digests appear in results/data.json. The [mirror dictionary](https://api.braincircuits.io/data/fruitfly_fafb_flywire_public/README.txt) describes segment-level detections beyond the proofread neuron set. The Codex table provides the required neuropil counts directly [1, 2, 7-10].

I summed syn_count over neuropils for each ordered pair of pre_root_id and post_root_id. Of {regional_rows:,} source rows, the aggregation produced {multiregion:,} multi-region pairs. No threshold was imposed. The {singles:,} one-synapse pairs account for {singles_pct:.2f}% of connections. The release contains {loops:,} self-pairs. Each model permits them in its sample space.

## A two-part description

**Uniform.** With n neurons and m occupied pairs, every location has probability m/n². Geometric gaps encode the distance to the next occupied location in row-major order. Encoding stops after m pairs. The trailing zeros follow from n and m. This is a sparse Bernoulli baseline. Counts are separate throughout.

**Degrees.** Transmit every in- and out-degree in distinct partners. Process one source at a time. Draw its partners from remaining incoming slots without replacement. Each draw consumes one slot. This model permits repeated partners. All observed rows have distinct partners, so their orders are interchangeable.

**Types, side and region.** Send the group assignments and sparse counts of pairs from each source group to each target group. Draw a target group from its remaining count in the source-group row, then a neuron from the remaining incoming slots of that target group. Side refines type. Region further refines the source by largest outgoing synapse sum and the target by largest incoming sum. Ties use the alphabetically first region. A neuron with no observed signal in a direction gets a separate category. The control uses just degrees and these two regions.

**Packing.** A range asymmetric numeral system (rANS) encodes the draws. Borrowing a permutation of each source’s partners and returning it on decode recovers the cost of their order [5]. Degree and group vectors use transmitted histograms. Gamma codes store positive differences and counts. The shared decoder is fixed across files. Frames, initial state, model choice, seed length and padding all count.

<!-- page -->

# Checks on coding and prediction

## A count-only length check

Let F(k) = log2(k!), with F(0) = 0. Write e(a,b) for the number of pairs from source group a to target group b. A and B are the row and column totals, and d and h are individual out- and in-degrees. The ideal topology cost on this simple graph is

**L = sum F(A) + sum F(B) - sum F(e) - sum F(d) - sum F(h).**

The group draws contribute sum F(A) - sum F(e) and the individual draws sum F(B) - sum F(h). Subtracting sum F(d) removes the order of partners within each source row. Only occupied blocks need storage. The degree case has one group. For the winning topology the formula gives {ideal_topology:,.0f} bits, about {overhead:,.0f} below the file’s topology stream. The file includes finite precision and the initial coding state.

## A probability for every test pair

With m training pairs, set u(i) = (d(i)+1)/(m+n) and v(j) = (h(j)+1)/(m+n). The degree model uses q(i,j) = u(i)v(j). The uniform model uses 1/n². For the grouped models, let U(a), V(b) be the sums of u, v within their respective groups.

**q(i,j) = u(i)v(j) [0.05 + 0.95 e(a,b)/(m U(a)V(b))].**

This fixed mixture assigns mass to unseen blocks. Set rate = m q(i,j)/0.8 to correct for the nominal training fraction. Presence has probability 1 - exp(-rate). Start by charging the rate in natural log units for every masked location, summing over colours and occupied blocks. Replace this cost on positives by the negative log of their presence probability. Convert to bits. The training probability for positive weight w is (count(w) + 1/(w(w+1)))/(m+1). The added mass sums to one across positive integers.

**Calibration.** The 0.8 adjustment is global. Whole small blocks can vanish from training. Across masks the sum of rates was {fine_rate:.2f} million for all types with side and region and {main_rate:.2f} million after pooling, versus {observed:.2f} million observed pairs. Presence probabilities cannot exceed rates. The fine predictor therefore underestimates the number of positives. Its loss reflects this smoothing choice as well as the groups.

## Independent checks

A small exhaustive implementation checks the sparse scores, including empty rows and reciprocal connections. A separate process decoded every archive and matched independently sorted IDs and weighted pairs byte for byte. The supplement adds the neuropil and transmitter dictionaries, region codes, split counts and transmitter tags, compressed with bzip2. The combined **{combined_bits:,} bits** restored all five source columns in canonical order. CSV formatting, row order, coordinates and synapse identities are outside the target.

<!-- page -->

# What these bits can tell us

## A scale comparison with DNA

Summing all {sequences:,} sequence lengths in [UCSC dm6](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/dm6.chrom.sizes) gives {assembly_bp:,} positions. The [release 6 assembly](https://hgdownload.soe.ucsc.edu/goldenPath/dm6/bigZips/) includes unplaced sequence, Y and mitochondrial DNA. Its composition therefore differs from this female’s nuclear genome. At two bits per position, even counting gaps at full capacity, the reference ceiling is {capacity_bits:,} bits. **Only the {rule_bits:,} rule bits** enter the comparison, equal to {rules_pct_dm6:.2f}% of that ceiling.

Most of the genome has nothing to do with wiring. The fitted degrees, memberships and block counts describe one adult specimen. There is no reason to assume the genome contains those tables. This ratio gives no estimate of the DNA used to build neural circuits.

## Interpretation and limits

Schlegel and colleagues discuss lossy compression by cell type [2]. Shuvaev and colleagues study a genomic bottleneck in artificial networks [6]. Here exact decoding keeps weak edges that thresholded graph studies often omit [1, 3]. Some are uncertain. Missed synapses, false detections, individual variation and unmodelled structure can all contribute to the residual.

Following the description-length approach to block models [4], a better fit has to pay for its parameters. The result depends on the chosen codes, type pooling and common weight model. Geometry, motifs and group-specific weight distributions might improve it. One specimen per sex cannot separate sex, individual variation and differences in reconstruction. The two prediction tests have different targets and baselines. Their percentage gains cannot measure a sex effect.

**Annotation dependence.** The MaleCNS authors used connectivity alongside morphology to align cell types [11]. The main test therefore measures transfer conditional on published correspondence. The coarse control avoids fine type matching but still assumes curated annotations. Neither establishes a developmental mechanism.

## References and data credit

[1] Dorkenwald et al. (2024). [Neuronal wiring diagram of an adult brain](https://doi.org/10.1038/s41586-024-07558-y). Nature.

[2] Schlegel et al. (2024). [Whole-brain annotation and multi-connectome cell typing of Drosophila](https://doi.org/10.1038/s41586-024-07686-5). Nature.

[3] Lin et al. (2024). [Network statistics of the whole-brain connectome of Drosophila](https://doi.org/10.1038/s41586-024-07968-y). Nature.

[4] Peixoto (2013). [Parsimonious module inference in large networks](https://arxiv.org/pdf/1212.4794). Physical Review Letters.

[5] Severo et al. (2023). [One-Shot Compression of Large Edge-Exchangeable Graphs using Bits-Back Coding](https://proceedings.mlr.press/v202/severo23a.html). ICML.

[6] Shuvaev et al. (2024). [Encoding innate ability through a genomic bottleneck](https://doi.org/10.1073/pnas.2409160121). PNAS.

[7] Zheng et al. (2018). [A complete electron microscopy volume of the brain of adult Drosophila melanogaster](https://doi.org/10.1016/j.cell.2018.06.019). Cell.

[8] Heinrich et al. (2018). [Synaptic cleft segmentation in non-isotropic volume electron microscopy of the complete Drosophila brain](https://arxiv.org/pdf/1805.02718). MICCAI.

[9] Buhmann et al. (2021). [Automatic detection of synaptic partners in a whole-brain Drosophila electron microscopy data set](https://doi.org/10.1038/s41592-021-01183-7). Nature Methods. [Open manuscript](https://doi.org/10.1101/2019.12.12.874172).

[10] Eckstein, Bates et al. (2024). [Neurotransmitter classification from electron microscopy images at synaptic sites in Drosophila melanogaster](https://doi.org/10.1016/j.cell.2024.03.016). Cell.

[11] Berg, Beckett et al. (2026). [Sexual dimorphism in the complete Drosophila male central nervous system connectome](https://doi.org/10.1016/j.cell.2026.08.015). Cell.

FlyWire Consortium and contributors. [Public data and credit policy](https://home.flywire.ai/guidelines), CC BY-NC 4.0. Transformations include aggregation, coding and annotation grouping.

[MaleCNS](https://male-cns.janelia.org/download/), FlyEM (HHMI Janelia), University of Cambridge, MRC Laboratory of Molecular Biology and Google Research, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This study selected regions, mapped labels and aggregated synaptic partners.
