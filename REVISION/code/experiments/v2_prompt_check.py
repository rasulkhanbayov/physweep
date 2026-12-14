#!/usr/bin/env python3
"""
Q2, prompt wording (claim-evidence audit; rules pre-registered in REVISION/LOG.md on 2026-12-08, before any clip
was generated). Exploratory: it changes no registered label, rule or number.

Runs `prompt_terse` and `prompt_verbose` repeat main_text's projectile cells (7 g x 4 scene seeds x 4 noise
seeds) for LTX-2 and HunyuanVideo-1.5 with only the prompt changed (physweep/prompts.py: terse_prompt,
verbose_prompt). The default wording is main_text itself. Per generator and wording, on the registered labels
(records read through load_latest(prefer_rescored=True), i.e. scored by the current rules):
  - valid clips, total and per requested g;
  - in-range beta with the clip-level (v2_analyze.seed_free) and the sweep-level (v2_frame_analysis.sweep_boot)
    95% interval; Spearman rho over the full grid;
  - variance shares with permutation p (the same variance_shares call and inclusion rule as v2_analyze);
  - valid fraction against main_text on the paired cells (system, g, scene seed, noise seed): exact McNemar test.
A slope is nonzero only if both intervals exclude 0 (the paper's rule); a share is significant at p < 0.01.

Usage:  python experiments/v2_prompt_check.py [--out-root RUNS]
Writes: <REVISION>/results_v2/prompt_wording.json and .md
"""

from __future__ import annotations

import argparse
import json
import os
import sys

CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE_DIR)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from physweep.decomposition import variance_shares
from physweep.prompts import build_prompt
from physweep.runio import load_latest
from v2_analyze import seed_free
from v2_frame_analysis import sweep_boot
from v2_style_compare import KEY, is_valid, mcnemar_exact

RESULTS = os.path.join(os.path.dirname(CODE_DIR), "results_v2")
BASE = "main_text"
RUNS = {"default": BASE, "terse": "prompt_terse", "verbose": "prompt_verbose"}
MODELS = ("ltx2", "hunyuan15_i2v")
SYSTEM = "projectile"
ALPHA = 0.01


def excludes0(ci):
    return bool(ci) and (ci[0] > 0 or ci[1] < 0)


def records(root, run, model):
    recs = load_latest(os.path.join(root, run, model), prefer_rescored=True).values()
    return [r for r in recs if r["system"] == SYSTEM]


def entry(rs):
    valid = [r for r in rs if is_valid(r)]
    e = seed_free(valid, len(rs))
    if "beta_in" in e:
        e["beta_in_ci_sweep"] = sweep_boot(valid)
    e["nonzero"] = excludes0(e.get("beta_in_ci")) and excludes0(e.get("beta_in_ci_sweep"))
    e["errors"] = sum("error" in r for r in rs)
    e["valid_per_theta"] = {str(t): sum(r["theta"] == t for r in valid) for t in sorted({r["theta"] for r in rs})}
    if len(valid) >= 8 and len({r["noise_seed"] for r in valid}) >= 2:
        d = variance_shares([r["theta"] for r in valid], [r["scene_seed"] for r in valid],
                            [r["noise_seed"] for r in valid], [r["theta_hat"] for r in valid], n_perm=500, n_boot=300)
        if d.get("shares") is not None:
            e["decomposition"] = {k: d.get(k) for k in ("n", "corrected", "p_value", "ci95")}
            e["sig"] = {f: d["p_value"][f] < ALPHA for f in ("request", "scene", "noise")}
    return e


def paired(base_rs, rs):
    old = {tuple(r[k] for k in KEY): r for r in base_rs}
    new = {tuple(r[k] for k in KEY): r for r in rs}
    keys = sorted(set(old) & set(new))
    vo = [is_valid(old[k]) for k in keys]
    vn = [is_valid(new[k]) for k in keys]
    b = sum(o and not n for o, n in zip(vo, vn))
    c = sum(n and not o for o, n in zip(vo, vn))
    return dict(n_pairs=len(keys), unmatched=len(new) - len(keys), valid_default=sum(vo), valid_variant=sum(vn),
                only_default=b, only_variant=c, mcnemar_p=mcnemar_exact(b, c))


def prompt_ok(rs, variant):
    """Every clip carries the wording the run is named for (guards against a mislabelled run)."""
    return all(r.get("prompt") == build_prompt(SYSTEM, r["theta"], variant) for r in rs if "error" not in r)


def reading(res):
    """The pre-registered reading (LOG.md, 2026-12-08)."""
    var = [(m, v) for m in MODELS for v in ("terse", "verbose")]
    nonzero = [f"{m}/{v}" for m, v in var if res[m][v]["nonzero"]]
    one_level = [f"{m}/{v}" for m, v in var if not res[m][v]["nonzero"]
                 and (excludes0(res[m][v].get("beta_in_ci")) or excludes0(res[m][v].get("beta_in_ci_sweep")))]
    c = []
    for m, v in var:
        d, e = res[m]["default"].get("sig", {}), res[m][v].get("sig", {})
        if d.get("request") is not None and e.get("request") is not None and d["request"] != e["request"]:
            c.append(f"{m}/{v}: request share {'significant' if e['request'] else 'not significant'} "
                     f"(default: {'significant' if d['request'] else 'not significant'})")
        p = res[m][v]["vs_default"]["mcnemar_p"]
        if p is not None and p < ALPHA:
            c.append(f"{m}/{v}: valid fraction changes (McNemar p = {p:.3g})")
    return dict(outcome="b" if nonzero else "a", nonzero=nonzero, one_level_only=one_level, c_items=c)


def fci(ci):
    return "–" if not ci else f"[{ci[0]:.2f}, {ci[1]:.2f}]"


def to_md(res, rd):
    out = ["# Q2, prompt wording: LTX-2 and HunyuanVideo-1.5, projectile", "",
           "Generated by `experiments/v2_prompt_check.py`; rules pre-registered in LOG.md (2026-12-08). Exploratory. "
           "Default = main_text; terse and verbose = the same 112 cells with only the prompt changed. β: in-range "
           "slope on valid clips with the clip-level and the sweep-level 95% interval; nonzero only if both exclude "
           "0. Shares: chance-corrected, permutation p (significant at p < 0.01). McNemar: exact, paired cells, "
           "valid in one wording only.", "",
           "| generator | wording | valid / clips | valid per g (1.6, 5, 7, 9.8, 12, 15, 25) | β | clip CI | sweep CI "
           "| nonzero | ρ | request (p) | scene (p) | noise (p) | McNemar vs default |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for v in ("default", "terse", "verbose"):
            e = res[m][v]
            d = e.get("decomposition") or {}
            cor, pv = d.get("corrected") or {}, d.get("p_value") or {}
            sh = lambda f: f"{cor[f]:.2f} ({pv[f]:.3f})" if f in cor else "–"
            vs = e.get("vs_default")
            mc = "–" if not vs else (f"{vs['only_default']} vs {vs['only_variant']}, p = "
                                     + ("–" if vs["mcnemar_p"] is None else f"{vs['mcnemar_p']:.3g}"))
            out.append(f"| {m} | {v} | {e['n_valid']} / {e['n_clips']} | "
                       f"{', '.join(str(x) for x in e['valid_per_theta'].values())} | "
                       f"{e['beta_in']:.3f} | " if "beta_in" in e else f"| {m} | {v} | {e['n_valid']} / {e['n_clips']} | – | – | ")
            out[-1] += (f"{fci(e.get('beta_in_ci'))} | {fci(e.get('beta_in_ci_sweep'))} | "
                        f"{'yes' if e['nonzero'] else 'no'} | "
                        + (f"{e['spearman_rho']:.2f}" if "spearman_rho" in e else "–")
                        + f" | {sh('request')} | {sh('scene')} | {sh('noise')} | {mc} |")
    out += ["", "## Pre-registered reading", "",
            f"- Outcome: ({rd['outcome']}) " + ("no slope is nonzero in any of the four runs."
                                                 if rd["outcome"] == "a" else
                                                 "nonzero slope in: " + ", ".join(rd["nonzero"])),
            "- Interval excluding 0 at one level only: " + (", ".join(rd["one_level_only"]) or "none"),
            "- (c) items: " + ("; ".join(rd["c_items"]) or "none")]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", default=os.environ.get("PHYSWEEP_OUT", os.path.join(CODE_DIR, "..", "runs")))
    ap.add_argument("--results-dir", default=RESULTS)
    a = ap.parse_args()
    res = {}
    for m in MODELS:
        base = records(a.out_root, BASE, m)
        res[m] = {}
        for v, run in RUNS.items():
            rs = base if v == "default" else records(a.out_root, run, m)
            if not prompt_ok(rs, v):
                raise SystemExit(f"{run}/{m}: a clip's prompt is not the {v} wording")
            e = entry(rs)
            if v != "default":
                e["vs_default"] = paired(base, rs)
            res[m][v] = e
    rd = reading(res)
    os.makedirs(a.results_dir, exist_ok=True)
    with open(os.path.join(a.results_dir, "prompt_wording.json"), "w") as f:
        json.dump(dict(runs=RUNS, system=SYSTEM, alpha=ALPHA, results=res, reading=rd), f, indent=1)
    md = to_md(res, rd)
    with open(os.path.join(a.results_dir, "prompt_wording.md"), "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
