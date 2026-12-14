#!/usr/bin/env python3
"""
Two exploratory checks of the measurement rules (CPU, from the stored records; no video is re-read). Both were
pre-registered in LOG.md on 2026-12-08, after the main results were seen; neither changes a registered label or
number.

--check rebound (P1). The registered fit window for the projectile and the slide ends where the ball comes
    within radius + 2 px of the drawn floor (`fits.contact_index`). A ball that rebounds above the floor without
    touching it is fitted through the rebound. Alternative window: when there is no contact, find the highest
    point before the track's lowest point; from there on keep the lowest point reached so far; at the first frame
    at least 2 px above it, end the window at that lowest point (inclusive). No such frame: the whole track. At
    least MIN_FIT_FRAMES frames, else the fit fails; any lost frame fails the fit, as now. --min-fall-px F (the
    corrected rule, added after the literal one was run): a rise ends the window only once the ball has fallen
    more than F px below that highest point; earlier rises are ignored. The literal rule (no F) also cuts tracks
    that never fall, e.g. pair-mode clips that rise from launch to the apex key frame, to a frame or two;
    F = 16 is one disk diameter, the fall `v2_frame_analysis.early_rebound` already uses. Applied to the blob
    track and the CoTracker3 track (both after the copied prefix), labels recomputed with `validity.classify`
    from the stored shape and camera statistics. Clips whose window the rule leaves unchanged keep their stored
    values, so every difference from the registered analysis comes from clips the rule actually changes.
    Runs: main_text, main_frame, api_text, shaded_text, photo_text, photo_frame.
--check fitgate (P2). Every clip that passes the fit gate (finite theta_hat, R^2 >= 0.8) counts, whatever its
    camera, shape and static labels. Runs: main_text, main_frame.

For each run, model and system: valid clips, in-range slope with the clip-level and the sweep-level 95% interval
(`v2_analyze.seed_free`, `v2_frame_analysis.sweep_boot`), Spearman rho, and for main_text the variance shares
(same call and inclusion rule as `v2_analyze.analyze_run`). "base" is the registered rule computed here from the
same records; the script checks that it reproduces the registered analysis files.

Usage:  python experiments/v2_rule_checks.py --check rebound [--min-fall-px 16] | --check fitgate
Writes: <REVISION>/results_v2/rebound_window[_fall16].{json,md} or fitgate_only.{json,md}
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import sys

CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE_DIR)
sys.path.insert(0, os.path.join(CODE_DIR, "experiments"))

import numpy as np

from physweep.decomposition import variance_shares
from physweep.fits import contact_index, fit_theta
from physweep.runio import load_latest, raw_files
from physweep.validity import FIT_R2_GATE, classify
from v2_analyze import seed_free
from v2_frame_analysis import sweep_boot

RESULTS = os.path.join(os.path.dirname(CODE_DIR), "results_v2")
RUNS = {"rebound": ("main_text", "main_frame", "api_text", "shaded_text", "photo_text", "photo_frame"),
        "fitgate": ("main_text", "main_frame")}
OUT = {"rebound": "rebound_window", "fitgate": "fitgate_only"}
WINDOW_SYSTEMS = ("projectile", "inclined_slide")
RISE_PX = 2.0
MIN_FALL_PX = None    # set by --min-fall-px; None = the literal pre-registered rule
ALPHA = 0.01          # share significance level used in the paper (reproduce_numbers.n_sig)


def track(rec, key):
    v = rec.get(key)
    return None if v is None else np.where(np.asarray(v, float) < 0, np.nan, np.asarray(v, float))


def finite(x):
    return x is not None and np.isfinite(x)


def window_end(cy, ground_row):
    """Length of the alternative fit window (see the module docstring); len(cy) when the rule changes nothing."""
    cy = np.asarray(cy, float)
    n = len(cy)
    if n == 0 or not np.isfinite(cy).all() or contact_index(cy, ground_row) < n:
        return n
    lo = int(np.argmax(cy))                      # lowest point (largest image row)
    a = int(np.argmin(cy[:lo + 1]))              # highest point before it
    m, im = cy[a], a
    for j in range(a + 1, n):
        if cy[j] > m:
            m, im = cy[j], j
        elif cy[j] <= m - RISE_PX and (MIN_FALL_PX is None or m - cy[a] > MIN_FALL_PX):
            return im + 1
    return n


def refit(rec, xkey, ykey, rebound):
    """(theta_hat, r2, window length, full length) for one tracker; None if the clip has no such track."""
    cx, cy = track(rec, xkey), track(rec, ykey)
    if cx is None or cy is None:
        return None
    k = rec.get("n_given") or 0
    cx, cy = cx[k:], cy[k:]
    dt = rec.get("dt") or 1.0 / rec["fps"]
    g = rec["ground_row0"]
    w = window_end(cy, g) if rebound else len(cy)
    hat, r2 = fit_theta(rec["system"], cx[:w], cy[:w], dt, ground_row=g)
    return (float(hat) if finite(hat) else None), float(r2), w, len(cy)


def rescore_rebound(rec):
    """Record under the alternative window, plus whether the window changed for either tracker."""
    if "error" in rec or rec["system"] not in WINDOW_SYSTEMS:
        return rec, False
    b = refit(rec, "blob_cx", "blob_cy", True)
    c = refit(rec, "cot_cx", "cot_cy", True)
    changed = (b is not None and b[2] < b[3]) or (c is not None and c[2] < c[3])
    if not changed:
        return rec, False
    hat, r2 = (rec.get("theta_hat"), rec.get("r2")) if (b is None or b[2] == b[3]) else (b[0], b[1])
    hat2, r2b = (rec.get("cot_theta_hat"), rec.get("cot_r2")) if (c is None or c[2] == c[3]) else (c[0], c[1])
    new = dict(rec, theta_hat=hat, r2=r2, cot_theta_hat=hat2, cot_r2=r2b, window_blob=b and b[2], window_cot=c and c[2])
    new.update(classify(rec["system"], rec, hat, r2, hat2, r2b))
    return new, True


def base_check(recs):
    """Refit every projectile/slide clip with the registered window from the stored (2-decimal) tracks."""
    n = same_label = 0
    max_dtheta = 0.0
    for r in recs:
        if "error" in r or r["system"] not in WINDOW_SYSTEMS:
            continue
        b = refit(r, "blob_cx", "blob_cy", False)
        c = refit(r, "cot_cx", "cot_cy", False)
        lab = classify(r["system"], r, b[0], b[1], c and c[0], c and c[1])["label"]
        n += 1
        same_label += lab == r["label"]
        if b[0] is not None and finite(r.get("theta_hat")):
            max_dtheta = max(max_dtheta, abs(b[0] - r["theta_hat"]))
    return dict(n=n, same_label=same_label, max_abs_theta_diff=max_dtheta)


def is_valid(r, rule):
    if "error" in r or r.get("theta_hat") is None:
        return False
    if rule == "fitgate":
        return r.get("label") != "invalid_fit" and finite(r.get("r2")) and r["r2"] >= FIT_R2_GATE
    return r.get("label") == "valid"


def entry(rs, rule, decompose):
    valid = [r for r in rs if is_valid(r, rule)]
    e = seed_free(valid, len(rs))
    if "beta_in" in e:
        e["beta_in_ci_sweep"] = sweep_boot(valid)
    e["valid_per_theta"] = {str(t): sum(r["theta"] == t for r in valid)
                            for t in sorted({r["theta"] for r in rs if "error" not in r})}
    if decompose and len(valid) >= 8 and len({r["noise_seed"] for r in valid}) >= 2:
        d = variance_shares([r["theta"] for r in valid], [r["scene_seed"] for r in valid],
                            [r["noise_seed"] for r in valid], [r["theta_hat"] for r in valid], n_perm=500, n_boot=300)
        if d.get("shares") is not None:
            e["decomposition"] = {k: d.get(k) for k in ("n", "corrected", "p_value")}
    return e


def ci_class(ci):
    if not ci:
        return None
    return dict(contains0=ci[0] <= 0 <= ci[1], excludes1=ci[1] < 1 or ci[0] > 1)


def summary(res):
    """Counts the paper states: pairs with an interval, how many contain 0 / exclude 1, significant shares."""
    out = {}
    for which in ("base", "new"):
        s = collections.Counter()
        for v in res.values():
            e = v[which]
            for name, key in (("clip", "beta_in_ci"), ("sweep", "beta_in_ci_sweep")):
                c = ci_class(e.get(key))
                if c:
                    s[f"{name}_pairs"] += 1
                    s[f"{name}_contains0"] += c["contains0"]
                    s[f"{name}_excludes1"] += c["excludes1"]
            d = e.get("decomposition")
            if d:
                s["decomposed"] += 1
                for f in ("request", "scene", "noise"):
                    s[f"sig_{f}"] += d["p_value"][f] < ALPHA
        out[which] = dict(s)
    return out


def analyze(root, run, check):
    res, checks = {}, {}
    for model in sorted(os.listdir(os.path.join(root, run))):
        mdir = os.path.join(root, run, model)
        if not os.path.isdir(mdir) or not raw_files(mdir):
            continue
        recs = list(load_latest(mdir, prefer_rescored=True).values())
        if check == "rebound":
            checks[model] = base_check(recs)
        for system in sorted({r["system"] for r in recs}):
            rs = [r for r in recs if r["system"] == system]
            if check == "rebound":
                pairs = [rescore_rebound(r) for r in rs]
                new_rs, n_changed = [p[0] for p in pairs], sum(p[1] for p in pairs)
                rule_new = "registered"
            else:
                new_rs, n_changed, rule_new = rs, None, "fitgate"
            dec = run == "main_text"
            base, new = entry(rs, "registered", dec), entry(new_rs, rule_new, dec)
            v = dict(base=base, new=new)
            if check == "rebound":
                v["window_changed"] = n_changed
                v["label_changed"] = sum(a.get("label") != b.get("label") for a, b in zip(rs, new_rs))
            else:
                v["added_by_label"] = dict(collections.Counter(
                    r["label"] for r in rs if is_valid(r, "fitgate") and not is_valid(r, "registered")))
            res[f"{model}/{system}"] = v
    return res, checks


def registered_check(run, res):
    """Base entries must equal the registered analysis (v2_analyze) for n_valid, beta and its clip interval."""
    path = os.path.join(RESULTS, f"{run}_analysis.json")
    if not os.path.exists(path):
        return None
    reg = json.load(open(path))["results"]
    bad = []
    for k, v in res.items():
        r, b = reg.get(k, {}), v["base"]
        for f in ("n_valid", "beta_in", "beta_in_ci"):
            if r.get(f) != b.get(f):
                bad.append(f"{k}:{f}")
        if run == "main_text" and r.get("decomposition"):
            if r["decomposition"]["p_value"] != b.get("decomposition", {}).get("p_value"):
                bad.append(f"{k}:p_value")
    return dict(pairs=len(res), mismatches=bad)


def fmt(x, nd=2):
    return "--" if x is None else f"{x:.{nd}f}"


def fci(ci):
    return "--" if not ci else f"[{ci[0]:.2f}, {ci[1]:.2f}]"


def write_md(check, out, path, min_fall=None):
    title = {"rebound": "P1: fit window ending at a rebound above the floor (exploratory" +
                        (f"; corrected rule, a rise counts only after a fall of more than {min_fall:g} px)"
                         if min_fall is not None else "; literal pre-registered rule)"),
             "fitgate": "P2: fit gate alone, without the camera, shape and static checks (exploratory)"}[check]
    L = [f"# {title}", "", "Pre-registered in LOG.md (2026-12-08) after the main results were seen. "
         "base = registered rule recomputed here; new = this check. CIs are 95% percentile bootstrap over clips "
         "(clip) and over whole (scene seed, noise seed) sweeps (sweep). Shares: p < 0.01.", ""]
    for run, d in out["runs"].items():
        L += [f"## {run}", ""]
        rc = d.get("registered_check")
        if rc:
            L.append(f"Base reproduces the registered analysis on {rc['pairs'] - len({m.split(':')[0] for m in rc['mismatches']})}"
                     f" of {rc['pairs']} pairs" + (f" (mismatches: {', '.join(rc['mismatches'])})" if rc["mismatches"] else "") + ".")
        if d.get("base_check"):
            n = sum(c["n"] for c in d["base_check"].values())
            s = sum(c["same_label"] for c in d["base_check"].values())
            L.append(f"Refitting stored tracks with the registered window reproduces the stored label for {s} of {n} "
                     f"projectile/slide clips (max |theta difference| "
                     f"{max(c['max_abs_theta_diff'] for c in d['base_check'].values()):.2g}).")
        L.append("")
        extra = "window changed / label changed" if check == "rebound" else "added (by label)"
        L += [f"| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | {extra} |",
              "|---|---|---|---|---|---|"]
        for k, v in d["pairs"].items():
            b, n = v["base"], v["new"]
            x = (f"{v['window_changed']} / {v['label_changed']}" if check == "rebound"
                 else ", ".join(f"{a} {c}" for a, c in v["added_by_label"].items()) or "0")
            L.append(f"| {k} | {b['n_valid']} -> {n['n_valid']} | {fmt(b.get('beta_in'))} -> {fmt(n.get('beta_in'))} | "
                     f"{fci(b.get('beta_in_ci'))} -> {fci(n.get('beta_in_ci'))} | "
                     f"{fci(b.get('beta_in_ci_sweep'))} -> {fci(n.get('beta_in_ci_sweep'))} | {x} |")
        s = d["summary"]
        L += ["", "| count | base | new |", "|---|---|---|"]
        for key in sorted(set(s["base"]) | set(s["new"])):
            L.append(f"| {key} | {s['base'].get(key, 0)} | {s['new'].get(key, 0)} |")
        L.append("")
    if check == "rebound":
        v = out["runs"]["main_frame"]["pairs"]["ltx2/projectile"]
        L += ["## LTX-2, frame channel, projectile: valid clips per requested g", "",
              "| g | base | new |", "|---|---|---|"]
        for t in v["base"]["valid_per_theta"]:
            L.append(f"| {t} | {v['base']['valid_per_theta'][t]} | {v['new']['valid_per_theta'][t]} |")
        L.append("")
    open(path, "w").write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", choices=("rebound", "fitgate"), required=True)
    ap.add_argument("--min-fall-px", type=float, default=None)
    ap.add_argument("--out-root", default=os.environ.get("PHYSWEEP_OUT", os.path.join(CODE_DIR, "..", "runs")))
    a = ap.parse_args()
    global MIN_FALL_PX
    MIN_FALL_PX = a.min_fall_px
    out = dict(check=a.check, rise_px=RISE_PX if a.check == "rebound" else None, min_fall_px=MIN_FALL_PX,
               alpha_shares=ALPHA, runs={})
    for run in RUNS[a.check]:
        res, checks = analyze(a.out_root, run, a.check)
        out["runs"][run] = dict(pairs=res, summary=summary(res), registered_check=registered_check(run, res),
                                base_check=checks or None)
        print(run, json.dumps(out["runs"][run]["summary"]), flush=True)
    base = os.path.join(RESULTS, OUT[a.check] + (f"_fall{MIN_FALL_PX:g}" if MIN_FALL_PX is not None else ""))
    json.dump(out, open(base + ".json", "w"), indent=1)
    write_md(a.check, out, base + ".md", MIN_FALL_PX)
    print("wrote", base + ".json", base + ".md")


if __name__ == "__main__":
    main()
