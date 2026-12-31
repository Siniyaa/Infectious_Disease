#!/usr/bin/env python3
"""Reproduces every number in the current manuscript from the deposited files.

This script supersedes the analysis that `pipeline.py` performs for the
threshold-and-window study. It is self-contained and takes no state from
pipeline.py.

Two conventions are load-bearing. Both are stated here because reproducing the
published counts is impossible without them, and neither is inferable from the
data files:

  (1) CROSS-SUBTYPE MATCHING. The deep mutational scan was performed on an
      RSV-A (Long) background. The reference residue differs between subtypes
      at several F sites, including 201 and 208, so substitutions are joined to
      the scan on SITE AND DERIVED RESIDUE ONLY. The ancestral residue is
      deliberately not used. Matching on (site, wildtype, mutant) instead drops
      RSV-B N201T and yields 13 post-rollout RSV-B events rather than 16.

  (2) SCORE AVAILABILITY. The scan table holds 9,812 rows over 504 sites. The
      scan's own wildtype residue at each site is excluded (it is no
      substitution), as are rows carrying no cell-entry or Fab-escape value.
      That leaves 6,898 scored mutations, which is the denominator of the
      occurrence models. Using all 9,308 non-wildtype rows gives 19.1% rather
      than the published 21.8% at one nucleotide step.

Thresholds follow the manuscript: a substitution is entry-competent at a
cell-entry score >= -0.5 and escape-associated at a Fab-escape score >= 2.036,
the value of F:N201T.

Patient age is read from the GISAID metadata export, which is NOT deposited
here: under the GISAID Database Access Agreement neither sequences nor record
level metadata may be redistributed. Supply the export with --gisaid-meta to
reproduce the age analysis; without it the script runs every other stage. Only
aggregate counts are written out.

Usage:
    python reanalysis_2026.py --repo .. --dms /path/to/nirsevimab_dms.csv \\
        [--gisaid-meta /path/to/gisaid_export_dir] [--out ../tables]

The DMS table is from Welsh et al., pinned at commit
3ecdfaa661304e3c284acdbeacc9662d2baa1dd9 of github.com/dms-vep/RSV_Long_F_DMS.
"""

import argparse
import glob
import os
import re
from itertools import product

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, hypergeom

FAB_ESCAPE = 2.036
ENTRY_COMPETENT = -0.5
BOUNDARY = pd.Timestamp("2023-07-01")
ELIGIBLE_MONTHS = 24

BASES = "TCAG"
AMINO = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
CODON = {"".join(c): AMINO[i] for i, c in enumerate(product(BASES, repeat=3))}


def codon_distance():
    """Fewest nucleotide changes between each ordered pair of amino acids."""
    by_aa = {}
    for codon, aa in CODON.items():
        by_aa.setdefault(aa, []).append(codon)
    return {
        (a, b): min(sum(x != y for x, y in zip(ca, cb))
                    for ca in by_aa[a] for cb in by_aa[b])
        for a in by_aa for b in by_aa if a != b
    }


def load_scan(path):
    """Scored mutations: convention (2) above."""
    dms = pd.read_csv(path)
    dist = codon_distance()
    d = dms[(dms.wildtype != dms.mutant)
            & (dms.mutant != "*") & (dms.wildtype != "*")].copy()
    d["min_nt"] = [dist[(w, m)] for w, m in zip(d.wildtype, d.mutant)]
    d = d.dropna(subset=["cell entry", "Nirsevimab-Fab escape"])
    return dms, d


def branch_table(repo, subtype):
    f = {"RSV-A": "tt_A_branch_mutations.txt", "RSV-B": "tt_B_branch_mutations.txt"}[subtype]
    return pd.read_csv(os.path.join(repo, "phylogenetics", f), sep="\t")


def occurrence(repo, scored):
    """Percentage of scored mutations ever observed, by nucleotide steps."""
    out = {}
    for subtype in ("RSV-A", "RSV-B"):
        bm = branch_table(repo, subtype)
        seen = {(int(p), s2) for p, s2 in zip(bm.pos, bm.state2)}       # convention (1)
        x = scored.copy()
        x["observed"] = [(int(s), m) in seen for s, m in zip(x.site, x.mutant)]
        out[subtype] = x
    return out


def events(repo, scan_best, manifest):
    """Escape events on dated terminal branches, against entry-competent ones."""
    competent = {(int(s), m) for (s, m), r in scan_best.iterrows()
                 if r["cell entry"] >= ENTRY_COMPETENT}
    escape = {(int(s), m) for (s, m), r in scan_best.iterrows()
              if r["cell entry"] >= ENTRY_COMPETENT
              and r["Nirsevimab-Fab escape"] >= FAB_ESCAPE}
    date = dict(zip(manifest.accession,
                    pd.to_datetime(manifest.collection_date_parsed, errors="coerce")))
    date.update({a.split(".")[0]: d for a, d in list(date.items())})
    country = dict(zip(manifest.accession, manifest.country))
    country.update({a.split(".")[0]: c for a, c in list(country.items())})

    out = {}
    for subtype in ("RSV-A", "RSV-B"):
        bm = branch_table(repo, subtype)
        term = bm[~bm.node.astype(str).str.startswith("NODE_")].copy()
        term["date"] = term.node.map(
            lambda n: date.get(n, date.get(str(n).split(".")[0], pd.NaT)))
        term = term[term.date.notna()]
        comp = term[[(int(p), s2) in competent
                     for p, s2 in zip(term.pos, term.state2)]].copy()
        comp["escape"] = [(int(p), s2) in escape
                          for p, s2 in zip(comp.pos, comp.state2)]
        comp["country"] = comp.node.map(
            lambda n: country.get(n, country.get(str(n).split(".")[0])))
        out[subtype] = comp
    return out, escape


def escape_set(scan_best, dms, ev):
    """The escape-defined, entry-competent mutations and whether each occurred."""
    dist = codon_distance()
    wt_ref = dict(zip(dms.site, dms.wildtype))
    observed = {}
    for subtype, comp in ev.items():
        for _, r in comp[comp.escape & (comp.date >= BOUNDARY)].iterrows():
            key = (int(r.pos), r.state2)
            observed.setdefault(key, {"events": 0, "subtypes": set(), "countries": set()})
            observed[key]["events"] += 1
            observed[key]["subtypes"].add(subtype)
            if isinstance(r.country, str):
                observed[key]["countries"].add(r.country.split(":")[0].strip())
    rows = []
    for (site, mut), r in scan_best.iterrows():
        wt = wt_ref.get(site)
        if wt is None or wt == mut or mut == "*":
            continue
        # Positive form on purpose: a NaN score fails `< threshold` as well as
        # `>= threshold`, so the negated test would let unscored mutations through.
        if not (r["Nirsevimab-Fab escape"] >= FAB_ESCAPE
                and r["cell entry"] >= ENTRY_COMPETENT):
            continue
        hit = observed.get((int(site), mut), {"events": 0, "subtypes": set(), "countries": set()})
        rows.append(dict(
            mutation=f"{int(site)}{mut}",
            fab_escape=round(r["Nirsevimab-Fab escape"], 3),
            cell_entry=round(r["cell entry"], 3),
            nucleotide_changes=dist[(wt, mut)],
            events=hit["events"],
            subtypes=", ".join(sorted(hit["subtypes"])) or "",
            countries=", ".join(sorted(hit["countries"])) or "",
        ))
    return (pd.DataFrame(rows)
            .sort_values(["nucleotide_changes", "events", "fab_escape"],
                         ascending=[True, False, False])
            .reset_index(drop=True))


# ---------------------------------------------------------------- patient age

BLANK = {"", "unknown", "unkown", "na", "n/a", "-", "none", "nan", "not provided"}
UNITS = {"y": 12.0, "yr": 12.0, "yrs": 12.0, "year": 12.0, "years": 12.0,
         "m": 1.0, "mo": 1.0, "mon": 1.0, "month": 1.0, "months": 1.0,
         "mes": 1.0, "meses": 1.0,
         "w": 1 / 4.348, "wk": 1 / 4.348, "wks": 1 / 4.348,
         "week": 1 / 4.348, "weeks": 1 / 4.348,
         "d": 1 / 30.4375, "day": 1 / 30.4375, "days": 1 / 30.4375}


def age_band(value):
    """'eligible' (<24 months), 'older' (>=24), or None where indeterminate.

    The GISAID age field is free text. Besides plain values it carries bounded
    categories ('<2', '<=24 months'), ranges ('18-64', '2-17', '0-4') and
    compound forms, some Spanish ('1 year y 4 months', '1 year y 1 mes'). A
    parser that accepts only 'N unit' silently discards about 780 records of the
    post-rollout cohort, among them a carrier, and biases the eligible band
    hardest. Ranges spanning 24 months, such as '0-4' years, stay indeterminate.
    """
    t = str(value).strip().lower().replace("\u00a0", " ")
    if t in BLANK:
        return None
    if re.fullmatch(r"[<\u2264]\s*2(\s*y(ears?)?)?", t):
        return "eligible"
    if re.fullmatch(r"[<\u2264]\s*24\s*months?", t):
        return "eligible"
    if re.fullmatch(r"0\s*-\s*12\s*months?", t):
        return "eligible"
    if re.fullmatch(r"[>\u2265]\s*\d+", t):
        return "older"
    rng = re.fullmatch(r"(\d+)\s*-\s*(\d+)(\s*y(ears?)?)?", t)
    if rng:
        lo, hi = int(rng.group(1)), int(rng.group(2))
        if lo >= 2:
            return "older"
        if hi < 2:
            return "eligible"
        return None
    total, found = 0.0, False
    for num, unit in re.findall(
            r"(\d+(?:\.\d+)?)\s*(years?|yrs?|y|months?|mon|mo|mes(?:es)?|m"
            r"|weeks?|wks?|w|days?|d)\b", t):
        total += float(num) * UNITS[unit]
        found = True
    if found:
        return "eligible" if total < ELIGIBLE_MONTHS else "older"
    if re.fullmatch(r"\d+(\.\d+)?", t):                 # bare number: years
        return "eligible" if float(t) * 12 < ELIGIBLE_MONTHS else "older"
    return None


def read_gisaid_meta(path):
    parts = sorted(glob.glob(os.path.join(path, "**", "*.tsv"), recursive=True))
    if not parts:
        raise SystemExit(f"no .tsv metadata parts under {path}")
    raw = pd.concat([pd.read_csv(p, sep="\t", dtype=str, low_memory=False)
                     for p in parts], ignore_index=True)
    acc = next(c for c in raw.columns if c.strip().lower().startswith("accession"))
    age = next(c for c in raw.columns if "age" in c.strip().lower())
    loc = next(c for c in raw.columns if c.strip().lower() == "location")
    raw = raw.drop_duplicates(subset=acc)                # parts overlap
    meta = pd.DataFrame({"accession": raw[acc].values,
                         "band": raw[age].map(age_band).values,
                         "location": raw[loc].fillna("").values})
    meta["continent"] = meta.location.str.split("/").str[0].str.strip()
    meta["country"] = meta.location.str.split("/").str[1].str.strip()
    return meta


def stratified_p(frame):
    """Exact conditional test of eligible vs older carriers, stratified by country."""
    strata = []
    for _, g in frame.groupby("country"):
        e, o = g[g.band == "eligible"], g[g.band == "older"]
        k = int(g.carrier.sum())
        if k and len(e) and len(o):
            strata.append((len(e), len(o), k, int(e.carrier.sum())))
    if not strata:
        return float("nan"), 0, 0.0
    observed = sum(s[3] for s in strata)
    expected = sum(k * n1 / (n1 + n2) for n1, n2, k, _ in strata)
    dist = {0: 1.0}
    for n1, n2, k, _ in strata:
        support = np.arange(max(0, k - n2), min(k, n1) + 1)
        pmf = hypergeom.pmf(support, n1 + n2, n1, k)
        nxt = {}
        for total, prob in dist.items():
            for v, q in zip(support, pmf):
                nxt[total + int(v)] = nxt.get(total + int(v), 0.0) + prob * q
        dist = nxt
    return sum(p for t, p in dist.items() if t >= observed), observed, expected


def two_by_two(frame, label):
    e, o = frame[frame.band == "eligible"], frame[frame.band == "older"]
    a, b = int(e.carrier.sum()), len(e)
    c, d = int(o.carrier.sum()), len(o)
    odds, p = fisher_exact([[a, b - a], [c, d - c]])
    print(f"  {label:22s} eligible {a}/{b}  older {c}/{d}  OR {odds:.2f}  p = {p:.4g}")
    return dict(group=label, eligible_carriers=a, eligible_n=b,
                older_carriers=c, older_n=d, odds_ratio=round(odds, 3), p=p)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default="..", help="repository root")
    ap.add_argument("--dms", required=True, help="nirsevimab DMS table (csv)")
    ap.add_argument("--gisaid-meta", help="directory of GISAID metadata .tsv parts")
    ap.add_argument("--out", default=None, help="where to write tables")
    args = ap.parse_args()
    out = args.out or os.path.join(args.repo, "tables")
    os.makedirs(out, exist_ok=True)

    dms, scored = load_scan(args.dms)
    best = dms.groupby(["site", "mutant"])[["Nirsevimab-Fab escape", "cell entry"]].max()
    manifest = pd.read_csv(os.path.join(args.repo, "manifests", "analysis_set_38925.csv"))
    print(f"scan rows {len(dms)} -> scored mutations {len(scored)} "
          f"over {scored.site.nunique()} sites")

    print("\nOccurrence by nucleotide steps (% of scored mutations ever observed)")
    for subtype, frame in occurrence(args.repo, scored).items():
        pct = frame.groupby("min_nt")["observed"].mean() * 100
        print(f"  {subtype}: " + ", ".join(f"{int(k)} nt {v:.1f}%" for k, v in pct.items()))

    ev, _ = events(args.repo, best, manifest)
    print("\nEscape events on dated terminal branches (against entry-competent)")
    for subtype, comp in ev.items():
        pre, post = comp[comp.date < BOUNDARY], comp[comp.date >= BOUNDARY]
        print(f"  {subtype}: pre {int(pre.escape.sum())}/{len(pre)}  "
              f"post {int(post.escape.sum())}/{len(post)}  "
              f"p = {fisher_exact([[int(post.escape.sum()), len(post) - int(post.escape.sum())], [int(pre.escape.sum()), len(pre) - int(pre.escape.sum())]])[1]:.4g}")

    es = escape_set(best, dms, ev)
    es.to_csv(os.path.join(out, "escape_set.csv"), index=False)
    one, two = es[es.nucleotide_changes == 1], es[es.nucleotide_changes > 1]
    odds, p = fisher_exact([[int((one.events > 0).sum()), int((one.events == 0).sum())],
                            [int((two.events > 0).sum()), int((two.events == 0).sum())]])
    print(f"\nEscape set: {len(es)} mutations; "
          f"{int((one.events > 0).sum())}/{len(one)} observed at one nucleotide, "
          f"{int((two.events > 0).sum())}/{len(two)} at two or more; p = {p:.4g}")
    unseen = one[one.events == 0].mutation.tolist()
    print(f"  reachable but never observed: {', '.join(unseen) if unseen else 'none'}")
    print(f"  wrote {os.path.join(out, 'escape_set.csv')}")

    if not args.gisaid_meta:
        print("\n[age analysis skipped: pass --gisaid-meta with the GISAID export]")
        return
    calls = pd.read_csv(os.path.join(args.repo, "data", "combined_escape_calls.csv"))
    calls["date"] = pd.to_datetime(calls.collection_date, errors="coerce")
    post = calls[(calls.date >= BOUNDARY) & (calls.database == "GISAID")]
    meta = read_gisaid_meta(args.gisaid_meta)
    m = post.merge(meta, on="accession", how="left", suffixes=("", "_meta"))
    m["country"] = m.country.fillna(m.country if "country" in m else "")
    print(f"\nPost-rollout GISAID records {len(m)}; age classified {int(m.band.notna().sum())}")
    print("Escape carriage by nirsevimab eligibility")
    rows = [two_by_two(m, "all countries")]
    eur = m[m.continent == "Europe"]
    rows.append(two_by_two(eur, "Europe"))
    rows.append(two_by_two(eur[eur.country == "Spain"], "Spain"))
    rows.append(two_by_two(eur[eur.country != "Spain"], "Europe excl. Spain"))
    rows.append(two_by_two(m[m.country != "Spain"], "world excl. Spain"))
    p_strat, obs, exp = stratified_p(m[m.band.notna()])
    print(f"  country-stratified: {obs} observed vs {exp:.2f} expected, p = {p_strat:.4g}")
    summary = pd.DataFrame(rows)
    summary.to_csv(os.path.join(out, "age_stratified_summary.csv"), index=False)
    print(f"  wrote {os.path.join(out, 'age_stratified_summary.csv')} (aggregate counts only;"
          " no record-level GISAID metadata is written)")


if __name__ == "__main__":
    main()
