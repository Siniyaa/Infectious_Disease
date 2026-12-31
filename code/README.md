# Analysis workflow

`pipeline.py` is the workflow. It replaces the earlier prose description (PIPELINE.md), which
described the analysis but could not be executed and is no longer distributed.

Run `python pipeline.py --help` for stages. `python pipeline.py phylo` prints the exact
phylogenetic commands, which were run once interactively and are not wrapped in a function.

`../logs/validation_run.txt` records the output of running the analysis functions against the
deposited analysis set.

## reanalysis_2026.py

`reanalysis_2026.py` is the analysis behind the current manuscript and supersedes `pipeline.py`
for those results. It is self-contained and takes no state from `pipeline.py`, which is retained
unchanged for the earlier threshold-and-window study.

Two conventions are load-bearing and are documented in the script's module docstring: mutations
are joined to the deep mutational scan on **site and derived residue only**, never on the
ancestral residue, because the scan is RSV-A-based and the reference residue differs between
subtypes at sites including 201 and 208; and the occurrence models run on the **6,898** scored
mutations that carry both a cell-entry and a Fab-escape value, not on all 9,308 non-wildtype rows.

Patient age comes from a GISAID metadata export, which is not deposited here. Supply it with
`--gisaid-meta` to reproduce the age analysis; only aggregate counts are written out.
