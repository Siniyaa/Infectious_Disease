# Genetic reachability and protein fitness, not escape magnitude, determine which nirsevimab escape substitutions arise in respiratory syncytial virus

Analysis code, manifests and derived tables for a study of nirsevimab-escape substitutions in the
respiratory syncytial virus (RSV) fusion (F) protein, using the combined public sequence archive
(GenBank and GISAID EpiRSV), 38,925 de-duplicated records.

## What the study found

Whether an F substitution ever appears in circulating virus is governed by two things, and
antibody escape is neither of them. Each additional nucleotide change a substitution requires
alters its odds of being observed by roughly twentyfold (odds ratio 0.046 in RSV-A, 0.058 in
RSV-B), and the deep mutational scan's cell-entry measurement adds a further strong, independent
effect (1.83 and 1.89). The Fab-escape score contributes nothing once these are held constant
(p = 0.32 and 0.19). The effects do not differ between subtypes (interaction p = 0.55), so the
RSV-A-derived scan predicts RSV-B natural variation as well as it predicts RSV-A.

The escape scores can then be checked directly. Twelve mutations in the scan combine a Fab-escape
score of at least 2.036 with retained cell entry. Seven are reachable by a single nucleotide
change and five require two. **Six of the seven single-nucleotide mutations have arisen in
circulating virus; none of the five two-nucleotide mutations has been observed anywhere in the
archive** (p = 0.015). Escape magnitude does not order the set: its highest-scoring member, 209N,
has never been seen, while 201T, the lowest-scoring, has arisen four times and in both subtypes.
209N is reachable, entry-competent and unobserved, and the study offers it as a testable
prediction.

A second result concerns measurement. Counting carrier genomes, the archive shows no change across
the 1 July 2023 prophylaxis boundary (13 of 12,861 against 35 of 26,064, p = 0.44), because a
single RSV-B clade sampled twelve times dominates the earlier period. Counting independent
reconstructed events on dated terminal branches, escape-associated substitutions are confined
almost entirely to the period since rollout (RSV-A 0 of 647 against 9 of 898, p = 0.013; RSV-B
1 of 581 against 16 of 852, p = 0.002). The counting unit, not the data, decides the answer.

Reported as hypothesis-generating: after rollout, escape carriage was concentrated in
nirsevimab-eligible ages (15 of 4,505 against 2 of 5,033, odds ratio 8.40). Spain contributed 12
of the 17 carriers with a reported age, the contrast falls short of significance without Spain
(p = 0.06), and preferential sequencing of suspected prophylaxis failures would produce the same
pattern with no selection at all.

## Two conventions that reproduction depends on

Neither is inferable from the data files, and the published counts cannot be reproduced without
both. They are documented at the top of `code/reanalysis_2026.py` and repeated here:

1. **Cross-subtype matching.** Substitutions are joined to the deep mutational scan on **site and
   derived residue only**. The scan was performed on an RSV-A (Long) background and the reference
   residue differs between subtypes at several sites, including 201 and 208. Matching on
   (site, wildtype, mutant) instead drops RSV-B N201T and gives 13 post-rollout RSV-B events
   rather than 16.
2. **Score availability.** The scan table holds 9,812 rows over 504 sites. Excluding the scan's own
   wildtype residue at each site, and rows carrying no cell-entry or Fab-escape value, leaves
   **6,898 scored mutations**, the denominator of the occurrence models. Using all 9,308
   non-wildtype rows gives 19.1% rather than 21.8% observed at one nucleotide step.

## Contents

- `code/reanalysis_2026.py` - the analysis behind the current manuscript. Reproduces every
  reported number from the deposited files. Run `python reanalysis_2026.py --help`.
- `code/pipeline.py` - the earlier threshold-and-window analysis, retained unchanged. It does not
  produce the results above.
- `manifests/analysis_set_38925.csv` - one row per analysed record: accession, database, subtype,
  lineage, country, the collection date exactly as deposited, the parsed date, a date-precision
  flag, F coverage, carrier call, period.
- `manifests/deduplication_groups.csv` - the complete de-duplication mapping, 65,416 member rows
  across 38,925 groups, by opaque group identifier, with the retained representative flagged.
  No sequence data.
- `manifests/genbank_accessions.txt`, `manifests/gisaid_epi_isl.txt` - the frozen input lists.
- `phylogenetics/` - maximum-likelihood trees, annotated TreeTime output, branch-mutation tables.
- `tables/escape_set.csv` - the twelve escape-defined, entry-competent mutations with their
  scores, nucleotide distance, and the events observed for each.
- `tables/age_stratified_summary.csv` - aggregate carriage counts by nirsevimab eligibility and
  region. Counts only.
- `tables/`, `supplementary/`, `figures/`, `logs/` - derived tables and outputs, including those
  of the earlier analysis.

## Data that is not here

The deep mutational scanning table is not redistributed. It is from
`github.com/dms-vep/RSV_Long_F_DMS`, pinned at commit
`3ecdfaa661304e3c284acdbeacc9662d2baa1dd9`; pass it with `--dms`.

GISAID sequence data and record-level GISAID metadata, patient age included, are not
redistributed, in accordance with the GISAID Database Access Agreement. GISAID records are
identified by EPI_ISL accession and must be obtained from https://gisaid.org. To reproduce the age
analysis, supply your own GISAID metadata export with `--gisaid-meta`; the script writes aggregate
counts only. Without it every other stage still runs.

## Reproducing

```
cd code
python reanalysis_2026.py --repo .. --dms /path/to/nirsevimab_dms.csv \
    [--gisaid-meta /path/to/gisaid_export_dir]
```

All classifications are predicted from the published scan. No virus was tested functionally in
this work, and no causal claim about prophylaxis is made.
