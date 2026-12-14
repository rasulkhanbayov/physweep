#!/usr/bin/env python3
"""
Recompute every number in the paper and the step reports from the archived data.

Each number has one registry entry: the document and an anchor string that
locates its line, the value as printed, a function that recomputes it from the
archived files, and a short description of the source. The check recomputes
the value, rounds it to the printed precision, and compares. PROVENANCE.md is
generated from the same registry (--write-md), so the ledger and the check
cannot drift apart.

Usage (from REVISION/code, any env with numpy, pyyaml, pillow):
  python experiments/reproduce_numbers.py                # check everything
  python experiments/reproduce_numbers.py --write-md     # also regenerate ../PROVENANCE.md
  python experiments/reproduce_numbers.py --recompute    # also re-run v2_analyze.py into a temp dir, diff
  python experiments/reproduce_numbers.py --show ID      # one entry in full
  python experiments/reproduce_numbers.py --find 0.033   # entries whose printed value contains a string
Point at a restored copy with --v1 --v2 --runs --logs-v1 --logs-v2.

Status per number
  match        recomputed value rounds to the printed value
  MISMATCH     it does not (the paper or report is wrong, or the data drifted)
  superseded   an earlier table in a report that a later table in the same report replaces, or a value
               computed with a method changed later (the note says which)
  qualitative  a wording claim: the underlying values are shown, no pass/fail
  unarchived   comes from a source never saved as data (the note says which)
  external     quoted from another paper
  missing      an input file is not present (e.g. runs/ not restored)
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import functools
import glob
import hashlib
import importlib.util
import io
import json
import math
import os
import re
import statistics as st
import subprocess
import sys
import tempfile
from dataclasses import dataclass

CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REV = os.path.dirname(CODE_DIR)
ROOT = os.path.dirname(REV)
sys.path.insert(0, CODE_DIR)
sys.path.insert(0, os.path.join(CODE_DIR, "experiments"))

import numpy as np

DATA = dict(
    v1=os.path.join(REV, "results_v1"),
    v2=os.path.join(REV, "results_v2"),
    runs=os.environ.get("PHYSWEEP_OUT", "/export/hbku-research/rakh90100/physweep_revision/runs"),
    logs_v1=os.path.join(ROOT, "slurm_jobs"),
    logs_v2=os.path.join(REV, "slurm", "v2"),
    prov=os.path.join(REV, "provenance"),
    code=CODE_DIR,
    rev=REV,
)
CODE_FILES = ["physweep_metrics.py", "physweep/metrics_v3.py", "physweep/decomposition.py", "physweep/validity.py",
              "physweep/fits.py", "physweep/runio.py", "physweep/render.py", "physweep/generators.py",
              "physweep/configs/systems.yaml", "experiments/e2_extrapolation.py", "experiments/v2_analyze.py",
              "experiments/reproduce_numbers.py", "physweep/photo.py", "physweep/configs/photo_scenes.yaml",
              "physweep/configs/photo_assets.json", "experiments/v2_photo_control.py", "experiments/v2_photo_sweep.py",
              "experiments/v2_photo_window.py", "experiments/v2_style_compare.py", "physweep/prompts.py"]

_USED: dict[str, set] = collections.defaultdict(set)    # entry id -> input files
_CLIPS: dict[str, list] = collections.defaultdict(list)  # entry id -> clip keys aggregated
_CUR = [None]


class Missing(Exception):
    pass


def F(area: str, rel: str) -> str:
    """Path of an input file, recorded as used by the current entry."""
    p = os.path.join(DATA[area], rel)
    if not os.path.exists(p):
        raise Missing(f"{area}:{rel}")
    if _CUR[0]:
        _USED[_CUR[0]].add((area, rel))
    return p


def clips(keys):
    if _CUR[0]:
        _CLIPS[_CUR[0]].extend(keys)


@functools.lru_cache(None)
def _json(area, rel):
    with open(os.path.join(DATA[area], rel)) as f:
        return json.load(f)


def J(area, rel):
    F(area, rel)
    return _json(area, rel)


@functools.lru_cache(None)
def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pm():          # v1 metrics (the submitted paper's numbers were computed with this)
    return module(os.path.join(CODE_DIR, "physweep_metrics.py"), "physweep_metrics")


def m3():          # VERSION3 metrics (SDI, Holm, margin rule)
    import physweep.metrics_v3 as m
    return m


def r(x, d):
    return None if x is None or not np.isfinite(x) else round(float(x), d)


# =============================================================================
# v1 data (results_v1/, the submitted WACV paper)
# =============================================================================
MODELS_V1 = ["ltx", "cogvideox", "dynamicrafter"]
SYSTEMS_V1 = ["projectile", "pendulum_omega", "pendulum_zeta", "bouncing_ball", "spring_mass", "inclined_slide"]
PF = {"ltx": "e0_pilot.json", "cogvideox": "e0_pilot_cogvideox.json", "dynamicrafter": "e0_pilot_dynamicrafter.json"}
FRAME_BOUND = ["pendulum_omega", "pendulum_zeta", "spring_mass"]
SHORT = ["projectile", "inclined_slide", "bouncing_ball"]


def v1file(model, system):
    return PF[model] if system == "projectile" else f"e4_{system}_{model}.json"


def v1rows(model, system):
    f = v1file(model, system)
    out = []
    for x in J("v1", f)["rows"]:
        if "g_true" in x:
            x = dict(theta=x["g_true"], theta_hat=x["g_hat"], r2=x["r2"], split=x["split"], seed=x["seed"])
        out.append(dict(x, _key=f"{f}:{x['theta']}:{x['split']}:{x['seed']}"))
    return out


def ok(x, gate=0.8):
    return x["r2"] is not None and x["r2"] >= gate and x["theta_hat"] is not None and np.isfinite(x["theta_hat"])


def gated(rows, split=None):
    g = [x for x in rows if ok(x) and (split is None or x["split"] == split)]
    clips([x["_key"] for x in g])
    return g


def arr(rows, k):
    return np.array([x[k] for x in rows], float)


def coverage(model, system):
    rows = v1rows(model, system)
    ins = [x for x in rows if x["split"] == "in"]
    return 100.0 * len(gated(ins)) / len(ins)


def slope_ci(model, system):
    g = gated(v1rows(model, system), "in")
    return pm().bootstrap_ci(pm().faithfulness_slope, arr(g, "theta"), arr(g, "theta_hat"))


def pre_in(model, system):
    g = gated(v1rows(model, system), "in")
    return pm().pre(arr(g, "theta"), arr(g, "theta_hat"))


SLOPE_CELLS = [("ltx", "projectile"), ("ltx", "inclined_slide"), ("cogvideox", "projectile"),
               ("dynamicrafter", "projectile"), ("dynamicrafter", "inclined_slide")]
E2_PAIRS = [("ltx", "projectile"), ("ltx", "bouncing_ball"), ("ltx", "inclined_slide"), ("cogvideox", "projectile"),
            ("cogvideox", "bouncing_ball"), ("dynamicrafter", "projectile"), ("dynamicrafter", "bouncing_ball"),
            ("dynamicrafter", "inclined_slide")]


def slope_estimable(model, system):
    """The paper's rule for a slope cell (CLAUDE.md 0zf): >= 5 gated in-range clips and, for the
    bouncing ball, no fitter-degenerate e_hat > 1.5 (DynamiCrafter's 10.28 at e=0.9, seed 1)."""
    g = gated(v1rows(model, system), "in")
    return len(g) >= 5 and not (system == "bouncing_ball" and any(x["theta_hat"] > 1.5 for x in g))


@functools.lru_cache(None)
def e2_recomputed(model, system):
    e2 = module(os.path.join(CODE_DIR, "experiments", "e2_extrapolation.py"), "e2_extrapolation")
    rows = [{k: v for k, v in x.items() if k != "_key"} for x in v1rows(model, system)]
    return e2.analyze_pair(model, system, rows, e2.theta_edge_for(system, e2.load_config()))


def e2(model, system):
    v1rows(model, system)            # records the input file
    gated(v1rows(model, system), "out")
    return e2_recomputed(model, system)


def sdi(model, system):
    g = gated(v1rows(model, system), "out")
    return m3().seed_determination_index(arr(g, "seed"), arr(g, "theta_hat"))


def bootstrap_pairs():
    out = []
    for m in MODELS_V1:
        for s in SYSTEMS_V1:
            if s in FRAME_BOUND and m == "dynamicrafter":
                pass
            res = e2(m, s) if os.path.exists(os.path.join(DATA["v1"], v1file(m, s))) else {}
            if res.get("paired_bootstrap_PRE_out_minus_in"):
                out.append(((m, s), res["paired_bootstrap_PRE_out_minus_in"]))
    return out


def holm():
    pb = bootstrap_pairs()
    adj = m3().holm_adjust([b[3] for _, b in pb])
    return {k: a for (k, _), a in zip(pb, adj)}


def perm_p(model, system, n=10000, seed=0):
    """Label-permutation null for beta (recreated; VERSION3's own script was never saved).
    Two-sided p = share of |beta_perm| >= |beta_obs|. rng seed 0 reproduces the 2026-08-26 values."""
    g = gated(v1rows(model, system), "in")
    th, h = arr(g, "theta"), arr(g, "theta_hat")
    b = pm().faithfulness_slope(th, h)
    rng = np.random.default_rng(seed)
    bs = np.array([pm().faithfulness_slope(rng.permutation(th), h) for _ in range(n)])
    return float(np.mean(np.abs(bs) >= abs(b)))


def tost_p(model, system, eps=0.2):
    """TOST of beta against +-eps, SE backed out of the 95% bootstrap CI (normal approx.)."""
    b, lo, hi = slope_ci(model, system)
    se = (hi - lo) / (2 * 1.959963985)
    phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
    return max(1 - phi((b + eps) / se), 1 - phi((eps - b) / se))


def seed_stats(model, system, seed, split, gate=True, ddof=0):
    """Mean and std of one seed's theta_hat. The paper is not consistent: the CogVideoX seed
    clusters (+-0.03, +-0.2) match the sample std (ddof=1); the DynamiCrafter slide clusters
    (0.04, 0.13) match the population std (ddof=0)."""
    rows = [x for x in v1rows(model, system) if x["seed"] == seed and x["split"] == split]
    rows = gated(rows) if gate else rows
    if not gate:
        clips([x["_key"] for x in rows])
    v = arr(rows, "theta_hat")
    return float(np.mean(v)), float(np.std(v, ddof=ddof)), rows


def e3_rows(model):
    out = []
    for s in SYSTEMS_V1:
        f = f"e3_plausibility_default_{s}_{model}.json"
        for x in J("v1", f)["rows"]:
            if x.get("plausibility") is not None:
                out.append(x)
                clips([f"{f}:{os.path.basename(x['video_path'])}"])
    return out


def e3_corr(model):
    rows = e3_rows(model)
    return float(np.corrcoef(arr(rows, "r2"), arr(rows, "plausibility"))[0, 1])


def e3_clip(basename):
    for m in MODELS_V1:
        for x in e3_rows(m):
            if os.path.basename(x["video_path"]) == basename:
                return x
    raise KeyError(basename)


def e5b_slopes(model):
    b = J("v1", "e5bdef_ablation_comparison.json")[model]
    return [v["slope_in"] for k, v in b.items() if k != "default" and v.get("slope_in") is not None]


def v1_timed():
    """The 69 result files that log their own elapsed_seconds, with clip counts."""
    out = []
    for f in sorted(glob.glob(os.path.join(DATA["v1"], "*.json"))):
        d = _json("v1", os.path.basename(f))
        if not isinstance(d, dict) or "rows" not in d:
            continue
        s = d.get("summary") if isinstance(d.get("summary"), dict) else {}
        e = s.get("elapsed_seconds", d.get("elapsed_seconds"))
        if isinstance(e, (int, float)):
            F("v1", os.path.basename(f))
            out.append((os.path.basename(f), float(e), len(d["rows"])))
    return out


def v1_rate(model):
    t = [(e, n) for f, e, n in v1_timed() if model in f.replace("e4_generality", "")
         and (model != "ltx" or True) and _model_of(f) == model]
    return sum(e for e, _ in t) / sum(n for _, n in t)


def _model_of(f):
    for m in ["dynamicrafter", "cogvideox", "ltx"]:
        if m in f:
            return m


def v1_untimed_hours():
    tot = 0.0
    for m in ["cogvideox", "dynamicrafter"]:
        tot += len(J("v1", PF[m])["rows"]) * v1_rate(m)
    return tot / 3600


def vlm_hours():
    """VLM scoring window: first to last e3_plausibility_* write, frozen to provenance/ because
    file times do not survive an archive round trip."""
    t = J("prov", "v1_file_times.json")["e3_plausibility_default"]
    return (t["last_write_epoch"] - t["first_write_epoch"]) / 3600


def v1_gpu_hours():
    return sum(e for _, e, _ in v1_timed()) / 3600 + v1_untimed_hours() + vlm_hours()


def per_file_rate_range(model):
    v = [e / n for f, e, n in v1_timed() if _model_of(f) == model]
    return min(v), max(v)


# =============================================================================
# v2 data (results_v2/, runs/)
# =============================================================================
def recs(run, model, rescored=True):
    from physweep.runio import load_latest, raw_files
    d = os.path.join(DATA["runs"], run, model)
    if not os.path.isdir(d):
        raise Missing(f"runs:{run}/{model}")
    files = ["clips_rescored.jsonl"] if rescored and os.path.exists(os.path.join(d, "clips_rescored.jsonl")) \
        else [os.path.basename(p) for p in raw_files(d)]
    for f in files:
        F("runs", f"{run}/{model}/{f}")
    out = list(load_latest(d, prefer_rescored=rescored).values())
    clips([f"{run}/{model}/{x['clip_id']}" for x in out])
    return out


def run_models(run):
    d = os.path.join(DATA["runs"], run)
    if not os.path.isdir(d):
        raise Missing(f"runs:{run}")
    return sorted(m for m in os.listdir(d) if os.path.isdir(os.path.join(d, m)))


def valid(rs, **kw):
    return [x for x in rs if "error" not in x and x.get("label") == "valid"
            and all(x.get(k) == v for k, v in kw.items())]


def analysis(confirmed=False):
    return J("v2", "main_text_confirmed_analysis.json" if confirmed else "main_text_analysis.json")


def est_pairs(confirmed=False):
    return {k: v for k, v in analysis(confirmed)["results"].items() if v.get("beta_in_ci")}


def dec_pairs(confirmed=False):
    return {k: v["decomposition"] for k, v in analysis(confirmed)["results"].items() if v.get("decomposition")}


def n_sig(factor, confirmed=False, alpha=0.01):
    d = dec_pairs(confirmed)
    return sum(v["p_value"][factor] < alpha for v in d.values()), len(d)


def ball_valid():
    """Valid bouncing-ball clips of the main text-channel sweep (the analysis' rule: label valid, theta_hat set)."""
    return [x for m in run_models("main_text") for x in valid(recs("main_text", m), system="bouncing_ball")
            if x.get("theta_hat") is not None]


def ball_npeaks(cy):
    """Number of bounce peaks, found exactly as physweep/fits.fit_theta does for the bouncing ball."""
    h = float(np.max(cy)) - np.asarray(cy, float)
    n, rising, last = 0, False, h[0]
    for v in h[1:]:
        if rising and v < last:
            n += 1
            rising = False
        elif v > last:
            rising = True
        last = v
    return n


def median_by_theta(run, model, system):
    v = valid(recs(run, model), system=system)
    by = collections.defaultdict(list)
    for x in v:
        if x.get("theta_hat") is not None:
            by[x["theta"]].append(x["theta_hat"])
    return {t: float(np.median(h)) for t, h in sorted(by.items())}


def fisher_two_sided(a, b, c, d):
    """Two-sided Fisher exact test for [[a, b], [c, d]] (sum of tables no more likely than observed)."""
    n1, n2, k = a + b, c + d, a + c
    lg = lambda n, r_: math.lgamma(n + 1) - math.lgamma(r_ + 1) - math.lgamma(n - r_ + 1)
    p = lambda x: math.exp(lg(n1, x) + lg(n2, k - x) - lg(n1 + n2, k))
    obs = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, k - n2), min(k, n1) + 1) if p(x) <= obs * (1 + 1e-9)))


def api_valid_rate_tests():
    """Seeded vs API-mode valid rate per model x system, Fisher exact (recreated: the original
    test was not saved). Returns {pair: p}."""
    out = {}
    for m in run_models("api_text"):
        seeded, api = recs("main_text", m), recs("api_text", m)
        for s in SHORT:
            a = len(valid(seeded, system=s)); n = sum(1 for x in seeded if x.get("system") == s)
            c = len(valid(api, system=s)); n2 = sum(1 for x in api if x.get("system") == s)
            out[f"{m}/{s}"] = fisher_two_sided(a, n - a, c, n2 - c)
    return out


def ci_overlap_count():
    cmp_ = analysis()["compare_results"]
    main = analysis()["results"]
    pairs = [k for k in cmp_ if cmp_[k].get("beta_in_ci") and main.get(k, {}).get("beta_in_ci")]
    ov = sum(1 for k in pairs if not (main[k]["beta_in_ci"][1] < cmp_[k]["beta_in_ci"][0]
                                      or cmp_[k]["beta_in_ci"][1] < main[k]["beta_in_ci"][0]))
    return ov, len(pairs)


def gpu_hours_v2(run):
    gen = load = 0.0
    for m in run_models(run):
        for x in recs(run, m, rescored=False):
            gen += x.get("gen_seconds", 0) if "error" not in x else 0
        for f in glob.glob(os.path.join(DATA["runs"], run, m, "run_meta_shard*.json")):
            load += _json("runs", os.path.relpath(f, DATA["runs"])).get("load_seconds", 0)
            F("runs", os.path.relpath(f, DATA["runs"]))
    return (gen + load) / 3600


def label_changes(run):
    out = {}
    for m in run_models(run):
        rs = recs(run, m)
        out[m] = sum(1 for x in rs if "error" not in x and x.get("original_label") != x.get("label"))
    return out


def pilot_row(run, model):
    rs = [x for x in recs(run, model) if "error" not in x]
    lab = collections.Counter(x["label"] for x in rs)
    sec = st.median([x["gen_seconds"] for x in rs]) if rs else float("nan")
    return dict(done=len(rs), sec=sec, vram=max((x["peak_vram_gb"] or 0) for x in rs) if rs else float("nan"),
                lab=lab, conf=sum(x.get("second_tracker") == "confirmed" for x in rs), hours=sec * 304 / 3600)


def specs():
    from physweep.generators import MODEL_SPECS
    F("code", "physweep/generators.py")
    return MODEL_SPECS


def inj(kind, systems=("projectile", "bouncing_ball", "inclined_slide")):
    d = J("v2", "validity_injection.json")
    rows = [x for x in d["rows"] if x["kind"] == kind and x["system"] in systems]
    return rows


def inj_sum(kind, field, systems=("projectile", "bouncing_ball", "inclined_slide")):
    s = J("v2", "validity_injection.json")["summary"]
    return sum(s[f"{sy}/{kind}"][field] for sy in systems if f"{sy}/{kind}" in s)


def inj_median(kind, system, what):
    rows = [x for x in inj(kind, (system,)) if x["fit_ok"] and x["theta_hat"] is not None and np.isfinite(x["theta_hat"])]
    if what == "r2":
        return float(np.median([x["r2"] for x in rows]))
    return float(np.median([abs(x["theta_hat"] - x["theta"]) / abs(x["theta"]) for x in rows]))


def va(key):
    return J("v2", "validity_reanalysis.json")["summaries"][key]


def va_rows(**kw):
    return [x for x in J("v2", "validity_reanalysis.json")["rows"] if all(x.get(k) == v for k, v in kw.items())]


def pc(style, system=None):
    d = J("v2", "positive_control.json")["results"][style]
    return d["pooled"] if system is None else d["per_system"][system]


def dry(rel):
    from physweep.runio import load_latest
    d = os.path.join(DATA["v2"], "dryruns", rel)
    if not os.path.isdir(d):
        raise Missing(f"v2:dryruns/{rel}")
    for f in os.listdir(d):
        if f.endswith(".jsonl"):
            F("v2", f"dryruns/{rel}/{f}")
    return [x for x in load_latest(d).values() if "error" not in x]


def rel_errs(rows):
    return [abs(x["theta_hat"] - x["theta"]) / abs(x["theta"]) for x in rows if x.get("theta_hat") is not None]


def log_text(area, rel):
    with open(F(area, rel)) as f:
        return f.read()


def sdi_smoke():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        m3().smoke_test(verbose=True)
    F("code", "physweep/metrics_v3.py")
    vals = {}
    for line in buf.getvalue().splitlines():
        mm = re.search(r"SDI (?:~ 0 on a faithful|~ 1 on a seed-locked|stays low on pure noise|stays low on a single).*SDI=([0-9.]+)", line)
        if mm:
            key = ("faithful" if "faithful" in line else "seedlock" if "seed-locked" in line
                   else "noise" if "noise" in line else "default")
            vals[key] = float(mm.group(1))
    return vals


def cfg():
    import yaml
    with open(F("code", "physweep/configs/systems.yaml")) as f:
        return yaml.safe_load(f)


def grid(key):
    s = cfg()["systems"][key]
    return (sorted(float(x) for x in s["in_range"]), sorted(float(x) for x in s["out_of_range"]))


def render_bit_identical():
    """minimal style of REVISION's renderer == the original 4-ICLR/physweep/render.py, all five simulators."""
    new = module(os.path.join(CODE_DIR, "physweep", "render.py"), "render_new")
    old = module(F("rev", "../physweep/render.py"), "render_old")
    calls = [("simulate_projectile", dict(g=9.8)), ("simulate_damped_pendulum", dict(omega=3, zeta=0.05)),
             ("simulate_bouncing_ball", dict(e=0.8)), ("simulate_spring_mass", dict(k=40)),
             ("simulate_inclined_slide", dict(mu=0.2))]
    for name, kw in calls:
        for seed in range(3):
            a = getattr(new, name)(seed=seed, style="minimal", **kw)[0]
            b = getattr(old, name)(seed=seed, **kw)[0]
            if not np.array_equal(a, b):
                return False
    return True


# =============================================================================
# Registry
# =============================================================================
@dataclass
class Num:
    id: str
    doc: str
    anchor: str
    printed: object
    fn: object
    src: str
    how: str
    kind: str = "num"     # num | int | frac | claim | set | ge | le | lt | approx | qual | unarchived | external
    note: str = ""
    tol: float | None = None


REG: list[Num] = []
WORDS = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eighteen=18)


def add(doc, anchor, printed, fn, src, how, kind="num", note="", tol=None, id=None):
    stem = "ivc" if doc.startswith("paper_ivc/") else os.path.splitext(os.path.basename(doc))[0]   # paper/ and
    i = id or f"{stem}:{len([x for x in REG if x.doc == doc]) + 1:03d}"                       # paper_ivc/ both have main.tex
    REG.append(Num(i, doc, anchor, printed, fn, src, how, kind, note, tol))


MAIN, APPX = "paper/main.tex", "paper/appendix.tex"
PERM_NOTE = ("superseded: computed with the earlier unrestricted permutation test; since 2026-12-08 the "
             "decomposition permutes each factor within the cells of the other two (LOG.md, method audit V-Y)")
S = {i: f"results_v2/STEP{i}_REPORT.md" for i in range(1, 7)}
NAME = {"ltx": "LTX-Video", "cogvideox": "CogVideoX", "dynamicrafter": "DynamiCrafter"}
SYS = {"projectile": "projectile", "bouncing_ball": "bouncing ball", "inclined_slide": "inclined slide"}
E6 = lambda: J("v1", "e6_negative_control.json")["overall"]
E6SRC = "results_v1/e6_negative_control.json:overall (203 simulator clips, 6 axes, in+out)"
E6HOW = "experiments/e6_negative_control.py (stored field)"
V1HOW = "recomputed from rows: physweep_metrics.bootstrap_ci(faithfulness_slope) on gated (R2>=0.8) in-range clips"


def build_main():
    # ---- Figure 1 ---------------------------------------------------------
    add(MAIN, r"(simulator video) $\beta{=}1.0001$", "1.0001", lambda: E6()["slope_in"][0], E6SRC, E6HOW)
    add(MAIN, r"seed A: $11.4\pm0.03$", "11.4", lambda: abs(seed_stats("cogvideox", "projectile", 0, "in")[0]),
        "results_v1/e0_pilot_cogvideox.json rows, seed 0, in-range, gated", "|mean g_hat|")
    add(MAIN, r"seed A: $11.4\pm0.03$", "0.03", lambda: seed_stats("cogvideox", "projectile", 0, "in", ddof=1)[1],
        "same clips", "sample std (ddof=1)")
    add(MAIN, r"seed B: $7.1\pm0.2$", "7.1", lambda: abs(seed_stats("cogvideox", "projectile", 4, "in")[0]),
        "results_v1/e0_pilot_cogvideox.json rows, seed 4, in-range, gated", "|mean g_hat|")
    add(MAIN, r"seed B: $7.1\pm0.2$", "0.2", lambda: seed_stats("cogvideox", "projectile", 4, "in", ddof=1)[1],
        "same clips", "sample std (ddof=1) = 0.198")
    add(MAIN, r"{$80\%$ of clips trackable", "80", lambda: coverage("cogvideox", "projectile"),
        "results_v1/e0_pilot_cogvideox.json, in-range rows", "100 x gated / all in-range (20/25)")
    add(MAIN, r"in $[0.97,1.00]$};", "[0.97,1.00]",
        lambda: all(0.965 <= x["theta_hat"] < 1.005 for x in gated(v1rows("dynamicrafter", "bouncing_ball"), "in")
                    if x["theta_hat"] < 1.5),
        "results_v1/e4_bouncing_ball_dynamicrafter.json, gated in-range, excluding the e_hat=10.28 outlier",
        "all values round into [0.97, 1.00]", kind="claim")
    add(MAIN, r"{$25.0\%$ trackable, clip fit $R^2{=}1.000$", "25.0", lambda: coverage("dynamicrafter", "bouncing_ball"),
        "results_v1/e4_bouncing_ball_dynamicrafter.json, in-range rows", "100 x 5/20")
    add(MAIN, r"{$25.0\%$ trackable, clip fit $R^2{=}1.000$", "1.000",
        lambda: min(x["r2"] for x in gated(v1rows("dynamicrafter", "bouncing_ball"), "in") if x["theta_hat"] < 1.5),
        "same file, the 4 plotted clips (seed 4)", "min R2 of the plotted clips")
    add(MAIN, r"slope $1.0001$. Each point", "1.0001", lambda: E6()["slope_in"][0], E6SRC, E6HOW)
    add(MAIN, r"$g$ ($80\%$ trackable in-range)", "80", lambda: coverage("cogvideox", "projectile"),
        "results_v1/e0_pilot_cogvideox.json", "100 x 20/25")
    add(MAIN, r"quality that rules out a tracking artifact ($25.0\%$", "25.0",
        lambda: coverage("dynamicrafter", "bouncing_ball"), "results_v1/e4_bouncing_ball_dynamicrafter.json", "100 x 5/20")
    add(MAIN, r"one fitter-degenerate outlier, $\hat e>1$", "one",
        lambda: sum(x["theta_hat"] > 1.5 for x in gated(v1rows("dynamicrafter", "bouncing_ball"), "in")),
        "same file", "count of gated in-range e_hat > 1.5 (10.28, seed 1, e=0.9)", kind="int",
        note="Two other plotted values (1.002) are also slightly above 1; only the degenerate one is excluded.")
    # ---- Section 4 --------------------------------------------------------
    add(MAIN, r"(our rule uses $\tau=0.1$;", "0.1",
        lambda: __import__("inspect").signature(m3().select_mechanism).parameters["min_loo_r2"].default,
        "code/physweep/metrics_v3.py select_mechanism(min_loo_r2=0.1)", "code default",
        note="Table 3's labels were computed with v1 physweep_metrics.select_mechanism, which has no margin; "
             "all 8 pairs are 'neither' under both rules (see entry 'tau-relabel').")
    add(MAIN, r"(our rule uses $\tau=0.1$;", "all 8 neither under tau=0.1",
        lambda: all(m3().select_mechanism(np.array(e2(m, s)["theta_out"]), np.array(e2(m, s)["hat_out"]),
                                          e2(m, s)["theta_edge"]).label == "neither" for m, s in E2_PAIRS),
        "the 8 adjudicated pairs' out-of-range data", "metrics_v3.select_mechanism on each", kind="claim", id="tau-relabel")
    sm = lambda k: (lambda: sdi_smoke()[k])
    add(MAIN, r"returns $\mathrm{SDI}=0.999$ for a seed-locked", "0.999", sm("seedlock"),
        "code/physweep/metrics_v3.py smoke_test() synthetic data", "smoke_test(verbose=True), parsed")
    add(MAIN, r"returns $\mathrm{SDI}=0.999$ for a seed-locked", "0.000", sm("faithful"), "same", "faithful generator")
    add(MAIN, r"faithful, $0.000$ pure noise and $0.060$ single", "0.000", sm("noise"), "same", "pure noise")
    add(MAIN, r"faithful, $0.000$ pure noise and $0.060$ single", "0.060", sm("default"), "same", "single global default")
    # ---- Table 1 grids ----------------------------------------------------
    for anchor, key, printed in [
        (r"Projectile      & $g$", "projectile", ([5, 7, 9.8, 12, 15], [1.6, 3, 20, 25])),
        (r"Damped pendulum & $\omega$", "damped_pendulum_omega", ([2, 3, 4, 5], [8, 12])),
        (r"& $\zeta$  & envelope decay", "damped_pendulum_zeta", ([.02, .05, .1], [.3, .6, .9])),
        (r"Bouncing ball   & $e$", "bouncing_ball", ([.6, .7, .8, .9], [.2, .35, .97])),
        (r"Spring--mass    & $k$", "spring_mass", ([20, 40, 60, 80], [5, 10, 200, 400])),
        (r"Inclined slide  & $\mu$", "inclined_slide", ([.1, .2, .3, .4], [.01, .7, 1.0]))]:
        add(MAIN, anchor, (sorted(map(float, printed[0])), sorted(map(float, printed[1]))), (lambda k=key: grid(k)),
            f"code/physweep/configs/systems.yaml:{key}", "in-range / out-of-range lists", kind="set")
    # ---- Pipeline / compute -----------------------------------------------
    add(MAIN, r"inference-only, run on a shared NVIDIA A100-SXM4 (40\,GB)", "40", None,
        "CLAUDE.md §6 (Vast.ai A100-SXM4-40GB, Jul 2026 runs E0/E1/E4/E6/E7)", "hardware record", kind="unarchived",
        note="Only partly true: the Aug 2026 v1 runs (E2 gap-fill, E3/E5, E8, E10) ran on Panther, whose gpu-A100 "
             "nodes are 'NVIDIA A100 80GB PCIe' (from v2 run_meta). v1 jobs did not log the GPU.")
    add(MAIN, r"consumer GPU (CogVideoX's $25.3$\,GB peak", "25.3", None,
        "CLAUDE.md §5, E0 CogVideoX entry (2026-07-04, Vast.ai)", "torch.cuda.max_memory_allocated, not logged to a file",
        kind="unarchived")
    add(MAIN, r"budget), for an estimated $\sim\!57$ total GPU-hours", "57", v1_gpu_hours,
        "the 69 results_v1 files with elapsed_seconds + E0 pilot row counts + provenance/v1_file_times.json",
        "54.4 h logged + 2.6 h (95 untimed clips x per-model s/clip) + VLM window", kind="approx", tol=0.5)
    # ---- Table 2 (coverage) -----------------------------------------------
    for anchor, model, cells in [(r"LTX-Video      & \tkb{20}", "ltx", ["20", "35", "5"]),
                                 (r"CogVideoX      & \tkb{80}", "cogvideox", ["80", r"\tzero", "5"]),
                                 (r"DynamiCrafter  & \tkb{64}", "dynamicrafter", ["64", "80", "25"])]:
        for s, p in zip(SHORT, cells):
            add(MAIN, anchor, "0" if p == r"\tzero" else p, (lambda m=model, s=s: coverage(m, s)),
                f"results_v1/{v1file(model, s)}, in-range rows", "100 x gated(R2>=0.8) / in-range clips",
                note="printed as \\tzero (gray)" if p == r"\tzero" else "")
    add(MAIN, r"inclined slide), and \textbf{bold} marks the five cells", "five",
        lambda: sum(slope_estimable(m, s) for m in MODELS_V1 for s in SHORT),
        "the 9 coverage cells", "count of cells with >=5 gated in-range clips and no degenerate e_hat", kind="int")
    # ---- Results ------------------------------------------------------------
    add(MAIN, r"tracker and fitter, pooled across all six axes and both splits ($203$", "203",
        lambda: E6()["n_rows"], E6SRC, E6HOW, kind="int")
    for p, k, i in [("0.0031", "PRE_in", 0), ("0.0019", "PRE_in", 1), ("0.0045", "PRE_in", 2)]:
        add(MAIN, r"measurements), give $\PRE(S_\text{in}) = 0.0031$", p, (lambda k=k, i=i: E6()[k][i]), E6SRC, E6HOW)
    for p, k, i in [("1.0001", "slope_in", 0), ("1.00008", "slope_in", 1), ("1.00023", "slope_in", 2)]:
        add(MAIN, r"slope $\beta = 1.0001$ (CI $[1.00008, 1.00023]$)", p, (lambda k=k, i=i: E6()[k][i]), E6SRC, E6HOW)
    add(MAIN, r"slope $\beta = 1.0001$ (CI $[1.00008, 1.00023]$)", "0.986", lambda: E6()["mean_fit_r2"], E6SRC, E6HOW)
    add(MAIN, r"all; trackability never exceeds $80\%$ there", "80",
        lambda: max(coverage(m, s) for m in MODELS_V1 for s in SHORT), "the 9 coverage cells", "max")
    add(MAIN, r"all; trackability never exceeds $80\%$ there", "nine",
        lambda: sum(coverage(m, s) == 0 for m in MODELS_V1 for s in FRAME_BOUND), "9 frame-bound cells",
        "count of 0% cells", kind="int")
    add(MAIN, r"architectural $0\%$ (Section~\ref{sec:limitations}), so ten of all", "ten",
        lambda: sum(coverage(m, s) == 0 for m in MODELS_V1 for s in SYSTEMS_V1), "all 18 model-axis pairs",
        "count of 0% in-range trackability", kind="int")
    add(MAIN, r"Only five cells support a slope estimate", "five",
        lambda: sum(slope_estimable(m, s) for m in MODELS_V1 for s in SHORT), "the 9 coverage cells",
        "slope-estimable rule", kind="int")
    slope_lines = {("ltx", "projectile"): (r"$-0.015$ [$-0.090$, $0.039$] and inclined slide", ["-0.015", "-0.090", "0.039"]),
                   ("ltx", "inclined_slide"): (None, ["-0.464", "-1.751", "1.097"]),
                   ("cogvideox", "projectile"): (r"CogVideoX projectile $0.070$ [$-0.168$, $0.305$];", ["0.070", "-0.168", "0.305"]),
                   ("dynamicrafter", "projectile"): (r"DynamiCrafter projectile $-0.025$ [$-0.466$, $0.480$]", ["-0.025", "-0.466", "0.480"]),
                   ("dynamicrafter", "inclined_slide"): (r"$0.521$ [$-6.185$, $6.850$]$^{\dagger}$", ["0.521", "-6.185", "6.850"])}
    for (m, s), (anchor, vals) in slope_lines.items():
        for i, p in enumerate(vals):
            a = anchor
            if (m, s) == ("ltx", "inclined_slide"):
                a = r"$-0.015$ [$-0.090$, $0.039$] and inclined slide" if i < 2 else r"$1.097$]$^{\dagger}$; CogVideoX"
            add(MAIN, a, p, (lambda m=m, s=s, i=i: slope_ci(m, s)[i]), f"results_v1/{v1file(m, s)}, gated in-range",
                V1HOW, note="also stored in e1_faithfulness.json / summary.slope_*")
    add(MAIN, r"contain $\beta=1$, showing lack of power", "the two dagger CIs contain 1",
        lambda: all(slope_ci(m, s)[1] <= 1 <= slope_ci(m, s)[2] for m, s in [("ltx", "inclined_slide"),
                                                                              ("dynamicrafter", "inclined_slide")]),
        "the two inclined-slide cells", "CI contains 1", kind="claim")
    add(MAIN, r"count them as evidence for the null; the remaining three are inconsistent", "three CIs exclude 1",
        lambda: all(not (slope_ci(m, s)[1] <= 1 <= slope_ci(m, s)[2]) for m, s in SLOPE_CELLS if s == "projectile"),
        "the three projectile cells", "CI excludes 1", kind="claim")
    for m, p in [("ltx", "0.853"), ("cogvideox", "2.016"), ("dynamicrafter", "0.781")]:
        add(MAIN, r"the projectile cells ($\PRE(S_\text{in})=0.853$, $2.016$, $0.781$ for", p,
            (lambda m=m: pre_in(m, "projectile")), f"results_v1/{PF[m]}, gated in-range",
            "physweep_metrics.pre (delta=0.05) recomputed from rows")
    add(MAIN, r"against $0.0031$ for the positive", "0.0031", lambda: E6()["PRE_in"][0], E6SRC, E6HOW)
    for m, k, p in [("ltx", "LTX-Video", "-0.268"), ("cogvideox", "CogVideoX-5B-I2V", "0.046")]:
        add(MAIN, r"projectile sweep is $-0.268$ (LTX-Video) and $0.046$ (CogVideoX)", p,
            (lambda k=k: J("v1", "e1_faithfulness.json")[k]["spearman_rho_full_grid"]),
            "results_v1/e1_faithfulness.json:<model>.spearman_rho_full_grid", "experiments/e1_faithfulness.py (stored)",
            note="Computed when e0_pilot.json had 40 rows; it now has 55 (out-of-range gap-fill), see 'rho-now'.")
    add(MAIN, r"projectile sweep is $-0.268$ (LTX-Video) and $0.046$ (CogVideoX)", "-0.268",
        lambda: pm().spearman_rho(arr(gated(v1rows("ltx", "projectile")), "theta"), arr(gated(v1rows("ltx", "projectile")), "theta_hat")),
        "results_v1/e0_pilot.json, all gated rows NOW (55-row file)", "physweep_metrics.spearman_rho on gated in+out",
        id="rho-now", kind="qual",
        note="Drift indicator: the file gained 15 out-of-range rows after E1 was computed, so today's value differs.")
    add(MAIN, r"on CogVideoX one seed gives $\hat g \approx -11.4 \pm 0.03$", "-11.4",
        lambda: seed_stats("cogvideox", "projectile", 0, "in")[0], "e0_pilot_cogvideox.json seed 0 in-range gated", "mean")
    add(MAIN, r"on CogVideoX one seed gives $\hat g \approx -11.4 \pm 0.03$", "0.03",
        lambda: seed_stats("cogvideox", "projectile", 0, "in", ddof=1)[1], "same", "sample std")
    add(MAIN, r"and another gives $-7.1\pm0.2$", "-7.1", lambda: seed_stats("cogvideox", "projectile", 4, "in")[0],
        "seed 4", "mean")
    add(MAIN, r"and another gives $-7.1\pm0.2$", "0.2", lambda: seed_stats("cogvideox", "projectile", 4, "in", ddof=1)[1],
        "seed 4", "sample std")
    add(MAIN, r"(\autoref{fig:teaser}), reproducing out-of-range on the same seeds", "reproducing out-of-range",
        lambda: "; ".join(f"seed {z}: in {seed_stats('cogvideox', 'projectile', z, 'in')[0]:.2f}, out "
                          + ", ".join(f"{x['theta_hat']:.2f}" for x in seed_stats('cogvideox', 'projectile', z, 'out')[2])
                          for z in (0, 4)),
        "e0_pilot_cogvideox.json seeds 0 and 4, gated", "per-seed values", kind="qual")
    disp = lambda: [seed_stats("cogvideox", "projectile", 0, "in", ddof=1)[1], seed_stats("cogvideox", "projectile", 4, "in", ddof=1)[1],
                    seed_stats("dynamicrafter", "inclined_slide", 0, "in")[1],
                    seed_stats("dynamicrafter", "inclined_slide", 0, "out", gate=False)[1],
                    seed_stats("dynamicrafter", "inclined_slide", 3, "in")[1]]
    add(MAIN, r"not tight. They are not (within-seed dispersion $0.03$--$0.13$,", "0.03", lambda: min(disp()),
        "the clusters the paper names: CogVideoX proj seeds 0, 4; DynamiCrafter slide seed 0 (in, out) and 3",
        "min within-seed std")
    add(MAIN, r"not tight. They are not (within-seed dispersion $0.03$--$0.13$,", "0.13", lambda: max(disp()),
        "same clusters", "max within-seed std",
        note="The paper's own seed B (CogVideoX seed 4) has sample std 0.198, reported as 7.1 +- 0.2 two paragraphs up.")
    add(MAIN, r"individual-clip fit $R^2$ up to $1.000$", "1.000",
        lambda: max(x["r2"] for m, s in [("cogvideox", "projectile"), ("dynamicrafter", "inclined_slide"),
                                         ("dynamicrafter", "bouncing_ball")] for x in gated(v1rows(m, s))),
        "gated clips of the seed-locked pairs", "max R2")
    add(MAIN, r"failure generalizes, with four of its five remaining axes below $6\%$", "four",
        lambda: sum(coverage("ltx", s) < 6 for s in SYSTEMS_V1 if s != "projectile"), "LTX-Video, 5 non-projectile axes",
        "count with in-range trackability < 6%", kind="int")
    add(MAIN, r"restitution in $[0.97,1.00]$ regardless of the request", "[0.97,1.00]",
        lambda: all(0.965 <= x["theta_hat"] < 1.005 for x in gated(v1rows("cogvideox", "bouncing_ball"))),
        "results_v1/e4_bouncing_ball_cogvideox.json, all gated clips (1 in, 9 out)", "all in range", kind="claim")
    add(MAIN, r"($\hat e = 0.99$--$1.00$ across the full grid, individual-clip", "0.99",
        lambda: min(x["theta_hat"] for x in gated(v1rows("dynamicrafter", "bouncing_ball"), "in") if x["theta_hat"] < 1.5),
        "e4_bouncing_ball_dynamicrafter.json gated in-range (seed 4, outlier excluded)", "min")
    add(MAIN, r"($\hat e = 0.99$--$1.00$ across the full grid, individual-clip", "1.00",
        lambda: max(x["theta_hat"] for x in gated(v1rows("dynamicrafter", "bouncing_ball"), "in") if x["theta_hat"] < 1.5),
        "same", "max")
    add(MAIN, r"$R^2=1.000$): two architectures landing", "1.000",
        lambda: min(x["r2"] for x in gated(v1rows("dynamicrafter", "bouncing_ball"), "in") if x["theta_hat"] < 1.5),
        "same 4 clips", "min R2")
    add(MAIN, r"behavior. Three of DynamiCrafter's axes", "Three",
        lambda: sum(coverage("dynamicrafter", s) == 0 for s in FRAME_BOUND), "DynamiCrafter frame-bound axes", "count 0%",
        kind="int")
    add(MAIN, r"are separately bounded by its fixed $16$-frame output", "16",
        lambda: J("v1", "e0_pilot_dynamicrafter.json")["n_frames"], "results_v1/e0_pilot_dynamicrafter.json:n_frames",
        "stored config", kind="int")
    add(MAIN, r"$\hat\mu\approx1.80$ across the whole grid", "1.80",
        lambda: float(np.mean([x["theta_hat"] for x in v1rows("dynamicrafter", "inclined_slide") if x["seed"] == 3])),
        "e4_inclined_slide_dynamicrafter.json, seed 3, all 7 grid values", "mean over the whole grid", kind="approx", tol=0.05,
        note="In-range mean is 1.80; out-of-range values are 1.52, 1.60, 1.68, so 'across the whole grid' overstates it.")
    add(MAIN, r"clusters, $\hat\mu\approx4.7$ ($\mathrm{std}=0.04$) in-range", "4.7",
        lambda: seed_stats("dynamicrafter", "inclined_slide", 0, "in")[0], "seed 0 in-range gated", "mean")
    add(MAIN, r"clusters, $\hat\mu\approx4.7$ ($\mathrm{std}=0.04$) in-range", "0.04",
        lambda: seed_stats("dynamicrafter", "inclined_slide", 0, "in")[1], "same", "std")
    add(MAIN, r"clusters, $\hat\mu\approx4.7$ ($\mathrm{std}=0.04$) in-range", "7.6",
        lambda: seed_stats("dynamicrafter", "inclined_slide", 0, "out", gate=False)[0], "seed 0 out-of-range, UNGATED",
        "mean", note="These 3 clips have R2 0.786-0.797, i.e. below the paper's own 0.8 gate.")
    add(MAIN, r"($\mathrm{std}=0.13$) out-of-range", "0.13",
        lambda: seed_stats("dynamicrafter", "inclined_slide", 0, "out", gate=False)[1], "same", "std")
    add(MAIN, r"points, yielding \textbf{8 of 18} pairs", "8",
        lambda: sum(e2(m, s).get("status") == "adjudicated" for m in MODELS_V1 for s in SYSTEMS_V1),
        "all 18 pairs", "experiments/e2_extrapolation.analyze_pair recomputed", kind="int")
    add(MAIN, r"$\mathrm{SDI}$ says so. The paired-bootstrap test is computable for six", "six",
        lambda: len(bootstrap_pairs()), "adjudicated pairs with >=2 gated in-range clips", "count", kind="int")
    add(MAIN, r"pairs and exactly two intervals exclude zero", "two",
        lambda: sum(not (b[1] <= 0 <= b[2]) for _, b in bootstrap_pairs()), "the six bootstrap CIs", "count", kind="int")
    add(MAIN, r"(adjusted $p=0.033$; every", "0.033", lambda: holm()[("cogvideox", "projectile")],
        "the six one-sided paired-bootstrap p-values", "metrics_v3.holm_adjust")
    add(MAIN, r"other pair's adjusted $p\ge0.53$", "0.53",
        lambda: min(v for k, v in holm().items() if k != ("cogvideox", "projectile")), "same", "min of the other five",
        kind="ge")
    add(MAIN, r"other pair's adjusted $p\ge0.53$). Ten pairs", "Ten",
        lambda: sum(e2(m, s).get("status") != "adjudicated" for m in MODELS_V1 for s in SYSTEMS_V1), "all 18 pairs",
        "count", kind="int")
    add(MAIN, r"other pair's adjusted $p\ge0.53$). Ten pairs stay unadjudicated: three hit", "three",
        lambda: sum(e2("dynamicrafter", s).get("status") != "adjudicated" for s in FRAME_BOUND), "DynamiCrafter frame-bound",
        "count", kind="int")
    add(MAIN, r"the other seven a near-zero gated yield", "seven",
        lambda: sum(e2(m, s).get("status") != "adjudicated" for m in ["ltx", "cogvideox"] for s in SYSTEMS_V1),
        "LTX-Video and CogVideoX unadjudicated", "count", kind="int")
    # ---- Table 3 ------------------------------------------------------------
    t3 = {("ltx", "projectile"): (r"LTX-Video     & projectile     & $7$", ["7", "0.985", "-0.33", "2.73", "1.000", "-4.0", "0.995"]),
          ("ltx", "bouncing_ball"): (r"LTX-Video     & bouncing ball  & $4$", ["4", None, None, None, "1.000", "-9.8", "0.985"]),
          ("ltx", "inclined_slide"): (r"LTX-Video     & inclined slide & $4$", ["4", "0.264", "-0.51", "1.00", "0.514", "-11.3", "0.511"]),
          ("cogvideox", "projectile"): (r"CogVideoX     & projectile     & $12$", ["12", "1.068", "0.27", "1.89", "0.974", "-47.9", "0.919"]),
          ("cogvideox", "bouncing_ball"): (r"CogVideoX     & bouncing ball  & $9$", ["9", None, None, None, "0.999", "-100.4", "0.997"]),
          ("dynamicrafter", "projectile"): (r"DynamiCrafter & projectile     & $17$", ["17", "0.050", "-0.22", "0.34", "0.988", "-22.2", "0.343"]),
          ("dynamicrafter", "bouncing_ball"): (r"DynamiCrafter & bouncing ball  & $6$", ["6", "-0.761", "-2.74", "0.34", "0.223", "-0.6", "0.997"]),
          ("dynamicrafter", "inclined_slide"): (r"DynamiCrafter & inclined slide & $20$", ["20", "-0.939", "-1.57", "-0.35", "1.000", "-16.0", "0.176"])}
    cols = [("n_out", lambda m, s: e2(m, s)["n_gated_out"], "int"),
            ("EG", lambda m, s: e2(m, s)["extrapolation_gap"], "num"),
            ("EG CI lo", lambda m, s: e2(m, s)["paired_bootstrap_PRE_out_minus_in"][1], "num"),
            ("EG CI hi", lambda m, s: e2(m, s)["paired_bootstrap_PRE_out_minus_in"][2], "num"),
            ("PRI", lambda m, s: e2(m, s)["select_mechanism_theta0_free"]["PRI"], "num"),
            ("dAIC", lambda m, s: e2(m, s)["select_mechanism_theta0_free"]["dAIC"], "num"),
            ("SDI", lambda m, s: sdi(m, s), "num")]
    for (m, s), (anchor, vals) in t3.items():
        for (cname, fn, kind), p in zip(cols, vals):
            if p is None:
                continue
            add(MAIN, anchor, p, (lambda fn=fn, m=m, s=s: fn(m, s)),
                f"results_v1/{v1file(m, s)}, gated (R2>=0.8)",
                "metrics_v3.seed_determination_index on gated out-of-range clips (recreated Tier-0)" if cname == "SDI"
                else f"experiments/e2_extrapolation.analyze_pair recomputed from rows ({cname}); stored in e2_extrapolation.json",
                kind=kind)
        add(MAIN, anchor, "neither", (lambda m=m, s=s: e2(m, s)["select_mechanism_theta0_free"]["selected"] == "neither"),
            f"results_v1/{v1file(m, s)}", "v1 select_mechanism label", kind="claim")
    add(MAIN, r"$^{*}$Excludes zero in the hypothesized direction ($p=0.0055$)", "0.0055",
        lambda: e2("cogvideox", "projectile")["paired_bootstrap_PRE_out_minus_in"][3], "CogVideoX projectile",
        "one-sided paired-bootstrap p (2000 draws)")
    # ---- Plausibility rater ----------------------------------------------
    add(MAIN, r"rated all $630$ saved generality clips", "630", lambda: sum(len(e3_rows(m)) for m in MODELS_V1),
        "results_v1/e3_plausibility_default_*_*.json (18 files)", "rows with a plausibility score", kind="int")
    add(MAIN, r"Pooled mean $P$ is low for every model (LTX-Video $2.20$,", "2.20",
        lambda: float(np.mean(arr(e3_rows("ltx"), "plausibility"))), "6 LTX-Video files, 210 rows", "mean")
    add(MAIN, r"DynamiCrafter $1.76$, CogVideoX $1.26$), which looks", "1.76",
        lambda: float(np.mean(arr(e3_rows("dynamicrafter"), "plausibility"))), "210 rows", "mean")
    add(MAIN, r"DynamiCrafter $1.76$, CogVideoX $1.26$), which looks", "1.26",
        lambda: float(np.mean(arr(e3_rows("cogvideox"), "plausibility"))), "210 rows", "mean")
    add(MAIN, r"it never assigned a $4$", "no score of 4",
        lambda: all(x["plausibility"] != 4 for m in MODELS_V1 for x in e3_rows(m)), "all 630 rows", "no 4", kind="claim")
    add(MAIN, r"are bimodal ($1$ or $5$, never $2$--$4$)", "CogVideoX scores only 1 or 5",
        lambda: set(arr(e3_rows("cogvideox"), "plausibility")) <= {1.0, 5.0}, "the 210 CogVideoX rows",
        "set of scores", kind="claim",
        note="Actual counts: 1 x191, 3 x11, 5 x8. Eleven CogVideoX clips scored 3.")
    for m, p, anchor in [("ltx", "0.075", r"the correlation between tracker fit $R^2$ and $P$ is $0.075$,"),
                         ("dynamicrafter", "0.019", r"$0.019$ and $-0.164$ respectively"),
                         ("cogvideox", "-0.164", r"$0.019$ and $-0.164$ respectively")]:
        add(MAIN, anchor, p, (lambda m=m: e3_corr(m)), f"the 210 {NAME[m]} rows",
            "np.corrcoef(r2, plausibility)", note="'respectively' maps the three values to LTX-Video, DynamiCrafter, "
            "CogVideoX; the data give LTX-Video 0.019, DynamiCrafter -0.164, CogVideoX 0.075.")
    add(MAIN, r"collapses into texture noise ($R^2=0.48$)", "0.48",
        lambda: e3_clip("cogvideox_projectile_seed4_34.mp4")["r2"], "cogvideox_projectile_seed4_34.mp4 (theta=3)", "r2")
    add(MAIN, r"scored $5/5$ while a cleanly tracked LTX-Video fall ($R^2=0.99$)", "5",
        lambda: e3_clip("cogvideox_projectile_seed4_34.mp4")["plausibility"], "same clip", "plausibility", kind="int")
    add(MAIN, r"scored $5/5$ while a cleanly tracked LTX-Video fall ($R^2=0.99$)", "0.99",
        lambda: e3_clip("ltx_projectile_seed3_3.mp4")["r2"], "ltx_projectile_seed3_3.mp4 (theta=5)", "r2")
    add(MAIN, r"$1/5$ (truncation, parsing failure", "1",
        lambda: e3_clip("ltx_projectile_seed3_3.mp4")["plausibility"], "same clip", "plausibility", kind="int")
    # ---- Nuisance parameters -----------------------------------------------
    add(MAIN, r"projectile $r=0.984$, inclined slide $r=0.997$)", "0.984",
        lambda: J("v1", "e5a_cotracker_comparison.json")["projectile_ltx"]["summary"]["corr_blob_cotracker_theta_hat"],
        "results_v1/e5a_cotracker_comparison.json:projectile_ltx", "experiments/e5a_cotracker_analysis.py (stored)")
    add(MAIN, r"projectile $r=0.984$, inclined slide $r=0.997$)", "0.997",
        lambda: J("v1", "e5a_cotracker_comparison.json")["inclined_slide_ltx"]["summary"]["corr_blob_cotracker_theta_hat"],
        "…:inclined_slide_ltx", "stored")
    fam = lambda pre: (lambda: sum(k.startswith(pre) for k in J("v1", "e5bdef_ablation_comparison.json")["ltx"]))
    add(MAIN, r"Across five disk-size and frame-rate rescalings, four guidance values, two", "five", fam("scale"),
        "results_v1/e5bdef_ablation_comparison.json:ltx", "count of scale variants", kind="int")
    add(MAIN, r"Across five disk-size and frame-rate rescalings, four guidance values, two", "four", fam("cfg"),
        "same", "count of cfg variants", kind="int")
    add(MAIN, r"Across five disk-size and frame-rate rescalings, four guidance values, two", "two", fam("prompt"),
        "same", "count of prompt variants", kind="int")
    add(MAIN, r"prompt templates and two conditioning resolutions", "two", fam("res"), "same", "count of res variants",
        kind="int")
    add(MAIN, r"(LTX-Video $-0.26$ to $+1.38$ over 13", "-0.26", lambda: min(e5b_slopes("ltx")), "LTX-Video, 13 variants",
        "min slope_in (experiments/e5bdef_ablation_analysis.py, stored)")
    add(MAIN, r"(LTX-Video $-0.26$ to $+1.38$ over 13", "1.38", lambda: max(e5b_slopes("ltx")), "same", "max")
    add(MAIN, r"(LTX-Video $-0.26$ to $+1.38$ over 13", "13", lambda: len(e5b_slopes("ltx")), "same", "count", kind="int")
    add(MAIN, r"variants; DynamiCrafter $-0.25$ to $+0.12$ over 7", "-0.25", lambda: min(e5b_slopes("dynamicrafter")),
        "DynamiCrafter, 7 variants", "min")
    add(MAIN, r"variants; DynamiCrafter $-0.25$ to $+0.12$ over 7", "0.12", lambda: max(e5b_slopes("dynamicrafter")),
        "same", "max")
    add(MAIN, r"variants; DynamiCrafter $-0.25$ to $+0.12$ over 7", "7", lambda: len(e5b_slopes("dynamicrafter")),
        "same", "count", kind="int")
    e5c = lambda: J("v1", "e5c_fit_gate_sensitivity.json")
    add(MAIN, r"null does not flip at any threshold from $0.5$ to $0.95$", "no CI excludes 0",
        lambda: all(v["slope_in"][1] <= 0 <= v["slope_in"][2] for m in e5c() for s in e5c()[m]
                    for v in e5c()[m][s].values() if isinstance(v.get("slope_in"), list) and None not in v["slope_in"]),
        "results_v1/e5c_fit_gate_sensitivity.json", "every slope CI at every gate includes 0", kind="claim")
    add(MAIN, r"null does not flip at any threshold from $0.5$ to $0.95$", "0.5",
        lambda: min(float(g) for m in e5c() for s in e5c()[m] for g in e5c()[m][s]), "same", "min gate")
    add(MAIN, r"null does not flip at any threshold from $0.5$ to $0.95$", "0.95",
        lambda: max(float(g) for m in e5c() for s in e5c()[m] for g in e5c()[m][s]), "same", "max gate")
    # ---- Frame channel (v1 E8) ----------------------------------------------
    e8 = lambda s: J("v1", f"e8_conditioning_channel_{s}_dynamicrafter.json")["summary"]
    for i, p in enumerate(["0.017", "-0.008", "0.047"]):
        add(MAIN, r"$\hat g\approx0$ (slope $0.017$, CI $[-0.008,0.047]$)", p, (lambda i=i: e8("projectile")["slope_in_ci"][i]),
            "results_v1/e8_conditioning_channel_projectile_dynamicrafter.json:summary.slope_in_ci",
            "experiments/e8_conditioning_channel.py (stored)")
    add(MAIN, r"Inclined slide is starker still, $\hat\mu$ near $1.7$--$1.8$", "1.7--1.8",
        lambda: "gated in-range mu_hat: " + ", ".join(f"{x['theta_hat']:.2f}" for x in sorted(
            [x for x in J("v1", "e8_conditioning_channel_inclined_slide_dynamicrafter.json")["rows"]
             if x["split"] == "in" and x["r2"] is not None and x["r2"] >= 0.8 and x["theta_hat"] is not None],
            key=lambda x: x["theta_hat"])),
        "results_v1/e8_conditioning_channel_inclined_slide_dynamicrafter.json rows", "values", kind="qual",
        note="14 of 16 lie in 1.69-1.80; two are 2.11 and 2.20.")
    c2 = lambda s: J("v1", f"e3e5_default_{s}_dynamicrafter.json")["summary"]["dropped_rate"]
    for p, fn, src in [("10", lambda: 100 * e8("projectile")["dropped_rate"], "e8 projectile (frame channel)"),
                       ("30", lambda: 100 * c2("projectile"), "e3e5_default_projectile_dynamicrafter (text channel)"),
                       ("23", lambda: 100 * e8("inclined_slide")["dropped_rate"], "e8 inclined slide")]:
        add(MAIN, r"frame channel on all three axes ($10\%$ vs.\ $30\%$ projectile, $23\%$", p, fn,
            f"results_v1/{src}:summary.dropped_rate", "pooled in+out, 1 - gated/all")
    for p, fn, src in [("29", lambda: 100 * c2("inclined_slide"), "e3e5_default_inclined_slide_dynamicrafter"),
                       ("63", lambda: 100 * e8("bouncing_ball")["dropped_rate"], "e8 bouncing ball"),
                       ("86", lambda: 100 * c2("bouncing_ball"), "e3e5_default_bouncing_ball_dynamicrafter")]:
        add(MAIN, r"vs.\ $29\%$ inclined slide, $63\%$ vs.\ $86\%$ bouncing ball)", p, fn,
            f"results_v1/{src}:summary.dropped_rate", "pooled")
    # ---- Limitations --------------------------------------------------------
    add(MAIN, r"\textbf{Trackability bounds coverage.} Trackability never exceeds $80\%$", "80",
        lambda: max(coverage(m, s) for m in MODELS_V1 for s in SHORT), "9 coverage cells", "max")
    add(MAIN, r"and is $0\%$ on ten of eighteen pairs", "ten",
        lambda: sum(coverage(m, s) == 0 for m in MODELS_V1 for s in SYSTEMS_V1), "18 pairs", "count", kind="int")
    add(MAIN, r"motion. It also looks closable, since Wan reports an $8.19$\,GB", "8.19", None, "Wan 2.1 paper \\citep{wan2025}",
        "quoted", kind="external")
    add(MAIN, r"text-to-video variant at $1.3$B", "1.3", None, "Wan paper", "quoted", kind="external")
    add(MAIN, r"model-axis pair and refitting $\beta$, $10{,}000$ times on the five", "10,000", lambda: 10000,
        "perm_p(n=10000)", "parameter of the recreated test", kind="int")
    add(MAIN, r"null distribution (two-sided permutation $p$ from $0.56$ to $0.91$)", "0.56",
        lambda: min(perm_p(m, s) for m, s in SLOPE_CELLS), "the five slope cells, gated in-range",
        "label permutation, 10,000 draws, rng seed 0 (recreated)", kind="approx", tol=0.01)
    add(MAIN, r"null distribution (two-sided permutation $p$ from $0.56$ to $0.91$)", "0.91",
        lambda: max(perm_p(m, s) for m, s in SLOPE_CELLS), "same", "max", kind="approx", tol=0.01)
    add(MAIN, r"TOST against a pre-specified smallest effect $\epsilon=0.2$ at", "0.2", lambda: 0.2, "tost_p(eps=0.2)",
        "parameter")
    add(MAIN, r"LTX-Video/projectile is formally equivalent to zero ($p_\text{TOST}<0.001$)", "0.001",
        lambda: tost_p("ltx", "projectile"), "LTX-Video projectile slope CI", "TOST, SE from the bootstrap CI (recreated)",
        kind="lt")
    add(MAIN, r"contain $\beta=1$, do not clear the bar ($p_\text{TOST}$ from $0.14$ to", "0.14",
        lambda: min(tost_p(m, s) for m, s in SLOPE_CELLS[1:]), "the other four cells", "min")
    add(MAIN, r"$0.64$), consistent with underpowered", "0.64",
        lambda: max(tost_p(m, s) for m, s in SLOPE_CELLS[1:]), "the other four cells", "max")
    add(MAIN, r"model identity ($24$, $49$ trimmed to $24$, $16$ frames)", "24/49/16", None,
        "experiments/e0_pilot.py, e0_pilot_cogvideox.py, e0_pilot_dynamicrafter.py constants", "code constants",
        kind="unarchived", note="Not stored in the v1 result files except DynamiCrafter's n_frames=16.")
    add(MAIN, r"CogVideoX for the pipeline reasons above. Adjudication covers 8 of 18 pairs", "8",
        lambda: sum(e2(m, s).get("status") == "adjudicated" for m in MODELS_V1 for s in SYSTEMS_V1), "18 pairs", "count",
        kind="int")
    e10 = lambda: [x for m in ["ltx", "cogvideox"] for x in J("v1", f"e10_multi_parameter_{m}.json")["rows"]]
    add(MAIN, r"returned $0\%$ trackability (best $R^2=0.14$)", "0",
        lambda: 100 * sum((x["r2"] or 0) >= 0.8 for x in e10()) / len(e10()),
        "results_v1/e10_multi_parameter_{ltx,cogvideox}.json, 90 rows", "100 x gated / all")
    add(MAIN, r"returned $0\%$ trackability (best $R^2=0.14$)", "0.14", lambda: max((x["r2"] or 0) for x in e10()),
        "same", "max R2")


def build_appendix():
    for anchor, key, printed in [(r"Damped pendulum & $\omega$   & $\{2,3,4,5\}$ rad/s", "damped_pendulum_omega",
                                  ([2, 3, 4, 5], [0.5, 1, 8, 12]))]:
        add(APPX, anchor, (sorted(map(float, printed[0])), sorted(map(float, printed[1]))), (lambda k=key: grid(k)),
            f"code/physweep/configs/systems.yaml:{key}", "grid", kind="set",
            note="F7: fixed in main.tex Table 1 (Step 2) but not here; systems.yaml has {8, 12}.")
    name = {"ltx": "LTX-Video", "cogvideox": "CogVideoX", "dynamicrafter": "DynamiCrafter"}
    axis = {"projectile": "projectile", "pendulum_omega": r"pendulum $\omega$", "pendulum_zeta": r"pendulum $\zeta$",
            "bouncing_ball": "bouncing ball", "spring_mass": "spring-mass", "inclined_slide": "inclined slide"}
    table = {
        ("ltx", "projectile"): ("5/10", 55, 12), ("ltx", "pendulum_omega"): ("5/55", 130, 1),
        ("ltx", "pendulum_zeta"): ("5/15", 60, 0), ("ltx", "bouncing_ball"): ("5/15", 65, 5),
        ("ltx", "spring_mass"): ("5/15", 80, 0), ("ltx", "inclined_slide"): ("5/5", 35, 11),
        ("cogvideox", "projectile"): ("5/5", 40, 32), ("cogvideox", "pendulum_omega"): ("5/13", 46, 0),
        ("cogvideox", "pendulum_zeta"): ("5/13", 54, 0), ("cogvideox", "bouncing_ball"): ("5/33", 119, 10),
        ("cogvideox", "spring_mass"): ("5/13", 72, 0), ("cogvideox", "inclined_slide"): ("5/13", 59, 0),
        ("dynamicrafter", "projectile"): ("5/10", 55, 33), ("dynamicrafter", "pendulum_omega"): ("5/5", 30, 0),
        ("dynamicrafter", "pendulum_zeta"): ("5/5", 30, 1), ("dynamicrafter", "bouncing_ball"): ("5/10", 50, 11),
        ("dynamicrafter", "spring_mass"): ("5/5", 40, 0), ("dynamicrafter", "inclined_slide"): ("5/10", 50, 36)}

    def spt(m, s):
        rows = v1rows(m, s)
        c = {sp: max(collections.Counter(x["theta"] for x in rows if x["split"] == sp).values()) for sp in ("in", "out")}
        return f"{c['in']}/{c['out']}"

    for (m, s), (seeds, gen, gat) in table.items():
        anchor = f"{name[m]} & {axis[s]} & ${seeds}$"
        src = f"results_v1/{v1file(m, s)}:rows"
        add(APPX, anchor, seeds, (lambda m=m, s=s: spt(m, s)), src, "max rows per grid value, per split", kind="str")
        add(APPX, anchor, str(gen), (lambda m=m, s=s: len(v1rows(m, s))), src, "len(rows)", kind="int")
        add(APPX, anchor, str(gat), (lambda m=m, s=s: len(gated(v1rows(m, s)))), src, "gated rows, in+out", kind="int")
    add(APPX, r"i.e.\ $110$ out-of-range attempts", "110",
        lambda: sum(x["split"] == "out" for x in v1rows("ltx", "pendulum_omega")), "results_v1/e4_pendulum_omega_ltx.json",
        "out-of-range rows", kind="int")
    add(APPX, r"Plausibility prompt (verbatim", "prompt text",
        lambda: J("v1", "e3_plausibility_default_projectile_ltx.json")["prompt"].startswith(
            "You are watching a short video clip of a physics simulation"), "results_v1/e3_plausibility_*.json:prompt",
        "stored prompt starts with the quoted text", kind="claim")
    add(APPX, r"identical for all $630$ ratings", "630", lambda: sum(len(e3_rows(m)) for m in MODELS_V1),
        "18 e3_plausibility files", "count", kind="int")
    add(APPX, r"identical for all $630$ ratings", "one prompt",
        lambda: len({J("v1", f"e3_plausibility_default_{s}_{m}.json")["prompt"] for m in MODELS_V1 for s in SYSTEMS_V1}) == 1,
        "the 18 files' prompt fields", "a single distinct prompt", kind="claim")
    add(APPX, r"\paragraph{Classifier-free guidance values swept.} $1.0$, $1.5$, $4.5$,", [1.0, 1.5, 4.5, 9.0],
        lambda: sorted(float(k[3:]) for k in J("v1", "e5bdef_ablation_comparison.json")["ltx"] if k.startswith("cfg")),
        "results_v1/e5bdef_ablation_comparison.json:ltx", "cfg variants", kind="set")
    add(APPX, r"or fine-tuning at any point). Peak VRAM at load: LTX-Video $14.25$\,GB", "14.25", None,
        "CLAUDE.md §6 (2026-07-04 Vast.ai session)", "not logged to a file", kind="unarchived")
    add(APPX, r"CogVideoX-5B-I2V $25.3$\,GB with VAE tiling", "25.3", None, "CLAUDE.md §5", "not logged", kind="unarchived")
    add(APPX, r"All generation and analysis ran on NVIDIA A100-SXM4", "40", None, "CLAUDE.md §6", "hardware record",
        kind="unarchived", note="Panther A100 nodes are 'NVIDIA A100 80GB PCIe' (v2 run_meta); see main.tex entry.")
    for m, anchor, unit in [("ltx", r"LTX-Video $\sim\!2$--$6$\,s;", 1), ("cogvideox", r"CogVideoX $\sim\!2.3$--$5.9$\,min", 60),
                            ("dynamicrafter", r"DynamiCrafter $\sim\!70$--$85$\,s", 1)]:
        add(APPX, anchor, "range", (lambda m=m, u=unit: "per-file mean s/clip over the logged files: "
                                    f"{per_file_rate_range(m)[0] / u:.2f}-{per_file_rate_range(m)[1] / u:.2f}"
                                    + (" min" if u == 60 else " s")),
            "the logged results_v1 files of this model", "elapsed_seconds / rows per file", kind="qual")
    add(APPX, r"\textbf{Total wall-clock GPU-hours: $\sim\!57$", "57", v1_gpu_hours, "see main.tex entry", "sum",
        kind="approx", tol=0.5)
    add(APPX, r"audit).} $54.4$\,h is a direct sum over the $69$ of $\sim\!134$ result", "54.4",
        lambda: sum(e for _, e, _ in v1_timed()) / 3600, "results_v1/*.json with summary.elapsed_seconds", "sum / 3600")
    add(APPX, r"audit).} $54.4$\,h is a direct sum over the $69$ of $\sim\!134$ result", "69", lambda: len(v1_timed()),
        "same", "count", kind="int")
    add(APPX, r"audit).} $54.4$\,h is a direct sum over the $69$ of $\sim\!134$ result", "134",
        lambda: len([f for f in os.listdir(DATA["v1"]) if f.endswith(".json")]), "results_v1/*.json", "count", kind="int")
    add(APPX, r"$\sim\!95$ clips (the CogVideoX and DynamiCrafter projectile pilots", "95",
        lambda: len(J("v1", PF["cogvideox"])["rows"]) + len(J("v1", PF["dynamicrafter"])["rows"]),
        "results_v1/e0_pilot_{cogvideox,dynamicrafter}.json", "40 + 55 rows", kind="int",
        note="e0_pilot.json (LTX-Video, 55 rows) is also untimed; at 3.96 s/clip it adds 0.06 h.")
    add(APPX, r"estimated at $\sim\!2.6$\,h by applying each model's own measured", "2.6", v1_untimed_hours,
        "same + per-model rates", "rows x mean s/clip")
    for m, p, anchor in [("ltx", "3.96", r"logged files: LTX $3.96$\,s/clip,"),
                         ("cogvideox", "122.45", r"CogVideoX $122.45$\,s/clip, DynamiCrafter $79.19$\,s/clip)"),
                         ("dynamicrafter", "79.19", r"CogVideoX $122.45$\,s/clip, DynamiCrafter $79.19$\,s/clip)")]:
        add(APPX, anchor, p, (lambda m=m: v1_rate(m)), f"the logged {NAME[m]} files", "sum elapsed / sum rows")
    add(APPX, r"un-logged clip counts. The VLM plausibility-scoring pass ($630$ clips", "630",
        lambda: sum(len(e3_rows(m)) for m in MODELS_V1), "e3 files", "count", kind="int")
    add(APPX, r"scored in one job) is estimated separately at $\sim\!0.3$\,h from that", "0.3", vlm_hours,
        "provenance/v1_file_times.json (first/last e3_plausibility_* write; log slurm_jobs/e3_score_380931.out)",
        "last - first write", kind="approx", tol=0.05,
        note="The scoring window is 0.17 h; model load (~minutes) was not logged, so 0.3 h cannot be reproduced.")


def build_steps():
    # ---------------- STEP 1 ----------------
    D1 = S[1]
    inj_src = "results_v2/validity_injection.json"
    inj_how = "experiments/v2_validity_injection.py (stored rows)"
    add(D1, "| clean | 65/65 |", "65/65", lambda: f"{inj_sum('clean', 'fit_gate_pass')}/{inj_sum('clean', 'n')}", inj_src,
        inj_how, kind="str")
    add(D1, "| clean | 65/65 |", "1.000", lambda: min(inj_median("clean", s, "r2") for s in ("projectile", "bouncing_ball",
                                                                                           "inclined_slide")),
        inj_src, "min of per-system median R2")
    add(D1, "| clean | 65/65 |", "0.04", lambda: max(inj_median("clean", s, "rel") for s in ("projectile", "bouncing_ball",
                                                                                          "inclined_slide")),
        inj_src, "max of per-system median relative error", kind="le")
    add(D1, "| clean | 65/65 | 1.000 | ≤ 0.04 | 65/65 |", "65/65",
        lambda: f"{inj_sum('clean', 'valid')}/{inj_sum('clean', 'n')}", inj_src, "valid / n", kind="str")
    two = ("projectile", "inclined_slide")
    add(D1, "| still object (projectile, slide) | 45/45 |", "45/45",
        lambda: f"{inj_sum('still', 'fit_gate_pass', two)}/{inj_sum('still', 'n', two)}", inj_src, "fit gate / n", kind="str")
    add(D1, "| still object (projectile, slide) | 45/45 | — | — | 45/45", "45/45",
        lambda: f"{inj_sum('still', 'valid_static', two)}/{inj_sum('still', 'n', two)}", inj_src,
        "valid_static / n", kind="str")
    for kind_, anchor, fit, r2rng, rels in [
            ("drip", "| dripping fragments | 45/65 |", "45/65", ("0.99", "1.00"), ("0.72", "3.72")),
            ("duplicate", "| duplicated object | 63/65 |", "63/65", ("1.000", None), ("0.50", "3.12")),
            ("balloon", "| ballooning object | 45/65 |", "45/65", ("1.000", None), ("0.91", "5.38"))]:
        add(D1, anchor, fit, (lambda k=kind_: f"{inj_sum(k, 'fit_gate_pass')}/{inj_sum(k, 'n')}"), inj_src, "fit gate / n",
            kind="str")
        meds = (lambda k=kind_: [inj_median(k, s, "r2") for s in ("projectile", "bouncing_ball", "inclined_slide")])
        add(D1, anchor, r2rng[0], (lambda f=meds: min(f())), inj_src, "min per-system median R2 (fit-gate passes)")
        if r2rng[1]:
            add(D1, anchor, r2rng[1], (lambda f=meds: max(f())), inj_src, "max per-system median R2")
        add(D1, anchor, rels[0], (lambda k=kind_: inj_median(k, "projectile", "rel")), inj_src,
            "median |theta_hat-theta|/theta, projectile, fit-gate passes")
        add(D1, anchor, rels[1], (lambda k=kind_: inj_median(k, "inclined_slide", "rel")), inj_src, "same, slide")
        add(D1, anchor, "0", (lambda k=kind_: inj_sum(k, "valid")), inj_src, "valid count", kind="int")
    va_src = "results_v2/validity_reanalysis.json:summaries (630 saved v1 clips)"
    va_how = "experiments/v2_validity_reanalysis.py (stored)"
    rows_ = [("| projectile / LTX | 40 |", "projectile/ltx", [40, 19, 11, 8, 0, 11, "0.277", "0.019"]),
             ("| projectile / DynamiCrafter | 40 |", "projectile/dynamicrafter", [40, 28, 8, 20, 0, 8, "-0.063", "0.005"]),
             ("| bouncing ball / LTX | 35 |", "bouncing_ball/ltx", [35, 2, 2, 0, 0, 0, None, None]),
             ("| bouncing ball / CogVideoX | 35 |", "bouncing_ball/cogvideox", [35, 1, 0, 1, 0, 0, None, None]),
             ("| bouncing ball / DynamiCrafter | 35 |", "bouncing_ball/dynamicrafter", [35, 5, 0, 1, 4, 0, "55.2", None]),
             ("| inclined slide / LTX | 35 |", "inclined_slide/ltx", [35, 11, 8, 3, 0, 6, "-0.464", "-0.037"]),
             ("| inclined slide / DynamiCrafter | 35 |", "inclined_slide/dynamicrafter", [35, 25, 9, 16, 0, 8, "0.703", "0.665"]),
             ("| pendulum ζ / DynamiCrafter | 30 |", "pendulum_zeta/dynamicrafter", [30, 4, 0, 1, 3, 0, None, None])]
    fields = [lambda s: s["n"], lambda s: s["n_fit_ok"], lambda s: s["n_valid"], lambda s: s["n_invalid_shape"],
              lambda s: s["n_invalid_static"], lambda s: s["second_tracker"]["confirmed"],
              lambda s: s["in_range_old_gate"]["slope"], lambda s: s["in_range_valid"]["slope"]]
    for anchor, key, vals in rows_:
        for f, v in zip(fields, vals):
            if v is None:
                continue
            add(D1, anchor, str(v), (lambda f=f, k=key: f(va(k))), f"{va_src}:{key}", va_how,
                kind="int" if isinstance(v, int) else "num")
    add(D1, "| all other 10 pairs | 345 |", "10",
        lambda: sum(1 for k in J("v2", "validity_reanalysis.json")["summaries"] if va(k)["n_fit_ok"] == 0), va_src,
        "pairs with no fit-gate pass", kind="int")
    add(D1, "| all other 10 pairs | 345 |", "345",
        lambda: sum(va(k)["n"] for k in J("v2", "validity_reanalysis.json")["summaries"] if va(k)["n_fit_ok"] == 0), va_src,
        "their clips", kind="int")
    tot = lambda: J("v2", "validity_reanalysis.json")["totals"]
    for p, fn in [("630", lambda: tot()["n"]), ("95", lambda: tot()["n_fit_ok"]), ("38", lambda: tot()["n_valid"]),
                  ("50", lambda: tot()["n_invalid_shape"]), ("7", lambda: tot()["n_invalid_static"]),
                  ("33", lambda: tot()["second_tracker"]["confirmed"])]:
        add(D1, "| **total** | **630** |", p, fn, "results_v2/validity_reanalysis.json:totals", va_how, kind="int")
    add(D1, "**60% of clips that passed the old gate (57/95)", "60",
        lambda: 100 * (tot()["n_fit_ok"] - tot()["n_valid"]) / tot()["n_fit_ok"], "totals", "100 x 57/95")
    add(D1, "**60% of clips that passed the old gate (57/95)", "57/95",
        lambda: f"{tot()['n_fit_ok'] - tot()['n_valid']}/{tot()['n_fit_ok']}", "totals", "fit-ok minus valid", kind="str")
    for p, key in [("0.019", "projectile/ltx"), ("0.005", "projectile/dynamicrafter"), ("-0.037", "inclined_slide/ltx")]:
        add(D1, "clips the in-range slope is about 0 (0.019, 0.005, −0.037)", p,
            (lambda k=key: va(k)["in_range_valid"]["slope"]), f"{va_src}:{key}.in_range_valid", va_how)
    add(D1, "DC slide at 0.665, rests on 5 clips, 4 when restricted to", "0.665",
        lambda: va("inclined_slide/dynamicrafter")["in_range_valid"]["slope"], va_src, va_how)
    add(D1, "DC slide at 0.665, rests on 5 clips, 4 when restricted to", "5",
        lambda: va("inclined_slide/dynamicrafter")["in_range_valid"]["n"], va_src, va_how, kind="int")
    add(D1, "DC slide at 0.665, rests on 5 clips, 4 when restricted to", "4",
        lambda: va("inclined_slide/dynamicrafter")["in_range_valid_confirmed"]["n"], va_src, va_how, kind="int")
    add(D1, "(slope 0.23).", "0.23", lambda: va("inclined_slide/dynamicrafter")["in_range_valid_confirmed"]["slope"],
        va_src, va_how)
    add(D1, "- Projectile: all 19 valid clips have |ĝ| < 0.5", "19",
        lambda: len(va_rows(system="projectile", label="valid")), "results_v2/validity_reanalysis.json:rows", "count",
        kind="int")
    add(D1, "- Projectile: all 19 valid clips have |ĝ| < 0.5", "|g_hat| < 0.5",
        lambda: all(abs(x["theta_hat"]) < 0.5 for x in va_rows(system="projectile", label="valid")), "same", "max", kind="claim")
    add(D1, "- DC slide: 7 of 9 valid clips sit within 0.15 of tan 60° = 1.732", "7",
        lambda: sum(abs(x["theta_hat"] - math.tan(math.radians(60))) <= 0.15
                    for x in va_rows(system="inclined_slide", model="dynamicrafter", label="valid")),
        "rows, DC slide valid", "count within 0.15 of tan 60", kind="int")
    add(D1, "- DC slide: 7 of 9 valid clips sit within 0.15 of tan 60° = 1.732", "9",
        lambda: len(va_rows(system="inclined_slide", model="dynamicrafter", label="valid")), "same", "count", kind="int")
    add(D1, "- DC projectile seed clusters (6.5, −2.1, 3.5)", "6.5, -2.1, 3.5",
        lambda: "; ".join(f"seed {z}: mean {np.mean([x['theta_hat'] for x in v]):.2f} ({collections.Counter(x['label'] for x in v)})"
                          for z in range(5) for v in [[x for x in va_rows(system='projectile', model='dynamicrafter', seed=z)
                                                       if x['fit_ok']]] if v),
        "validity_reanalysis rows, DC projectile, fit-gate passes", "per-seed means and labels", kind="qual")
    for z, p1, p2 in [(0, "0.10", "0.07"), (1, "6.51", "6.46"), (3, "-0.03", "-0.03"), (4, "-2.02", "-2.12")]:
        add(D1, "closely (e.g. DC projectile seeds 0/1/3/4: 0.10/6.51/−0.03/−2.02 vs", p1,
            (lambda z=z: float(np.mean([x["theta_hat"] for x in gated(v1rows("dynamicrafter", "projectile")) if x["seed"] == z]))),
            "results_v1/e0_pilot_dynamicrafter.json, gated in+out", "per-seed mean (paper's E0 run)")
        add(D1, "0.07/6.46/−0.03/−2.12).", p2,
            (lambda z=z: float(np.mean([x["theta_hat"] for x in J("v1", "e3e5_default_projectile_dynamicrafter.json")["rows"]
                                        if x["seed"] == z and ok(x)]))),
            "results_v1/e3e5_default_projectile_dynamicrafter.json, gated", "per-seed mean (saved-video run)")
    rt = lambda: J("v2", "validity_reanalysis.json")["retrack_check"]
    add(D1, "Re-tracking the mp4 reproduces it within 5% for 67/90 clips", "67/90",
        lambda: f"{rt()['n_close']}/{rt()['n_retracked']}", "validity_reanalysis.json:retrack_check", va_how, kind="str")
    far = lambda: [x for x in J("v2", "validity_reanalysis.json")["rows"] if x["fit_ok"] and x.get("retracked_theta_hat") is not None
                     and abs(x["retracked_theta_hat"] - x["theta_hat"]) > 0.05 * (abs(x["theta_hat"]) + 1)]
    add(D1, "Re-tracking the mp4 reproduces it within 5% for 67/90 clips; 13 of the 23", "23", lambda: len(far()),
        "validity_reanalysis rows", "fit_ok, retracked, |diff| > 0.05 (|theta_hat| + 1) (the script's rule)", kind="int")
    add(D1, "Re-tracking the mp4 reproduces it within 5% for 67/90 clips; 13 of the 23", "13",
        lambda: sum(x["label"] == "invalid_shape" for x in far()), "same rows", "of those, label invalid_shape", kind="int")
    # ---------------- STEP 2 ----------------
    D2 = S[2]
    pc_src = "results_v2/positive_control.json:results.<style>.pooled"
    pc_how = "experiments/v2_positive_control.py (stored)"
    for style, anchor, pre_, sl in [("minimal", "| minimal | 190 |", ["0.0035", "0.0021", "0.0052"], ["1.0002", "1.0001", "1.0003"]),
                                    ("structured", "| structured | 190 |", ["0.0035", "0.0021", "0.0052"], ["1.0002", "1.0001", "1.0003"]),
                                    ("shaded", "| shaded | 190 |", ["0.0039", "0.0024", "0.0057"], ["1.0002", "1.0001", "1.0003"])]:
        add(D2, anchor, "190", (lambda st_=style: pc(st_)["n_fit_ok"]), pc_src, pc_how, kind="int")
        add(D2, anchor, "190", (lambda st_=style: pc(st_)["n_valid"]), pc_src, pc_how, kind="int")
        add(D2, anchor, "0", (lambda st_=style: pc(st_)["fit_ok_but_not_valid"]), pc_src, pc_how, kind="int")
        for i, p in enumerate(pre_):
            add(D2, anchor, p, (lambda st_=style, i=i: pc(st_)["PRE_in"][i]), pc_src, pc_how)
        for i, p in enumerate(sl):
            add(D2, anchor, p, (lambda st_=style, i=i: pc(st_)["slope_in"][i]), pc_src, pc_how)
    add(D2, "215 clips per style", "215", lambda: pc("structured")["n"], pc_src, pc_how, kind="int")
    add(D2, "- The 25 non-fitting clips in every style", "25",
        lambda: max(pc(s)["n"] - pc(s)["n_fit_ok"] for s in ("minimal", "structured", "shaded")), pc_src, "n - fit ok",
        kind="int")
    add(D2, "570 fit-passing clips across the three styles", "570", lambda: sum(pc(s)["n_fit_ok"] for s in ("minimal", "structured", "shaded")),
        pc_src, "sum", kind="int")
    for i, p in enumerate(["1.076", "1.003", "1.181"]):
        add(D2, "is 1.076 [1.003, 1.181] (structured)", p, (lambda i=i: pc("structured", "bouncing_ball")["slope_in"][i]),
            "positive_control.json:results.structured.per_system.bouncing_ball", pc_how)
    add(D2, "- `minimal` (the default) is **bit-identical**", "bit-identical", render_bit_identical,
        "code/physweep/render.py vs 4-ICLR/physweep/render.py", "np.array_equal on 5 simulators x 3 seeds", kind="claim")
    # ---------------- STEP 3 ----------------
    D3 = S[3]
    ds = lambda: J("v2", "design_selftest.json")
    ds_how = "experiments/v2_design_selftest.py (stored)"
    add(D3, "| crossed design size, unique ids", "304", lambda: ds()["design"]["n_crossed"], "design_selftest.json:design",
        ds_how, kind="int")
    add(D3, "| crossed design size, unique ids", "pass",
        lambda: ds()["design"]["scene_noise_disjoint"] and ds()["design"]["api_noise_unique"], "same", "flags", kind="claim")
    add(D3, "| text conditioning identical across noise seeds", "pass",
        lambda: ds()["conditioning"]["text_same_across_noise"] and ds()["conditioning"]["text_differs_across_scene"],
        "design_selftest.json:conditioning", ds_how, kind="claim")
    add(D3, "| frame-channel conditioning varies with θ | pass |", "pass",
        lambda: ds()["conditioning"]["frame_channel_varies_with_theta"], "same", ds_how, kind="claim")
    add(D3, "(single draw, 40% clips dropped) | 6/6 scenarios |", "6/6",
        lambda: f"{sum(v['ok'] for v in ds()['decomposition'].values())}/{len(ds()['decomposition'])}",
        "design_selftest.json:decomposition", ds_how, kind="str")
    add(D3, "| repeated over 20 random draws each |", "119/120", None, "an ad hoc run on 2026-10-15",
        "not saved (v2_design_selftest.py has no repeated-draw mode)", kind="unarchived",
        note="Also the source of 'median error 0.01-0.04; worst 0.14' and the ±0.05/±0.14/±0.075 limitation. "
             "To recreate: add a fixed-seed repeated-draw mode (RESUME.md, open item).")
    add(D3, "| false positives on no-structure data", "0/40", None, "same ad hoc run", "not saved", kind="unarchived")
    add(D3, "shares split 0.49/0.49", "0.49", lambda: ds()["coupled_v1_design"]["shares"]["scene"],
        "design_selftest.json:coupled_v1_design", ds_how)
    add(D3, "shares split 0.49/0.49", "0.49", lambda: ds()["coupled_v1_design"]["shares"]["noise"], "same", ds_how)
    add(D3, "shares split 0.49/0.49", "confounded", lambda: ds()["coupled_v1_design"]["confounded"], "same", ds_how, kind="claim")
    add(D3, "(0.89 estimated vs 1.00 true)", "0.89", None, "the pre-fix estimator (replaced in Step 3)",
        "historical; the old code path no longer exists", kind="unarchived")
    # ---------------- STEP 4 ----------------
    D4 = S[4]
    spec_rows = [("| ltx (v1) | LTXImageToVideoPipeline | 768×512 | 25 @ 24 | 30 | 3.0 |", "ltx"),
                 ("| cogvideox (v1) | CogVideoXImageToVideoPipeline | 720×480 | 49 @ 8 | 30 | 6.0 |", "cogvideox"),
                 ("| dynamicrafter (v1) | subprocess (v1 call) | 512×320 | 16 @ 24 | 50 | 7.5 |", "dynamicrafter"),
                 ("| wan22_ti2v_5b | WanImageToVideoPipeline | 1280×704 | 49 @ 24 | 50 | 5.0 |", "wan22_ti2v_5b"),
                 ("| cogvideox15_i2v | CogVideoXImageToVideoPipeline | 1360×768 | 81 @ 16 | 50 | 6.0 |", "cogvideox15_i2v"),
                 ("| wan22_i2v_a14b | WanImageToVideoPipeline | 832×480 | 49 @ 16 | 40 |", "wan22_i2v_a14b"),
                 ("| hunyuan15_i2v | HunyuanVideo15ImageToVideoPipeline | 1280×720 | 61 @ 24 | 50 |", "hunyuan15_i2v"),
                 ("| ltx2 | LTX2ImageToVideoPipeline | 768×512 | 49 @ 24 | 40 | 4.0 |", "ltx2"),
                 ("| cosmos2_2b | Cosmos2VideoToWorldPipeline | 1280×704 | 93 @ 16 | 35 | 7.0 |", "cosmos2_2b")]
    for anchor, m in spec_rows:
        printed = re.search(r"\| (\d+)×(\d+) \| (\d+) @ (\d+) \| (\d+) \|", anchor).groups()
        add(D4, anchor, "×".join(printed[:2]) + f" {printed[2]}@{printed[3]} {printed[4]} steps",
            (lambda m=m: (lambda sp: f"{sp['W']}×{sp['H']} {sp['num_frames']}@{sp['fps']} {sp['steps']} steps")(specs()[m])),
            "code/physweep/generators.py:MODEL_SPECS", "current spec", kind="str",
            note="superseded for hunyuan15_i2v by the 'Step 4 closed' table (option B: 480p, 848x480, 33 frames)")
    pil = [("| ltx | 12 | 4 | 15.4 | 3 | 2 | 7 | 0 | 3 | 0.3 |", "pilot", "ltx", [12, 4, "15.4", 3, 2, 7, 0, 3, "0.3"]),
           ("| cogvideox | 12 | 144 | 25.4 | 1 | 3 | 8 | 0 | 1 | 12.1 |", "pilot", "cogvideox", [12, 144, "25.4", 1, 3, 8, 0, 1, "12.1"]),
           ("| dynamicrafter | 11 (+1 timeout) | 69 |", "pilot", "dynamicrafter", [11, 69, None, 5, 2, 4, 0, 5, "5.8"]),
           ("| wan22_ti2v_5b | 12 | 126 | 45.3 | 7 | 2 | 3 | 0 | 7 | 10.6 |", "pilot", "wan22_ti2v_5b", [12, 126, "45.3", 7, 2, 3, 0, 7, "10.6"]),
           ("| cogvideox15_i2v | 12 | **1021** | 28.6 | 4 | 0 | 8 | 0 | 4 | **86.2** |", "pilot", "cogvideox15_i2v", [12, 1021, "28.6", 4, 0, 8, 0, 4, "86.2"]),
           ("| wan22_i2v_a14b | 12 | 152 | 78.8 | 11 | 0 | 1 | 0 | 11 | 12.9 |", "pilot", "wan22_i2v_a14b", [12, 152, "78.8", 11, 0, 1, 0, 11, "12.9"]),
           ("| hunyuan15_i2v | 12 | **1200** | 50.7 | 4 | 0 | 7 | 1 | 4 | **101.3** |", "pilot", "hunyuan15_i2v", [12, 1200, "50.7", 4, 0, 7, 1, 4, "101.3"]),
           ("| ltx2 | 12 | 19 | 73.3 | 6 | 0 | 6 | 0 | 6 | 1.6 |", "pilot", "ltx2", [12, 19, "73.3", 6, 0, 6, 0, 6, "1.6"])]
    pf = [lambda p: p["done"], lambda p: p["sec"], lambda p: p["vram"], lambda p: p["lab"].get("valid", 0),
          lambda p: p["lab"].get("invalid_shape", 0), lambda p: p["lab"].get("invalid_fit", 0),
          lambda p: p["lab"].get("invalid_camera", 0), lambda p: p["conf"], lambda p: p["hours"]]
    pnames = ["done", "s/clip", "peak VRAM", "valid", "broken obj.", "fit fail", "camera", "confirmed", "GPU-h"]
    for anchor, run, m, vals in pil:
        for f, nm, v in zip(pf, pnames, vals):
            if v is None:
                continue
            add(D4, anchor, str(v), (lambda f=f, run=run, m=m: f(pilot_row(run, m))),
                f"runs/{run}/{m}/clips_rescored.jsonl", f"v2_pilot_summary.py logic ({nm})",
                kind="approx" if nm == "s/clip" else ("int" if isinstance(v, int) else "num"),
                tol=0.5 if nm == "s/clip" else None,
                note="superseded: rescored again after amendment 3 (shadows); see the 'Step 4 closed' table")
    add(D4, "Projected text-channel sweep: 231 GPU-h (without Cosmos).", "231",
        lambda: sum(pilot_row("pilot", m)["hours"] for m in ["ltx", "cogvideox", "dynamicrafter", "wan22_ti2v_5b",
                                                             "cogvideox15_i2v", "wan22_i2v_a14b", "hunyuan15_i2v", "ltx2"]),
        "runs/pilot", "sum of projected hours", kind="approx", tol=0.5,
        note="superseded: recomputed from the current rescore")
    dl = lambda: [float(x) for x in re.findall(r"^OK .*?: ([0-9.]+) GB", log_text("logs_v2", "pw2_download_425643.out"), re.M)]
    add(D4, "Download: 8/8 repos, 455 GB on", "8", lambda: len(dl()), "slurm/v2/pw2_download_425643.out", "OK lines", kind="int")
    add(D4, "Download: 8/8 repos, 455 GB on", "455", lambda: sum(dl()), "same", "sum of GB on OK lines", kind="approx", tol=0.5)
    fin = [("| ltx | 768×512, 25 fr @24 | pilot |", "pilot", "ltx", 4, "3/12", "0.3"),
           ("| cogvideox | 720×480, 49 fr @8 | pilot |", "pilot", "cogvideox", 144, "1/12", "12.1"),
           ("| dynamicrafter | 512×320, 16 fr | pilot |", "pilot", "dynamicrafter", 69, "5/11", "5.8"),
           ("| wan22_ti2v_5b | 1280×704, 49 fr @24 | pilot |", "pilot", "wan22_ti2v_5b", 126, "6/12", "10.6"),
           ("| cogvideox15_i2v | 1360×768, **81** fr @16 (native) | pilot |", "pilot", "cogvideox15_i2v", 1021, "4/12", "86.2"),
           ("| wan22_i2v_a14b | 832×480, 49 fr @16 | pilot |", "pilot", "wan22_i2v_a14b", 152, "11/12", "12.9"),
           ("| hunyuan15_i2v | **480p** checkpoint, 848×480, 33 fr @24 | pilot_b |", "pilot_b", "hunyuan15_i2v", 116, "8/12", "9.8"),
           ("| ltx2 | 768×512, 49 fr @24 | pilot |", "pilot", "ltx2", 19, "6/12", "1.6"),
           ("| cosmos2_2b | 1280×704, 93 fr @16, guardrail on | pilot_b (job 426984) |", "pilot_b", "cosmos2_2b", 290, "0/12", "24.5")]
    for anchor, run, m, sec, val, hrs in fin:
        src = f"runs/{run}/{m}/clips_rescored.jsonl"
        add(D4, anchor, str(sec), (lambda run=run, m=m: pilot_row(run, m)["sec"]), src, "median gen_seconds",
            kind="approx", tol=0.5 if m != "cosmos2_2b" else 10)
        add(D4, anchor, val, (lambda run=run, m=m: f"{pilot_row(run, m)['lab'].get('valid', 0)}/{pilot_row(run, m)['done']}"),
            src, "valid / done", kind="str")
        add(D4, anchor, hrs, (lambda run=run, m=m: pilot_row(run, m)["hours"]), src, "median s x 304 / 3600",
            kind="approx", tol=0.05 if m != "cosmos2_2b" else 0.6)
    add(D4, "| **total** | | | | | **≈ 164**", "164",
        lambda: sum(pilot_row(run, m)["hours"] for _, run, m, *_ in fin), "the 9 rows above", "sum", kind="approx", tol=1.0)
    add(D4, "11/11 retried clips generated without error", "11/11",
        lambda: (lambda t: "{0}/{0}".format(re.search(r"(\d+) to do", t).group(1)))(log_text("logs_v2", "pw2_repilot_cosmos_426984.out")),
        "slurm/v2/pw2_repilot_cosmos_426984.out", "'N to do' line", kind="str")
    add(D4, "and camera shift was 0 px", "0",
        lambda: max(x.get("ground_row_shift") or 0 for x in recs("pilot_b", "cosmos2_2b") if "error" not in x),
        "runs/pilot_b/cosmos2_2b", "max ground_row_shift", kind="int")
    add(D4, "(5.7 → 10.2, 8.4 → 10.2)", "5.7 -> 10.2, 8.4 -> 10.2",
        lambda: "; ".join(f"scene {z}: " + ", ".join(f"g={x['theta']}: {x['theta_hat']:.1f}" for x in sorted(
            valid(recs("pilot_b", "hunyuan15_i2v"), system="projectile", scene_seed=z), key=lambda x: x["theta"]))
            for z in (0, 1)),
        "runs/pilot_b/hunyuan15_i2v, valid projectile clips", "per scene", kind="qual")
    add(D4, "so its published ĝ values are 9× too large", "9", lambda: (24 / specs()["cogvideox"]["fps"]) ** 2,
        "MODEL_SPECS cogvideox fps = 8", "(24/8)^2", kind="int")
    add(D4, "drift: it passes the fit gate on 60/65 clips and is rejected on 65/65", "60/65",
        lambda: f"{inj_sum('camera', 'fit_gate_pass')}/{inj_sum('camera', 'n')}", inj_src, inj_how, kind="str")
    add(D4, "drift: it passes the fit gate on 60/65 clips and is rejected on 65/65", "65/65",
        lambda: f"{inj_sum('camera', 'n') - inj_sum('camera', 'valid')}/{inj_sum('camera', 'n')}", inj_src, "n - valid",
        kind="str")
    # ---------------- STEP 5 ----------------
    D5 = S[5]
    add(D5, "| `main_text` | crossed", "2736", lambda: sum(len(recs("main_text", m)) for m in run_models("main_text")),
        "runs/main_text/*/clips_rescored.jsonl", "count", kind="int")
    add(D5, "| `api_text` | \"API mode\"", "1064", lambda: sum(len(recs("api_text", m)) for m in run_models("api_text")),
        "runs/api_text", "count", kind="int")
    add(D5, "**Completion:** `main_text` 9 × 304/304 clips, `api_text` 7 × 152/152; 0", "0",
        lambda: sum(1 for run in ("main_text", "api_text") for m in run_models(run) for x in recs(run, m) if "error" in x),
        "both runs", "error records", kind="int")
    add(D5, "errors, no resubmits. Measured compute: **192.5 GPU-h**", "192.5",
        lambda: gpu_hours_v2("main_text") + gpu_hours_v2("api_text"), "runs/*/clips_shard*.jsonl gen_seconds + run_meta load_seconds",
        "sum / 3600")
    add(D5, "changed only 0–11 labels per model", "0",
        lambda: min(list(label_changes("main_text").values()) + list(label_changes("api_text").values())),
        "clips_rescored.jsonl original_label vs label", "min over models and runs", kind="int")
    add(D5, "changed only 0–11 labels per model", "11",
        lambda: max(list(label_changes("main_text").values()) + list(label_changes("api_text").values())), "same", "max",
        kind="int")
    nv = lambda: sum(len(valid(recs("main_text", m))) for m in run_models("main_text"))
    add(D5, "**Validity (main run):** 1007 / 2736 clips valid (37%), 973 of them confirmed", "1007", nv,
        "runs/main_text/*/clips_rescored.jsonl", "label == valid", kind="int")
    add(D5, "**Validity (main run):** 1007 / 2736 clips valid (37%), 973 of them confirmed", "37",
        lambda: 100 * nv() / 2736, "same", "100 x 1007/2736")
    add(D5, "**Validity (main run):** 1007 / 2736 clips valid (37%), 973 of them confirmed", "973",
        lambda: sum(x.get("second_tracker") == "confirmed" for m in run_models("main_text") for x in valid(recs("main_text", m))),
        "same", "valid and second_tracker == confirmed", kind="int")
    for anchor, pairs_ in [("by CoTracker3. By model: LTX-2 179", [("ltx2", 179), ("wan22_i2v_a14b", 170), ("hunyuan15_i2v", 161)]),
                           ("Wan2.2-5B 119, DynamiCrafter 103", [("wan22_ti2v_5b", 119), ("dynamicrafter", 103), ("ltx", 86),
                                                                 ("cogvideox", 69), ("cosmos2_2b", 67)]),
                           ("CogVideoX1.5 53.", [("cogvideox15_i2v", 53)])]:
        for m, v in pairs_:
            add(D5, anchor, str(v), (lambda m=m: len(valid(recs("main_text", m)))), f"runs/main_text/{m}/clips_rescored.jsonl",
                "label == valid", kind="int")
    inc0 = lambda c: (lambda: f"{sum(v['beta_in_ci'][0] <= 0 <= v['beta_in_ci'][1] for v in est_pairs(c).values())}/{len(est_pairs(c))}")
    add(D5, "   in 24/24 estimable model × system pairs (22/22 confirmed-only) and", "24/24", inc0(False),
        "results_v2/main_text_analysis.json:results.*.beta_in_ci", "experiments/v2_analyze.py; CI includes 0", kind="str")
    add(D5, "   in 24/24 estimable model × system pairs (22/22 confirmed-only) and", "22/22", inc0(True),
        "results_v2/main_text_confirmed_analysis.json", "same, confirmed-only", kind="str")
    add(D5, "   excludes 1 (faithful) in 19/24.", "19/24",
        lambda: f"{sum(not (v['beta_in_ci'][0] <= 1 <= v['beta_in_ci'][1]) for v in est_pairs().values())}/{len(est_pairs())}",
        "main_text_analysis.json", "CI excludes 1", kind="str")
    for anchor, factor, p_main, p_conf in [("   noise share significant (p < 0.01) in 14/22 pairs (16/21 confirmed-only);", "noise", "14/22", "16/21"),
                                           ("   scene share in 6/22 (5/21), mostly the older models", "scene", "6/22", "5/21"),
                                           ("request share in only 4/22", "request", "4/22", None)]:
        add(D5, anchor, p_main, (lambda f=factor: "{}/{}".format(*n_sig(f))),
            "main_text_analysis.json:results.*.decomposition.p_value", "count p < 0.01", kind="str", note=PERM_NOTE)
        if p_conf:
            add(D5, anchor, p_conf, (lambda f=factor: "{}/{}".format(*n_sig(f, True))),
                "main_text_confirmed_analysis.json", "same, confirmed-only", kind="str", note=PERM_NOTE)
    add(D5, "request share in only 4/22 (the same 4 in both", "the same 4",
        lambda: {k for k, v in dec_pairs().items() if v["p_value"]["request"] < 0.01}
        == {k for k, v in dec_pairs(True).items() if v["p_value"]["request"] < 0.01}, "both analyses", "set equality",
        kind="claim", note=PERM_NOTE)
    hm = lambda: median_by_theta("main_text", "hunyuan15_i2v", "projectile")
    add(D5, "3. **HunyuanVideo-1.5 partly responds to the request:** median ĝ 1.1 for the", "1.1", lambda: hm()[1.6],
        "runs/main_text/hunyuan15_i2v, valid projectile clips", "median theta_hat at g = 1.6")
    add(D5, "\"Moon\" request (1.6), rising from ~6–7 at g = 5–9.8 to ~9.4 at 12–15, then", "6–7",
        lambda: ", ".join(f"g={t}: {hm()[t]:.2f}" for t in (5, 7, 9.8)), "same", "medians", kind="qual")
    add(D5, "\"Moon\" request (1.6), rising from ~6–7 at g = 5–9.8 to ~9.4 at 12–15, then", "9.4",
        lambda: ", ".join(f"g={t}: {hm()[t]:.2f}" for t in (12, 15)), "same", "medians", kind="qual")
    add(D5, "   3.65 at g = 25; Spearman ρ 0.47;", "3.65", lambda: hm()[25], "same", "median at g = 25")
    hp = lambda: analysis()["results"]["hunyuan15_i2v/projectile"]
    add(D5, "   3.65 at g = 25; Spearman ρ 0.47;", "0.47", lambda: hp()["spearman_rho"], "main_text_analysis.json", "stored")
    for i, p in [(None, "0.08"), (0, "-0.30"), (1, "0.37")]:
        add(D5, "   3.65 at g = 25; Spearman ρ 0.47;", p,
            (lambda i=i: hp()["beta_in"] if i is None else hp()["beta_in_ci"][i]), "main_text_analysis.json", "stored")
    wm = lambda: median_by_theta("main_text", "wan22_i2v_a14b", "bouncing_ball")
    add(D5, "   (ê 0.82 vs 0.96–0.99 elsewhere).", "0.82", lambda: wm()[0.2], "runs/main_text/wan22_i2v_a14b, valid ball",
        "median at e = 0.2")
    add(D5, "   (ê 0.82 vs 0.96–0.99 elsewhere).", "0.96", lambda: min(v for t, v in wm().items() if t != 0.2), "same",
        "min median elsewhere")
    add(D5, "   (ê 0.82 vs 0.96–0.99 elsewhere).", "0.99", lambda: max(v for t, v in wm().items() if t != 0.2), "same",
        "max median elsewhere")
    add(D5, "falls (Wan2.2-A14B, ĝ = −14,", "-14",
        lambda: min(x["theta_hat"] for x in valid(recs("main_text", "wan22_i2v_a14b"), system="projectile")),
        "runs/main_text/wan22_i2v_a14b, valid projectile", "most negative theta_hat", kind="approx", tol=0.5)
    add(D5, "bounces (HunyuanVideo, ê ≈ 3.5–4.8,", "3.5–4.8",
        lambda: ", ".join(f"{x['theta_hat']:.2f} (cot {x.get('cot_theta_hat') or float('nan'):.2f})" for x in sorted(
            [x for x in valid(recs("main_text", "hunyuan15_i2v"), system="bouncing_ball") if x["theta_hat"] > 1.5],
            key=lambda x: x["theta_hat"])),
        "runs/main_text/hunyuan15_i2v, valid ball with e_hat > 1.5", "values (blob, CoTracker3)", kind="qual")
    add(D5, "**Seed-free tier (seeded vs API mode, 7 models):** β CIs overlap in 16/16", "16/16",
        lambda: "{}/{}".format(*ci_overlap_count()), "main_text_analysis.json: results vs compare_results", "overlap count",
        kind="str")
    add(D5, "rates differ at p < 0.01 in 5/21 pairs.", "5/21",
        lambda: f"{sum(p < 0.01 for p in api_valid_rate_tests().values())}/{len(api_valid_rate_tests())}",
        "runs/main_text and runs/api_text rescored, 7 models x 3 systems",
        "two-sided Fisher exact test on valid counts (RECREATED: the original test was not saved)", kind="str")
    # ---------------- STEP 6 ----------------
    D6 = S[6]
    for anchor, rel, vals in [("| text (regression) | 12/12 | 0.4% / 1.5% | ≤ 0.14 px |", "fcdry/text/simulator", ("0.4", "1.5", "0.14")),
                              ("| pair | 12/12 | 1.3% / 6.5% | ≤ 0.49 px |", "fcdry/frame/simulator_pair", ("1.3", "6.5", "0.49"))]:
        add(D6, anchor, "12/12", (lambda rel=rel: f"{len(valid(dry(rel)))}/{len(dry(rel))}"), f"results_v2/dryruns/{rel}",
            "valid / clips", kind="str")
        add(D6, anchor, vals[0], (lambda rel=rel: 100 * float(np.median(rel_errs(dry(rel))))), f"results_v2/dryruns/{rel}",
            "median relative error, %")
        add(D6, anchor, vals[1], (lambda rel=rel: 100 * max(rel_errs(dry(rel)))), f"results_v2/dryruns/{rel}", "max, %")
        add(D6, anchor, vals[2], (lambda rel=rel: max(e for x in dry(rel) for e in (x.get("key_frame_err_px") or []) if e is not None)),
            f"results_v2/dryruns/{rel}", "max key_frame_err_px", kind="le")
    pre_rel = "fcdry/frame/simulator_prefix"
    add(D6, "| prefix (16 fps, k = 5) | 12/12 |", "12/12", lambda: f"{len(valid(dry(pre_rel)))}/{len(dry(pre_rel))}",
        f"results_v2/dryruns/{pre_rel}", "valid / clips", kind="str")
    add(D6, "| prefix (16 fps, k = 5) | 12/12 |", "3",
        lambda: 100 * max(rel_errs([x for x in dry(pre_rel) if x["system"] != "bouncing_ball"])), "same",
        "max rel. error, projectile and slide, %", kind="le")
    add(D6, "| prefix (16 fps, k = 5) | 12/12 |", "4",
        lambda: 100 * min(rel_errs([x for x in dry(pre_rel) if x["system"] == "bouncing_ball"])), "same", "min, ball, %",
        kind="approx", tol=0.5)
    add(D6, "| prefix (16 fps, k = 5) | 12/12 |", "15",
        lambda: 100 * max(rel_errs([x for x in dry(pre_rel) if x["system"] == "bouncing_ball"])), "same", "max, ball, %",
        kind="approx", tol=0.5)
    add(D6, "| prefix (16 fps, k = 5) | 12/12 |", "0.14",
        lambda: max(e for x in dry(pre_rel) for e in (x.get("key_frame_err_px") or []) if e is not None), "same",
        "max key_frame_err_px", kind="le")
    add(D6, "| LTX-2 | prefix: 9 frames at latent index 0", "9", lambda: specs()["ltx2"]["frame_k"],
        "MODEL_SPECS['ltx2']['frame_k']", "spec", kind="int")
    add(D6, "| Cosmos-Predict2-2B | prefix: 5 frames", "5", lambda: specs()["cosmos2_2b"]["frame_k"],
        "MODEL_SPECS['cosmos2_2b']['frame_k']", "spec", kind="int")


# =============================================================================
# Steps 7-10 of the IVC revision (added 2026-11-28)
# =============================================================================
PL_RATERS = ("qwen3vl_30b_a3b", "qwen25vl_7b")


@functools.lru_cache(None)
def _plaus():
    mod = module(os.path.join(CODE_DIR, "experiments", "v2_plausibility_analysis.py"), "v2_plausibility_analysis")
    return mod.analyze(os.path.join(DATA["runs"], "main_text"), list(PL_RATERS))


def plaus():
    """experiments/v2_plausibility_analysis.analyze on runs/main_text (rating files + rescored labels)."""
    for m in run_models("main_text"):
        for rt in PL_RATERS:
            F("runs", f"main_text/{m}/plausibility_{rt}.jsonl")
        F("runs", f"main_text/{m}/clips_rescored.jsonl")
    return _plaus()


def rating_rows(rater):
    out = []
    for m in run_models("main_text"):
        with open(F("runs", f"main_text/{m}/plausibility_{rater}.jsonl")) as f:
            out += [json.loads(x) for x in f if x.strip()]
    return out


def pr(rater):
    return plaus()["per_rater"][rater]


def auroc_side(rater, side):
    ci = [d["auroc_ci95"] for d in pr(rater).values()]
    return sum((c[0] > 0.5) if side == "above" else (c[1] < 0.5) for c in ci)


def faith_zero(rater):
    return sum(d["rho_rel_err_pooled_ci95"][0] <= 0 <= d["rho_rel_err_pooled_ci95"][1] for d in pr(rater).values()
               if d.get("rho_rel_err_pooled_ci95"))


def hist_total(rater, k):
    return sum(d["hist"][str(k)] if str(k) in d["hist"] else d["hist"][k] for d in pr(rater).values())


def build_reports_v2():
    D7 = "results_v2/STEP7_REPORT.md"
    R3, R2 = PL_RATERS
    src = "runs/main_text/<model>/plausibility_<rater>.jsonl + clips_rescored.jsonl (labels, theta_hat)"
    how = "experiments/v2_plausibility_analysis.analyze"
    a = "9 generators × 304 clips = 2,736 clips per rater, 0"
    add(D7, a, "9", lambda: len(pr(R3)), src, "models rated", kind="int")
    add(D7, a, "2,736", lambda: sum(d["n"] for d in pr(R3).values()), src, f"{R3}: rated clips", kind="int")
    add(D7, a, "2,736", lambda: sum(d["n"] for d in pr(R2).values()), src, f"{R2}: rated clips", kind="int")
    add(D7, a, "0", lambda: sum("error" in x for rt in PL_RATERS for x in rating_rows(rt)), src,
        "rating rows with an error field, both raters", kind="int")
    for rt, repo, sha in [(R3, "Qwen/Qwen3-VL-30B-A3B-Instruct", "9c4b90e1"), (R2, "Qwen/Qwen2.5-VL-7B-Instruct", "cc594898")]:
        add(D7, f"| `{rt}` | {repo} @ {sha}", sha,
            lambda repo=repo: J("rev", "env/hf_snapshots.json")[repo]["revision"][:8], "env/hf_snapshots.json",
            "pinned snapshot revision", kind="str")
        add(D7, f"| `{rt}` | {repo} @ {sha}", "same revision in every rating row",
            lambda rt=rt, repo=repo: {x.get("revision", "")[:8] for x in rating_rows(rt)}
            == {J("rev", "env/hf_snapshots.json")[repo]["revision"][:8]}, src, "revision field of every row", kind="claim")
    add(D7, "Prompt: v1's verbatim (sha 152c79cfd04b628f", "152c79cfd04b628f",
        lambda: "/".join(sorted({x.get("prompt_sha") for rt in PL_RATERS for x in rating_rows(rt)})), src,
        "prompt_sha field of every rating row (both raters)", kind="str")
    a = "Qwen3-VL-30B: 0.31–0.70 across the nine"
    add(D7, a, "0.31", lambda: min(d["auroc_valid"] for d in pr(R3).values()), src, how + ": min AUROC (valid vs not)")
    add(D7, a, "0.70", lambda: max(d["auroc_valid"] for d in pr(R3).values()), src, how + ": max AUROC")
    a = "generators; the CI lies above 0.5 for 3 generators"
    add(D7, a, "3", lambda: auroc_side(R3, "above"), src, "AUROC CI lower bound > 0.5", kind="int")
    add(D7, a, "3", lambda: auroc_side(R3, "below"), src, "AUROC CI upper bound < 0.5", kind="int")
    for a, m, p in [("(Cosmos 0.31, Hunyuan 0.38,", "cosmos2_2b", "0.31"), ("(Cosmos 0.31, Hunyuan 0.38,", "hunyuan15_i2v", "0.38"),
                    ("DynamiCrafter 0.40: clips that pass", "dynamicrafter", "0.40")]:
        add(D7, a, p, lambda m=m: pr(R3)[m]["auroc_valid"], src, f"{R3} AUROC, {m}")
    a = "0.42–0.83, above 0.5 for 6 generators, below for 1"
    add(D7, a, "0.42", lambda: min(d["auroc_valid"] for d in pr(R2).values()), src, f"{R2}: min AUROC")
    add(D7, a, "0.83", lambda: max(d["auroc_valid"] for d in pr(R2).values()), src, f"{R2}: max AUROC")
    add(D7, a, "6", lambda: auroc_side(R2, "above"), src, "AUROC CI lower bound > 0.5", kind="int")
    add(D7, a, "1", lambda: auroc_side(R2, "below"), src, "AUROC CI upper bound < 0.5", kind="int")
    add(D7, "Qwen3-VL-30B: the CI includes 0 for all 9 generators", "9", lambda: faith_zero(R3), src,
        "pooled Spearman(expected, relative error) on valid clips, ranked within model x system: CI contains 0",
        kind="int")
    a = "CI includes 0 for 7 of 9; CogVideoX"
    add(D7, a, "7", lambda: faith_zero(R2), src, "same, Qwen2.5-VL-7B", kind="int")
    add(D7, a, "−0.29", lambda: pr(R2)["cogvideox"]["rho_rel_err_pooled"], src, "pooled rho, CogVideoX-5B")
    add(D7, a, "−0.25", lambda: pr(R2)["ltx2"]["rho_rel_err_pooled"], src, "pooled rho, LTX-2")
    add(D7, "With 18 tests at the 5% level", "18",
        lambda: sum(d.get("rho_rel_err_pooled") is not None for rt in PL_RATERS for d in pr(rt).values()), src,
        "pooled faithfulness tests, both raters", kind="int")
    a = "Qwen3-VL-30B almost never answers 2 (6 of 2,736)"
    add(D7, a, "6", lambda: hist_total(R3, 2), src, "greedy score = 2, all clips", kind="int")
    add(D7, a, "53", lambda: 100 * hist_total(R3, 5) / sum(d["n"] for d in pr(R3).values()), src, "% greedy score = 5")
    add(D7, "almost never answers 5 (25 of 2,736)", "25", lambda: hist_total(R2, 5), src, f"{R2}: greedy score = 5",
        kind="int")
    ag = lambda: plaus()["agreement"]
    a = "quadratic-weighted κ from −0.13 (Hunyuan) to 0.43 (Cosmos)"
    add(D7, a, "−0.13", lambda: min(d["kappa_quadratic"] for d in ag().values()), src, how + ": min kappa (quadratic)")
    add(D7, a, "0.43", lambda: max(d["kappa_quadratic"] for d in ag().values()), src, "max kappa")
    add(D7, a, "min at Hunyuan, max at Cosmos",
        lambda: (min(ag(), key=lambda m: ag()[m]["kappa_quadratic"]), max(ag(), key=lambda m: ag()[m]["kappa_quadratic"]))
        == ("hunyuan15_i2v", "cosmos2_2b"), src, "argmin / argmax", kind="claim")
    a = "Spearman ρ of expected scores −0.04 to 0.81"
    add(D7, a, "−0.04", lambda: min(d["rho"] for d in ag().values()), src, "min Spearman between raters")
    add(D7, a, "0.81", lambda: max(d["rho"] for d in ag().values()), src, "max Spearman between raters")
    a = "(0/9 and 2/9 weak"
    add(D7, a, "0/9", lambda: f"{len(pr(R3)) - faith_zero(R3)}/{len(pr(R3))}", src, "CI excludes 0, Qwen3-VL-30B",
        kind="str")
    add(D7, a, "2/9", lambda: f"{len(pr(R2)) - faith_zero(R2)}/{len(pr(R2))}", src, "CI excludes 0, Qwen2.5-VL-7B",
        kind="str")


# ---------------------------------------------------------------------------
# Step 6: frame-implied channel (pilot_frame, main_frame), and the frame figure (added 2026-11-28)
# ---------------------------------------------------------------------------
FRAME_MODELS = ("dynamicrafter", "wan22_i2v_a14b", "ltx2", "cosmos2_2b")


def mstr(x, d=2):
    """Format like the reports: fixed decimals, Unicode minus."""
    return f"{x:.{d}f}".replace("-", "−")


def ci_str(b, ci, sweep=None):
    s = f"{mstr(b)} [{mstr(ci[0])}, {mstr(ci[1])}]"
    return s + (f" ({mstr(sweep[0])}, {mstr(sweep[1])})" if sweep else "")


def vhat(run, model, system, theta):
    """Valid theta_hat of one grid point, ordered by (scene seed, noise seed)."""
    v = valid(recs(run, model), system=system, theta=theta)
    return [x["theta_hat"] for x in sorted(v, key=lambda x: (x["scene_seed"], x["noise_seed"]))]


def lst(vals, d):
    return ", ".join(f"{v:.{d}f}" for v in vals)


def ok_recs(run, model):
    return [x for x in recs(run, model) if "error" not in x]


def kfe(run, model):
    return [e for x in ok_recs(run, model) for e in (x.get("key_frame_err_px") or []) if e is not None]


def frame_json():
    return J("v2", "main_frame_frame.json")


def frame_an():
    return J("v2", "main_frame_analysis.json")["results"]


def fa():
    return module(os.path.join(CODE_DIR, "experiments", "v2_frame_analysis.py"), "v2_frame_analysis")


@functools.lru_cache(None)
def _cond_track(system, theta, seed, mode, k=5, fps=None):
    from physweep.conditioning import build_conditioning
    from physweep.validity import centroid_track_above, shape_stats
    fr = np.stack(build_conditioning(dict(system=system, theta=theta, scene_seed=seed, style="structured",
                                          channel="frame"), mode, k=k, model_fps=fps)["frames"])
    cx, cy = centroid_track_above(fr, shape_stats(fr)["ground_row0"])
    return fr, cx, cy


def gate2(what, theta=None, k=None, fps=None):
    """Ideal observer on the conditioning frames, mean over scene seeds 0-3 (physweep.conditioning)."""
    F("code", "physweep/conditioning.py")
    vals = []
    for s in range(4):
        if what == "rise":                    # projectile pair: height gained first -> middle key frame (px)
            _, cx, cy = _cond_track("projectile", theta, s, "pair")
            vals.append(cy[0] - cy[1])
        elif what == "slide_disp":            # slide pair: ball displacement first -> last key frame (px)
            _, cx, cy = _cond_track("inclined_slide", theta, s, "pair")
            vals.append(math.hypot(cx[1] - cx[0], cy[1] - cy[0]))
        elif what == "prefix_range":          # slide prefix: spread of along-slope displacement over in-range mu
            a = np.deg2rad(__import__("physweep.design", fromlist=["load_cfg"]).load_cfg()["systems"]["inclined_slide"]["incline_deg"])
            d = []
            for mu in (0.1, 0.2, 0.3, 0.4):
                _, cx, cy = _cond_track("inclined_slide", mu, s, "prefix", k, fps)
                d.append((cx[-1] - cx[0]) * np.cos(a) + (cy[-1] - cy[0]) * np.sin(a))
            vals.append(max(d) - min(d))
        elif what == "ball_shift":            # ball pair: last-key-frame position vs e = 0.2 (px)
            _, cx, cy = _cond_track("bouncing_ball", theta, s, "pair")
            _, cx0, cy0 = _cond_track("bouncing_ball", 0.2, s, "pair")
            vals.append(math.hypot(cx[1] - cx0[1], cy[1] - cy0[1]))
        elif what == "ball_identical":        # both key frames pixel-identical to e = 0.2
            f1, _, _ = _cond_track("bouncing_ball", theta, s, "pair")
            f0, _, _ = _cond_track("bouncing_ball", 0.2, s, "pair")
            vals.append(float(np.array_equal(f1, f0)))
    return float(np.mean(vals))


@functools.lru_cache(None)
def _win_clips(path):
    with open(path) as f:
        return tuple(json.loads(x) for x in f if x.strip())


def win_clips():
    return _win_clips(F("v2", "window_sensitivity_clips.jsonl"))


def win_stats(run, model, system):
    """seed_free (v2_analyze) on the window-valid clips of one run/model/system."""
    from v2_analyze import seed_free
    cs = [c for c in win_clips() if c["run"] == run and c["model"] == model and c["system"] == system]
    v = [c for c in cs if c["label"] == "valid" and c["theta_hat"] is not None]
    return seed_free(v, len(cs))


def rebound_gaps(model="ltx2"):
    """Ball bottom to drawn floor line (px) at the lowest point, frame-channel projectile clips that rebound."""
    from physweep.fits import contact_index
    from physweep.render import DISK_RADIUS
    out = []
    for x in ok_recs("main_frame", model):
        if x["system"] == "projectile" and fa().early_rebound(x):
            cy = fa().track(x, "blob_cy")[x.get("n_given") or 0:]
            k = contact_index(cy, x["ground_row0"])
            out.append(x["ground_row0"] - (np.nanmax(cy[:k]) + DISK_RADIUS))
    return np.array(out)


def pilot_profile(model, system, theta, key):
    return float(np.median([fa().profile(x)[key] for x in ok_recs("pilot_frame", model)
                            if fa().is_valid(x) and x["system"] == system and x["theta"] == theta]))


def build_frame_reports():
    D6, D10 = S[6], "results_v2/STEP10_REPORT.md"
    PR = "runs/pilot_frame/<model>/clips_rescored.jsonl"
    MR = "runs/main_frame/<model>/clips_rescored.jsonl"
    FJ, AJ = "results_v2/main_frame_frame.json (v2_frame_analysis.py)", "results_v2/main_frame_analysis.json (v2_analyze.py)"
    # ---- pilot -----------------------------------------------------------------------------------
    a = "run `pilot_frame`: 12"
    add(D6, a, "12", lambda: {len(recs("pilot_frame", m)) for m in FRAME_MODELS} == {12} and 12, PR, "clips per model",
        kind="int")
    add(D6, "clips per model (lowest and highest in-range θ, scene seeds 0–1, noise seed 1000), 0 errors", "0",
        lambda: sum("error" in x for m in FRAME_MODELS for x in recs("pilot_frame", m)), PR, "records with error",
        kind="int")
    add(D6, "no label changed on rescoring", "0 label changes",
        lambda: sum(label_changes("pilot_frame").values()) == 0, PR, "original_label vs label", kind="claim")
    for anchor, m, med, mx in [("DynamiCrafter 0.22 / 0.36 px", "dynamicrafter", "0.22", "0.36"),
                               ("Wan2.2-A14B 0.20 / 0.50 px", "wan22_i2v_a14b", "0.20", "0.50"),
                               ("LTX-2 0.12 / 2.18 px (one clip", "ltx2", "0.12", "2.18"),
                               ("Cosmos 0.22 / 0.33 px", "cosmos2_2b", "0.22", "0.33")]:
        add(D6, anchor, med, lambda m=m: float(np.median(kfe("pilot_frame", m))), PR,
            "median key_frame_err_px over all key frames")
        add(D6, anchor, mx, lambda m=m: max(kfe("pilot_frame", m)), PR, "max key_frame_err_px")
    add(D6, "LTX-2 0.12 / 2.18 px (one clip", "one clip, 9th prefix frame",
        lambda: [(i, round(e, 2)) for x in ok_recs("pilot_frame", "ltx2") for i, e in enumerate(x["key_frame_err_px"] or [])
                 if e is not None and e > 2] == [(8, 2.18)], PR, "key frames > 2 px: (index, error)", kind="claim")
    # gate 2 (ideal observer)
    a = "| system | pair (first + middle/last frame) | prefix (LTX-2: 9 frames at 24 fps"
    for v, fn in [("9", lambda: specs()["ltx2"]["frame_k"]), ("24", lambda: specs()["ltx2"]["fps"]),
                  ("5", lambda: specs()["cosmos2_2b"]["frame_k"]), ("16", lambda: specs()["cosmos2_2b"]["fps"])]:
        add(D6, a, v, fn, "physweep/generators.py MODEL_SPECS", "spec", kind="int")
    G2 = "physweep/conditioning.build_conditioning on ground-truth scenes, scene seeds 0-3"
    a = "| projectile | strong: key-frame rise 23 px (g=5) to 69 px (g=15)"
    add(D6, a, "23", lambda: gate2("rise", 5), G2, "mean px rise, first -> middle key frame, g = 5")
    add(D6, a, "69", lambda: gate2("rise", 15), G2, "same, g = 15")
    a = "| inclined slide | weak: displacement 112 → 92 px over μ = 0.1 → 0.4"
    add(D6, a, "112", lambda: gate2("slide_disp", 0.1), G2, "mean px displacement first -> last key frame, mu = 0.1")
    add(D6, a, "92", lambda: gate2("slide_disp", 0.4), G2, "same, mu = 0.4")
    add(D6, a, "2.5", lambda: gate2("prefix_range", k=9, fps=24), G2,
        "LTX-2 prefix (9 frames, 24 fps): max - min along-slope displacement over mu = 0.1-0.4")
    add(D6, a, "1.4", lambda: gate2("prefix_range", k=5, fps=16), G2, "Cosmos prefix (5 frames, 16 fps), same")
    a = "| bouncing ball | **almost none**: both key frames are pixel-identical for e = 0.2–0.6"
    add(D6, a, "identical for e = 0.2, 0.35, 0.6; not for 0.7",
        lambda: all(gate2("ball_identical", e) == 1.0 for e in (0.35, 0.6)) and gate2("ball_identical", 0.7) == 0.0,
        G2, "np.array_equal of both key frames vs e = 0.2, every scene seed", kind="claim")
    for e, v in [(0.7, "0.2"), (0.8, "1.1"), (0.9, "7.3"), (0.97, "3.5")]:
        add(D6, a, v, lambda e=e: gate2("ball_shift", e), G2, f"mean px shift of the last key frame's ball vs e = 0.2, e = {e}")
    # pilot results table
    for anchor, m, cells in [
        ("| DynamiCrafter (pair) | 7/12 |", "dynamicrafter",
         [("projectile", 5, 2, "1.87, 2.93"), ("projectile", 15, 2, "7.20, 14.65"), ("inclined_slide", 0.1, 2, "2.87"),
          ("inclined_slide", 0.4, 2, "1.42, 1.48")]),
        ("| Wan2.2-A14B (pair) | 9/12 |", "wan22_i2v_a14b",
         [("projectile", 5, 1, "92.8, 117.1"), ("projectile", 15, 1, "16.3, 16.1"), ("inclined_slide", 0.1, 2, "1.34, 1.49"),
          ("inclined_slide", 0.4, 2, "1.67, 1.71"), ("bouncing_ball", 0.9, 2, "0.93")]),
        ("| LTX-2 (prefix) | 8/12 |", "ltx2",
         [("projectile", 15, 2, "9.13"), ("inclined_slide", 0.1, 2, "1.14, 1.16"), ("inclined_slide", 0.4, 2, "1.13, 1.16"),
          ("bouncing_ball", 0.6, 2, "0.97"), ("bouncing_ball", 0.9, 2, "0.96, 1.10")]),
        ("| Cosmos (prefix) | 2/12 |", "cosmos2_2b",
         [("inclined_slide", 0.1, 2, "1.72"), ("inclined_slide", 0.4, 2, "1.71")])]:
        add(D6, anchor, anchor.split("|")[2].strip(),
            lambda m=m: f"{len(valid(recs('pilot_frame', m)))}/{len(recs('pilot_frame', m))}", PR, "valid / clips", kind="str")
        for system, th, d, printed in cells:
            add(D6, anchor, printed, lambda m=m, system=system, th=th, d=d: lst(vhat("pilot_frame", m, system, th), d), PR,
                f"valid theta_hat, {system} theta = {th}, scene-seed order", kind="str")
    for anchor, m, system in [("| DynamiCrafter (pair) | 7/12 |", "dynamicrafter", "bouncing_ball"),
                              ("| Cosmos (prefix) | 2/12 |", "cosmos2_2b", "projectile"),
                              ("| Cosmos (prefix) | 2/12 |", "cosmos2_2b", "bouncing_ball")]:
        add(D6, anchor, "0/4 valid", lambda m=m, system=system: len(valid(recs("pilot_frame", m), system=system)) == 0
            and sum(x["system"] == system for x in recs("pilot_frame", m)) == 4, PR, f"{system}: no valid clip of 4", kind="claim")
    # pilot readings
    add(D6, "linear interpolation gives g = 0 and μ = tan 60° = 1.73", "1.73", lambda: math.tan(math.radians(60)),
        "calculation", "tan(60 deg)")
    a = "the true θ. Wan2.2 at g = 15 follows the physical profile (RMS 1.2 px from it vs 14.6 px from linear"
    add(D6, a, "1.2", lambda: pilot_profile("wan22_i2v_a14b", "projectile", 15, "rms_physics"), PR,
        "v2_frame_analysis.profile: RMS along the fitted coordinate to the true motion, median over the 2 valid clips")
    add(D6, a, "14.6", lambda: pilot_profile("wan22_i2v_a14b", "projectile", 15, "rms_linear"), PR, "same, to constant-speed motion")
    sl = lambda: sorted(x["theta_hat"] for m in ("dynamicrafter", "wan22_i2v_a14b") for x in valid(recs("pilot_frame", m), system="inclined_slide"))
    a = "on the slide both pair models land much closer to the linear reference than to the true μ (μ̂ 1.34–1.71,"
    add(D6, a, "1.34", lambda: sl()[0], PR, "pair-mode valid slide mu_hat, both models: min")
    add(D6, a, "1.71", lambda: sl()[-2], PR, "second largest (the largest is the DynamiCrafter clip below)")
    add(D6, "one DynamiCrafter clip 2.87, i.e. decelerating", "2.87",
        lambda: max(x["theta_hat"] for x in valid(recs("pilot_frame", "dynamicrafter"), system="inclined_slide")), PR,
        "largest pair-mode slide mu_hat (DynamiCrafter)")
    a = "rises above its start (energy gain). The fit uses only the pre-contact fall, so θ̂ ≈ 93–117 is a correct"
    add(D6, a, "93", lambda: min(vhat("pilot_frame", "wan22_i2v_a14b", "projectile", 5)), PR, "Wan2.2 g = 5 valid g_hat: min")
    add(D6, a, "117", lambda: max(vhat("pilot_frame", "wan22_i2v_a14b", "projectile", 5)), PR, "max")
    ib = lambda m: [b for b in (fa().inserted_bounce(x) for x in ok_recs("pilot_frame", m) if x["system"] == "projectile") if b is not None]
    a = "key frame: 2/4 Wan2.2 projectile clips, 0/4 DynamiCrafter)"
    add(D6, a, "2/4", lambda: f"{sum(ib('wan22_i2v_a14b'))}/{len(ib('wan22_i2v_a14b'))}", PR,
        "v2_frame_analysis.inserted_bounce: floor contact before the last frame, clips with a track", kind="str")
    add(D6, a, "0/4", lambda: f"{sum(ib('dynamicrafter'))}/{len(ib('dynamicrafter'))}", PR, "same, DynamiCrafter", kind="str")
    a = "μ = 0.1 and 0.4 (μ̂ 1.13–1.16), and its ball converges to e ≈ 1"
    lt = lambda: [x["theta_hat"] for x in valid(recs("pilot_frame", "ltx2"), system="inclined_slide")]
    add(D6, a, "1.13", lambda: min(lt()), PR, "LTX-2 valid slide mu_hat: min")
    add(D6, a, "1.16", lambda: max(lt()), PR, "max")
    add(D6, "continues at constant speed (μ̂ ≈ 1.71 ≈ tan 60°)", "1.71",
        lambda: float(np.mean([x["theta_hat"] for x in valid(recs("pilot_frame", "cosmos2_2b"), system="inclined_slide")])),
        PR, "Cosmos valid slide mu_hat, mean of 2 (1.72, 1.71)", kind="approx", tol=0.01)
    # main-run plan (estimates from the pilot)
    sec = lambda m: float(np.median([x["gen_seconds"] for x in ok_recs("pilot_frame", m)]))
    nclip = lambda m: len(recs("main_frame", m))
    est = lambda m: nclip(m) * sec(m) / 3600
    PM = "pilot gen_seconds (runs/pilot_frame) x main_frame clip count; generation only, model load excluded"
    for anchor, m, n, h in [("(DynamiCrafter, projectile + slide, 208 clips, ~6 GPU-h)", "dynamicrafter", "208", "6"),
                            ("(Wan2.2-A14B 208 clips in 2 shards ~9 GPU-h;", "wan22_i2v_a14b", "208", "9"),
                            ("LTX-2 304 clips ~2 GPU-h; Cosmos 304 clips", "ltx2", "304", "2"),
                            ("in 3 shards ~24 GPU-h). Total ≈ 41 GPU-h.", "cosmos2_2b", "304", "24")]:
        if m != "cosmos2_2b":
            add(D6, anchor, n, lambda m=m: nclip(m), MR, "clips in main_frame", kind="int")
        add(D6, anchor, h, lambda m=m: est(m), PM, "clips x median pilot s/clip / 3600", kind="approx", tol=0.5)
    add(D6, "LTX-2 304 clips ~2 GPU-h; Cosmos 304 clips", "304", lambda: nclip("cosmos2_2b"), MR, "Cosmos clips", kind="int")
    add(D6, "in 3 shards ~24 GPU-h). Total ≈ 41 GPU-h.", "41", lambda: sum(round(est(m)) for m in FRAME_MODELS), PM,
        "sum of the four rounded estimates", kind="int")
    a = "Per-clip times from the pilot: DynamiCrafter 107 s, Wan2.2 149 s"
    add(D6, a, "107", lambda: sec("dynamicrafter"), PR, "median gen_seconds, 12 pilot clips", kind="approx", tol=1)
    add(D6, a, "149", lambda: sec("wan22_i2v_a14b"), PR, "same (148.5 s)", kind="approx", tol=1)
    a = "(+33 min load), LTX-2 20 s (+26 min load), Cosmos 282 s."
    add(D6, a, "33", lambda: _json("runs", "pilot_frame/wan22_i2v_a14b/run_meta_shard0.json")["load_seconds"] / 60,
        "runs/pilot_frame/wan22_i2v_a14b/run_meta_shard0.json", "load_seconds / 60")
    add(D6, a, "20", lambda: sec("ltx2"), PR, "median gen_seconds", kind="approx", tol=1)
    add(D6, a, "26", lambda: _json("runs", "pilot_frame/ltx2/run_meta_shard0.json")["load_seconds"] / 60,
        "runs/pilot_frame/ltx2/run_meta_shard0.json", "load_seconds / 60")
    add(D6, a, "282", lambda: sec("cosmos2_2b"), PR, "median gen_seconds (281.4 s; the log prints whole seconds)",
        kind="approx", tol=1)
    # ---- main run --------------------------------------------------------------------------------
    a = "483548 (Wan2.2-A14B, LTX-2, Cosmos): 1,024 clips (Cosmos 304,"
    add(D6, a, "1,024", lambda: sum(nclip(m) for m in FRAME_MODELS), MR, "clips, 4 models", kind="int")
    add(D6, a, "304", lambda: nclip("cosmos2_2b"), MR, "Cosmos", kind="int")
    a = "LTX-2 304, Wan2.2 208, DynamiCrafter 208), 0 errors, all rescored."
    for m, v in [("ltx2", "304"), ("wan22_i2v_a14b", "208"), ("dynamicrafter", "208")]:
        add(D6, a, v, lambda m=m: nclip(m), MR, m, kind="int")
    add(D6, a, "0", lambda: sum("error" in x for m in FRAME_MODELS for x in recs("main_frame", m)), MR, "errors", kind="int")
    add(D6, a, "all rescored", lambda: all(os.path.exists(os.path.join(DATA["runs"], "main_frame", m, "clips_rescored.jsonl"))
                                           and all("original_label" in x for x in recs("main_frame", m)) for m in FRAME_MODELS),
        MR, "every record carries original_label (written by v2_rescore.py)", kind="claim")
    a = "**Key frames are reproduced** by all four models: median error 0.12–0.26 px; 3 LTX-2 bouncing-ball clips"
    add(D6, a, "0.12", lambda: min(d["key_frame_err_median"] for d in frame_json().values()), FJ, "min over model/system medians")
    add(D6, a, "0.26", lambda: max(d["key_frame_err_median"] for d in frame_json().values()), FJ, "max")
    add(D6, a, "3", lambda: frame_json()["ltx2/bouncing_ball"]["clips_missing_a_key_frame"], FJ,
        "clips with a key frame > 2 px off or untracked", kind="int")
    add(D6, "miss a prefix frame by more than 2 px (max 2.24 px).", "2.24",
        lambda: max(d["key_frame_err_max"] for d in frame_json().values()), FJ, "max key-frame error")
    rows = [("| LTX-2 / projectile | prefix |", "ltx2/projectile", True), ("| LTX-2 / slide | prefix |", "ltx2/inclined_slide", False),
            ("| LTX-2 / ball | prefix |", "ltx2/bouncing_ball", True), ("| Cosmos / projectile | prefix |", "cosmos2_2b/projectile", None),
            ("| Cosmos / slide | prefix |", "cosmos2_2b/inclined_slide", False),
            ("| DynamiCrafter / projectile | pair |", "dynamicrafter/projectile", False),
            ("| DynamiCrafter / slide | pair |", "dynamicrafter/inclined_slide", False),
            ("| Wan2.2 / projectile | pair |", "wan22_i2v_a14b/projectile", False),
            ("| Wan2.2 / slide | pair |", "wan22_i2v_a14b/inclined_slide", True)]
    for anchor, key, sweep in rows:
        line = next(l for l in doc_lines(D6) if l.startswith(anchor))
        cells = [c.strip() for c in line.strip("|").split("|")]
        add(D6, anchor, cells[2], lambda key=key: f"{frame_json()[key]['frame']['n_valid']}/{frame_json()[key]['frame']['n_clips']}",
            FJ, "valid / clips, frame channel", kind="str")
        fr, tx = (lambda key=key: frame_json()[key]["frame"]), (lambda key=key: frame_json()[key]["text"])
        if sweep is None:
            add(D6, anchor, "– (no valid clip)", lambda fr=fr: "beta_in" not in fr(), FJ, "no in-range slope", kind="claim")
        else:
            add(D6, anchor, cells[3].replace("**", "").split(":")[0].strip(),
                lambda fr=fr, sweep=sweep: ci_str(fr()["beta_in"], fr()["beta_in_ci"], fr()["beta_in_ci_sweep"] if sweep else None),
                FJ, "beta_in [clip-bootstrap CI]" + (" (sweep-bootstrap CI)" if sweep else ""), kind="str")
        add(D6, anchor, cells[4], lambda tx=tx: ci_str(tx()["beta_in"], tx()["beta_in_ci"]), FJ,
            "text channel (runs/main_text), beta_in [clip CI]", kind="str")
    a = "prefix's acceleration: median ĝ 1.50, 3.84, 5.00, 7.07, 9.71, 14.78, 20.29 for g = 1.6 … 25 (valid clips)"
    add(D6, a, "1.50, 3.84, 5.00, 7.07, 9.71, 14.78, 20.29",
        lambda: lst(median_by_theta("main_frame", "ltx2", "projectile").values(), 2), MR, "median valid g_hat per g", kind="str")
    a = "same model ignores g in the text channel. Request share of θ̂ variance 0.19 (p = 0.004)."
    add(D6, a, "0.19", lambda: frame_an()["ltx2/projectile"]["decomposition"]["corrected"]["request"], AJ,
        "chance-corrected request share")
    add(D6, a, "0.004", lambda: frame_an()["ltx2/projectile"]["decomposition"]["p_value"]["request"], AJ, "permutation p",
        note=PERM_NOTE)
    vc = lambda th: len(valid(recs("main_frame", "ltx2"), system="projectile", theta=th))
    a = "2. **Valid rate falls with g for LTX-2** (16/16 clips at g = 1.6; 3–6/16 at g ≥ 9.8)."
    add(D6, a, "16/16", lambda: f"{vc(1.6)}/{sum(x['system'] == 'projectile' and x['theta'] == 1.6 for x in recs('main_frame', 'ltx2'))}",
        MR, "valid / clips at g = 1.6", kind="str")
    add(D6, a, "3–6/16", lambda: f"{min(vc(t) for t in (9.8, 12, 15, 25))}–{max(vc(t) for t in (9.8, 12, 15, 25))}/16", MR,
        "valid counts at g = 9.8, 12, 15, 25", kind="str")
    a = "the ball's bottom stops a few pixels above the drawn floor line (median 5.7 px, 10th–90th percentile 2.9–16.0"
    add(D6, a, "5.7", lambda: float(np.median(rebound_gaps())), MR, "early_rebound clips: floor row - (lowest centroid + radius)")
    add(D6, a, "2.9", lambda: float(np.percentile(rebound_gaps(), 10)), MR, "10th percentile")
    add(D6, a, "16.0", lambda: float(np.percentile(rebound_gaps(), 90)), MR, "90th percentile")
    a = "px; corrected 2026-11-28 from an eyeballed \"10–25 px\") and rebounds without touching it (48/112 clips, 43 of"
    reb = lambda: frame_json()["ltx2/projectile"]["early_rebound"]["frame"]
    add(D6, a, "48/112", lambda: f"{reb()['n']}/{reb()['n_tracked']}", FJ, "early_rebound, frame channel", kind="str")
    add(D6, a, "43", lambda: reb()["invalid_fit"], FJ, "of them labelled invalid_fit", kind="int")
    add(D6, "its 52 invalid_fit). The fit window ends only at contact", "52", lambda: frame_an()["ltx2/projectile"]["labels"]["invalid_fit"],
        AJ, "invalid_fit clips, LTX-2 projectile", kind="int")
    a = "3. **Cosmos follows the prefix for about one second, then the object degrades.** Registered: 0/112 projectile"
    add(D6, a, "0/112", lambda: f"{frame_json()['cosmos2_2b/projectile']['frame']['n_valid']}/{frame_json()['cosmos2_2b/projectile']['frame']['n_clips']}",
        FJ, "valid / clips", kind="str")
    a = "clips valid (93-frame, 5.8-s clips; the ball shrinks and fades)."
    add(D6, a, "93", lambda: {x["n_frames_out"] for x in ok_recs("main_frame", "cosmos2_2b")} == {93} and 93, MR, "n_frames_out",
        kind="int")
    add(D6, a, "5.8", lambda: 93 / specs()["cosmos2_2b"]["fps"], "MODEL_SPECS fps", "93 frames / 16 fps")
    WS = "results_v2/window_sensitivity_clips.jsonl (v2_window_sensitivity.py), seed_free on window-valid clips"
    a = "rules (exploratory, `window_sensitivity.md`): 93/112 valid, β = 0.71 [0.54, 0.89]."
    w = lambda: win_stats("main_frame", "cosmos2_2b", "projectile")
    add(D6, a, "93/112", lambda: f"{w()['n_valid']}/{w()['n_clips']}", WS, "window-valid / clips", kind="str")
    add(D6, a, "0.71", lambda: w()["beta_in"], WS, "beta_in")
    add(D6, a, "0.54", lambda: w()["beta_in_ci"][0], WS, "CI low")
    add(D6, a, "0.89", lambda: w()["beta_in_ci"][1], WS, "CI high")
    pp = lambda key: frame_json()[key]["pair_profile"]
    a = "constant-speed motion than to the true motion in most clips: DynamiCrafter projectile 36/102 closer to"
    add(D6, a, "36/102", lambda: f"{pp('dynamicrafter/projectile')['closer_to_physics']}/{pp('dynamicrafter/projectile')['n']}", FJ,
        "valid clips closer to the true motion than to constant speed", kind="str")
    a = "physics (median RMS 6.1 px physics vs 3.9 px linear), slide 5/85; Wan2.2 projectile 30/97, slide 0/92 (1.0 px"
    add(D6, a, "6.1", lambda: pp("dynamicrafter/projectile")["median_rms_physics"], FJ, "median RMS to true motion")
    add(D6, a, "3.9", lambda: pp("dynamicrafter/projectile")["median_rms_linear"], FJ, "median RMS to constant speed")
    for key, v in [("dynamicrafter/inclined_slide", "5/85"), ("wan22_i2v_a14b/projectile", "30/97"), ("wan22_i2v_a14b/inclined_slide", "0/92")]:
        add(D6, a, v, lambda key=key: f"{pp(key)['closer_to_physics']}/{pp(key)['n']}", FJ, f"{key}: closer to physics", kind="str")
    add(D6, a, "1.0", lambda: pp("wan22_i2v_a14b/inclined_slide")["median_rms_linear"], FJ, "Wan2.2 slide median RMS to constant speed")
    a = "from linear). Wan2.2's small positive slide slope: μ̂ rises from 1.59 to 1.71 over the grid, just below"
    wm = lambda: list(median_by_theta("main_frame", "wan22_i2v_a14b", "inclined_slide").values())
    add(D6, a, "1.59", lambda: wm()[0], MR, "median valid mu_hat at the lowest mu (0.01)")
    add(D6, a, "1.71", lambda: max(wm()), MR, "largest median over the grid")
    add(D6, a, "rises (lowest at the lowest mu)", lambda: wm()[0] == min(wm()), MR, "the lowest median is at mu = 0.01",
        kind="claim")
    add(D6, "tan 60° = 1.73 (constant speed), i.e. a slight acceleration", "1.73", lambda: math.tan(math.radians(60)),
        "calculation", "tan(60 deg)")
    a = "established. Wan2.2 meets the apex key frame by inserting a bounce in 33/112 projectile clips."
    ibm = lambda: frame_json()["wan22_i2v_a14b/projectile"]["inserted_bounce"]
    add(D6, a, "33/112", lambda: f"{ibm()['n']}/{ibm()['n_tracked']}", FJ, "inserted_bounce", kind="str")
    a = "β = 0.71 [0.56, 0.86], ρ = 0.90 on 108/112 clips, and leaves every text-channel slope CI including 0; the"
    lw = lambda: win_stats("main_frame", "ltx2", "projectile")
    add(D6, a, "0.71", lambda: lw()["beta_in"], WS, "LTX-2 projectile, window beta_in")
    add(D6, a, "0.56", lambda: lw()["beta_in_ci"][0], WS, "CI low")
    add(D6, a, "0.86", lambda: lw()["beta_in_ci"][1], WS, "CI high")
    add(D6, a, "0.90", lambda: lw()["spearman_rho"], WS, "Spearman rho, full grid")
    add(D6, a, "108/112", lambda: f"{lw()['n_valid']}/{lw()['n_clips']}", WS, "window-valid / clips", kind="str")
    add(D6, a, "every text-channel CI includes 0",
        lambda: all(win_stats(r, m, s)["beta_in_ci"][0] <= 0 <= win_stats(r, m, s)["beta_in_ci"][1]
                    for r in ("main_text", "shaded_text") for m in {c["model"] for c in win_clips() if c["run"] == r}
                    for s in ("projectile", "inclined_slide") if win_stats(r, m, s).get("beta_in_ci")),
        WS, "window beta_in CI contains 0 for every main_text and shaded_text model x system", kind="claim")
    LF = "results_v2/lostframe_check.json (v2_lostframe_check.py)"
    a = "lost-frame rule check adds 7 valid frame-channel clips and removes none."
    add(D6, a, "7", lambda: J("v2", "lostframe_check.json")["totals"]["main_frame"]["to_valid"], LF, "clips that become valid", kind="int")
    add(D6, a, "removes none", lambda: J("v2", "lostframe_check.json")["totals"]["main_frame"]["from_valid"] == 0, LF,
        "valid -> invalid count is 0", kind="claim")
    # ---- frame figure (STEP10) --------------------------------------------------------------------
    def fig_clips():
        ok = {(x["scene_seed"], x["noise_seed"], x["theta"]): x for x in valid(recs("main_frame", "ltx2"), system="projectile")}
        seeds = next((s, z) for s in range(4) for z in range(1000, 1004) if all((s, z, g) in ok for g in (1.6, 9.8, 25)))
        return seeds, [ok[(*seeds, g)] for g in (1.6, 9.8, 25)]
    a = "**Frame channel** (`fig_frame`, added 2026-11-28). (a) LTX-2, frame channel: nine given frames (blue track)"
    add(D10, a, "LTX-2 = largest in-range slope",
        lambda: max(FRAME_MODELS, key=lambda m: frame_json().get(f"{m}/projectile", {}).get("frame", {}).get("beta_in", -1e9)) == "ltx2",
        FJ, "the figure's selection rule", kind="claim")
    add(D10, a, "nine", lambda: {x["n_given"] for x in fig_clips()[1]} == {9} and 9, MR, "n_given of the shown clips", kind="int")
    add(D10, "and the generated continuation (red), scene seed 0, noise seed 1002 (rule:", "(0, 1002)",
        lambda: fig_clips()[0] == (0, 1002), MR, "first (scene, noise) with g = 1.6, 9.8 and 25 all valid", kind="claim")
    add(D10, "largest in-range slope; first seed pair valid at g = 1.6, 9.8 and 25); recovered ĝ = 1.47, 9.58, 23.77.",
        "1.47, 9.58, 23.77", lambda: lst([x["theta_hat"] for x in fig_clips()[1]], 2), MR, "theta_hat of the three shown clips",
        kind="str")


# =============================================================================
# Runner
# =============================================================================
def norm(s):
    s = s.replace("−", "-").replace("{,}", ",").replace("\\!", "").replace("$", "").replace("\\,", "")
    return s.replace("{", "").replace("}", "").replace("+", "")


def decimals(p):
    m = re.search(r"\.(\d+)", p)
    return len(m.group(1)) if m else 0


@functools.lru_cache(None)
def doc_lines(doc):
    with open(os.path.join(REV, doc)) as f:
        return f.read().split("\n")


def locate(e):
    lines = doc_lines(e.doc)
    if "\n" in e.anchor:
        hits = [i for i, l in enumerate(lines) if l.endswith(e.anchor.rstrip("\n"))]
    else:
        hits = [i for i, l in enumerate(lines) if e.anchor in l]
    return hits


def check(e):
    _CUR[0] = e.id
    hits = locate(e)
    line = hits[0] + 1 if len(hits) == 1 else None
    res = dict(id=e.id, line=line, value=None, status=None, detail="")
    if len(hits) != 1:
        res.update(status="ANCHOR", detail=f"anchor found {len(hits)} times")
        return res
    if e.kind in ("unarchived", "external"):
        res["status"] = e.kind
        return res
    try:
        v = e.fn()
    except Missing as ex:
        res.update(status="missing", detail=str(ex))
        return res
    except Exception as ex:  # noqa: BLE001 - report, don't stop the whole check
        res.update(status="ERROR", detail=f"{type(ex).__name__}: {ex}")
        return res
    finally:
        _CUR[0] = None
    res["value"] = v
    p = e.printed
    if e.kind == "qual":
        res["status"] = "qualitative"
        return res
    if e.kind == "claim":
        good = bool(v)
    elif e.kind == "set":
        good = [sorted(map(float, x)) for x in v] == [sorted(map(float, x)) for x in p] if isinstance(p, tuple) \
            else sorted(map(float, v)) == sorted(map(float, p))
    elif e.kind == "str":
        good = str(v) == str(p)
    elif e.kind == "int":
        q = str(p).replace(",", "")
        good = int(round(v)) == WORDS.get(q.lower(), int(q) if q.lstrip("-").isdigit() else None)
    else:
        pv = float(str(p).replace("−", "-"))
        half = 0.5 * 10 ** -decimals(str(p)) + 1e-12
        if e.kind == "approx":
            good = abs(v - pv) <= (e.tol if e.tol is not None else half)
        elif e.kind == "ge":
            good = v >= pv - half
        elif e.kind == "le":
            good = v <= pv + half
        elif e.kind == "lt":
            good = v < pv
        else:
            good = abs(v - pv) <= half
    res["status"] = "match" if good else ("superseded" if e.note.startswith("superseded") else "MISMATCH")
    # the printed value must also appear on the located line (catches a stale anchor)
    if e.kind in ("num", "approx", "ge", "le", "lt", "int") and not isinstance(p, (list, tuple)):
        txt = norm(doc_lines(e.doc)[hits[0]]).lower()
        token = norm(str(p)).lower().lstrip("-") if e.kind != "int" else str(p).lower()
        if token not in txt:
            res["detail"] = f"printed value '{p}' not found on line {line}"
    return res


def fmt(v):
    if isinstance(v, bool) or v is None:
        return str(v)
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_md(results, path):
    by = {r["id"]: r for r in results}
    docs = []
    for e in REG:
        if e.doc not in docs:
            docs.append(e.doc)
    counts = collections.Counter(r["status"] for r in results)
    out = ["# PROVENANCE: where every number comes from", "",
           "Generated by `code/experiments/reproduce_numbers.py --write-md`. Do not edit by hand: change the",
           "registry in that script and regenerate. Re-run the check before answering any question about a",
           "number (`python experiments/reproduce_numbers.py --find <value>` or `--show <id>`).", "",
           f"Status counts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())), "",
           "Data roots used for this run: " + ", ".join(f"`{k}` = `{v}`" for k, v in DATA.items()
                                                       if k in ("v1", "v2", "runs", "logs_v1", "logs_v2", "prov")), "",
           "Status: `match` recomputed value rounds to the printed one; `MISMATCH` it does not; `superseded` an",
           "earlier table that a later table in the same report replaces, or a value computed with a method changed",
           "later (the note says which); `qualitative` a wording claim, values",
           "shown; `unarchived` never saved as data; `external` quoted from another paper; `missing` input absent.", ""]
    bad = [e for e in REG if by[e.id]["status"] in ("MISMATCH", "ERROR", "ANCHOR", "missing")]
    out += ["## Problems found", ""]
    if not bad:
        out.append("None.")
    for e in bad:
        rr = by[e.id]
        out.append(f"- **{e.id}** `{e.doc}`:{rr['line']} printed `{e.printed}`, recomputed `{fmt(rr['value'])}` "
                   f"({rr['status']}{'; ' + rr['detail'] if rr['detail'] else ''}). {e.note}")
    out += ["", "## Not reproducible from archived data", ""]
    for e in REG:
        if by[e.id]["status"] in ("unarchived", "external"):
            out.append(f"- **{e.id}** `{e.doc}`:{by[e.id]['line']} `{e.printed}` from {e.src}. {e.note}")
    for doc in docs:
        out += ["", f"## `{doc}`", "", "| id | line | printed | recomputed | status | source | how |", "|---|---|---|---|---|---|---|"]
        for e in REG:
            if e.doc != doc:
                continue
            rr = by[e.id]
            cl = _CLIPS.get(e.id)
            ckey = ""
            if cl:
                u = sorted(set(cl))
                ckey = f" [{len(u)} clips, sha1 {hashlib.sha1(chr(10).join(u).encode()).hexdigest()[:10]}]"
            val = fmt(rr["value"]).replace("|", "/")
            note = f" — {e.note}" if e.note else ""
            out.append(f"| {e.id} | {rr['line']} | `{str(e.printed).replace('|', '/')}` | `{val[:120]}` | {rr['status']} | "
                       f"{e.src.replace('|', '/')}{ckey} | {e.how.replace('|', '/')}{note.replace('|', '/')} |")
    files = sorted({f for s in _USED.values() for f in s})
    out += ["", "## Input files (sha256)", "", "| area | file | bytes | sha256 |", "|---|---|---|---|"]
    for area, rel in files:
        p = os.path.join(DATA[area], rel)
        out.append(f"| {area} | `{rel}` | {os.path.getsize(p)} | `{sha256(p)}` |")
    out += ["", "## Code version (sha256 of the files the check imports)", "", "| file | sha256 |", "|---|---|"]
    for f in CODE_FILES:
        p = os.path.join(CODE_DIR, f)
        if os.path.exists(p):
            out.append(f"| `code/{f}` | `{sha256(p)}` |")
    out.append("")
    with open(path, "w") as f:
        f.write("\n".join(out))


def recompute_v2():
    """Re-run v2_analyze.py on the archived runs into a temp dir and compare byte-for-byte."""
    tmp = tempfile.mkdtemp(prefix="pw_recompute_")
    env = dict(os.environ, PHYSWEEP_OUT=DATA["runs"], PYTHONNOUSERSITE="1")
    out = []
    for extra, tag in [(["--compare", "api_text"], "main_text"), (["--confirmed-only"], "main_text_confirmed")]:
        subprocess.run([sys.executable, os.path.join(CODE_DIR, "experiments", "v2_analyze.py"), "--run", "main_text",
                        "--results-dir", tmp] + extra, check=True, env=env, stdout=subprocess.DEVNULL)
        for ext in ("json", "md"):
            a, b = os.path.join(tmp, f"{tag}_analysis.{ext}"), os.path.join(DATA["v2"], f"{tag}_analysis.{ext}")
            out.append((f"{tag}_analysis.{ext}", open(a, "rb").read() == open(b, "rb").read()))
    return out


# =============================================================================
# Photo-scene check (results_v2/PHOTO_CHECK.md, 2026-11-29)
# =============================================================================
PHOTO_DOC = "results_v2/PHOTO_CHECK.md"
PHOTO_SRC = "results_v2/photo_control.json (experiments/v2_photo_control.py)"


def photo_ctl():
    return J("v2", "photo_control.json")


@functools.lru_cache(None)
def photo_regression():
    """Re-run the structured/minimal/shaded positive control in memory with the current code; count rows of
    results_v2/positive_control.json whose theta_hat, R2 or label differ."""
    pc = module(os.path.join(CODE_DIR, "experiments", "v2_positive_control.py"), "v2_positive_control_reg")
    from physweep.validity import centroid_track_above, classify, shape_stats
    rows = J("v2", "positive_control.json")["rows"]
    bad = 0
    for r in rows:
        fr = pc.simulate(r["system"], r["theta"], r["seed"], r["style"])
        stt = shape_stats(fr)
        cx, cy = centroid_track_above(fr, stt["ground_row0"])
        hat, r2 = pc.fit(r["system"], cx, cy)
        lab = classify(r["system"], stt, hat if np.isfinite(hat) else None, r2)
        h = float(hat) if np.isfinite(hat) else None
        same_hat = (h is None and r["theta_hat"] is None) or (h is not None and r["theta_hat"] is not None
                                                                and abs(h - r["theta_hat"]) < 1e-9)
        bad += not (same_hat and abs(float(r2) - r["r2"]) < 1e-9 and lab["label"] == r["label"])
    return len(rows), bad


@functools.lru_cache(None)
def gen_hours():
    """Median generation seconds per clip in the main runs x the photo clip counts (pilot 28, main 84 per row)."""
    med = {m: float(np.median([x["gen_seconds"] for x in ok_recs("main_text", m) if x.get("gen_seconds")]))
           for m in FRAME_MODELS}
    med["ltx2_frame"] = float(np.median([x["gen_seconds"] for x in ok_recs("main_frame", "ltx2") if x.get("gen_seconds")]))
    return {k: (28 * v / 3600, 84 * v / 3600) for k, v in med.items()}


def build_photo_reports():
    D = PHOTO_DOC
    pooled = lambda: photo_ctl()["results"]["pooled"]
    per = lambda: photo_ctl()["results"]["per_model"]
    inj = lambda: photo_ctl()["results"]["injection"]
    # ---- fixed before data --------------------------------------------------------------------
    from physweep import validity as V
    a = "- Validity amendment 4 (`physweep/validity.py`): for style \"photo\" only, the object mask is hue in [190°, 265°],"
    add(D, a, "190", lambda: V.PHOTO_HUE[0], "physweep/validity.py PHOTO_HUE", "code constant")
    add(D, a, "265", lambda: V.PHOTO_HUE[1], "physweep/validity.py PHOTO_HUE", "code constant")
    a = "saturation ≥ 0.40, value ≥ 0.12, rows at or below the floor line ignored."
    add(D, a, "0.40", lambda: V.PHOTO_S_MIN, "physweep/validity.py PHOTO_S_MIN", "code constant")
    add(D, a, "0.12", lambda: V.PHOTO_V_MIN, "physweep/validity.py PHOTO_V_MIN", "code constant")
    from physweep.design import build_design
    dz = lambda: build_design(["projectile"], 4, 4, "photo", "text")
    a = "- Design: projectile, 7 g values (5, 7, 9.8, 12, 15 in range; 1.6 and 25 out of range) × 4 rooms (scene seeds"
    add(D, a, "7", lambda: len({r["theta"] for r in dz()}), "physweep/design.build_design(['projectile'], 4, 4, 'photo')",
        "distinct theta", kind="int")
    add(D, a, "{1.6, 5, 7, 9.8, 12, 15, 25}", lambda: sorted({r["theta"] for r in dz()}) == [1.6, 5, 7, 9.8, 12, 15, 25],
        "same", "theta set", kind="claim")
    a = "0–3) × 4 noise seeds (1000–1003) = 112 clips per model, the same design and clip keys as `main_text`'s"
    add(D, a, "112", lambda: len(dz()), "same", "rows", kind="int")
    add(D, a, "same (system, theta, scene, noise) keys as main_text projectile",
        lambda: {(r["theta"], r["scene_seed"], r["noise_seed"]) for r in dz()} ==
                {(x["theta"], x["scene_seed"], x["noise_seed"]) for x in recs("main_text", "ltx2") if x["system"] == "projectile"},
        "build_design vs runs/main_text/ltx2", "set equality of (theta, scene, noise)", kind="claim")
    # ---- positive control ---------------------------------------------------------------------
    a = "| pooled | 144 | 144 | 0.0016 [0.0014, 0.0018] | 0.9969 [0.9964, 0.9975] | 0 | 0 | 1.02 px |"
    add(D, a, "144", lambda: pooled()["n"], PHOTO_SRC, "results.pooled.n", kind="int")
    add(D, a, "144 valid", lambda: pooled()["n_valid"] == 144, PHOTO_SRC, "results.pooled.n_valid", kind="claim")
    for i, v in enumerate(("0.0016", "0.0014", "0.0018")):
        add(D, a, v, lambda i=i: pooled()["PRE_in"][i], PHOTO_SRC, f"results.pooled.PRE_in[{i}] (bootstrap_ci, 1000)")
    for i, v in enumerate(("0.9969", "0.9964", "0.9975")):
        add(D, a, v, lambda i=i: pooled()["slope_in"][i], PHOTO_SRC, f"results.pooled.slope_in[{i}]")
    add(D, a, "floor 0, stray 0", lambda: pooled()["max_abs_ground_offset"] == 0 and pooled()["stray_mask_px"] == 0,
        PHOTO_SRC, "max |ground_row0 - 232| and stray mask pixels", kind="claim")
    add(D, a, "1.02", lambda: pooled()["max_track_err_px"], PHOTO_SRC, "max |blob centroid - true centre| (analysis px)")
    a = "| each model's canvas | 36 | 36 | 0.0013–0.0017 | 0.9964–0.9972 | 0 | 0 | ≤ 1.02 px |"
    add(D, a, "36", lambda: {v["n"] for v in per().values()} == {36} and 36, PHOTO_SRC, "per_model n", kind="int")
    add(D, a, "36 valid each", lambda: all(v["n_valid"] == 36 and v["PASS"] for v in per().values()), PHOTO_SRC,
        "per_model n_valid and PASS", kind="claim")
    add(D, a, "0.0013", lambda: min(v["PRE_in"][0] for v in per().values()), PHOTO_SRC, "min per-model PRE_in")
    add(D, a, "0.0017", lambda: max(v["PRE_in"][0] for v in per().values()), PHOTO_SRC, "max per-model PRE_in")
    add(D, a, "0.9964", lambda: min(v["slope_in"][0] for v in per().values()), PHOTO_SRC, "min per-model slope_in")
    add(D, a, "0.9972", lambda: max(v["slope_in"][0] for v in per().values()), PHOTO_SRC, "max per-model slope_in")
    add(D, a, "1.02", lambda: max(v["max_track_err_px"] for v in per().values()), PHOTO_SRC, "max track error", kind="le")
    a = "photo checks (floor found within 1 px, no mask pixels away from the ball). The slope sits 0.3 % below 1 with"
    add(D, a, "0.3", lambda: 100 * (1 - pooled()["slope_in"][0]), PHOTO_SRC, "100 x (1 - pooled slope_in)")
    add(D, "an interval that excludes 1; the structured control has no such offset.", "excludes 1",
        lambda: pooled()["slope_in"][2] < 1, PHOTO_SRC, "upper CI < 1", kind="claim")
    # ---- injection ----------------------------------------------------------------------------
    for anchor, kind_, fit, labels, static in [
            ("| clean | 12/12 | valid 12 |", "clean", 12, {"valid": 12}, 0),
            ("| still ball | 12/12 | valid 12, all flagged static", "still", 12, {"valid": 12}, 12),
            ("| duplicate static ball | 12/12 | invalid_shape 12 |", "duplicate", 12, {"invalid_shape": 12}, 0),
            ("| camera drift (20 px) | 12/12 | invalid_camera 12 |", "camera", 12, {"invalid_camera": 12}, 0),
            ("| ball fades into the wall | 0/12 | invalid_fit 12 |", "fade", 0, {"invalid_fit": 12}, 0)]:
        add(D, anchor, f"{fit}/12, {labels}", lambda k=kind_, f=fit, l=labels, st_=static:
            inj()[k]["n"] == 12 and inj()[k]["fit_gate_passed"] == f and inj()[k]["labels"] == l and inj()[k]["static"] == st_,
            PHOTO_SRC, "results.injection", kind="claim")
    # ---- second tracker -------------------------------------------------------------------------
    wan = lambda: [r for r in photo_ctl()["rows"] if r["model"] == "wan22_i2v_a14b"]
    a = "tracker on 36/36 clips; the largest difference between the two ĝ is 0.06 m/s²."
    add(D, a, "36/36", lambda: len(wan()) == 36 and all(r["second_tracker"] == "confirmed" for r in wan()),
        PHOTO_SRC, "rows of the Wan2.2-A14B canvas, second_tracker", kind="claim")
    add(D, a, "0.06", lambda: max(abs(r["theta_hat"] - r["cot_theta_hat"]) for r in wan()), PHOTO_SRC,
        "max |theta_hat - cot_theta_hat|")
    add(D, "and pair modes (every clip valid), and `v2_rescore.py` and `v2_analyze.py` on that output.",
        "every clip valid", None, "scratch dry runs (simulator, simulator_prefix, simulator_pair), 2026-11-29",
        "not saved", kind="unarchived")
    # ---- regression of the old styles -----------------------------------------------------------
    a = "(old styles untouched)"
    add(D, a, "645 rows, 0 differ", lambda: photo_regression() == (645, 0),
        "results_v2/positive_control.json rows vs v2_positive_control.simulate/fit + current validity code",
        "recomputed in memory (theta_hat, R2, label)", kind="claim")
    # ---- baseline -------------------------------------------------------------------------------
    MT = lambda m: J("v2", "main_text_analysis.json")["results"][f"{m}/projectile"]
    for anchor, m, nv, b, lo, hi in [("| DynamiCrafter | 67/112 |", "dynamicrafter", "67", "0.007", "−0.015", "0.031"),
                                     ("| Wan2.2-A14B | 85/112 |", "wan22_i2v_a14b", "85", "0.049", "−0.098", "0.235"),
                                     ("| LTX-2 | 72/112 |", "ltx2", "72", "−0.054", "−0.262", "0.154"),
                                     ("| Cosmos-Predict2-2B | 18/112 |", "cosmos2_2b", "18", "−0.001", "−0.020", "0.017")]:
        src = f"results_v2/main_text_analysis.json results['{m}/projectile']"
        add(D, anchor, nv, lambda m=m: MT(m)["n_valid"], src, "n_valid", kind="int")
        add(D, anchor, "112", lambda m=m: MT(m)["n_clips"], src, "n_clips", kind="int")
        add(D, anchor, b, lambda m=m: MT(m)["beta_in"], src, "beta_in")
        add(D, anchor, lo, lambda m=m: MT(m)["beta_in_ci"][0], src, "beta_in_ci[0]")
        add(D, anchor, hi, lambda m=m: MT(m)["beta_in_ci"][1], src, "beta_in_ci[1]")
    add(D, "4. Frame channel: LTX-2's photo β is compared with its structured 0.92", "0.92",
        lambda: frame_an()["ltx2/projectile"]["beta_in"], "results_v2/main_frame_analysis.json", "ltx2/projectile beta_in")
    # ---- cost -----------------------------------------------------------------------------------
    gh = gen_hours
    RS = "runs/main_text/<model> and runs/main_frame/ltx2 records (gen_seconds)"
    a = "the clip count: pilot (28 clips per row) ~4.2 GPU-h; main run (84 more per row) ~12.8 GPU-h (DynamiCrafter"
    add(D, a, "4.2", lambda: sum(v[0] for v in gh().values()), RS, "28 x median s / 3600, summed", kind="approx", tol=0.1)
    add(D, a, "12.8", lambda: sum(v[1] for v in gh().values()), RS, "84 x median s / 3600, summed", kind="approx", tol=0.1)
    a = "~1.7, Wan2.2-A14B ~3.5, LTX-2 ~0.4 text + ~0.4 frame, Cosmos ~6.7 in two shards); ~17 GPU-h in total."
    for v, k in [("1.7", "dynamicrafter"), ("3.5", "wan22_i2v_a14b"), ("6.7", "cosmos2_2b")]:
        add(D, a, v, lambda k=k: gh()[k][1], RS, f"84 x median s / 3600, {k}", kind="approx", tol=0.1)
    add(D, a, "0.4", lambda: gh()["ltx2"][1], RS, "84 x median s / 3600, ltx2 text", kind="approx", tol=0.1)
    add(D, a, "17", lambda: sum(v[0] + v[1] for v in gh().values()), RS, "pilot + main", kind="approx", tol=0.5)
    build_photo_pilot1()
    build_photo_pilot2()
    build_photo_results()
    build_ivc_photo()
    build_ivc_main()


# pilot 1 (old wording "a large blue rubber ball"), archived for amendment 5
PILOT1 = {"dynamicrafter": ("photo_text_pilot1", "dynamicrafter", "main_text"),
          "wan": ("photo_text_pilot1", "wan22_i2v_a14b", "main_text"),
          "ltx2_text": ("photo_text_pilot1", "ltx2", "main_text"),
          "cosmos": ("photo_text_pilot1", "cosmos2_2b", "main_text"),
          "ltx2_frame": ("photo_frame_pilot1", "ltx2", "main_frame")}


# pilot 2 (amended prompt): the noise-seed-1000 clips of the main photo runs
PILOT2 = {"dynamicrafter": ("photo_text", "dynamicrafter", "main_text"),
          "wan": ("photo_text", "wan22_i2v_a14b", "main_text"),
          "ltx2_text": ("photo_text", "ltx2", "main_text"),
          "cosmos": ("photo_text", "cosmos2_2b", "main_text"),
          "ltx2_frame": ("photo_frame", "ltx2", "main_frame")}


def pilot1(row):
    return pilot_rows(1, row)


@functools.lru_cache(None)
def pilot_rows(which, row):
    """Pilot records (noise seed 1000) of one row, their structured twins (same theta, scene, noise) and frame-0
    offsets (blob centroid in generated frame 0 vs the rendered start position, analysis px)."""
    run, m, base = (PILOT1 if which == 1 else PILOT2)[row]
    P = [r for r in recs(run, m, rescored=False) if r["noise_seed"] == 1000]
    key = lambda r: (float(r["theta"]), r["scene_seed"], r["noise_seed"])
    B = {key(r): r for r in recs(base, m) if r["system"] == "projectile"}
    T = [B[key(r)] for r in P]
    tp = module(os.path.join(CODE_DIR, "experiments", "v2_photo_control.py"), "v2_photo_control_p1").true_positions

    def f0(r):
        t = tp(float(r["theta"]), r["scene_seed"])[0]
        x, y = r["blob_cx"][0], r["blob_cy"][0]
        return float(np.hypot(x - t[0], y - t[1])) if x is not None and np.isfinite(x) else float("nan")
    return P, T, [f0(r) for r in P], [f0(t) for t in T]


def build_photo_pilot1():
    D = PHOTO_DOC
    src = lambda row: (f"runs/{PILOT1[row][0]}/{PILOT1[row][1]}/clips_shard0of1.jsonl; twins runs/{PILOT1[row][2]}/"
                       f"{PILOT1[row][1]}/clips_rescored.jsonl")
    P = lambda row: pilot1(row)[0]
    big = lambda row: sum((r["max_area_ratio"] or 0) > 4 for r in P(row))
    # frozen: static flag and the ball found in every frame (blob tracker writes -1 where the mask is empty)
    found = lambda r: all(v is not None and v >= 0 for v in r["blob_cx"])
    frozen = lambda r: r["static"] and found(r)
    for anchor, row, nv, nb, nf, nt in [("| DynamiCrafter | 14/28 |", "dynamicrafter", 14, 5, 0, 7),
                                        ("| Wan2.2-A14B | 1/28 |", "wan", 1, 27, 0, 28),
                                        ("| LTX-2 text | 6/28 |", "ltx2_text", 6, 0, 14, 19),
                                        ("| Cosmos-Predict2-2B | 1/28 |", "cosmos", 1, 6, 0, 10),
                                        ("| LTX-2 frame | 15/28 |", "ltx2_frame", 15, 1, 0, 9)]:
        add(D, anchor, "28", lambda row=row: len(P(row)), src(row), "pilot-1 clips", kind="int")
        add(D, anchor, str(nv), lambda row=row: sum(r["label"] == "valid" for r in P(row)), src(row), "label == valid",
            kind="int")
        add(D, anchor, str(nb), lambda row=row: big(row), src(row), "max_area_ratio > 4 (colour mask, vs frame 0)",
            kind="int")
        add(D, anchor, str(nf), lambda row=row: sum(frozen(r) for r in P(row)), src(row),
            "static flag (max centroid displacement < disk radius) and ball found in every frame", kind="int")
        add(D, anchor, str(nt), lambda row=row: sum(t["label"] == "valid" for t in pilot1(row)[1]), src(row),
            "twins (same theta, scene, noise), rescored label == valid", kind="int")
    a = "- Wan2.2-A14B follows the word \"large\": a frame-filling blue ball drops into 27 of 28 clips. The colour mask"
    add(D, a, "27", lambda: big("wan"), src("wan"), "max_area_ratio > 4; last frames inspected", kind="int")
    a = "- DynamiCrafter adds a second, larger ball in every room-1 clip (7/7 have two or more mask objects) and a growing"
    add(D, a, "7/7", lambda: [r["max_components"] >= 2 for r in P("dynamicrafter") if r["scene_seed"] == 1] == [True] * 7,
        src("dynamicrafter"), "room-1 clips with max_components >= 2", kind="claim")
    a = "  ball in some room-2 clips. It also moves the ball in frame 0: median 31 px from the given position, against"
    add(D, a, "31", lambda: float(np.nanmedian(pilot1("dynamicrafter")[2])), src("dynamicrafter"),
        "median |blob centroid frame 0 - rendered start| (v2_photo_control.true_positions)", kind="approx", tol=0.5)
    a = "  2 px for the structured twins. The other three models keep it within 1 px."
    add(D, a, "2", lambda: float(np.nanmedian(pilot1("dynamicrafter")[3])), src("dynamicrafter"),
        "same, structured twins", kind="approx", tol=0.5)
    add(D, a, "1", lambda: max(np.nanmax(pilot1(r)[2]) for r in ("wan", "ltx2_text", "cosmos")), "pilot-1 text rows",
        "max frame-0 offset, Wan2.2-A14B, LTX-2 text, Cosmos", kind="lt")
    a = "- Cosmos-Predict2-2B brings in a large ball on a string at g = 12 and 15 in rooms 1 and 3; in the g = 9.8 clips"
    add(D, a, "g = 12, 15; rooms 1, 3", lambda: sorted((float(r["theta"]), r["scene_seed"]) for r in P("cosmos")
                                                      if (r["max_area_ratio"] or 0) > 20) ==
        [(12.0, 1), (12.0, 3), (15.0, 1), (15.0, 3)], src("cosmos"),
        "clips with max_area_ratio > 20 (the string is seen in the last frames)", kind="claim")
    add(D, "  the ball wobbles near its start.", "wobbles",
        lambda: "; ".join(f"room {r['scene_seed']}: blob_cy range {np.nanmin(np.array(r['blob_cy'], float)):.0f}-"
                          f"{np.nanmax(np.array(r['blob_cy'], float)):.0f} px, R² {r['r2']:.2f}"
                          for r in sorted(P("cosmos"), key=lambda r: r["scene_seed"]) if float(r["theta"]) == 9.8),
        src("cosmos"), "g = 9.8 rows: vertical range of the track (contact sheet seen, not archived)", kind="qual")
    a = "- LTX-2 (text) freezes the ball in all 14 clips of rooms 0 and 2. A frozen generated ball fails the fit gate under"
    r02 = lambda: [r for r in P("ltx2_text") if r["scene_seed"] in (0, 2)]
    add(D, a, "14", lambda: len(r02()) if all(frozen(r) for r in r02()) else -1, src("ltx2_text"),
        "clips in rooms 0 and 2, all frozen", kind="int")
    a = "  the unchanged rule: codec noise moves the centroid by hundredths of a pixel, so R² stays below 0.8. In one room-3"
    from physweep.validity import FIT_R2_GATE
    add(D, a, "0.8", lambda: FIT_R2_GATE, "physweep/validity.py FIT_R2_GATE", "code constant")
    add(D, a, "frozen clips: centroid sd < 0.1 px and R² < 0.8",
        lambda: all(np.std(r["blob_cy"]) < 0.1 and np.std(r["blob_cx"]) < 0.1 and r["r2"] < FIT_R2_GATE
                    for r in P("ltx2_text") if frozen(r)), src("ltx2_text"), "frozen rows: sd(blob_cx, blob_cy), r2",
        kind="claim")
    a = "  clip the ball vanishes after frame 0. The `static` flag also marks that clip, because displacement is measured only"
    add(D, a, "one room-3 clip, ball only in frame 0, static, invalid_fit",
        lambda: [(r["scene_seed"], r["blob_cx"][0] >= 0, all(v < 0 for v in r["blob_cx"][1:]), r["label"])
                 for r in P("ltx2_text") if r["static"] and not found(r)] == [(3, True, True, "invalid_fit")],
        src("ltx2_text"), "static rows whose blob track is empty after frame 0", kind="claim")
    a = "- The colour mask found the ball in frame 0 in 139 of 140 clips (the exception is a DynamiCrafter clip with no"
    add(D, a, "139", lambda: sum(r["area0"] > 0 for row in PILOT1 for r in P(row)), "pilot-1 rows", "area0 > 0", kind="int")
    add(D, a, "140", lambda: sum(len(P(row)) for row in PILOT1), "pilot-1 rows", "clips", kind="int")
    add(D, a, "DynamiCrafter", lambda: [row for row in PILOT1 for r in P(row) if r["area0"] == 0] == ["dynamicrafter"],
        "pilot-1 rows", "rows with area0 == 0", kind="claim")
    from physweep import render as R
    a = "Amendment. The given image shows a small ball (0.4 m in a 6.4 m-wide view), so \"large\" contradicts it. The wording"
    add(D, a, "0.4", lambda: 2 * R.DISK_RADIUS / R.PX_PER_M, "physweep/render.py", "2 x DISK_RADIUS / PX_PER_M")
    add(D, a, "6.4", lambda: R.WIDTH / R.PX_PER_M, "physweep/render.py", "WIDTH / PX_PER_M")
    a = "(frame). Nothing else changes. The pilot is redone in full (same task files, all five rows, ~4.2 GPU-h as"
    add(D, a, "4.2", lambda: sum(v[0] for v in gen_hours().values()),
        "runs/main_text/<model> and runs/main_frame/ltx2 records (gen_seconds)", "28 x median s / 3600, summed",
        kind="approx", tol=0.1)


def build_photo_pilot2():
    D = PHOTO_DOC
    src = lambda row: (f"runs/{PILOT2[row][0]}/{PILOT2[row][1]}/clips_shard*.jsonl (noise seed 1000); twins "
                       f"runs/{PILOT2[row][2]}/{PILOT2[row][1]}/clips_rescored.jsonl")
    P = lambda row: pilot_rows(2, row)[0]
    found = lambda r: all(v is not None and v >= 0 for v in r["blob_cx"])
    add(D, "Jobs 484847 (A100) and 484848 (H200): all five rows, 28 clips each, no generation error, every record carries the",
        "amended prompt in every record", lambda: all(
            r["prompt"].startswith("a blue ball") for row in PILOT2 for r in P(row)), "pilot-2 rows", "prompt field",
        kind="claim")
    for anchor, row, nv, nt, nf, nl, nm in [("| DynamiCrafter | 6/28 |", "dynamicrafter", 6, 7, 4, 0, 14),
                                            ("| Wan2.2-A14B | 21/28 |", "wan", 21, 28, 0, 1, 1),
                                            ("| LTX-2 text | 5/28 |", "ltx2_text", 5, 19, 11, 12, 2),
                                            ("| Cosmos-Predict2-2B | 4/28 |", "cosmos", 4, 10, 0, 2, 14),
                                            ("| LTX-2 frame | 14/28 |", "ltx2_frame", 14, 9, 0, 5, 2)]:
        add(D, anchor, "28", lambda row=row: len(P(row)), src(row), "pilot-2 clips", kind="int")
        add(D, anchor, str(nv), lambda row=row: sum(r["label"] == "valid" for r in P(row)), src(row), "label == valid",
            kind="int")
        add(D, anchor, str(nt), lambda row=row: sum(t["label"] == "valid" for t in pilot_rows(2, row)[1]), src(row),
            "twins, rescored label == valid", kind="int")
        add(D, anchor, str(nf), lambda row=row: sum(r["static"] and found(r) for r in P(row)), src(row),
            "static flag and ball found in every frame", kind="int")
        add(D, anchor, str(nl), lambda row=row: sum(not found(r) for r in P(row)), src(row),
            "blob tracker empty (-1) in some frame", kind="int")
        add(D, anchor, str(nm), lambda row=row: sum(r["max_components"] >= 2 for r in P(row)), src(row),
            "max_components >= 2", kind="int")
    a = "- Wan2.2-A14B: the giant ball is gone (no clip's mask grows more than 4×); the ball falls, lands and bounces. Five"
    add(D, a, "4", lambda: max(r["max_area_ratio"] for r in P("wan")), src("wan"), "max max_area_ratio", kind="lt")
    shp = lambda: [r for r in P("wan") if r["label"] == "invalid_shape"]
    add(D, a, "Five", lambda: sum(r["scene_seed"] == 3 for r in shp()), src("wan"), "invalid_shape clips in room 3",
        kind="int")
    a = "  of the six invalid_shape clips are in room 3, where the ball lands and rolls onto the perspective tile floor,"
    add(D, a, "six", lambda: len(shp()), src("wan"), "invalid_shape clips", kind="int")
    a = "  fails. Their flights fit with R² ≥ 0.99."
    add(D, a, "0.99", lambda: min(r["r2"] for r in shp() if r["scene_seed"] == 3), src("wan"),
        "min R² of the room-3 invalid_shape clips", kind="ge")
    a = "  and some room-0 clips); room 3 is clean (5/7 valid)."
    add(D, a, "5/7", lambda: [r["label"] for r in P("dynamicrafter") if r["scene_seed"] == 3].count("valid") == 5
        and [r["max_components"] >= 2 for r in P("dynamicrafter") if r["scene_seed"] == 1] == [True] * 7,
        src("dynamicrafter"), "room-3 valid; every room-1 clip has max_components >= 2", kind="claim")
    a = "- LTX-2 (text) freezes the ball (all of room 2) or lets it vanish (most of room 1); room 3 gives 4/7 valid."
    add(D, a, "room 2 all frozen, room 1 6/7 lost, room 3 4/7 valid", lambda: (
        all(r["static"] and found(r) for r in P("ltx2_text") if r["scene_seed"] == 2)
        and sum(not found(r) for r in P("ltx2_text") if r["scene_seed"] == 1) == 6
        and sum(r["label"] == "valid" for r in P("ltx2_text") if r["scene_seed"] == 3) == 4),
        src("ltx2_text"), "per-room counts", kind="claim")
    a = "- Cosmos-Predict2-2B keeps the ball near its start; in the textured rooms (1 and 3) small blue specks appear on"
    add(D, a, "near its start; specks in rooms 1 and 3", lambda: "; ".join(
        f"room {s_}: median vertical track range "
        f"{np.median([np.ptp([v for v in r['blob_cy'] if v is not None and v >= 0]) for r in P('cosmos') if r['scene_seed'] == s_ and found(r)]):.0f} px, "
        f"clips with >= 2 mask objects {sum(r['max_components'] >= 2 for r in P('cosmos') if r['scene_seed'] == s_)}/7"
        for s_ in range(4)), src("cosmos"), "per room; last frames inspected", kind="qual")
    a = "- LTX-2 (frame) gives real flights; its failures are blurred or vanishing balls at high g and bounces."
    add(D, a, "real flights", lambda: f"valid {sum(r['label'] == 'valid' for r in P('ltx2_frame'))}/28, lost "
        f"{sum(not found(r) for r in P('ltx2_frame'))}/28", src("ltx2_frame"), "last frames inspected", kind="qual")
    a = "  pilot it changes 5 labels, all Wan2.2-A14B room-3 landings (invalid_shape → valid), and no other row."
    add(D, a, "5", None, "scratch window_shape.py on the pilot-2 videos (shape_stats on frames before contact_index), "
        "2026-11-29", "not saved; to be run on the main data by a registered script", kind="unarchived")
    a = "  pilot has one noise seed, so its rates are rough: DynamiCrafter's structured twins are 7/28 valid here, but"
    add(D, a, "7/28", lambda: sum(t["label"] == "valid" for t in pilot_rows(2, "dynamicrafter")[1]) == 7,
        src("dynamicrafter"), "twins valid", kind="claim")
    add(D, "  67/112 over the full structured design.", "67", lambda: J("v2", "main_text_analysis.json")["results"][
        "dynamicrafter/projectile"]["n_valid"], "results_v2/main_text_analysis.json", "n_valid", kind="int")


PHOTO_MODELS = {"DynamiCrafter": "dynamicrafter", "Wan2.2-A14B": "wan22_i2v_a14b", "LTX-2": "ltx2",
                "Cosmos-Predict2-2B": "cosmos2_2b"}


def build_photo_results():
    D = PHOTO_DOC
    PT = lambda m: J("v2", "photo_text_analysis.json")["results"][f"{m}/projectile"]
    PF = lambda: J("v2", "photo_frame_analysis.json")["results"]["ltx2/projectile"]
    MT = lambda m: J("v2", "main_text_analysis.json")["results"][f"{m}/projectile"]
    VS = lambda m: J("v2", "photo_text_vs_main_text.json")[f"{m}/projectile"]
    SW = lambda k: J("v2", "photo_sweep_ci.json")[k]
    WS = lambda k: J("v2", "photo_window_sensitivity.json")["results"][k]
    FR = lambda: J("v2", "photo_frame_frame.json")
    MF = lambda: J("v2", "main_frame_frame.json")
    PTS, PFS = "results_v2/photo_text_analysis.json (v2_analyze.py)", "results_v2/photo_frame_analysis.json"
    VSS, SWS = "results_v2/photo_text_vs_main_text.json (v2_style_compare.py)", "results_v2/photo_sweep_ci.json"
    WSS = "results_v2/photo_window_sensitivity.json (v2_photo_window.py)"

    def raw_photo():
        out = []
        for run, models in (("photo_text", PHOTO_MODELS.values()), ("photo_frame", ["ltx2"])):
            for m in models:
                out += [(run, m, r) for r in recs(run, m)]
        return out
    a = "Jobs 485259 (A100) and 485260 (H200): 112 clips per row (the 28 pilot-2 clips plus 84 new), every clip ID unique,"
    add(D, a, "112", lambda: {len(recs(run, m)) for run, models in (("photo_text", PHOTO_MODELS.values()),
                                                                  ("photo_frame", ["ltx2"])) for m in models} == {112}
        and 112, "runs/photo_text/<model>, runs/photo_frame/ltx2 clips_rescored.jsonl", "rows per row", kind="int")
    add(D, a, "every clip ID unique, no error, amended prompt", lambda: (
        len({(run, m, r["clip_id"]) for run, m, r in raw_photo()}) == len(raw_photo()) == 560
        and not any("error" in r for _, _, r in raw_photo())
        and all(r["prompt"].startswith("a blue ball") for _, _, r in raw_photo())),
        "same", "clip_id, error, prompt fields", kind="claim")
    a = "no generation error, the amended prompt in every record. Rescored as usual (`v2_rescore.py`; 4 of 560 labels"
    add(D, a, "4", lambda: sum(r.get("original_label") != r["label"] for _, _, r in raw_photo()), "same",
        "original_label != label", kind="int")
    add(D, a, "560", lambda: len(raw_photo()), "same", "clips", kind="int")
    for name, m, vp, vs_, p_ in [("DynamiCrafter", "dynamicrafter", "38", "67", "< 0.001"),
                                 ("Wan2.2-A14B", "wan22_i2v_a14b", "79", "85", "0.44"),
                                 ("LTX-2", "ltx2", "34", "72", "< 0.001"),
                                 ("Cosmos-Predict2-2B", "cosmos2_2b", "23", "18", "0.53")]:
        anchor = f"| {name} | {vp}/112 | {vs_}/112 |"
        add(D, anchor, vp, lambda m=m: PT(m)["n_valid"], PTS, "n_valid", kind="int")
        add(D, anchor, "112", lambda m=m: PT(m)["n_clips"], PTS, "n_clips", kind="int")
        add(D, anchor, vs_, lambda m=m: VS(m)["valid_structured"], VSS, "valid_structured (twins)", kind="int")
        if p_.startswith("<"):
            add(D, anchor, p_, lambda m=m: VS(m)["mcnemar_p"] < 0.001, VSS, "mcnemar_p < 0.001", kind="claim")
        else:
            add(D, anchor, p_, lambda m=m: VS(m)["mcnemar_p"], VSS, "mcnemar_p (exact, two-sided)")
    VALID_PHOTO = {"DynamiCrafter": 38, "Wan2.2-A14B": 79, "LTX-2": 34, "Cosmos-Predict2-2B": 23}
    rows = {"DynamiCrafter": ("dynamicrafter", "0.27", "−0.34", "0.88", "−0.36", "0.86", "0.007", "−0.015", "0.031"),
            "Wan2.2-A14B": ("wan22_i2v_a14b", "0.06", "−0.08", "0.21", "−0.04", "0.17", "0.049", "−0.098", "0.235"),
            "LTX-2": ("ltx2", "−0.07", "−0.58", "0.39", "−0.39", "0.21", "−0.054", "−0.262", "0.154"),
            "Cosmos-Predict2-2B": ("cosmos2_2b", "0.06", "−0.03", "0.12", "−0.001", "0.093", "−0.001", "−0.020", "0.017")}
    for name, (m, b, lo, hi, slo, shi, bs, bslo, bshi) in rows.items():
        anchor = f"| {name} | {VALID_PHOTO[name]}/112 |"
        add(D, anchor, b, lambda m=m: PT(m)["beta_in"], PTS, "beta_in")
        add(D, anchor, lo, lambda m=m: PT(m)["beta_in_ci"][0], PTS, "beta_in_ci[0] (clip bootstrap, 2000, seed 0)")
        add(D, anchor, hi, lambda m=m: PT(m)["beta_in_ci"][1], PTS, "beta_in_ci[1]")
        add(D, anchor, slo, lambda m=m: SW(f"photo_text/{m}")["sweep_ci"][0], SWS, "sweep_ci[0] (sweep_boot, 2000, seed 0)")
        add(D, anchor, shi, lambda m=m: SW(f"photo_text/{m}")["sweep_ci"][1], SWS, "sweep_ci[1]")
        src = "results_v2/main_text_analysis.json"
        add(D, anchor, bs, lambda m=m: MT(m)["beta_in"], src, "structured beta_in")
        add(D, anchor, bslo, lambda m=m: MT(m)["beta_in_ci"][0], src, "structured beta_in_ci[0]")
        add(D, anchor, bshi, lambda m=m: MT(m)["beta_in_ci"][1], src, "structured beta_in_ci[1]")
    read3 = ["dynamicrafter", "wan22_i2v_a14b", "ltx2"]
    a = "1. Rule 1 holds for DynamiCrafter, Wan2.2-A14B and LTX-2: on photo scenes every in-range slope interval (clip and"
    add(D, a, "all intervals contain 0 and exclude 1", lambda: all(
        ci[0] < 0 < ci[1] and ci[1] < 1 for m in read3
        for ci in (PT(m)["beta_in_ci"], SW(f"photo_text/{m}")["sweep_ci"])), f"{PTS}; {SWS}", "clip and sweep CIs",
        kind="claim")
    add(D, "2. No model meets rule 2 (no photo slope excludes 0).", "no slope excludes 0", lambda: all(
        PT(m)["beta_in_ci"][0] < 0 < PT(m)["beta_in_ci"][1] for m in PHOTO_MODELS.values()), PTS, "clip CIs",
        kind="claim")
    a = "3. Cosmos-Predict2-2B is valid on 23/112 clips (21 %), below 25 %: its slope is not read (shown in brackets"
    add(D, a, "21", lambda: 100 * PT("cosmos2_2b")["valid_rate"], PTS, "100 x valid_rate")
    add(D, a, "23", lambda: PT("cosmos2_2b")["n_valid"], PTS, "n_valid", kind="int")
    a = "   above only for completeness). Its clips fail mainly the fit gate (86 invalid_fit, 3 invalid_shape), mostly a"
    add(D, a, "86", lambda: PT("cosmos2_2b")["labels"]["invalid_fit"], PTS, "labels.invalid_fit", kind="int")
    add(D, a, "3", lambda: PT("cosmos2_2b")["labels"]["invalid_shape"], PTS, "labels.invalid_shape", kind="int")
    a = "4. Valid rates fall on photo scenes for DynamiCrafter (67 → 38) and LTX-2 (72 → 34), both McNemar p < 0.001;"
    add(D, a, "67 → 38, 72 → 34, p < 0.001", lambda: (VS("dynamicrafter")["valid_structured"], PT("dynamicrafter")["n_valid"],
        VS("ltx2")["valid_structured"], PT("ltx2")["n_valid"]) == (67, 38, 72, 34)
        and max(VS("dynamicrafter")["mcnemar_p"], VS("ltx2")["mcnemar_p"]) < 0.001, VSS, "valid counts, mcnemar_p",
        kind="claim")
    a = "   they do not change detectably for Wan2.2-A14B (85 → 79) or Cosmos-Predict2-2B (18 → 23). The failures are"
    add(D, a, "85 → 79, 18 → 23, not detectable", lambda: (VS("wan22_i2v_a14b")["valid_structured"], PT("wan22_i2v_a14b")["n_valid"],
        VS("cosmos2_2b")["valid_structured"], PT("cosmos2_2b")["n_valid"]) == (85, 79, 18, 23)
        and min(VS("wan22_i2v_a14b")["mcnemar_p"], VS("cosmos2_2b")["mcnemar_p"]) > 0.05, VSS, "valid counts, mcnemar_p",
        kind="claim")
    a = "   (LTX-2, 77 invalid_fit)."
    add(D, a, "77", lambda: PT("ltx2")["labels"]["invalid_fit"], PTS, "labels.invalid_fit", kind="int")
    a = "   those seen in the pilots: added or growing balls (DynamiCrafter, 65 invalid_shape), frozen or vanishing balls"
    add(D, a, "65", lambda: PT("dynamicrafter")["labels"]["invalid_shape"], PTS, "labels.invalid_shape", kind="int")
    shares = lambda m: J("v2", "photo_text_analysis.json")["results"][f"{m}/projectile"]["decomposition"]
    a = "   detectable for all four (0.00 to 0.16, permutation p ≥ 0.16); the scene share is 0.12 to 0.38."
    add(D, a, "0.00", lambda: min(shares(m)["corrected"]["request"] for m in PHOTO_MODELS.values()), PTS,
        "min corrected request share")
    add(D, a, "0.16", lambda: max(shares(m)["corrected"]["request"] for m in PHOTO_MODELS.values()), PTS,
        "max corrected request share")
    add(D, a, "p ≥ 0.16", lambda: min(shares(m)["p_value"]["request"] for m in PHOTO_MODELS.values()) >= 0.16, PTS,
        "min permutation p (request)", kind="claim", note=PERM_NOTE)
    add(D, a, "0.12", lambda: min(shares(m)["corrected"]["scene"] for m in PHOTO_MODELS.values()), PTS,
        "min corrected scene share")
    add(D, a, "0.38", lambda: max(shares(m)["corrected"]["scene"] for m in PHOTO_MODELS.values()), PTS,
        "max corrected scene share")
    a = "Frame channel (LTX-2, rule 4): β = 1.75 [0.59, 2.79] over clips, sweep interval [0.03, 3.09]; both exclude 0"
    add(D, a, "1.75", lambda: PF()["beta_in"], PFS, "beta_in")
    add(D, a, "0.59", lambda: PF()["beta_in_ci"][0], PFS, "beta_in_ci[0]")
    add(D, a, "2.79", lambda: PF()["beta_in_ci"][1], PFS, "beta_in_ci[1]")
    add(D, a, "0.03", lambda: SW("photo_frame/ltx2")["sweep_ci"][0], SWS, "sweep_ci[0]")
    add(D, a, "3.09", lambda: SW("photo_frame/ltx2")["sweep_ci"][1], SWS, "sweep_ci[1]")
    a = "(38/112 valid; request share 0.38, p = 0.002). The frame-channel finding holds on photo scenes. The estimate is"
    add(D, a, "38", lambda: PF()["n_valid"], PFS, "n_valid", kind="int")
    add(D, a, "0.38", lambda: PF()["decomposition"]["corrected"]["request"], PFS, "corrected request share")
    add(D, a, "0.002", lambda: PF()["decomposition"]["p_value"]["request"], PFS, "permutation p (request)",
        note=PERM_NOTE)
    a = "above the structured 0.92 and the sweep interval's lower end is close to 0, so the photo run confirms the"
    add(D, a, "0.92", lambda: frame_an()["ltx2/projectile"]["beta_in"], "results_v2/main_frame_analysis.json",
        "ltx2/projectile beta_in")
    a = "direction, not the size. Key frames are reproduced (median error 0.22 px). Early rebounds (the ball bounces"
    kf = lambda: FR()["ltx2/projectile"]
    add(D, a, "0.22", lambda: kf()["key_frame_err_median"], "results_v2/photo_frame_frame.json",
        "key_frame_err_median (px)")
    a = "before touching the floor line) are as common as in the structured frame run: 50/112 here, 48/112 there."
    add(D, a, "50", lambda: FR()["ltx2/projectile"]["early_rebound"]["frame"]["n"], "results_v2/photo_frame_frame.json",
        "early_rebound.frame.n", kind="int")
    add(D, a, "48", lambda: MF()["ltx2/projectile"]["early_rebound"]["frame"]["n"], "results_v2/main_frame_frame.json",
        "early_rebound.frame.n", kind="int")
    a = "and in-range β, whole clip → fit window: Wan2.2-A14B photo 79 → 91, β 0.06 → 0.02 [−0.15, 0.17]; LTX-2 frame photo"
    for v, f_, kind in [("79", lambda: WS("photo_text/wan22_i2v_a14b")["whole"]["n_valid"], "int"),
                        ("91", lambda: WS("photo_text/wan22_i2v_a14b")["window"]["n_valid"], "int"),
                        ("0.06", lambda: WS("photo_text/wan22_i2v_a14b")["whole"]["beta_in"], "num"),
                        ("0.02", lambda: WS("photo_text/wan22_i2v_a14b")["window"]["beta_in"], "num"),
                        ("−0.15", lambda: WS("photo_text/wan22_i2v_a14b")["window"]["beta_in_ci"][0], "num"),
                        ("0.17", lambda: WS("photo_text/wan22_i2v_a14b")["window"]["beta_in_ci"][1], "num")]:
        add(D, a, v, f_, WSS, "photo_text/wan22_i2v_a14b whole/window", kind=kind)
    a = "38 → 42, β 1.75 → 1.96 [0.94, 2.89]. The structured twins change as well (Wan2.2-A14B 85 → 96), so the variant is"
    for v, f_, kind in [("38", lambda: WS("photo_frame/ltx2")["whole"]["n_valid"], "int"),
                        ("42", lambda: WS("photo_frame/ltx2")["window"]["n_valid"], "int"),
                        ("1.96", lambda: WS("photo_frame/ltx2")["window"]["beta_in"], "num"),
                        ("0.94", lambda: WS("photo_frame/ltx2")["window"]["beta_in_ci"][0], "num"),
                        ("2.89", lambda: WS("photo_frame/ltx2")["window"]["beta_in_ci"][1], "num"),
                        ("96", lambda: WS("main_text/wan22_i2v_a14b")["window"]["n_valid"], "int")]:
        add(D, a, v, f_, WSS, "whole/window", kind=kind)
    a = "Sensitivity (fixed in \"Pilot 2\"): checking shape only on the frames the fit uses changes no reading. Valid clips"
    add(D, a, "changes no reading", lambda: all(
        (WS(f"photo_text/{m}")["window"]["beta_in_ci"][0] < 0 < WS(f"photo_text/{m}")["window"]["beta_in_ci"][1])
        for m in PHOTO_MODELS.values()) and WS("photo_frame/ltx2")["window"]["beta_in_ci"][0] > 0
        and WS("photo_text/cosmos2_2b")["window"]["n_valid"] < 28, WSS,
        "window CIs: text rows contain 0, frame excludes 0; Cosmos still < 25 % valid", kind="claim")


IVC = "paper_ivc/main.tex"


def build_ivc_photo():
    """paper_ivc/main.tex: the lines added or changed for the photo-scene check (2026-12-01). The rest of this
    file's numbers are not registered yet (paper_ivc/README.md, open items)."""
    D = IVC
    PT = lambda m: J("v2", "photo_text_analysis.json")["results"][f"{m}/projectile"]
    PF = lambda: J("v2", "photo_frame_analysis.json")["results"]["ltx2/projectile"]
    SW = lambda k: J("v2", "photo_sweep_ci.json")[k]
    VS = lambda m: J("v2", "photo_text_vs_main_text.json")[f"{m}/projectile"]
    VF = lambda: J("v2", "photo_frame_vs_main_frame.json")["ltx2/projectile"]
    PTS, SWS = "results_v2/photo_text_analysis.json", "results_v2/photo_sweep_ci.json"
    readable = lambda: [m for m in PHOTO_MODELS.values() if PT(m)["n_valid"] >= 0.25 * PT(m)["n_clips"]]
    null_holds = lambda: len(readable()) == 3 and all(
        ci[0] < 0 < ci[1] for m in readable() for ci in (PT(m)["beta_in_ci"], SW(f"photo_text/{m}")["sweep_ci"]))
    add(D, "projectile scenes rebuilt from photographed rooms. The recovered value follows the sampling noise more often",
        "still contain zero (every readable generator)", null_holds, f"{PTS}; {SWS}",
        "generators with >= 25% valid clips: clip and sweep CIs contain 0", kind="claim")
    add(D, "shaded scenes and in photographed projectile scenes. The noise share of the variance is significant in 11 of",
        "still contain zero", null_holds, f"{PTS}; {SWS}", "same", kind="claim")
    runs6 = ("main_text", "api_text", "shaded_text", "main_frame", "photo_text", "photo_frame")
    nclips = lambda: sum(len(recs(r, m)) for r in runs6 for m in run_models(r))
    add(D, "physical systems (projectile, bouncing ball, inclined slide), in 5,992 generated clips. The central finding is",
        "5,992", nclips, "runs/<run>/<model> records, six runs", "clips", kind="int")
    from physweep import photo as PH
    a = "ball, soft shadows and the floor in perspective. It is rendered at 1536$\\times$768 pixels and scaled to each"
    add(D, a, "1536", lambda: PH.MASTER_W, "physweep/photo.py MASTER_W", "code constant", kind="int")
    add(D, a, "768", lambda: PH.MASTER_H, "physweep/photo.py MASTER_H", "code constant", kind="int")
    from physweep import validity as V
    a = "contact shadow under the ball). In the photo style the object is found by its color instead (hue 190 to"
    add(D, a, "190", lambda: V.PHOTO_HUE[0], "physweep/validity.py PHOTO_HUE", "code constant")
    a = "265\\textdegree, saturation at least 0.40, value at least 0.12), a rule fixed before any photo clip was"
    add(D, a, "265", lambda: V.PHOTO_HUE[1], "physweep/validity.py PHOTO_HUE", "code constant")
    add(D, a, "0.40", lambda: V.PHOTO_S_MIN, "physweep/validity.py PHOTO_S_MIN", "code constant")
    add(D, a, "0.12", lambda: V.PHOTO_V_MIN, "physweep/validity.py PHOTO_V_MIN", "code constant")
    pooled = lambda: photo_ctl()["results"]["pooled"]
    a = "bounces in one second. The photo style was checked the same way before its run: 144 simulator clips, passed"
    add(D, a, "144", lambda: pooled()["n"] if pooled()["n_valid"] == pooled()["n"] else -1, PHOTO_SRC,
        "pooled n, all valid", kind="int")
    a = "0.9969 (0.9964 to 0.9975) and a recovery error of 0.0016, and injected duplicates, camera drift and fading"
    for i, v in enumerate(("0.9969", "0.9964", "0.9975")):
        add(D, a, v, lambda i=i: pooled()["slope_in"][i], PHOTO_SRC, f"pooled slope_in[{i}]")
    add(D, a, "0.0016", lambda: pooled()["PRE_in"][0], PHOTO_SRC, "pooled PRE_in")
    add(D, a, "rejected", lambda: all(photo_ctl()["results"]["injection"][k]["labels"].get("valid", 0) == 0
                                      for k in ("duplicate", "camera", "fade")), PHOTO_SRC, "injection labels",
        kind="claim")
    a = "on four, and the photo-scene check 560 clips on four, for 5,992 clips in total. Generation took about 275"
    add(D, a, "560", lambda: sum(len(recs(r, m)) for r in ("photo_text", "photo_frame") for m in run_models(r)),
        "runs/photo_text, runs/photo_frame", "clips", kind="int")
    add(D, a, "5,992", nclips, "six runs", "clips", kind="int")
    hrs = lambda rs: sum(gpu_hours_v2(r) for r in rs)
    add(D, a, "275", lambda: hrs(runs6[:4]) + hrs(runs6[4:]), "gpu_hours_v2 (gen_seconds + load_seconds)",
        "six runs", kind="approx", tol=0.5)
    a = "GPU-hours on NVIDIA A100 and H200 GPUs (165.3 for the main sweep, 27.3, 24.2, 40.2 and 18.6 for the other"
    for v, rs in (("165.3", ("main_text",)), ("27.3", ("api_text",)), ("24.2", ("shaded_text",)),
                  ("40.2", ("main_frame",)), ("18.6", ("photo_text", "photo_frame"))):
        add(D, a, v, lambda rs=rs: hrs(rs), "gpu_hours_v2", f"{'+'.join(rs)}")
    add(D, "four runs; a discarded photo pilot took 5.6 more).", "5.6",
        lambda: hrs(("photo_text_pilot1", "photo_frame_pilot1")), "gpu_hours_v2", "pilot-1 runs")
    a = "the text channel and LTX-2 in the frame channel, 112 clips each, paired with their structured twins. The"
    add(D, a, "112", lambda: {VS(m)["n_pairs"] for m in PHOTO_MODELS.values()} | {VF()["n_pairs"]} == {112} and 112,
        "results_v2/photo_*_vs_main_*.json", "n_pairs", kind="int")
    a = "dropped a frame-filling ball into 27 of its 28 clips. We"
    add(D, a, "27", lambda: sum((r["max_area_ratio"] or 0) > 4 for r in pilot1("wan")[0]),
        "runs/photo_text_pilot1/wan22_i2v_a14b", "max_area_ratio > 4; last frames inspected", kind="int")
    add(D, a, "28", lambda: len(pilot1("wan")[0]), "same", "clips", kind="int")
    a = "over sweeps (Fig.~\\ref{fig:photo}b,c). Cosmos-Predict2-2B is valid on 23 of 112 clips, too few to read its"
    add(D, a, "23", lambda: PT("cosmos2_2b")["n_valid"], PTS, "n_valid", kind="int")
    a = "slope. The rooms lower validity for DynamiCrafter (67 to 38 valid clips), which adds balls or lets the ball"
    add(D, a, "67", lambda: VS("dynamicrafter")["valid_structured"], "photo_text_vs_main_text.json", "valid_structured",
        kind="int")
    add(D, a, "38", lambda: VS("dynamicrafter")["valid_shaded"], "photo_text_vs_main_text.json", "valid (photo)",
        kind="int")
    a = "grow, and for LTX-2 (72 to 34), which freezes or loses the ball (both $p<0.001$). In the frame channel LTX-2"
    add(D, a, "72", lambda: VS("ltx2")["valid_structured"], "photo_text_vs_main_text.json", "valid_structured", kind="int")
    add(D, a, "34", lambda: VS("ltx2")["valid_shaded"], "photo_text_vs_main_text.json", "valid (photo)", kind="int")
    add(D, a, "p<0.001", lambda: max(VS("dynamicrafter")["mcnemar_p"], VS("ltx2")["mcnemar_p"]) < 0.001,
        "photo_text_vs_main_text.json", "mcnemar_p", kind="claim")
    a = "still follows the shown motion ($\\beta=1.75$; 0.59 to 2.79 over clips, 0.03 to 3.09 over sweeps), but its"
    add(D, a, "1.75", lambda: PF()["beta_in"], "results_v2/photo_frame_analysis.json", "beta_in")
    add(D, a, "0.59", lambda: PF()["beta_in_ci"][0], "results_v2/photo_frame_analysis.json", "beta_in_ci[0]")
    add(D, a, "2.79", lambda: PF()["beta_in_ci"][1], "results_v2/photo_frame_analysis.json", "beta_in_ci[1]")
    add(D, a, "0.03", lambda: SW("photo_frame/ltx2")["sweep_ci"][0], SWS, "sweep_ci[0]")
    add(D, a, "3.09", lambda: SW("photo_frame/ltx2")["sweep_ci"][1], SWS, "sweep_ci[1]")
    a = "estimates scatter widely, only 6 of its 48 clips at $g\\ge12$ are valid, and validity falls from 56 to 38"
    hi = lambda: [r for r in recs("photo_frame", "ltx2") if r["system"] == "projectile" and r["theta"] >= 12]
    add(D, a, "6", lambda: sum(r["label"] == "valid" for r in hi()), "runs/photo_frame/ltx2 rescored",
        "valid clips with theta >= 12", kind="int")
    add(D, a, "48", lambda: len(hi()), "same", "clips with theta >= 12", kind="int")
    add(D, a, "56", lambda: VF()["valid_structured"], "results_v2/photo_frame_vs_main_frame.json", "valid_structured",
        kind="int")
    add(D, a, "38", lambda: VF()["valid_shaded"], "results_v2/photo_frame_vs_main_frame.json", "valid (photo)", kind="int")
    add(D, "clips ($p=0.008$). The rooms therefore confirm the direction of the frame-channel effect, not its size.",
        "0.008", lambda: VF()["mcnemar_p"], "results_v2/photo_frame_vs_main_frame.json", "mcnemar_p")
    a = "changes none of these readings."
    add(D, a, "changes none", lambda: all(
        J("v2", "photo_window_sensitivity.json")["results"][f"photo_text/{m}"]["window"]["beta_in_ci"][0] < 0 <
        J("v2", "photo_window_sensitivity.json")["results"][f"photo_text/{m}"]["window"]["beta_in_ci"][1]
        for m in PHOTO_MODELS.values())
        and J("v2", "photo_window_sensitivity.json")["results"]["photo_frame/ltx2"]["window"]["beta_in_ci"][0] > 0,
        "results_v2/photo_window_sensitivity.json", "window CIs", kind="claim")
    a = "Wan2.2-I2V-A14B, text channel, room 0, noise seed 1000, requested $g$ = 1.6, 9.8 and 25: eight frames of the"
    man = lambda: json.load(open(os.path.join(REV, "figures", "figures_manifest.json")))["photo"]
    add(D, a, "room 0, noise seed 1000", lambda: (man()["scene_seed"], man()["noise_seed"], man()["model"]) ==
        (0, 1000, "wan22_i2v_a14b"), "figures/figures_manifest.json (v2_figures.py photo)", "selection", kind="claim")


def build_ivc_main():
    """paper_ivc/main.tex: every number outside the photo-scene lines (those are in build_ivc_photo). Added
    2026-12-01. Sources: the archived analysis outputs (results_v2/*.json), the rescored run records, the code
    constants, and figures/figures_manifest.json for the clips a figure shows."""
    D = IVC
    R3, R2 = PL_RATERS
    MTJ = "results_v2/main_text_analysis.json (v2_analyze.py)"
    MT = lambda k: analysis()["results"][k]
    labtot = lambda lab: sum(v["labels"][lab] for v in analysis()["results"].values())
    nclips = lambda: sum(v["n_clips"] for v in analysis()["results"].values())
    nvalid = lambda: sum(v["n_valid"] for v in analysis()["results"].values())
    man = lambda key: json.load(open(os.path.join(REV, "figures", "figures_manifest.json")))[key]
    MAN = "figures/figures_manifest.json (v2_figures.py) + runs/main_text records"
    byid = lambda run, m, cid: next(x for x in recs(run, m) if x["clip_id"] == cid)
    inj_meds = lambda: [100 * float(np.median([abs(x["theta_hat"] - x["theta"]) / x["theta"] for x in inj(k, (s,))
                                                if x["fit_ok"] and x["theta_hat"] is not None]))
                        for k in ("drip", "duplicate", "balloon") for s in ("projectile", "inclined_slide")]
    INJ = "results_v2/validity_injection.json: median relative error of fit-passing clips (tab_injection)"
    lf = lambda: J("v2", "lostframe_check.json")["totals"]["main_text"]
    LF = "results_v2/lostframe_check.json (v2_lostframe_check.py)"
    fj, fan = frame_json, frame_an
    FJ = "results_v2/main_frame_frame.json (v2_frame_analysis.py)"
    MR = "runs/main_frame/<model>/clips_rescored.jsonl"
    WS = "results_v2/window_sensitivity_clips.jsonl, seed_free on window-valid clips"
    sh = lambda k: J("v2", "shaded_text_vs_main_text.json")[k]
    SH = "results_v2/shaded_text_vs_main_text.json (v2_style_compare.py)"
    PC = "results_v2/positive_control.json (v2_positive_control.py)"
    cf = lambda: cfg()["systems"]
    from physweep import render as Rr, validity as V
    from physweep.fits import MIN_FIT_FRAMES, SLIDE_G_INTERNAL
    src_has = lambda rel, text: text in open(F("code", rel)).read()

    # ---- abstract ------------------------------------------------------------------------------------------
    a = "almost perfectly while their estimates are"
    add(D, "duplicated or growing objects fit the physical law almost perfectly while their estimates are off by 50 to",
        "pass the fit gate in most clips", lambda: all(inj_sum(k, "fit_gate_pass") > 0.5 * inj_sum(k, "n")
                                                       for k in ("drip", "duplicate", "balloon")),
        "results_v2/validity_injection.json", "fit_gate_pass > half of n, three artifacts", kind="claim")
    add(D, "duplicated or growing objects fit the physical law almost perfectly while their estimates are off by 50 to",
        "50", lambda: min(inj_meds()), INJ, "min over artifact x system", kind="approx", tol=0.5)
    a = "538 percent. On nine open generators and 2,736 text-conditioned clips, 37 percent are valid measurements, and"
    add(D, a, "538", lambda: max(inj_meds()), INJ, "max over artifact x system", kind="approx", tol=0.5)
    add(D, a, "2,736", nclips, MTJ, "n_clips, all pairs", kind="int")
    add(D, a, "37", lambda: 100 * nvalid() / nclips(), MTJ, "100 x valid / clips", kind="approx", tol=0.5)
    a = "all 24 model and system pairs with enough valid clips and excludes a faithful slope of one for 19, also in"
    add(D, a, "24", lambda: len(est_pairs()) if all(v["beta_in_ci"][0] <= 0 <= v["beta_in_ci"][1]
                                                     for v in est_pairs().values()) else -1, MTJ,
        "pairs with a slope CI, all containing 0", kind="int")
    a = "was shown (slope 0.92, 95\\% confidence interval 0.29 to 1.46). Two vision-language plausibility raters"
    add(D, a, "0.92", lambda: fan()["ltx2/projectile"]["beta_in"], "results_v2/main_frame_analysis.json", "beta_in")
    add(D, a, "0.29", lambda: fan()["ltx2/projectile"]["beta_in_ci"][0], "results_v2/main_frame_analysis.json", "CI low")
    add(D, a, "1.46", lambda: fan()["ltx2/projectile"]["beta_in_ci"][1], "results_v2/main_frame_analysis.json", "CI high")

    # ---- introduction and teaser -----------------------------------------------------------------------------
    tz = lambda: [byid("main_text", man("teaser")["model"], c["clip_id"]) for c in man("teaser")["clips"]]
    add(D, "gravities of 1.6, 9.8 and 25\\,m\\,s$^{-2}$; the ball falls along the same smooth path each time.",
        "1.6, 9.8, 25", lambda: [x["theta"] for x in tz()] == [1.6, 9.8, 25], MAN, "teaser clips' theta", kind="claim")
    add(D, "\\caption{(a) Three clips from Wan2.2-I2V-A14B that differ only in the requested gravity (scene seed 0, noise",
        "Wan2.2-I2V-A14B, scene seed 0", lambda: (man("teaser")["model"], man("teaser")["scene_seed"]) ==
        ("wan22_i2v_a14b", 0), MAN, "teaser selection", kind="claim")
    add(D, "seed 1000). Top: the request read literally, the first frame's ball dropped from rest under $g$. Bottom: the",
        "1000", lambda: man("teaser")["noise_seed"], MAN, "teaser noise seed", kind="int")
    from physweep import render as _R
    from physweep.conditioning import PROJECTILE_CLEARANCE_PX as _CLR, render_ground_truth
    t_floor = lambda g: math.sqrt(2 * _CLR / _R.PX_PER_M / g)      # drop from rest, clearance px at 40 px per m
    a = "generated clip. Each tile overlays eight equal times over the 0.71\\,s the ball needs to reach the floor under"
    add(D, a, "eight", lambda: len(man("teaser")["snapshot_times_s"]), MAN, "snapshot times", kind="int")
    add(D, a, "0.71", lambda: t_floor(9.8) if abs(man("teaser")["window_s"] - t_floor(9.8)) < 1e-6 else -1,
        "physweep/render.py PX_PER_M, conditioning.PROJECTILE_CLEARANCE_PX; = manifest teaser.window_s",
        "sqrt(2 x clearance / 40 px per m / 9.8)")
    a = "the floor contact: at 1.77, 0.71 and 0.45\\,s under the request, at 1.81, 1.25 and 1.31\\,s in the generated clips."
    add(D, a, "1.77, 0.71, 0.45", lambda: lst([t_floor(c["theta"]) for c in man("teaser")["clips"]], 2)
        if all(abs(c["floor_time_physics_s"] - t_floor(c["theta"])) < 1e-3 for c in man("teaser")["clips"]) else "differs",
        "physweep/render.py + conditioning.py; = manifest teaser.clips[].floor_time_physics_s",
        "sqrt(2 x clearance / 40 px per m / g), g = 1.6, 9.8, 25", kind="str")
    add(D, a, "1.81, 1.25, 1.31", lambda: lst([c["floor_time_generated_s"] for c in man("teaser")["clips"]], 2), MAN,
        "floor contact frame (end of the fit window, contact_index) x dt of each shown clip", kind="str")
    a = "Recovered $\\hat g$ = $-0.05$, 0.34 and 0.17. (b) Median recovered $\\hat g$ against requested $g$, valid"
    add(D, a, "-0.05", lambda: tz()[0]["theta_hat"], MAN, "theta_hat, g = 1.6 clip (rescored record)")
    add(D, a, "0.34", lambda: tz()[1]["theta_hat"], MAN, "theta_hat, g = 9.8 clip")
    add(D, a, "0.17", lambda: tz()[2]["theta_hat"], MAN, "theta_hat, g = 25 clip")
    a = "almost perfectly while their estimates are off by 50 to 538 percent (Section~\\ref{sec:validation}). Third,"
    add(D, a, "50", lambda: min(inj_meds()), INJ, "min", kind="approx", tol=0.5)
    add(D, a, "538", lambda: max(inj_meds()), INJ, "max", kind="approx", tol=0.5)
    a = "We apply the protocol to nine open image-to-video generators released between 2023 and 2026, on three"
    add(D, a, "nine", lambda: len(run_models("main_text")), "runs/main_text", "models", kind="int")
    add(D, a, "2023 and 2026", None, "model cards / papers of the nine generators (LTX-Video 2024 ... LTX-2 2026; "
        "DynamiCrafter 2023)", "release years", kind="external")
    a = "\\item Evidence from nine generators and two conditioning channels. For all 24 model and system pairs with"
    add(D, a, "24", lambda: len(est_pairs()), MTJ, "pairs with a slope CI", kind="int")
    add(D, "enough valid clips the 95\\% interval of the in-range slope contains zero, and for 19 it excludes the faithful",
        "contains zero", lambda: all(v["beta_in_ci"][0] <= 0 <= v["beta_in_ci"][1] for v in est_pairs().values()), MTJ,
        "every slope CI contains 0", kind="claim")
    a = "shaded scenes and in photographed projectile scenes. The noise share of the variance is significant in 11 of"
    add(D, a, "11", lambda: n_sig("noise")[0], MTJ, "noise share p < 0.01", kind="int")
    a = "20 pairs, the request share in 2. LTX-2 continues a fall with the acceleration shown in nine conditioning"
    add(D, a, "20", lambda: n_sig("noise")[1], MTJ, "decomposed pairs", kind="int")
    add(D, a, "2", lambda: n_sig("request")[0], MTJ, "request share p < 0.01", kind="int")
    add(D, "frames (slope 0.92, 95\\% interval 0.29 to 1.46) but not when the value is stated in text ($-0.05$). Two VLM",
        "0.92", lambda: fan()["ltx2/projectile"]["beta_in"], "results_v2/main_frame_analysis.json", "beta_in")
    add(D, "growing objects fit the law almost perfectly while their estimates are off by 50 to 538 percent. Only 37",
        "37", lambda: 100 * nvalid() / nclips(), MTJ, "100 x valid / clips", kind="approx", tol=0.5)

    # ---- metrics and protocol --------------------------------------------------------------------------------
    add(D, "that factor's labels within the cells of the other two (500 permutations). A large request share means the generator follows the request; a",
        "500", lambda: src_has("experiments/v2_analyze.py", "n_perm=500") and 500, "experiments/v2_analyze.py",
        "variance_shares(..., n_perm=500)", kind="int")
    add(D, "Confidence intervals are 95\\% percentile bootstrap intervals with 2,000 draws over clips; resamples with a",
        "2,000", lambda: src_has("experiments/v2_analyze.py", "def boot(fn, x, y, n=2000") and 2000,
        "experiments/v2_analyze.py", "boot(n=2000)", kind="int")
    add(D, "successive bounce heights; and the slide's acceleration along a 60\\textdegree{} incline gives the friction",
        "60", lambda: cf()["inclined_slide"]["incline_deg"], "physweep/configs/systems.yaml", "incline_deg", kind="int")
    a = "The sweep scenes are rendered at 24 frames per second over 1\\,s with a single dark disk (radius 8\\,px on a"
    add(D, a, "24", lambda: round(1 / Rr.DT), "physweep/render.py", "1 / DT", kind="int")
    add(D, a, "1", lambda: Rr.N_FRAMES * Rr.DT, "physweep/render.py", "N_FRAMES x DT (s)", kind="approx", tol=0.05)
    add(D, a, "8", lambda: Rr.DISK_RADIUS, "physweep/render.py", "DISK_RADIUS", kind="int")
    a = "256\\,px frame) and a scale of 40\\,px per meter. The structured style used in all main runs draws the floor"
    add(D, a, "256", lambda: Rr.WIDTH, "physweep/render.py", "WIDTH", kind="int")
    add(D, a, "40", lambda: Rr.PX_PER_M, "physweep/render.py", "PX_PER_M", kind="int")
    for anchor, key in [("Projectile & gravity $g$ (m\\,s$^{-2}$) & 5, 7, 9.8, 12, 15 & 1.6, 25 \\\\", "projectile"),
                        ("Bouncing ball & restitution $e$ & 0.6, 0.7, 0.8, 0.9 & 0.2, 0.97 \\\\", "bouncing_ball"),
                        ("Inclined slide & friction $\\mu$ & 0.1, 0.2, 0.3, 0.4 & 0.01, 1.0 \\\\", "inclined_slide")]:
        cells = anchor.split("&")
        ins = [float(x) for x in cells[2].split(",")]
        outs = [float(x.replace("\\\\", "")) for x in cells[3].split(",")]
        from physweep.design import theta_grid
        add(D, anchor, "grid", lambda key=key, ins=ins, outs=outs: [t for t, s in theta_grid(key) if s == "in"] == ins
            and [t for t, s in theta_grid(key) if s == "out"] == outs, "physweep/design.theta_grid", "in / out grid",
            kind="claim")
    add(D, "a qualitative description, for example ``a dark ball falling on a plain background with acceleration 1.6",
        "verbatim", lambda: __import__("physweep.prompts", fromlist=["x"]).gravity_prompt(1.6) ==
        "a dark ball falling on a plain background with acceleration 1.6 meters per second squared, extremely weak "
        "gravity, like the Moon, very gentle slow-motion drifting fall, simple physics simulation",
        "physweep/prompts.py", "gravity_prompt(1.6)", kind="claim")
    a = "for LTX-2 and five for Cosmos-Predict2-2B. Given frames are excluded from the fit. The bouncing ball is not"
    add(D, a, "nine / five", lambda: (specs()["ltx2"]["frame_k"], specs()["cosmos2_2b"]["frame_k"]) == (9, 5),
        "physweep/generators.py MODEL_SPECS", "frame_k", kind="claim")
    add(D, "pixel-identical for $e$ from 0.2 to 0.6.", "0.2 to 0.6",
        lambda: all(gate2("ball_identical", e) == 1.0 for e in (0.35, 0.6)) and gate2("ball_identical", 0.7) == 0.0,
        "physweep/conditioning.build_conditioning", "key frames identical to e = 0.2", kind="claim")
    add(D, "projectile values and six for each other system, a model receives 304 clips. A seed-free tier mimics",
        "304", lambda: {len(recs("main_text", m)) for m in run_models("main_text")} == {304} and 304,
        "runs/main_text", "clips per model", kind="int")
    add(D, "per value and scene seed, 152 per model).", "152",
        lambda: {len(recs("api_text", m)) for m in run_models("api_text")} == {152} and 152, "runs/api_text",
        "clips per model", kind="int")
    add(D, "fits use the renderer's coordinates. The tracker takes the centroid of pixels within 30 gray levels of the",
        "30", lambda: V.MASK_TOL, "physweep/validity.py", "MASK_TOL (object mask: |grey - DISK_VALUE| <= MASK_TOL)",
        kind="int")
    add(D, "from 8 to 24 frames per second across generators (\\ref{app:settings}). For the projectile and the",
        "8 to 24", lambda: (min(s["fps"] for m, s in specs().items() if m in run_models("main_text")),
                            max(s["fps"] for m, s in specs().items() if m in run_models("main_text"))) == (8, 24),
        "physweep/generators.py MODEL_SPECS", "fps range, nine generators", kind="claim")
    add(D, "bend the fit. A fit with $R^2<0.8$ yields no measurement. \\ref{app:recovery} gives the estimators,",
        "0.8", lambda: V.FIT_R2_GATE, "physweep/validity.py", "FIT_R2_GATE")
    add(D, "\\item \\emph{invalid\\_fit}: no fit, a fit with $R^2<0.8$, or the object lost in some frame;", "0.8",
        lambda: V.FIT_R2_GATE, "physweep/validity.py", "FIT_R2_GATE")
    add(D, "\\item \\emph{invalid\\_camera}: the floor line moves by more than 3\\,px from its first-frame position;", "3",
        lambda: V.CAMERA_MAX_SHIFT_PX, "physweep/validity.py", "CAMERA_MAX_SHIFT_PX", kind="int")
    a = "\\item \\emph{invalid\\_shape}: fewer than 90\\% of frames contain exactly one object (a connected region of at"
    add(D, a, "90", lambda: 100 * V.SINGLE_OBJECT_FRAC, "physweep/validity.py", "SINGLE_OBJECT_FRAC", kind="int")
    a = "least 4\\,px and 10\\% of the first-frame area), or fewer than 90\\% keep its"
    add(D, a, "90 (size)", lambda: 100 * V.STABLE_SIZE_FRAC == 90, "physweep/validity.py", "STABLE_SIZE_FRAC",
        kind="claim")
    add(D, "area within 0.5 to 2 times its first-frame area;", "0.5", lambda: V.SIZE_RANGE[0], "physweep/validity.py",
        "SIZE_RANGE[0]")
    add(D, "area within 0.5 to 2 times its first-frame area;", "2", lambda: V.SIZE_RANGE[1], "physweep/validity.py",
        "SIZE_RANGE[1]", kind="int")

    # ---- validating the measurement --------------------------------------------------------------------------
    add(D, "Simulator video replaces the generator and passes through the identical pipeline: 215 clips per style over",
        "215", lambda: {pc(s)["n"] for s in ("minimal", "structured", "shaded")} == {215} and 215, PC, "n per style",
        kind="int")
    a = "the full suite. In the structured style, 190 clips pass the fit gate and all 190 are valid; the remaining"
    add(D, a, "190", lambda: pc("structured")["n_fit_ok"], PC, "structured n_fit_ok", kind="int")
    add(D, a, "all 190 valid", lambda: pc("structured")["n_valid"] == pc("structured")["n_fit_ok"] == 190, PC,
        "n_valid == n_fit_ok", kind="claim")
    add(D, "the three styles the validity checks reject none of the 570 correct clips that pass the fit gate. The",
        "570", lambda: sum(pc(s)["n_fit_ok"] for s in ("minimal", "structured", "shaded"))
        if all(pc(s)["fit_ok_but_not_valid"] == 0 for s in ("minimal", "structured", "shaded")) else -1, PC,
        "fit-passing clips, three styles, none rejected", kind="int")
    a = "pooled in-range slope is 1.0002 (95\\% CI 1.0001 to 1.0003) with a parameter recovery error of 0.0035. The"
    for i, v in enumerate(("1.0002", "1.0001", "1.0003")):
        add(D, a, v, lambda i=i: pc("structured")["slope_in"][i], PC, f"structured pooled slope_in[{i}]")
    add(D, a, "0.0035", lambda: pc("structured")["PRE_in"][0], PC, "structured pooled PRE_in")
    a = "bouncing ball's slope, 1.076 (1.003 to 1.181), shows the precision floor of reading restitution from a few"
    for i, v in enumerate(("1.076", "1.003", "1.181")):
        add(D, a, v, lambda i=i: pc("structured", "bouncing_ball")["slope_in"][i], PC, f"bouncing ball slope_in[{i}]")
    a = "50 to 538 percent, and the validity layer rejects every one of them. A moving camera is rejected as well. A"
    add(D, a, "50", lambda: min(inj_meds()), INJ, "min", kind="approx", tol=0.5)
    add(D, a, "538", lambda: max(inj_meds()), INJ, "max", kind="approx", tol=0.5)
    add(D, a, "rejects every one; camera rejected", lambda: all(inj_sum(k, "valid") == 0 for k in
                                                                ("drip", "duplicate", "balloon", "camera")),
        "results_v2/validity_injection.json", "valid count 0", kind="claim")
    add(D, "drop shadow and an object held still are accepted, as intended.", "accepted",
        lambda: inj_sum("shadow", "valid") == inj_sum("shadow", "n") and inj_sum("still", "valid") ==
        inj_sum("still", "fit_gate_pass"), "results_v2/validity_injection.json", "valid == n / fit-passing", kind="claim")
    add(D, "\\caption{Artifact injection on simulator clips (65 per artifact). ``Median error'' is the median relative",
        "65", lambda: {inj_sum(k, "n") for k in ("clean", "shadow", "still", "drip", "duplicate", "balloon", "camera")}
        == {65} and 65, "results_v2/validity_injection.json", "n per artifact", kind="int")
    conf = lambda: [x for m in run_models("main_text") for x in valid(recs("main_text", m))]
    a = "CoTracker3 confirms 973 of the 1,007 valid clips of the main text-channel sweep and disagrees on five;"
    add(D, a, "973", lambda: sum(x.get("second_tracker") == "confirmed" for x in conf()), "runs/main_text rescored",
        "second_tracker == confirmed", kind="int")
    add(D, a, "1,007", lambda: len(conf()), "runs/main_text rescored", "valid clips", kind="int")
    add(D, a, "five", lambda: sum(x.get("second_tracker") == "disagree" for x in conf()), "runs/main_text rescored",
        "second_tracker == disagree", kind="int")
    trk = lambda: man("trackers")["shown"]
    a = "(7.87 against 7.68, and 0.84 against 0.84). One gives two estimates near zero. Two are bouncing-ball clips in"
    wan = lambda: next(c for c in trk() if c["model"] == "wan22_i2v_a14b")
    sld = lambda: next(c for c in trk() if c["model"] == "ltx2")
    add(D, a, "7.87", lambda: wan()["same_window_blob"], MAN, "Wan2.2 projectile clip, both fitted on the same frames")
    add(D, a, "7.68", lambda: wan()["same_window_cotracker"], MAN, "same, CoTracker3")
    add(D, a, "0.84", lambda: sld()["same_window_blob"], MAN, "LTX-2 slide clip, same frames, blob")
    add(D, a, "0.84 (CoTracker3)", lambda: round(sld()["same_window_cotracker"], 2) == 0.84, MAN,
        "LTX-2 slide clip, same frames, CoTracker3", kind="claim")
    add(D, "\\caption{All five valid clips (of 1,007) on which the blob tracker and CoTracker3 disagree. (a) Both tracks",
        "five of 1,007", lambda: (man("trackers")["n_disagree"], man("trackers")["n_valid"]) == (5, 1007), MAN,
        "figure counts", kind="claim")
    a = "to the fitted frames adds four valid clips to the 1,007 of the main sweep and removes none; 212 clips change"
    add(D, a, "four", lambda: lf()["to_valid"], LF, "to_valid", kind="int")
    add(D, a, "1,007", lambda: lf()["valid_stored"], LF, "valid_stored", kind="int")
    add(D, a, "212", lambda: lf()["fit_to_shape"], LF, "fit_to_shape", kind="int")
    add(D, a, "removes none", lambda: lf()["from_valid"] == 0, LF, "from_valid == 0", kind="claim")
    add(D, "same rules, leaves every text-channel slope interval containing zero. So does changing one validity",
        "every interval contains 0", lambda: all(win_stats(r, m, s)["beta_in_ci"][0] <= 0 <= win_stats(r, m, s)["beta_in_ci"][1]
                                                 for r in ("main_text", "shaded_text")
                                                 for m in {c["model"] for c in win_clips() if c["run"] == r}
                                                 for s in ("projectile", "inclined_slide", "bouncing_ball")
                                                 if win_stats(r, m, s).get("beta_in_ci")),
        WS, "window CIs, main_text and shaded_text", kind="claim")

    # ---- setup ----------------------------------------------------------------------------------------------
    a = "The main text-channel sweep gives 2,736 clips (nine generators, 304 each). The seed-free tier adds 1,064"
    add(D, a, "2,736", lambda: sum(len(recs("main_text", m)) for m in run_models("main_text")), "runs/main_text", "clips",
        kind="int")
    add(D, a, "1,064", lambda: sum(len(recs("api_text", m)) for m in run_models("api_text")), "runs/api_text", "clips",
        kind="int")
    a = "clips on seven generators, the shaded-style ablation 608 clips on four, the frame-channel run 1,024 clips"
    add(D, a, "seven", lambda: len(run_models("api_text")), "runs/api_text", "models", kind="int")
    add(D, a, "608", lambda: sum(len(recs("shaded_text", m)) for m in run_models("shaded_text")), "runs/shaded_text",
        "clips", kind="int")
    add(D, a, "1,024", lambda: sum(len(recs("main_frame", m)) for m in run_models("main_frame")), "runs/main_frame",
        "clips", kind="int")
    add(D, "Two VLMs rate every clip of the main sweep on a 1 to 5 plausibility scale with the same prompt: Qwen2.5-VL-7B",
        "every clip", lambda: all(sum(d["n"] for d in pr(r).values()) == nclips() for r in (R3, R2)),
        "runs/main_text plausibility files", "rated clips == 2,736, both raters", kind="claim")

    # ---- results: validity ------------------------------------------------------------------------------------
    a = "Of the 2,736 clips of the main sweep, 1,007 (37\\%) are valid. Of the rest, 1,432 fail the fit, 256 the shape"
    add(D, a, "2,736", nclips, MTJ, "clips", kind="int")
    add(D, a, "1,007", nvalid, MTJ, "valid", kind="int")
    add(D, a, "37", lambda: 100 * nvalid() / nclips(), MTJ, "percent valid", kind="approx", tol=0.5)
    add(D, a, "1,432", lambda: labtot("invalid_fit"), MTJ, "labels.invalid_fit", kind="int")
    add(D, a, "256", lambda: labtot("invalid_shape"), MTJ, "labels.invalid_shape", kind="int")
    a = "checks, 25 the static rule and 16 the camera check. Figure~\\ref{fig:failures} shows one example of each"
    add(D, a, "25", lambda: labtot("invalid_static"), MTJ, "labels.invalid_static", kind="int")
    add(D, a, "16", lambda: labtot("invalid_camera"), MTJ, "labels.invalid_camera", kind="int")
    add(D, "failure. Validity varies widely by generator and system, from 0 of 96 bouncing-ball clips for DynamiCrafter",
        "0 of 96", lambda: (MT("dynamicrafter/bouncing_ball")["n_valid"], MT("dynamicrafter/bouncing_ball")["n_clips"])
        == (0, 96), MTJ, "n_valid / n_clips", kind="claim")
    add(D, "to all 96 slide clips for HunyuanVideo-1.5 and LTX-2 (Table~\\ref{tab:text}). The bouncing ball is the hardest",
        "96 of 96", lambda: all(MT(f"{m}/inclined_slide")["n_valid"] == MT(f"{m}/inclined_slide")["n_clips"] == 96
                                for m in ("hunyuan15_i2v", "ltx2")), MTJ, "n_valid / n_clips", kind="claim")
    fl = lambda k: byid("main_text", man("failures")[k]["model"], man("failures")[k]["clip_id"])
    add(D, "\\caption{One example per validity failure: extra objects (DynamiCrafter, up to six",
        "six", lambda: fl("multiple_objects")["max_components"] if man("failures")["multiple_objects"]["model"] ==
        "dynamicrafter" else -1, MAN, "max_components of the shown clip (HunyuanVideo-1.5 excluded, 2026-12-04)",
        kind="int")
    add(D, "in a frame), the ball growing (DynamiCrafter, area up to 78.9 times its first-frame area), a moving floor line",
        "78.9", lambda: fl("unstable_size")["max_area_ratio"], MAN, "max_area_ratio of the shown DynamiCrafter clip")
    a = "(CogVideoX-5B, 8\\,px), no motion (DynamiCrafter, at most 0.1\\,px), and a clean single ball whose motion does"
    add(D, a, "8", lambda: fl("camera")["ground_row_shift"], MAN, "ground_row_shift of the shown CogVideoX-5B clip", kind="int")
    add(D, a, "0.1", lambda: fl("static")["max_displacement_px"], MAN, "max_displacement_px of the shown clip", kind="le")
    add(D, "not fit the system (Cosmos-Predict2-2B, $R^2=-1.46$). Left: the failure, request, generator, system and clip",
        "-1.46", lambda: fl("fit")["r2"], MAN,
        "r2 of the shown Cosmos clip")

    # ---- results: text channel -------------------------------------------------------------------------------
    a = "Table~\\ref{tab:text} gives the in-range slope for every pair. For all 24 pairs with enough valid clips the"
    add(D, a, "24", lambda: len(est_pairs()), MTJ, "pairs with a slope CI", kind="int")
    add(D, "95\\% interval contains zero, and for 19 of them it also excludes one; the other five, four of them on the",
        "19", lambda: sum(not (v["beta_in_ci"][0] <= 1 <= v["beta_in_ci"][1]) for v in est_pairs().values()), MTJ,
        "CI excludes 1", kind="int")
    meds8 = lambda: [v for m in run_models("main_text") if m != "hunyuan15_i2v"
                     for v in median_by_theta("main_text", m, "projectile").values()]
    a = "median recovered gravity stays between $-1.1$ and $0.9$\\,m\\,s$^{-2}$ for every request from 1.6 to"
    add(D, a, "-1.1", lambda: min(meds8()), "runs/main_text rescored", "min median valid g_hat, 8 generators, all g")
    add(D, a, "0.9", lambda: max(meds8()), "runs/main_text rescored", "max of the same")
    hm = lambda: median_by_theta("main_text", "hunyuan15_i2v", "projectile")
    a = "HunyuanVideo-1.5 is the one partial exception. Its median $\\hat g$ is 1.1 for the Moon request, between 5.7"
    add(D, a, "1.1", lambda: hm()[1.6], "runs/main_text/hunyuan15_i2v", "median valid g_hat, g = 1.6")
    add(D, a, "5.7", lambda: min(hm()[t] for t in (5, 7, 9.8)), "same", "min median, g = 5-9.8")
    a = "and 7.5 for requests from 5 to 9.8, and 9.4 to 9.5 for 12 and 15, but 3.65 for 25; Spearman's $\\rho$ is 0.47,"
    add(D, a, "7.5", lambda: max(hm()[t] for t in (5, 7, 9.8)), "same", "max median, g = 5-9.8")
    add(D, a, "9.4", lambda: min(hm()[12], hm()[15]), "same", "g = 12, 15: min")
    add(D, a, "9.5", lambda: max(hm()[12], hm()[15]), "same", "g = 12, 15: max")
    add(D, a, "3.65", lambda: hm()[25], "same", "g = 25")
    add(D, a, "0.47", lambda: MT("hunyuan15_i2v/projectile")["spearman_rho"], MTJ, "spearman_rho")
    a = "while its in-range slope, 0.08 (95\\% CI $-0.30$ to 0.37), is not distinguishable from zero."
    add(D, a, "0.08", lambda: MT("hunyuan15_i2v/projectile")["beta_in"], MTJ, "beta_in")
    add(D, a, "-0.30", lambda: MT("hunyuan15_i2v/projectile")["beta_in_ci"][0], MTJ, "CI low")
    add(D, a, "0.37", lambda: MT("hunyuan15_i2v/projectile")["beta_in_ci"][1], MTJ, "CI high")

    # ---- results: decomposition ------------------------------------------------------------------------------
    # 2026-12-08 (Groups V-Y): within-cell permutation test; counts 14/6/4 became 11/3/2. The Wan2.2-I2V-A14B
    # ball paragraph of Appendix E was removed (its request share is no longer significant); its three entries
    # are repurposed for the bouncing-ball gate disclosure of Appendix A.
    # 2026-12-08 (math check, Group M2): pairs with no more clips than model parameters are no longer
    # decomposed (CogVideoX-5B slide, HunyuanVideo-1.5 ball), so 22 decomposed pairs became 20.
    a = "significant at $p<0.01$ in 11 of the 20 pairs that can be decomposed, the scene share in 3, all on the"
    add(D, a, "11", lambda: n_sig("noise")[0], MTJ, "noise p < 0.01", kind="int")
    add(D, a, "20", lambda: n_sig("noise")[1], MTJ, "decomposed pairs", kind="int")
    add(D, a, "3", lambda: n_sig("scene")[0], MTJ, "scene p < 0.01", kind="int")
    add(D, "projectile, and the request share in 2. For most generators the same scene and the same request give systematically different results",
        "2", lambda: n_sig("request")[0], MTJ, "request p < 0.01", kind="int")
    reqsig = lambda: sorted(k for k, v in dec_pairs().items() if v["p_value"]["request"] < 0.01)
    add(D, "request. The two significant request shares come from HunyuanVideo-1.5 on the projectile and the slide.",
        "which two", lambda: reqsig() == ["hunyuan15_i2v/inclined_slide", "hunyuan15_i2v/projectile"], MTJ,
        "pairs with request p < 0.01", kind="claim")
    add(D, "Neither amounts to a faithful response: the in-range slope intervals of both contain zero (Table~\\ref{tab:text}).",
        "both contain zero", lambda: all(MT(k)["beta_in_ci"][0] <= 0 <= MT(k)["beta_in_ci"][1] for k in reqsig()), MTJ,
        "beta_in_ci of those two", kind="claim")
    BV = "runs/main_text/<model> records, valid bouncing-ball clips; peaks as in physweep/fits.fit_theta"
    a = "the peaks, which is 1 with exactly two peaks, as in 72 of the 95 valid ball clips. \\emph{Inclined slide}: the displacement along the"
    add(D, a, "72", lambda: sum(ball_npeaks(x["blob_cy"]) == 2 for x in ball_valid()), BV,
        "valid ball clips with exactly two peaks", kind="int")
    add(D, a, "95", lambda: len(ball_valid()), BV, "valid ball clips", kind="int")
    add(D, a, "1", lambda: min(x["r2"] for x in ball_valid() if ball_npeaks(x["blob_cy"]) == 2) > 1 - 1e-6, BV,
        "min stored r2 of the two-peak clips > 1 - 1e-6", kind="claim")
    sc = lambda: sorted(k for k in dec_pairs() if dec_pairs()[k]["p_value"]["scene"] < 0.01)
    add(D, "projectile, and the request share in 2. For most generators the same scene and the same request give systematically different results",
        "all on the projectile", lambda: len(sc()) > 0 and all(k.endswith("/projectile") for k in sc()), MTJ,
        "pairs with scene p < 0.01", kind="claim")

    # ---- results: seed-free tier, shaded style ---------------------------------------------------------------
    add(D, "of the seeded and seed-free runs overlap in all 16 pairs where both exist, so the conclusion does not depend",
        "16", lambda: ci_overlap_count()[0] if ci_overlap_count()[0] == ci_overlap_count()[1] else -1, MTJ,
        "overlapping CIs = pairs", kind="int")
    cr = lambda: analysis()["compare_results"]
    excl = lambda: [k for k, v in cr().items() if v.get("beta_in_ci") and not v["beta_in_ci"][0] <= 0 <= v["beta_in_ci"][1]]
    a = "on seed control. One seed-free interval excludes zero, HunyuanVideo-1.5 on the slide (0.27, 95\\% CI 0.06 to"
    add(D, a, "One: HunyuanVideo-1.5 slide", lambda: excl() == ["hunyuan15_i2v/inclined_slide"], MTJ,
        "compare_results CIs excluding 0", kind="claim")
    add(D, a, "0.27", lambda: cr()["hunyuan15_i2v/inclined_slide"]["beta_in"], MTJ, "seed-free beta_in")
    add(D, a, "0.06", lambda: cr()["hunyuan15_i2v/inclined_slide"]["beta_in_ci"][0], MTJ, "CI low")
    add(D, "0.50), a small effect that its seeded run does not show.", "0.50",
        lambda: cr()["hunyuan15_i2v/inclined_slide"]["beta_in_ci"][1], MTJ, "CI high")
    add(D, "0.50), a small effect that its seeded run does not show.",
        "seeded run does not show it", lambda: MT("hunyuan15_i2v/inclined_slide")["beta_in_ci"][0] <= 0, MTJ,
        "seeded CI contains 0", kind="claim")
    a = "$p<0.01$ in 5 of 21 pairs, as expected if the noise seed drives the output: four noise seeds give a noisy"
    add(D, a, "5", lambda: sum(p < 0.01 for p in api_valid_rate_tests().values()), "runs/main_text vs runs/api_text",
        "Fisher exact p < 0.01", kind="int")
    add(D, a, "21", lambda: len(api_valid_rate_tests()), "same", "pairs", kind="int")
    shk = lambda: J("v2", "shaded_text_vs_main_text.json")
    add(D, "shaded style (four generators, 608 clips paired with their structured twins) does not change the result: the",
        "608", lambda: sum(v["n_pairs"] for v in shk().values()), SH, "pairs", kind="int")
    add(D, "slope interval contains zero for every model and system in both styles. Shading lowers validity in 4 of 12",
        "contains zero, both styles", lambda: all(c[0] <= 0 <= c[1] for v in shk().values()
                                                 for c in (v["beta_in_structured_ci"], v["beta_in_shaded_ci"]) if c),
        SH, "beta CIs", kind="claim")
    add(D, "slope interval contains zero for every model and system in both styles. Shading lowers validity in 4 of 12",
        "4", lambda: sum(v["mcnemar_p"] < 0.05 and v["valid_shaded"] < v["valid_structured"] for v in shk().values()), SH,
        "McNemar p < 0.05, fewer valid shaded", kind="int")
    add(D, "slope interval contains zero for every model and system in both styles. Shading lowers validity in 4 of 12",
        "12", lambda: len(shk()), SH, "cells", kind="int")
    a = "cells at $p<0.05$ (exact McNemar test on paired clips), most for DynamiCrafter (slide 25 to 7 valid clips of"
    add(D, a, "25", lambda: sh("dynamicrafter/inclined_slide")["valid_structured"], SH, "valid structured", kind="int")
    add(D, a, "7", lambda: sh("dynamicrafter/inclined_slide")["valid_shaded"], SH, "valid shaded", kind="int")
    add(D, "48, $p<0.001$). On pairs valid in both styles,", "48", lambda: sh("dynamicrafter/inclined_slide")["n_pairs"], SH,
        "pairs", kind="int")
    add(D, "48, $p<0.001$). On pairs valid in both styles,", "p<0.001",
        lambda: sh("dynamicrafter/inclined_slide")["mcnemar_p"] < 0.001, SH, "mcnemar_p", kind="claim")
    a = "the recovered gravity stays linked across styles ($\\rho=0.83$, 0.71 and 0.58 for LTX-2, DynamiCrafter and"
    for v, m in (("0.83", "ltx2"), ("0.71", "dynamicrafter"), ("0.58", "wan22_i2v_a14b")):
        add(D, a, v, lambda m=m: sh(f"{m}/projectile")["rho_theta_hat"], SH, f"{m} projectile rho_theta_hat")

    # ---- results: frame channel ------------------------------------------------------------------------------
    a = "key-frame error 0.12 to 0.26\\,px). Table~\\ref{tab:frame} compares the two channels and"
    add(D, a, "0.12", lambda: min(d["key_frame_err_median"] for d in fj().values()), FJ, "min median key-frame error")
    add(D, a, "0.26", lambda: max(d["key_frame_err_median"] for d in fj().values()), FJ, "max")
    lp = lambda: fj()["ltx2/projectile"]
    add(D, "LTX-2 continues a nine-frame projectile prefix with the acceleration it was shown: $\\beta=0.92$, with",
        "0.92", lambda: lp()["frame"]["beta_in"], FJ, "beta_in")
    a = "intervals 0.29 to 1.46 over clips and 0.23 to 1.60 over sweeps, against $-0.05$ for the same model in the"
    add(D, a, "0.29", lambda: lp()["frame"]["beta_in_ci"][0], FJ, "clip CI low")
    add(D, a, "1.46", lambda: lp()["frame"]["beta_in_ci"][1], FJ, "clip CI high")
    add(D, a, "0.23", lambda: lp()["frame"]["beta_in_ci_sweep"][0], FJ, "sweep CI low")
    add(D, a, "1.60", lambda: lp()["frame"]["beta_in_ci_sweep"][1], FJ, "sweep CI high")
    add(D, a, "-0.05", lambda: lp()["text"]["beta_in"], FJ, "text channel beta_in")
    add(D, "text channel. Its median $\\hat g$ is 1.50, 3.84, 5.00, 7.07, 9.71, 14.78 and 20.29 for requests from 1.6 to",
        "1.50, 3.84, 5.00, 7.07, 9.71, 14.78, 20.29", lambda: lst(median_by_theta("main_frame", "ltx2", "projectile").values(), 2),
        MR, "median valid g_hat per g", kind="str")
    a = "25, and the request share of its variance is 0.19 ($p=0.002$). No other generator and system has a nonzero"
    add(D, a, "0.19", lambda: fan()["ltx2/projectile"]["decomposition"]["corrected"]["request"],
        "results_v2/main_frame_analysis.json", "corrected request share")
    add(D, a, "0.002", lambda: fan()["ltx2/projectile"]["decomposition"]["p_value"]["request"],
        "results_v2/main_frame_analysis.json", "permutation p")
    ws = lambda: fj()["wan22_i2v_a14b/inclined_slide"]["frame"]
    a = "slide in pair mode (0.27; 0.10 to 0.46 over clips, 0.10 to 0.44 over sweeps). LTX-2 on the bouncing ball excludes"
    add(D, a, "0.27", lambda: ws()["beta_in"], FJ, "Wan2.2 slide pair beta_in")
    add(D, a, "0.10", lambda: ws()["beta_in_ci"][0], FJ, "clip CI low")
    add(D, a, "0.46", lambda: ws()["beta_in_ci"][1], FJ, "clip CI high")
    add(D, a, "0.10 (sweep)", lambda: round(ws()["beta_in_ci_sweep"][0], 2) == 0.10, FJ, "sweep CI low", kind="claim")
    add(D, a, "0.44", lambda: ws()["beta_in_ci_sweep"][1], FJ, "sweep CI high")
    add(D, "on seed control. One seed-free interval excludes zero, HunyuanVideo-1.5 on the slide (0.27, 95\\% CI 0.06 to",
        "0.27 (seed-free)", lambda: round(cr()["hunyuan15_i2v/inclined_slide"]["beta_in"], 2) == 0.27, MTJ,
        "seed-free Hunyuan slide beta_in", kind="claim")
    vc = lambda th: len(valid(recs("main_frame", "ltx2"), system="projectile", theta=th))
    add(D, "LTX-2's valid rate falls with gravity (16 of 16 clips at 1.6, 3 to 6", "16 of 16; 3 to 6 of 16",
        lambda: vc(1.6) == 16 and (min(vc(t) for t in (9.8, 12, 15, 25)), max(vc(t) for t in (9.8, 12, 15, 25))) == (3, 6),
        MR, "valid per g, LTX-2 frame projectile", kind="claim")
    a = "of 16 at 9.8 and above) because in 48 of 112 clips the ball rebounds a few pixels above the drawn floor"
    add(D, a, "48", lambda: lp()["early_rebound"]["frame"]["n"], FJ, "early_rebound n", kind="int")
    add(D, a, "112", lambda: lp()["early_rebound"]["frame"]["n_tracked"], FJ, "tracked clips", kind="int")
    add(D, "without touching it (median 5.7\\,px), and the fit window, which ends at floor contact, runs into the rebound.",
        "5.7", lambda: float(np.median(rebound_gaps())), MR, "median gap to the floor line")
    a = "Cosmos-Predict2-2B produces no valid projectile clip: its 93-frame, 5.8\\,s clips lose the ball as it shrinks"
    add(D, a, "no valid clip", lambda: fj()["cosmos2_2b/projectile"]["frame"]["n_valid"] == 0, FJ, "n_valid", kind="claim")
    add(D, a, "93", lambda: {x["n_frames_out"] for x in ok_recs("main_frame", "cosmos2_2b")} == {93} and 93, MR,
        "n_frames_out", kind="int")
    add(D, a, "5.8", lambda: 93 / specs()["cosmos2_2b"]["fps"], "MODEL_SPECS", "93 / fps")
    cw = lambda: win_stats("main_frame", "cosmos2_2b", "projectile")
    a = "and fades. Over the scene's first second alone (exploratory; Fig.~\\ref{fig:frame}e), 93 of its 112 clips are"
    add(D, a, "93", lambda: cw()["n_valid"], WS, "window-valid", kind="int")
    add(D, a, "112", lambda: cw()["n_clips"], WS, "clips", kind="int")
    a = "valid and it too follows the prefix ($\\beta=0.71$, 0.54 to 0.89)."
    add(D, a, "0.71", lambda: cw()["beta_in"], WS, "beta_in")
    add(D, a, "0.54", lambda: cw()["beta_in_ci"][0], WS, "CI low")
    add(D, a, "0.89", lambda: cw()["beta_in_ci"][1], WS, "CI high")
    add(D, "information (the prefix displacement varies by at most 2.5\\,px across the in-range grid).", "2.5",
        lambda: max(gate2("prefix_range", k=9, fps=24), gate2("prefix_range", k=5, fps=16)),
        "physweep/conditioning ideal observer", "max of LTX-2 and Cosmos prefix ranges")
    add(D, "Linear interpolation corresponds to zero acceleration ($g=0$; $\\mu=\\tan 60^\\circ\\approx1.73$). The tracked",
        "1.73", lambda: math.tan(math.radians(60)), "calculation", "tan 60 deg")
    pp = lambda key: fj()[key]["pair_profile"]
    a = "most clips (projectile: 36 of 102 and 30 of 97 closer to the true motion; slide: 5 of 85 and 0 of 92)."
    for key, c, n_ in (("dynamicrafter/projectile", "36", "102"), ("wan22_i2v_a14b/projectile", "30", "97"),
                       ("dynamicrafter/inclined_slide", "5", "85"), ("wan22_i2v_a14b/inclined_slide", "0", "92")):
        add(D, a, f"{c} of {n_}", lambda key=key, c=c, n_=n_: (pp(key)["closer_to_physics"], pp(key)["n"]) == (int(c), int(n_)),
            FJ, f"{key} pair_profile", kind="claim")
    wm = lambda: list(median_by_theta("main_frame", "wan22_i2v_a14b", "inclined_slide").values())
    add(D, "Wan2.2-I2V-A14B's slide estimates sit just below the constant-speed value (median $\\hat\\mu$ from 1.59 to",
        "1.59", lambda: min(wm()), MR, "min median mu_hat over the grid")
    add(D, "1.71 across the grid), which is where its small positive slope comes from. It also meets the apex key frame by",
        "1.71", lambda: max(wm()), MR, "max median mu_hat")
    ibm = lambda: fj()["wan22_i2v_a14b/projectile"]["inserted_bounce"]
    add(D, "inserting a bounce in 33 of 112 projectile clips.", "33", lambda: ibm()["n"], FJ, "inserted_bounce n", kind="int")
    add(D, "inserting a bounce in 33 of 112 projectile clips.", "112", lambda: ibm()["n_tracked"], FJ, "tracked", kind="int")
    fc = lambda: [byid("main_frame", "ltx2", c["clip_id"]) for c in man("frame")["clips"]]
    a = "shaded: given frames. Recovered $\\hat g$ = 1.47, 9.58 and 23.77. (b) Median"
    add(D, a, "1.47, 9.58, 23.77", lambda: lst([x["theta_hat"] for x in fc()], 2), MAN,
        "theta_hat of the three clips the frame figure shows (rescored records)", kind="str")
    add(D, "1\\,s clip for the same request (top) and the generated clip (bottom), at five equal times from 0 to 0.96\\,s;",
        "1", lambda: {c["simulator_n_frames"] / byid("main_frame", "ltx2", c["clip_id"])["fps"] for c in man("frame")["clips"]}
        == {1.0} and 1, MAN + " + physweep/conditioning.prefix_clip_frames",
        "simulator frames / clip fps for the shown clips (s)", kind="int")
    add(D, "\\caption{Frame channel. (a) LTX-2 clips with nine given frames, at $g$ = 1.6, 9.8 and 25: the simulator's own",
        "nine", lambda: {c["n_given"] for c in man("frame")["clips"]} == {9} and 9, MAN, "n_given of the shown clips",
        kind="int")

    # ---- results: raters --------------------------------------------------------------------------------------
    PLS = "runs/main_text plausibility files (experiments/v2_plausibility_analysis.analyze)"
    add(D, "(Table~\\ref{tab:raters}). For Qwen3-VL-30B-A3B the correlation between the plausibility score and the",
        "all nine contain zero", lambda: faith_zero(R3) == len(pr(R3)) == 9, PLS, "rho CI contains 0", kind="claim")
    a = "Qwen2.5-VL-7B for seven of nine, with two weak negative correlations ($\\rho=-0.29$ for CogVideoX-5B and"
    add(D, a, "seven", lambda: faith_zero(R2), PLS, "rho CI contains 0", kind="int")
    add(D, a, "-0.29", lambda: pr(R2)["cogvideox"]["rho_rel_err_pooled"], PLS, "CogVideoX-5B pooled rho")
    add(D, "$-0.25$ for LTX-2). Plausibility does not separate valid from invalid clips consistently either: the area",
        "-0.25", lambda: pr(R2)["ltx2"]["rho_rel_err_pooled"], PLS, "LTX-2 pooled rho")
    a = "under the ROC curve (AUROC) ranges from 0.31 to 0.70 for the larger rater and from 0.42 to 0.83 for the"
    add(D, a, "0.31", lambda: min(d["auroc_valid"] for d in pr(R3).values()), PLS, "min AUROC, 30B")
    add(D, a, "0.70", lambda: max(d["auroc_valid"] for d in pr(R3).values()), PLS, "max AUROC, 30B")
    add(D, a, "0.42", lambda: min(d["auroc_valid"] for d in pr(R2).values()), PLS, "min AUROC, 7B")
    add(D, a, "0.83", lambda: max(d["auroc_valid"] for d in pr(R2).values()), PLS, "max AUROC, 7B")
    add(D, "smaller, and for three generators the larger rater gives valid clips lower scores than invalid ones. The two",
        "three", lambda: auroc_side(R3, "below"), PLS, "AUROC CI upper bound < 0.5, 30B", kind="int")
    a = "raters agree poorly (quadratic-weighted $\\kappa$ from $-0.13$ to 0.43)."
    add(D, a, "-0.13", lambda: min(d["kappa_quadratic"] for d in plaus()["agreement"].values()), PLS, "min kappa")
    add(D, a, "0.43", lambda: max(d["kappa_quadratic"] for d in plaus()["agreement"].values()), PLS, "max kappa")
    a = "The two plausibility raters use compressed parts of the scale: Qwen3-VL-30B-A3B answers ``2'' for 6 of 2,736"
    add(D, a, "6", lambda: hist_total(R3, 2), PLS, "greedy score 2, 30B", kind="int")
    add(D, a, "2,736", lambda: sum(d["n"] for d in pr(R3).values()), PLS, "rated clips", kind="int")
    add(D, "clips and ``5'' for 53\\% of them, and Qwen2.5-VL-7B answers ``5'' for 25 clips.", "53", lambda: 100 * hist_total(R3, 5) / sum(d["n"] for d in pr(R3).values()), PLS, "% score 5, 30B",
        kind="approx", tol=0.5)
    add(D, "for 25 clips.", "25", lambda: hist_total(R2, 5), PLS, "greedy score 5, 7B", kind="int")

    # ---- appendix A ------------------------------------------------------------------------------------------
    add(D, "\\emph{Projectile}: the vertical centroid, converted to meters with the renderer's 40\\,px per meter, is fitted",
        "40", lambda: Rr.PX_PER_M, "physweep/render.py", "PX_PER_M", kind="int")
    add(D, "rendered radius (8\\,px) plus 2\\,px of the floor line.",
        "2", lambda: src_has("physweep/fits.py", "<= DISK_RADIUS + 2") and 2, "physweep/fits.py contact_index",
        "DISK_RADIUS + 2", kind="int")
    add(D, "For the projectile and the slide the fit uses the frames before contact and needs at least six.", "six",
        lambda: MIN_FIT_FRAMES, "physweep/fits.py", "MIN_FIT_FRAMES", kind="int")
    G2 = "physweep/conditioning.build_conditioning, ideal observer, scene seeds 0-3"
    a = "for the projectile: between the first and middle key frames the ball rises 23\\,px at $g=5$ and 69\\,px at"
    add(D, a, "23", lambda: gate2("rise", 5), G2, "rise, g = 5")
    add(D, a, "69", lambda: gate2("rise", 15), G2, "rise, g = 15")
    a = "$g=15$. For the slide it is weak: the displacement between first and last frame falls from 112 to 92\\,px over"
    add(D, a, "112", lambda: gate2("slide_disp", 0.1), G2, "displacement, mu = 0.1")
    add(D, a, "92", lambda: gate2("slide_disp", 0.4), G2, "displacement, mu = 0.4")
    a = "$\\mu=0.1$ to 0.4, and a prefix's displacement varies by 2.5\\,px (LTX-2) or 1.4\\,px (Cosmos) across the"
    add(D, a, "2.5", lambda: gate2("prefix_range", k=9, fps=24), G2, "LTX-2 prefix range")
    add(D, a, "1.4", lambda: gate2("prefix_range", k=5, fps=16), G2, "Cosmos prefix range")
    add(D, "in-range grid. For the bouncing ball, the two key frames are pixel-identical for $e=0.2$ to 0.6, and the last",
        "0.2 to 0.6", lambda: all(gate2("ball_identical", e) == 1.0 for e in (0.35, 0.6)) and gate2("ball_identical", 0.7) == 0.0,
        G2, "identical to e = 0.2", kind="claim")
    a = "frame's ball moves by 0.2, 1.1 and 7.3\\,px at $e=0.7$, 0.8 and 0.9."
    for e, v in ((0.7, "0.2"), (0.8, "1.1"), (0.9, "7.3")):
        add(D, a, v, lambda e=e: gate2("ball_shift", e), G2, f"shift at e = {e}")

    # ---- appendix B ------------------------------------------------------------------------------------------
    add(D, "The decomposition is computed for every model and system with at least eight valid clips from at least two",
        "eight / two", lambda: src_has("experiments/v2_analyze.py",
                                       'if len(valid) >= 8 and len({r["noise_seed"] for r in valid}) >= 2:'),
        "experiments/v2_analyze.py", "condition for variance_shares", kind="claim")
    # 2026-12-08 (math check, Group M2): no shares when a pair has no more clips than model parameters.
    add(D, "noise seeds and more clips than model parameters. The three factors are the requested value (categorical, so",
        "more clips than model parameters", lambda: src_has("physweep/decomposition.py", "if n <= p:")
        and src_has("experiments/v2_analyze.py", 'if d.get("shares") is not None:')
        and all(v["n"] > 1 + sum(len({r[f] for r in valid(recs("main_text", k.split("/")[0]), system=k.split("/")[1])
                                       if r.get("theta_hat") is not None}) - 1
                                  for f in ("theta", "scene_seed", "noise_seed"))
                for k, v in dec_pairs().items()),
        "physweep/decomposition.variance_shares; results_v2/main_text_analysis.json", "n > q for every decomposed pair",
        kind="claim")
    a = "the adjusted-$R^2$ correction applied to each factor. A factor's $p$-value comes from 500 permutations of"
    add(D, a, "500", lambda: src_has("experiments/v2_analyze.py", "n_perm=500, n_boot=300") and 500,
        "experiments/v2_analyze.py", "n_perm", kind="int")
    a = "when cells are unbalanced, $p=(1+\\#\\{s_f^{\\text{perm}}\\ge s_f\\})/501$; intervals for the shares come from 300 bootstrap"
    add(D, a, "501", lambda: src_has("physweep/decomposition.py", "(1 + np.sum(null >= obs[f] - 1e-12)) / (1 + n_perm)") and 501,
        "physweep/decomposition.py", "(1 + #) / (1 + n_perm), n_perm = 500", kind="int")
    add(D, a, "300", lambda: src_has("experiments/v2_analyze.py", "n_perm=500, n_boot=300") and 300,
        "experiments/v2_analyze.py", "n_boot", kind="int")
    add(D, "design (seven values, four scene seeds, four noise seeds) with 40\\% of clips removed at random, as invalid",
        "40", lambda: src_has("experiments/v2_design_selftest.py", "drop=0.4") and 40, "experiments/v2_design_selftest.py",
        "synth(drop=0.4)", kind="int")
    add(D, "but a global default with small noise. The criterion is that each corrected share lies within 0.10 of the",
        "0.10", lambda: src_has("experiments/v2_design_selftest.py", "<= 0.10") and 0.10,
        "experiments/v2_design_selftest.py", "pass criterion")
    add(D, "share of variance its component actually generates in the kept clips, and that no factor reaches $p<0.01$ in",
        "0.01", lambda: src_has("experiments/v2_design_selftest.py", ">= 0.01") and 0.01,
        "experiments/v2_design_selftest.py", "pass criterion, no-structure scenarios")
    add(D, "scene and noise is flagged as confounded.", "all pass; confounded",
        lambda: J("v2", "design_selftest.json")["all_ok"] and J("v2", "design_selftest.json")["coupled_v1_design"]["confounded"],
        "results_v2/design_selftest.json", "all_ok, coupled_v1_design.confounded", kind="claim")
    add(D, "\\caption{Decomposition self-test on synthetic data (200 permutations). True share: variance of the",
        "200", lambda: src_has("experiments/v2_design_selftest.py", "n_perm=200") and 200,
        "experiments/v2_design_selftest.py", "n_perm", kind="int")

    # ---- appendix D ------------------------------------------------------------------------------------------
    add(D, "The renderer draws a 256$\\times$256 frame. It is upscaled with nearest-neighbour interpolation to the",
        "256", lambda: Rr.WIDTH if Rr.WIDTH == Rr.HEIGHT else -1, "physweep/render.py", "WIDTH == HEIGHT", kind="int")
    from physweep import photo as PH
    add(D, "are rendered at 1536$\\times$768 and scaled with Lanczos interpolation, then cropped at the sides. For analysis,",
        "1536", lambda: PH.MASTER_W, "physweep/photo.py", "MASTER_W", kind="int")
    add(D, "the center square of every generated frame is resized back to 256$\\times$256, so the physics square is the",
        "256", lambda: __import__("physweep.generators", fromlist=["x"]).ANALYSIS_SIZE, "physweep/generators.py",
        "ANALYSIS_SIZE", kind="int")
    RS = lambda: open(os.path.join(REV, "RESTORE.md")).read()
    add(D, "inference script at code commit 859021927d8e, with the \\texttt{DynamiCrafter\\_512} checkpoint at revision",
        "859021927d8e", lambda: "859021927d8e" in RS(), "RESTORE.md", "DynamiCrafter code commit", kind="claim")
    add(D, "9eb8744 for the text channel and the interpolation checkpoint at revision 5163d01 for pair mode.",
        "9eb8744 / 5163d01", lambda: "DynamiCrafter_512@9eb8744" in RS() and "_Interp@5163d01" in RS(), "RESTORE.md",
        "checkpoint revisions", kind="claim")
    add(D, "prompt, ``blurry, distorted, artifacts, morphing, multiple objects, text, watermark''. The frame interval used",
        "verbatim", lambda: __import__("physweep.prompts", fromlist=["x"]).NEGATIVE_PROMPT ==
        "blurry, distorted, artifacts, morphing, multiple objects, text, watermark", "physweep/prompts.py",
        "NEGATIVE_PROMPT", kind="claim")
    add(D, "except for one qualifier: ``violent rapid acceleration'' became ``very rapid",
        "one qualifier changed", lambda: "very rapid acceleration" in __import__("physweep.prompts", fromlist=["x"]).gravity_prompt(25)
        and src_has("physweep/prompts.py", 'v1 said "violent rapid acceleration downward"'), "physweep/prompts.py",
        "g > 16 qualifier and its comment", kind="claim")
    pl = lambda: man("pipeline")
    add(D, "Shown: the clip of Fig.~\\ref{fig:teaser}a for $g=1.6$ (Wan2.2-I2V-A14B, scene seed 0, noise seed 1000).}",
        "same clip as the teaser, g = 1.6, seeds 0 / 1000", lambda: pl()["clip_id"] == next(
            c["clip_id"] for c in man("teaser")["clips"] if c["theta"] == 1.6) and (pl()["theta"], pl()["scene_seed"],
                                                                                    pl()["noise_seed"]) == (1.6, 0, 1000),
        MAN, "pipeline figure clip vs teaser clip", kind="claim")
    a = "\\caption{The PhysWeep pipeline. A known $\\theta$ (here $g=1.6$, one of seven values from 1.6 to 25) sets the"
    add(D, a, "seven", lambda: len(__import__("physweep.design", fromlist=["x"]).theta_grid("projectile")),
        "physweep/design.theta_grid", "projectile requests", kind="int")
    add(D, "frame, or the first 5 or 9 frames). Each of the nine frozen generators makes a clip; the noise seed sets",
        "nine", lambda: len(run_models("main_text")), "runs/main_text", "models", kind="int")
    a = "tracked ball; the object mask the validity checks of Section~\\ref{sec:validity} read (1,007 of the 2,736"
    add(D, a, "1,007", lambda: nvalid() if man("pipeline")["n_valid_text"] == nvalid() else -1, MTJ,
        "valid clips (= manifest pipeline.n_valid_text)", kind="int")
    add(D, a, "2,736", lambda: nclips() if man("pipeline")["n_clips_text"] == nclips() else -1, MTJ,
        "clips (= manifest pipeline.n_clips_text)", kind="int")
    a = "column shows five of the clip's 24 frames, at equal times from 0 to 0.96\\,s, top to bottom. The bouncing ball"
    add(D, a, "0.96", lambda: (len(render_ground_truth("projectile", 9.8, 0, "structured")) - 1) * _R.DT
        if abs(man("scenes")["times_s"][-1] - (len(render_ground_truth("projectile", 9.8, 0, "structured")) - 1) * _R.DT)
        < 1e-3 else -1, "physweep/conditioning.render_ground_truth + render.DT; = manifest scenes.times_s[-1]",
        "time of the last simulator frame (s)")
    add(D, a, "five", lambda: len(set(man("scenes")["frames_shown"])), MAN, "distinct frames shown per column",
        kind="int")
    add(D, a, "24", lambda: {len(render_ground_truth(s_, t_, 0, "structured")) for s_, t_ in
                             (("projectile", 9.8), ("bouncing_ball", 0.6), ("inclined_slide", 0.4))} == {24} and 24,
        "physweep/conditioning.render_ground_truth", "frames per simulator clip, three systems", kind="int")
    add(D, "drops only 15\\,px, so its frames are cropped near the floor and enlarged 4$\\times$.}",
        "15", lambda: __import__("inspect").signature(_R.simulate_bouncing_ball).parameters["drop_height_px"].default
        if not src_has("physweep/conditioning.py", "drop_height_px") else -1, "physweep/render.py",
        "simulate_bouncing_ball drop_height_px default (render_ground_truth does not override it)", kind="int")
    # ---- remaining lines (captions, design rationale) ---------------------------------------------------------
    dur = lambda: {m: specs()[m]["num_frames"] / specs()[m]["fps"] for m in run_models("main_text")}
    add(D, "The sweeps use three deterministic 2D systems that a 1--2\\,s clip can identify (Table~\\ref{tab:systems}).",
        "longer than most clips", lambda: "; ".join(f"{m} {v:.1f} s" for m, v in sorted(dur().items()))
        + f" | two periods at the lowest pendulum omega: {2 * 2 * math.pi / min(cf()['damped_pendulum_omega']['in_range']):.1f} s",
        "physweep/generators.py MODEL_SPECS (num_frames / fps)", "generated clip durations", kind="qual")
    add(D, "Generated frames are center-cropped, converted to gray and resized bilinearly to the 256\\,px analysis frame of the renderer, so tracks and",
        "256", lambda: __import__("physweep.generators", fromlist=["x"]).ANALYSIS_SIZE, "physweep/generators.py",
        "ANALYSIS_SIZE", kind="int")
    add(D, "\\caption{All five valid clips (of 1,007) on which the blob tracker and CoTracker3 disagree. (a) Both tracks",
        "1,007", nvalid, MTJ, "valid clips", kind="int")
    add(D, "25\\,m\\,s$^{-2}$. The ball falls, or drifts, at a rate unrelated to the request.", "25",
        lambda: max(t for t, _ in __import__("physweep.design", fromlist=["x"]).theta_grid("projectile")),
        "physweep/design.theta_grid", "largest projectile request", kind="int")
    add(D, "\\caption{Text channel: valid clips and in-range faithfulness slope $\\beta$ with 95\\% bootstrap interval, per",
        "95", lambda: src_has("experiments/v2_analyze.py", "np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))")
        and 95, "experiments/v2_analyze.py boot", "2.5 / 97.5 percentiles", kind="int")
    add(D, "and pooled), with 95\\% bootstrap intervals.}", "95",
        lambda: src_has("experiments/v2_plausibility_analysis.py", "np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))")
        and 95, "experiments/v2_plausibility_analysis.py", "2.5 / 97.5 percentiles", kind="int")
    add(D, "clips. Bold: $p<0.01$ (label permutation within cells). ``--'': too few valid clips.}", "0.01",
        lambda: src_has("experiments/v2_paper_tables.py", "if p < 0.01 else s") and 0.01, "experiments/v2_paper_tables.py",
        "share(): bold threshold")
    PCK = lambda: open(os.path.join(REV, "results_v2", "PHOTO_CHECK.md")).read()
    add(D, "among them that a slope is not interpreted when fewer than 25\\% of the clips are valid. The prompt changes",
        "25", lambda: "valid rate falls below 25 % on photo scenes" in PCK() and 25, "results_v2/PHOTO_CHECK.md",
        "reading rule 3, fixed before data", kind="int")
    add(D, "interval. \\dag: fewer than 25\\% of clips valid, the floor set before the run; the slope is not interpreted.}",
        "25", lambda: src_has("experiments/v2_paper_tables.py", 'e["n_valid"] < 0.25 * e["n_clips"]') and 25,
        "experiments/v2_paper_tables.py tab_photo", "dagger rule", kind="int")
    add(D, "channel unless marked; dashed: $\\hat g = g$. *Fewer than 25\\% of clips valid.}",
        "25 (Cosmos only)", lambda: [m for m in PHOTO_MODELS.values() if
                                     J("v2", "photo_text_analysis.json")["results"][f"{m}/projectile"]["valid_rate"] < 0.25]
        == ["cosmos2_2b"], "results_v2/photo_text_analysis.json", "the starred model is the only one below 25 %",
        kind="claim")
    add(D, "\\caption{Photographed rooms against the structured twins: projectile, 112 pairs per row with the same request,",
        "112", lambda: {J("v2", "photo_text_vs_main_text.json")[f"{m}/projectile"]["n_pairs"] for m in PHOTO_MODELS.values()}
        | {J("v2", "photo_frame_vs_main_frame.json")["ltx2/projectile"]["n_pairs"]} == {112} and 112,
        "results_v2/photo_*_vs_main_*.json", "n_pairs", kind="int")
    add(D, "generator in the text channel (dotted, open markers); dashed: $\\hat g = g$. (c, d) Pair mode, $g=15$: tracked",
        "15", lambda: {byid("main_frame", m, c["clip_id"])["theta"] for m, cs in man("frame")["pair"].items() for c in cs}
        == {15} and 15, MAN, "theta of the pair-mode clips the figure shows", kind="int")
    add(D, "60\\textdegree{} slope is fitted with a quadratic for the acceleration $a$, and", "60",
        lambda: cf()["inclined_slide"]["incline_deg"], "physweep/configs/systems.yaml", "incline_deg", kind="int")
    add(D, "one neutral prompt per system that states no value, for example ``a dark ball moving under gravity on a",
        "verbatim", lambda: __import__("physweep.conditioning", fromlist=["x"]).NEUTRAL_PROMPTS["projectile"] ==
        "a dark ball moving under gravity on a plain background, simple physics simulation", "physweep/conditioning.py",
        "NEUTRAL_PROMPTS['projectile']", kind="claim")

    # ---- figure captions, redrawn figures (2026-12-03); appended here so that earlier entry ids stay the same ------
    a = "projectile clips, all nine generators; dashed: $\\hat g = g$; shaded: in-range grid. The medians of the other"
    add(D, a, "nine", lambda: len(man("teaser")["medians"]) if set(man("teaser")["medians"]) == set(run_models("main_text"))
        else -1, MAN, "models plotted in the teaser = runs/main_text models", kind="int")
    a = "eight generators (all but HunyuanVideo-1.5) stay between $-1.1$ and 0.9.}"
    add(D, a, "eight", lambda: man("teaser")["others_n"], MAN, "models in the call-out range", kind="int")
    add(D, a, "all but HunyuanVideo-1.5", lambda: man("teaser")["others_excluded"] == "hunyuan15_i2v", MAN,
        "model left out of the call-out: largest spread (max - min) of its medians", kind="claim")
    add(D, a, "-1.1", lambda: min(meds8()) if abs(min(meds8()) - man("teaser")["others_range"][0]) < 1e-9 else 99,
        "runs/main_text rescored; = manifest teaser.others_range", "min median valid g_hat, eight generators, all g")
    add(D, a, "0.9", lambda: max(meds8()) if abs(max(meds8()) - man("teaser")["others_range"][1]) < 1e-9 else 99,
        "runs/main_text rescored; = manifest teaser.others_range", "max of the same")
    a = "\\caption{The PhysWeep pipeline. A known $\\theta$ (here $g=1.6$, one of seven values from 1.6 to 25) sets the"
    add(D, a, "1.6 to 25", lambda: (lambda v: (min(v), max(v)))(
        [t for t, _ in __import__("physweep.design", fromlist=["x"]).theta_grid("projectile")]) == (1.6, 25),
        "physweep/design.theta_grid", "smallest and largest projectile request", kind="claim")
    a = "frame, or the first 5 or 9 frames). Each of the nine frozen generators makes a clip; the noise seed sets"
    add(D, a, "5 or 9", lambda: sorted({x["n_given"] for m in run_models("main_frame") for x in recs("main_frame", m)
                                        if x.get("n_given")}) == [5, 9], "runs/main_frame records",
        "n_given of the prefix-mode clips", kind="claim")
    a = "its sampling noise. The filmstrips show the simulator's own clip (top) and the generated clip (bottom) at four"
    add(D, a, "four", lambda: len(man("pipeline")["times_s"]), MAN, "filmstrip times", kind="int")
    a = "equal times from 0 to 0.96\\,s. Measurements, for the simulator (above) and the generated clip (below): the"
    add(D, a, "0.96", lambda: man("pipeline")["sim_end_s"] if abs(man("pipeline")["sim_end_s"] - (len(
        render_ground_truth("projectile", 1.6, 0, "structured")) - 1) * _R.DT) < 1e-3 else -1,
        "manifest pipeline.sim_end_s = (simulator frames - 1) x render.DT", "last filmstrip time (s)")
    a = "text-channel clips are valid); the closed-form fit of the height over time, here $\\hat g=-0.05$; and the"
    add(D, a, "-0.05", lambda: byid("main_text", man("pipeline")["model"], man("pipeline")["clip_id"])["theta_hat"],
        MAN, "theta_hat of the pipeline clip (rescored record)")
    a = "\\caption{The three systems as the simulator renders them (scene seed 0): for each, three parameter values in"
    add(D, a, "three", lambda: {len(v) for v in man("scenes")["thetas"].values()} == {3} and 3, MAN,
        "values per system", kind="int")
    add(D, a, "scene seed 0", lambda: man("scenes")["scene_seed"] == 0, MAN, "scene seed of the scenes figure", kind="claim")
    add(D, "drops only 15\\,px, so its frames are cropped near the floor and enlarged 4$\\times$.}",
        "4", lambda: man("scenes")["crop_zoom"]["bouncing_ball"], MAN, "256 px / crop width", kind="int")
    add(D, "frame's ball dropped from rest) and the generated clip, at six equal times over $T$; red boxes mark each object",
        "six", lambda: {len(v["times_s"]) for k, v in man("failures").items()} == {6} and 6, MAN,
        "times shown per failure", kind="int")
    add(D, "length $T$. Middle: the simulator for the same request and scene seed (reference; for the projectile, the first",
        "reference = simulator, projectile = drop from rest", lambda: all(
            v["reference"]["source"] == ("free_fall" if v["system"] == "projectile" else "render_ground_truth")
            for v in man("failures").values()), MAN, "failures[*].reference.source", kind="claim")
    a = "Wan2.2-I2V-A14B, text channel, room 0, noise seed 1000, requested $g$ = 1.6, 9.8 and 25: eight frames of the"
    add(D, a, "1.6, 9.8 and 25", lambda: [c["theta"] for c in man("photo")["clips"]] == [1.6, 9.8, 25], MAN,
        "photo clips' theta", kind="claim")
    add(D, a, "eight", lambda: {len(c["frames_shown"]) for c in man("photo")["clips"]} == {8} and 8, MAN,
        "frames per photo strobe", kind="int")
    add(D, "\\caption{Photographed rooms. (a) The first frame of each of the four rooms as the analysis sees it, with the",
        "four", lambda: len(man("photo")["rooms"]), MAN, "rooms", kind="int")
    add(D, "$\\hat g$. (c) Median recovered $\\hat g$ against requested $g$ on valid clips, where at least two are valid; text",
        "two", lambda: src_has("experiments/v2_figures.py", "float(np.median(v)) if len(v) >= 2 else np.nan") and 2,
        "experiments/v2_figures.py medians", "minimum valid clips per plotted median", kind="int")
    a = "\\caption{Frame channel. (a) LTX-2 clips with nine given frames, at $g$ = 1.6, 9.8 and 25: the simulator's own"
    add(D, a, "1.6, 9.8 and 25", lambda: [c["theta"] for c in man("frame")["clips"]] == [1.6, 9.8, 25], MAN,
        "frame clips' theta", kind="claim")
    a = "1\\,s clip for the same request (top) and the generated clip (bottom), at five equal times from 0 to 0.96\\,s;"
    add(D, a, "five", lambda: {len(c["times_s"]) for c in man("frame")["clips"]} == {5} and 5, MAN, "times shown",
        kind="int")
    add(D, a, "0.96", lambda: max(c["times_s"][-1] for c in man("frame")["clips"]), MAN, "last time shown (s)")
    add(D, "(exploratory). Shaded in (b) and (e): in-range grid; the call-out in (b) gives LTX-2's in-range slope, 0.92.}",
        "0.92", lambda: fan()["ltx2/projectile"]["beta_in"] if abs(fan()["ltx2/projectile"]["beta_in"]
                                                                   - man("frame")["beta_in"]) < 1e-6 else -1,
        "results_v2/main_frame_analysis.json; = manifest frame.beta_in", "beta_in, LTX-2 projectile")
    # ---- HunyuanVideo-1.5 license (2026-12-04): none of its generated frames in a figure, videos held back -----
    HY, HIDE = "hunyuan15_i2v", {"hunyuan15_i2v", "ltx2"}
    add(D, "of each tracker. For HunyuanVideo-1.5 and LTX-2 the tracks are drawn on the input frame instead, because",
        "drawn on the input frame", lambda: all((c["background"] == "input_frame") == (c["model"] in HIDE)
                                                for c in man("trackers")["shown"]), MAN,
        "trackers.shown[*].background", kind="claim")
    add(D, "No HunyuanVideo-1.5 or LTX-2 clip is shown (Section~\\ref{sec:discussion}).}", "no HunyuanVideo-1.5 or LTX-2 clip",
        lambda: all(v["model"] not in HIDE for v in man("failures").values()), MAN, "failures[*].model", kind="claim")
    a = "figure shows its generated frames and its videos are left out of the data release. As a precaution, LTX-2 is"
    add(D, a, "no figure shows its generated frames",
        lambda: all(man(k)["model"] != HY for k in ("teaser", "pipeline", "photo", "frame"))
        and all(v["model"] != HY for v in man("failures").values())
        and all(c["background"] == "input_frame" for c in man("trackers")["shown"] if c["model"] in HIDE),
        MAN, "model of every figure that shows generated frames", kind="claim")
    add(D, a, "videos left out of the data release",
        lambda: 'HOLD_DEFAULT = ["hunyuan15_i2v"' in open(F("rev", "archive/release_to_hf.py")).read(),
        "archive/release_to_hf.py HOLD_DEFAULT", "default hold list", kind="claim")
    # LTX-2 too (2026-12-05, authors' decision); appended so no earlier id moves
    a = "treated the same way. The numbers of both are reported like those of every other generator."
    add(D, a, "treated the same way",
        lambda: all(man(k)["model"] not in HIDE for k in ("teaser", "pipeline", "photo"))
        and all(c["generated_row"] == "redrawn_from_track" for c in man("frame")["clips"])
        and all(v["model"] not in HIDE for v in man("failures").values())
        and all(c["background"] == "input_frame" for c in man("trackers")["shown"] if c["model"] in HIDE)
        and 'HOLD_DEFAULT = ["hunyuan15_i2v", "ltx2"]' in open(F("rev", "archive/release_to_hf.py")).read(),
        MAN, "no LTX-2 generated frame in any figure; videos in the builder's default hold list", kind="claim")
    add(D, "the bottom row is redrawn by our renderer at the ball positions tracked in the clip (Section~\\ref{sec:discussion});",
        "redrawn at the tracked positions", lambda: man("frame")["model"] in HIDE and
        all(c["generated_row"] == "redrawn_from_track" for c in man("frame")["clips"]), MAN,
        "frame.clips[*].generated_row", kind="claim")
    # Data availability (2026-12-05, after the upload): the uploaded manifest, which --check matched against HF
    staged = os.path.normpath(os.path.join(F("runs", "."), "..", "hf_release_staging", "MANIFEST.sha256"))

    def _release_split():
        paths = [ln.rstrip("\n").split("  ", 1)[1] for ln in open(staged)]
        vids = [p for p in paths if p.endswith(".mp4")]
        recs = [p for p in paths if p.endswith("/clips.jsonl")]
        return (vids and not any(f"/{m}/" in p for p in vids for m in HIDE)
                and all(any(f"/{m}/" in p for p in recs) for m in HIDE))
    add(D, "videos generated by HunyuanVideo-1.5 and LTX-2 are not included (Section~\\ref{sec:discussion}); their per-clip",
        "are not included", _release_split, "hf_release_staging/MANIFEST.sha256 (the uploaded release; --check OK)",
        "no .mp4 of either model in the uploaded manifest; clips.jsonl of both present", kind="claim")

    # Group A (2026-12-05): the slope intervals that also exclude one and the five that exclude neither, the
    # scale sentence, and the selection check (valid fraction vs request). Appended so no earlier id moves.
    cis = lambda: {k: v["beta_in_ci"] for k, v in est_pairs().items()}
    ex1 = lambda: sum(not (lo <= 1 <= hi) for lo, hi in cis().values())
    wide = lambda: [k for k, (lo, hi) in cis().items() if lo <= 0 and hi >= 1]
    add(D, "all 24 model and system pairs with enough valid clips and excludes a faithful slope of one for 19, also in",
        "19", ex1, MTJ, "slope CIs that exclude 1", kind="int")
    add(D, "enough valid clips the 95\\% interval of the in-range slope contains zero, and for 19 it excludes the faithful",
        "19", ex1, MTJ, "slope CIs that exclude 1", kind="int")
    add(D, "95\\% interval contains zero, and for 19 of them it also excludes one; the other five, four of them on the",
        "five", lambda: len(wide()) if len(wide()) + ex1() == len(cis()) else -1, MTJ,
        "slope CIs that contain both 0 and 1 (and together with the 19 make all 24)", kind="int")
    a = "95\\% interval contains zero, and for 19 of them it also excludes one; the other five, four of them on the"
    add(D, a, "five", lambda: len(wide()), MTJ, "slope CIs that contain both 0 and 1", kind="int")
    add(D, a, "four", lambda: sum(k.endswith("/bouncing_ball") for k in wide()), MTJ,
        "of those five, the bouncing-ball pairs", kind="int")
    a = "makes the pattern plain (Fig.~\\ref{fig:teaser}): for eight of the nine generators the"
    in_band = lambda m: all(-1.1 <= round(v, 1) <= 0.9 for v in median_by_theta("main_text", m, "projectile").values())
    add(D, a, "eight", lambda: sum(in_band(m) for m in run_models("main_text")), "runs/main_text rescored",
        "generators whose median valid g_hat rounds into [-1.1, 0.9] at every requested g", kind="int")
    add(D, a, "nine", lambda: len(run_models("main_text")), "runs/main_text", "models", kind="int")
    from physweep.prompts import build_prompt
    from physweep.design import theta_grid

    def wording(s):      # the in-range prompts with the stated number removed (as tab_prompts groups them)
        out = set()
        for th, sp in theta_grid(s):
            if sp == "in":
                pr = build_prompt(s, th)
                out.add(pr.replace(next(f for f in (f"{th:.2f}", f"{th:.1f}") if f in pr), "#", 1))
        return out
    add(D, "number and describe its regime in words, such as ``like the Moon'' (Table~\\ref{tab:prompts}); within the",
        "like the Moon", lambda: "like the Moon" in build_prompt("projectile", 1.6), "physweep/prompts.py build_prompt",
        "the g = 1.6 prompt", kind="claim")
    add(D, "in-range grids of the bouncing ball and the slide only the number changes. For the projectile the words",
        "only the number changes", lambda: len(wording("bouncing_ball")) == len(wording("inclined_slide")) == 1
        < len(wording("projectile")), "physweep/prompts.py build_prompt + design.theta_grid",
        "in-range prompts without the number: one wording each for ball and slide, several for the projectile",
        kind="claim")
    SC = "results_v2/selection_check.json (v2_selection_check.py)"
    scs = lambda: J("v2", "selection_check.json")["summary"]
    a = "analysis). In every pair with both valid and invalid clips (24 of 27), a permutation test of the valid"
    add(D, a, "24", lambda: scs()["n_tested"], SC, "pairs with a test (some but not all clips valid)", kind="int")
    add(D, a, "27", lambda: scs()["n_pairs"] if scs()["n_pairs"] == len(analysis()["results"]) else -1, SC,
        "model x system pairs of the main sweep", kind="int")
    add(D, "fraction across requested values gives no $p$ below 0.01, the threshold used for the variance shares; the",
        "no p below 0.01", lambda: scs()["n_p_below_0_01"] == 0 and src_has("experiments/v2_paper_tables.py",
                                                                             "if p < 0.01 else s"),
        SC + "; experiments/v2_paper_tables.py share()", "no tested pair below 0.01; the shares' bold threshold",
        kind="claim")
    a = "smallest, 0.04, is HunyuanVideo-1.5 on the projectile. The same pipeline also recovers fast falls when a"
    add(D, a, "0.04", lambda: scs()["min_p"] if scs()["min_p_pair"] == "hunyuan15_i2v/projectile" else -1, SC,
        "smallest permutation p (chi-square statistic, 10,000 permutations, seed 0)")
    add(D, "generator produces them: medians of 14.78 and 20.29\\,m\\,s$^{-2}$ from LTX-2's frame-channel clips at",
        "14.78, 20.29", lambda: lst([median_by_theta("main_frame", "ltx2", "projectile")[g] for g in (15, 25)], 2), MR,
        "median valid g_hat at g = 15 and 25", kind="str")

    # Group D (2026-12-05): contribution 3 rewritten around the findings. Appended so no earlier id moves.
    add(D, "\\item Evidence from nine generators and two conditioning channels. For all 24 model and system pairs with",
        "nine", lambda: len(run_models("main_text")), "runs/main_text", "models", kind="int")
    add(D, "frames (slope 0.92, 95\\% interval 0.29 to 1.46) but not when the value is stated in text ($-0.05$). Two VLM",
        "two", lambda: len(PL_RATERS) if all(sum(d["n"] for d in pr(r).values()) == nclips() for r in PL_RATERS)
        else -1, "runs/main_text plausibility files", "raters that scored every clip", kind="int")

    # Group B (2026-12-06): three systems first; pendulum and spring named as the rest of the suite.
    sweep_sys = lambda: {x["system"] for m in run_models("main_text") for x in recs("main_text", m)}
    add(D, "The sweeps use three deterministic 2D systems that a 1--2\\,s clip can identify (Table~\\ref{tab:systems}).",
        "three", lambda: len(sweep_sys()), "runs/main_text records", "systems swept", kind="int")
    add(D, "(stiffness). These need two or more oscillation periods to be identified, longer than most generators' clips,",
        "two or more periods, longer than most clips",
        lambda: f"two periods at the lowest pendulum omega: {2 * 2 * math.pi / min(cf()['damped_pendulum_omega']['in_range']):.1f} s"
        + " | clips: " + "; ".join(f"{m} {v:.1f} s" for m, v in sorted(dur().items())),
        "physweep/configs/systems.yaml; physweep/generators.py MODEL_SPECS", "two periods vs clip durations", kind="qual")
    pcs = lambda: {x["system"] for x in J("v2", "positive_control.json")["rows"]}
    add(D, "and appear only in the positive control (Section~\\ref{sec:validation}).", "only in the positive control",
        lambda: {"pendulum_omega", "pendulum_zeta", "spring_mass"} <= pcs() and not sweep_sys() & {
            "pendulum_omega", "pendulum_zeta", "spring_mass"}, "results_v2/positive_control.json rows; runs/main_text",
        "in the positive control, in no sweep", kind="claim")

    # Preprint citation and Group F (2026-12-07).
    add(D, "An earlier version of this study, with three generators and a fit-quality gate in place of the validity",
        "three", lambda: sum(1 for m in MODELS_V1 if J("v1", PF[m])["rows"]), "results/e0_pilot*.json (v1)",
        "generators of the earlier version (v1 pilot files with rows)", kind="int")
    add(D, "layer, is available as a preprint \\citep{khanbayov2026physweeppreprint}.", "fit-quality gate only",
        lambda: "is the only point where a generation" in open(os.path.join(REV, "paper", "main.tex")).read(),
        "paper/main.tex (the earlier text)", "the earlier text names the R2 gate as the only rejection", kind="claim")

    def nonzero_with_one():
        """Places in results_v2/*.json where a slope is nonzero (clip and sweep interval both exclude 0; an
        interval with no partner counts alone) and its intervals contain 1. fitgate_only.json's "new" branch is
        skipped: it ignores the validity layer on purpose (Sec. 5 reports it)."""
        hits = set()
        CLIP, SWEEP = ("beta_in_ci", "ci_clip"), ("beta_in_ci_sweep", "sweep_ci", "ci_sweep")

        def ok(v):
            return isinstance(v, list) and len(v) == 2 and None not in v and v[0] > 0 and v[0] <= 1 <= v[1]

        def ivs(o, keys):
            return [o[k] for k in keys if isinstance(o.get(k), list) and len(o[k]) == 2 and None not in o[k]]

        def walk(o, path):
            if isinstance(o, dict):
                if "fitgate_only.json" in path and path.endswith("/new"):
                    return
                ci = ivs(o, CLIP) + ivs(o, SWEEP)
                if ci and all(ok(v) for v in ci):
                    hits.add(path)
                for k, v in o.items():
                    walk(v, path + "/" + k)
            elif isinstance(o, list):
                for v in o:
                    walk(v, path)
        for f in sorted(glob.glob(os.path.join(DATA["v2"], "*.json"))):
            walk(J("v2", os.path.basename(f)), os.path.basename(f))
        return hits
    add(D, "slope whose intervals contain one. LTX-2's valid rate falls with gravity (16 of 16 clips at 1.6, 3 to 6",
        "no other generator and system", lambda: bool(nonzero_with_one()) and all(
            "ltx2" in h and ("projectile" in h or h.startswith("photo")) for h in nonzero_with_one()),
        "results_v2/*.json slope intervals", "every nonzero slope (both intervals exclude 0) whose intervals contain 1 "
        "is LTX-2 projectile; fitgate_only.json's validity-off branch skipped", kind="claim")
    fr = lambda k: fj()[k]["frame"]
    add(D, "One other frame-channel slope excludes zero over both clips and sweeps, and it is small: Wan2.2-I2V-A14B on the",
        "one other (Wan2.2 slide)", lambda: [k for k in fj() if k != "ltx2/projectile" and fr(k).get("beta_in_ci")
            and fr(k).get("beta_in_ci_sweep") and fr(k)["beta_in_ci"][0] > 0 and fr(k)["beta_in_ci_sweep"][0] > 0]
        == ["wan22_i2v_a14b/inclined_slide"], FJ, "frame pairs other than LTX-2 projectile with both lower bounds > 0",
        kind="claim")
    add(D, "zero over clips but not over sweeps (Table~\\ref{tab:frame}).", "LTX-2 ball: clips only",
        lambda: fr("ltx2/bouncing_ball")["beta_in_ci"][0] > 0 >= fr("ltx2/bouncing_ball")["beta_in_ci_sweep"][0], FJ,
        "LTX-2 bouncing ball, frame channel", kind="claim")
    add(D, "frames (slope 0.92, 95\\% interval 0.29 to 1.46) but not when the value is stated in text ($-0.05$). Two VLM",
        "ignores the same value in text", lambda: lp()["text"]["beta_in_ci"][0] < 0 < lp()["text"]["beta_in_ci"][1], FJ,
        "LTX-2 projectile, text channel: slope CI contains 0", kind="claim")
    add(D, "The same model ignores the value when it is stated in text, so for LTX-2 the failure is not that it cannot",
        "ignores the value in text", lambda: lp()["text"]["beta_in_ci"][0] < 0 < lp()["text"]["beta_in_ci"][1], FJ,
        "LTX-2 projectile, text channel: slope CI contains 0", kind="claim")
    # Group H (2026-12-07): the in-range set, why the slope uses it, and the projectile's in-range wording.
    add(D, "(Earth's gravity, a normal bouncy ball, a surface with moderate friction) and an out-of-range set",
        "everyday value per system", lambda: "normal Earth-like gravity" in build_prompt("projectile", 9.8)
        and (9.8, "in") in [(round(t, 2), sp) for t, sp in theta_grid("projectile")]
        and all("a normal bouncy ball" in build_prompt("bouncing_ball", t) for t, sp in theta_grid("bouncing_ball") if sp == "in")
        and all("a normal surface with moderate friction" in build_prompt("inclined_slide", t)
                for t, sp in theta_grid("inclined_slide") if sp == "in"),
        "physweep/prompts.py build_prompt; physweep/design.py theta_grid",
        "the in-range prompts name Earth-like gravity (9.8 is in range), a normal bouncy ball, a normal surface with "
        "moderate friction", kind="claim")
    add(D, "$S_\\text{out}$ of extreme values (Table~\\ref{tab:systems}). All metrics are computed on valid clips only",
        "out-of-range values are extreme", lambda: all(
            (t < min(u for u, q in theta_grid(s) if q == "in") or t > max(u for u, q in theta_grid(s) if q == "in"))
            and any(w in build_prompt(s, t) for w in ("extremely", "almost frictionless", "barely bounces"))
            for s in ("projectile", "bouncing_ball", "inclined_slide") for t, sp in theta_grid(s) if sp == "out"),
        "physweep/prompts.py build_prompt; physweep/design.py theta_grid",
        "every out-of-range value lies outside the in-range interval, and its prompt names an extreme regime "
        "('extremely', 'almost frictionless' or 'barely bounces')", kind="claim")
    add(D, "values; $S_\\text{out}$ enters through Spearman's $\\rho$ and the recovery error.",
        "S_out in rho and PRE_out", lambda: "PRE$_\\mathrm{out}$" in open(os.path.join(REV, "paper_ivc", "tables",
            "text_full.tex")).read() and "$\\rho$" in open(os.path.join(REV, "paper_ivc", "tables", "text_full.tex")).read(),
        "paper_ivc/tables/text_full.tex", "the full table reports rho and the out-of-range recovery error", kind="claim")
    pin = sorted(t for t, sp in theta_grid("projectile") if sp == "in")
    add(D, "change as well, from ``weak gravity, slow floaty fall'' at the lowest in-range value to ``strong gravity,",
        "weak at the lowest", lambda: "weak gravity, slow floaty fall" in build_prompt("projectile", pin[0])
        and all("weak gravity" not in build_prompt("projectile", t) for t in pin[1:]),
        "physweep/prompts.py build_prompt", "projectile prompt at the lowest in-range g", kind="claim")
    add(D, "fast falling speed'' at the two highest, so a generator that followed only the words, on any scale, would",
        "two", lambda: sum("strong gravity, fast falling speed" in build_prompt("projectile", t) for t in pin),
        "physweep/prompts.py build_prompt", "in-range projectile prompts that say strong gravity, fast falling speed",
        kind="int")
    add(D, "fast falling speed'' at the two highest, so a generator that followed only the words, on any scale, would",
        "the two highest", lambda: all("strong gravity, fast falling speed" in build_prompt("projectile", t)
                                       for t in pin[-2:]), "physweep/prompts.py build_prompt",
        "the two highest in-range g carry the strong-gravity words", kind="claim")

    def word_slope():   # least-squares slope of the word level (weak 0, normal 1, strong 2) on the in-range g
        lev = [0 if "weak gravity" in build_prompt("projectile", t) else 2 if "strong gravity" in
               build_prompt("projectile", t) else 1 for t in pin]
        mt, ml = sum(pin) / len(pin), sum(lev) / len(lev)
        return sum((t - mt) * (l - ml) for t, l in zip(pin, lev)) / sum((t - mt) ** 2 for t in pin)
    add(D, "also give a positive slope. Spearman's $\\rho$ over the full grid measures whether the order of requests",
        "words alone give a positive slope", lambda: word_slope() > 0, "physweep/prompts.py build_prompt",
        "slope of the word level on the in-range g", kind="claim")
    # Literature audit, Group I (2026-12-07): numbers quoted from cited papers (read in their PDFs that day).
    add(D, "prompt that states 9.8\\,m\\,s$^{-2}$ does not significantly change it \\citep{thozhiyoor2026gravity}. Prompt", "9.8", None,
        "Thozhiyoor et al. 2026 (CVPR Findings), Table 2 and appendix 'Expanded Prompt': the prompt states the fall "
        "'at 9.8 meters per second square'; 'no significant improvement'", "quoted", kind="external")
    add(D, "Models trained from scratch on synthetic 2D physics and conditioned on the first three frames mimic the",
        "three", None, "Kang et al. 2025 (ICML), Sec. 3 Models: 'The first three frames are provided as conditioning'",
        "quoted", kind="external")
    # Literature audit, Group J (2026-12-07): a number quoted from PhysEval (camera-ready PDF, read that day).
    add(D, "vision-language model and human checks and uses a single sampling seed. PhysEval pairs 500 text-to-video",
        "500", None, "Zeng et al. 2026 (NeurIPS Evaluations and Datasets Track), abstract: 'PhysEval pairs 500 prompts "
        "with auditable metadata specifying ... target physical values'", "quoted", kind="external")
    # Literature audit, Group K (2026-12-07): the injection result restated where the validity claim was narrowed.
    fit_passes = lambda: all(inj_sum(k, "fit_gate_pass") > 0.5 * inj_sum(k, "n") for k in ("drip", "duplicate", "balloon"))
    for a in ("with rule-based checks and shows by artifact injection that a law fit alone accepts broken objects, and it adds",
              "make this decision itself, because clips with broken objects fit the law almost perfectly",
              "evidence that fit quality cannot decide it: in an artifact-injection test, clips with fragmented, duplicated or"):
        add(D, a, "pass the fit gate in most clips", fit_passes, "results_v2/validity_injection.json",
            "fit_gate_pass > half of n, three artifacts", kind="claim")
    # Story audit, Groups R and S (2026-12-07): numbers of the rewritten abstract and contributions not covered above.
    add(D, "538 percent. On nine open generators and 2,736 text-conditioned clips, 37 percent are valid measurements, and",
        "nine", lambda: len(run_models("main_text")), "runs/main_text", "models", kind="int")
    a = "growing objects fit the law almost perfectly while their estimates are off by 50 to 538 percent. Only 37"
    add(D, a, "50", lambda: min(inj_meds()), INJ, "min over artifact x system", kind="approx", tol=0.5)
    add(D, a, "538", lambda: max(inj_meds()), INJ, "max over artifact x system", kind="approx", tol=0.5)
    add(D, "percent of the 2,736 text-channel clips pass it. A simulator positive control and a second tracker validate",
        "2,736", nclips, MTJ, "n_clips, all pairs", kind="int")
    add(D, "\\item Evidence from nine generators and two conditioning channels. For all 24 model and system pairs with",
        "two", lambda: len({r.split("_")[1] for r in ("main_text", "main_frame") if run_models(r)}), "runs/main_text, "
        "runs/main_frame", "conditioning channels with clips", kind="int")
    add(D, "20 pairs, the request share in 2. LTX-2 continues a fall with the acceleration shown in nine conditioning",
        "nine", lambda: specs()["ltx2"]["frame_k"], "MODEL_SPECS['ltx2']['frame_k']", "spec", kind="int")
    a = "frames (slope 0.92, 95\\% interval 0.29 to 1.46) but not when the value is stated in text ($-0.05$). Two VLM"
    add(D, a, "0.29", lambda: lp()["frame"]["beta_in_ci"][0], FJ, "clip CI low")
    add(D, a, "1.46", lambda: lp()["frame"]["beta_in_ci"][1], FJ, "clip CI high")
    add(D, a, "-0.05", lambda: lp()["text"]["beta_in"], FJ, "text channel beta_in")
    add(D, "plausibility raters, a 7B and a 30B model, track neither parameter error nor validity consistently",
        "a 7B and a 30B model", lambda: set(PL_RATERS) == {"qwen3vl_30b_a3b", "qwen25vl_7b"}, "PL_RATERS",
        "Qwen3-VL-30B-A3B and Qwen2.5-VL-7B", kind="claim")
    # Method audit, Groups V-Y (2026-12-08): disclosed rules and settings, text-channel sweep-level intervals,
    # threshold sensitivity. TS and TH are written by v2_text_sweep_ci.py and v2_threshold_sensitivity.py.
    TS = lambda: J("v2", "text_sweep_ci.json")["summary"]
    TSJ = "results_v2/text_sweep_ci.json (v2_text_sweep_ci.py)"
    TH = lambda name: J("v2", "threshold_sensitivity.json")["settings"][name]
    THJ = "results_v2/threshold_sensitivity.json (v2_threshold_sensitivity.py)"
    add(D, "for every $\\theta\\in S$, the expectation taken over valid clips (Section~\\ref{sec:validity}).",
        "over valid clips", lambda: src_has("experiments/v2_analyze.py", 'r["label"] == "valid" and r["theta_hat"] is not None'),
        "experiments/v2_analyze.py analyze_run", "metrics use valid clips only", kind="claim")
    a = "so that a flat slope cannot be put down to extrapolation, and needs at least three valid clips at two or more"
    rule = 'if len(inn) >= 3 and len({r["theta"] for r in inn}) >= 2:'
    add(D, a, "three", lambda: src_has("experiments/v2_analyze.py", rule) and 3, "experiments/v2_analyze.py seed_free",
        "len(inn) >= 3", kind="int")
    add(D, a, "two", lambda: src_has("experiments/v2_analyze.py", rule) and 2, "experiments/v2_analyze.py seed_free",
        ">= 2 distinct theta", kind="int")
    a = "\\PRE(S)=\\frac{1}{|V_S|}\\sum_{v\\in V_S}\\frac{|\\thetah_v-\\theta_v|}{|\\theta_v|+1},"
    add(D, a, "1", lambda: (src_has("physweep_metrics.py", "delta: float = 1.0")
                            and src_has("physweep_metrics.py", "np.mean(np.abs(theta_hat - theta) / (np.abs(theta) + delta))")
                            and src_has("experiments/v2_analyze.py", 'out["pre_in"] = float(pre(x, y))')) and 1,
        "physweep_metrics.pre (mean over clips, delta = 1.0); v2_analyze calls it with the default", "delta", kind="int")
    add(D, "single requested value are skipped. Clips that share a", "skipped",
        lambda: src_has("experiments/v2_analyze.py", "if len(np.unique(x[i])) < 2:"), "experiments/v2_analyze.py boot",
        "resamples with < 2 distinct theta skipped", kind="claim")
    a = "intervals exclude zero. Under this rule no text-channel slope is nonzero either, and the 17 slopes with both"
    add(D, a, "no ... nonzero", lambda: TS()["nonzero_both"] == 0 and TS()["n_pairs"] == len(est_pairs()), TSJ,
        "pairs whose clip and sweep CIs both exclude 0", kind="claim")
    add(D, a, "17", lambda: TS()["excl_one_both"] if TS()["excl_one_both"] == TS()["excl_one_clip"] - sum(
        1 for v in J("v2", "text_sweep_ci.json")["pairs"].values()
        if v["ci_sweep"] is None and not (v["ci_clip"][0] <= 1 <= v["ci_clip"][1])) else -1, TSJ,
        "clip CI and sweep CI both exclude 1; every clip-excluding pair with a sweep CI", kind="int")
    add(D, "intervals that exclude one over clips also exclude it over sweeps; four pairs have too few sweeps.",
        "four", lambda: TS()["n_no_sweep_ci"], TSJ, "pairs without a sweep CI (< 4 sweeps)", kind="int")
    add(D, "Generated frames are center-cropped, converted to gray and resized bilinearly to the 256\\,px analysis frame of the renderer, so tracks and",
        "gray, bilinear", lambda: src_has("physweep/generators.py", '.convert("L")') and src_has(
            "physweep/generators.py", "crop.resize((ANALYSIS_SIZE, ANALYSIS_SIZE), Image.BILINEAR)"),
        "physweep/generators.to_analysis_frames", "grayscale, bilinear", kind="claim")
    add(D, "rendered ball (20 of 255) above the floor line. Each clip is fitted in its model's declared frame rate, since frame rates range",
        "20", lambda: Rr.DISK_VALUE, "physweep/render.py DISK_VALUE", "code constant", kind="int")
    a = "least 4\\,px and 10\\% of the first-frame area), or fewer than 90\\% keep its"
    add(D, a, "4", lambda: V.MIN_AREA_ABS, "physweep/validity.py MIN_AREA_ABS", "code constant", kind="int")
    add(D, a, "10", lambda: 100 * V.MIN_AREA_FRAC, "physweep/validity.py MIN_AREA_FRAC", "x 100", kind="int")
    a = "both estimates pass the fit gate and differ by at most 0.5 ($g$), 0.05 ($e$) or 0.10 ($\\mu$) plus 15\\% of their"
    add(D, a, "0.5", lambda: V.ABS_TOL["projectile"], "physweep/validity.py ABS_TOL", "projectile")
    add(D, a, "0.05", lambda: V.ABS_TOL["bouncing_ball"], "physweep/validity.py ABS_TOL", "bouncing_ball")
    add(D, a, "0.10", lambda: V.ABS_TOL["inclined_slide"], "physweep/validity.py ABS_TOL", "inclined_slide")
    add(D, a, "15", lambda: 100 * V.AGREE_REL if src_has("physweep/validity.py",
        "abs(a - b) <= ABS_TOL[system] + AGREE_REL * (abs(a) + abs(b)) / 2") else -1,
        "physweep/validity.py trackers_agree", "AGREE_REL x 100, of the mean magnitude", kind="int")
    a = "threshold at a time (fit gate 0.7, floor shift 2 or 5\\,px, single-object and size fractions 0.80 or 0.95),"
    others = ("r2=0.7", "camera=2", "camera=5", "single=0.8", "single=0.95", "size=0.8", "size=0.95")
    add(D, a, "every interval contains zero", lambda: all(TH(n)["contain_zero"] == TH(n)["n_pairs_with_ci"] for n in others)
        and TH("paper")["n_valid"] == nvalid(), THJ, "contain_zero == pairs with a CI, each setting; paper setting "
        "reproduces the valid count", kind="claim")
    a = "except a fit gate of 0.9, under which CogVideoX1.5-5B's projectile interval, from seven clips, excludes zero"
    add(D, a, "seven", lambda: TH("r2=0.9")["excluding_zero"]["cogvideox15_i2v/projectile"]["n_valid"]
        if list(TH("r2=0.9")["excluding_zero"]) == ["cogvideox15_i2v/projectile"] else -1, THJ,
        "the only CI excluding 0 at R^2 >= 0.9; its valid clips", kind="int")
    add(D, "at $\\beta=0.06$. Ending the window also where the ball rises again short of the floor, after falling more than",
        "0.06", lambda: TH("r2=0.9")["excluding_zero"]["cogvideox15_i2v/projectile"]["beta_in"], THJ, "beta_in")
    add(D, "peak heights $h_k$ above the lowest tracked position give $\\hat e$ as the mean of the ratios",
        "mean of the ratios", lambda: src_has("physweep_metrics.py", "e = float(np.mean(np.sqrt(np.clip(ratios, 0, None))))"),
        "physweep_metrics.fit_restitution_from_bounces", "mean of sqrt ratios", kind="claim")
    add(D, "$\\sqrt{h_{k+1}/h_k}$, which needs at least two peaks. Its fit gate uses the $R^2$ of a geometric decay through",
        "geometric decay", lambda: src_has("physweep_metrics.py", "log_fit = np.polyfit(k, np.log(h + EPS), 1)"),
        "physweep_metrics.fit_restitution_from_bounces", "log-linear fit on the peaks", kind="claim")
    add(D, "$\\hat\\mu=\\tan\\alpha-a/(g_r\\cos\\alpha)$ with the renderer's internal gravity $g_r=300$\\,px\\,s$^{-2}$.",
        "300", lambda: SLIDE_G_INTERNAL if src_has("physweep/render.py", "incline_deg: float = 60.0, g: float = 300.0") else -1,
        "physweep/fits.py SLIDE_G_INTERNAL = render.simulate_inclined_slide g", "code constant", kind="int")
    add(D, "The floor line of a frame is the row whose mean brightness drops most from the row above, searched from",
        "drops most", lambda: src_has("physweep/validity.py", "return np.argmin(step, axis=1) + lo"),
        "physweep/validity.ground_rows", "argmin of the row-mean step", kind="claim")
    a = "40\\,px above to 20\\,px below the rendered floor. Contact is the first frame in which the tracked centroid is within the"
    add(D, a, "40", lambda: Rr.GROUND_Y - V.GROUND_SEARCH[0], "physweep/validity.py GROUND_SEARCH", "GROUND_Y - lo", kind="int")
    add(D, a, "20", lambda: V.GROUND_SEARCH[1] - Rr.GROUND_Y, "physweep/validity.py GROUND_SEARCH", "hi - GROUND_Y", kind="int")
    add(D, "rendered radius (8\\,px) plus 2\\,px of the floor line.", "8", lambda: Rr.DISK_RADIUS,
        "physweep/render.py DISK_RADIUS", "code constant", kind="int")
    add(D, "its labels within the cells of the other two factors, which keeps the test exact under no effect of the factor",
        "within the cells", lambda: src_has("physweep/decomposition.py",
                                            "cells.setdefault(tuple(labels[g][i] for g in others), []).append(i)"),
        "physweep/decomposition.variance_shares", "within-cell permutation", kind="claim")
    add(D, "faithfulness. Applied to valid clips, the model also assumes that validity does not depend on the request,",
        "supported", lambda: J("v2", "selection_check.json")["summary"]["n_p_below_0_01"] == 0,
        "results_v2/selection_check.json (v2_selection_check.py)", "no pair with p < 0.01", kind="claim")
    # Claim-evidence audit P1 and P2 (2026-12-08, exploratory, pre-registered in LOG.md): v2_rule_checks.py.
    # P1 corrected rule (--min-fall-px 16); the literal rule's file rebound_window.json is archived too.
    RW = lambda: J("v2", "rebound_window_fall16.json")
    RWJ = "results_v2/rebound_window_fall16.json (v2_rule_checks.py --check rebound --min-fall-px 16)"
    FG = lambda: J("v2", "fitgate_only.json")
    FGJ = "results_v2/fitgate_only.json (v2_rule_checks.py --check fitgate)"

    def nonzero(pairs):    # both the clip and the sweep interval exclude 0 (the paper's rule)
        return sorted(k for k, v in pairs.items() if v.get("beta_in_ci") and v.get("beta_in_ci_sweep")
                      and not v["beta_in_ci"][0] <= 0 <= v["beta_in_ci"][1]
                      and not v["beta_in_ci_sweep"][0] <= 0 <= v["beta_in_ci_sweep"][1])

    def sig_changes(run_pairs, factor):
        out = []
        for k, v in run_pairs.items():
            b, n = v["base"].get("decomposition"), v["new"].get("decomposition")
            sb, sn = bool(b) and b["p_value"][factor] < 0.01, bool(n) and n["p_value"][factor] < 0.01
            if sb != sn:
                out.append((k, sn))
        return out

    def rebound_beta():
        m = module(os.path.join(CODE_DIR, "experiments", "v2_rule_checks.py"), "v2_rule_checks")
        m.MIN_FALL_PX = 2.0 * Rr.DISK_RADIUS
        rs = [x for x in recs("main_frame", "ltx2") if x["system"] == "projectile"]
        new = [m.rescore_rebound(x)[0] for x in rs]
        return m.seed_free([x for x in new if m.is_valid(x, "registered")], len(rs))["beta_in"]

    a = "at $\\beta=0.06$. Ending the window also where the ball rises again short of the floor, after falling more than"
    add(D, a, "falling more than", lambda: RW()["min_fall_px"] == 2 * Rr.DISK_RADIUS and RW()["rise_px"] == 2.0
        and src_has("experiments/v2_rule_checks.py", "elif cy[j] <= m - RISE_PX and (MIN_FALL_PX is None or m - cy[a] > MIN_FALL_PX):"),
        RWJ, "rise of >= 2 px after a fall of more than one diameter (16 px)", kind="claim")
    a = "its diameter, has the same effect ($\\beta=0.05$, interval 0.004 to 0.13) and makes the scene share of"
    rbc = lambda: RW()["runs"]["main_text"]["pairs"]["cogvideox15_i2v/projectile"]["new"]
    add(D, a, "the same effect", lambda: nonzero({k: v["new"] for k, v in RW()["runs"]["main_text"]["pairs"].items()})
        == ["cogvideox15_i2v/projectile"] and not nonzero({k: v["base"] for k, v in RW()["runs"]["main_text"]["pairs"].items()}),
        RWJ, "main_text: the only pair whose clip and sweep CIs both exclude 0 (none under the registered window)", kind="claim")
    add(D, a, "0.05", lambda: rbc()["beta_in"], RWJ, "beta_in, CogVideoX1.5-5B projectile")
    add(D, a, "0.004", lambda: rbc()["beta_in_ci"][0], RWJ, "clip CI, lower")
    add(D, a, "0.13", lambda: rbc()["beta_in_ci"][1], RWJ, "clip CI, upper")
    a = "Cosmos-Predict2-2B's slide significant. Dropping the camera, shape and static checks (1,304 clips pass the fit gate) makes"
    rbm = lambda: RW()["runs"]["main_text"]["pairs"]
    add(D, a, "slide significant", lambda: sig_changes(rbm(), "scene") == [("cosmos2_2b/inclined_slide", True)]
        and not sig_changes(rbm(), "request") and not sig_changes(rbm(), "noise"), RWJ,
        "the only change in a share's significance (p < 0.01) under the alternative window", kind="claim")
    add(D, a, "1,304", lambda: sum(1 for m in run_models("main_text") for x in recs("main_text", m)
                                   if "error" not in x and x.get("fit_ok") and x.get("theta_hat") is not None)
        if sum(v["new"]["n_valid"] for v in FG()["runs"]["main_text"]["pairs"].values()) == 1304 else -1,
        "runs/main_text clips_rescored.jsonl; = fitgate_only.json total", "clips passing the fit gate", kind="int")
    a = "Wan2.2-TI2V-5B's bouncing-ball interval exclude zero ($\\beta=2.5$) and the request share significant in 5 of 23"
    fgm = lambda: FG()["runs"]["main_text"]
    add(D, a, "exclude zero", lambda: nonzero({k: v["new"] for k, v in fgm()["pairs"].items()}) == ["wan22_ti2v_5b/bouncing_ball"]
        and not nonzero({k: v["base"] for k, v in fgm()["pairs"].items()}), FGJ,
        "fit gate alone: the only main_text pair whose clip and sweep CIs both exclude 0", kind="claim")
    add(D, a, "2.5", lambda: fgm()["pairs"]["wan22_ti2v_5b/bouncing_ball"]["new"]["beta_in"], FGJ, "beta_in, fit gate alone")
    add(D, a, "5", lambda: fgm()["summary"]["new"]["sig_request"], FGJ, "request share p < 0.01, fit gate alone", kind="int")
    add(D, a, "23", lambda: fgm()["summary"]["new"]["decomposed"], FGJ, "pairs decomposed, fit gate alone", kind="int")
    a = "pairs, not 2 of 20. These checks were defined after seeing the data and are reported as exploratory."
    add(D, a, "2", lambda: n_sig("request")[0] if fgm()["summary"]["base"]["sig_request"] == n_sig("request")[0] else -1,
        "results_v2/main_text_analysis.json", "registered request shares p < 0.01", kind="int")
    add(D, a, "20", lambda: n_sig("request")[1] if fgm()["summary"]["base"]["decomposed"] == n_sig("request")[1] else -1,
        "results_v2/main_text_analysis.json", "registered decomposed pairs", kind="int")
    a = "Ending the window at such a rebound too (exploratory) makes 89 of 112 clips valid and gives $\\beta=0.75$ (0.49 to"
    rbf = lambda: RW()["runs"]["main_frame"]["pairs"]["ltx2/projectile"]["new"]
    add(D, a, "89", lambda: rbf()["n_valid"], RWJ, "LTX-2 frame projectile, valid clips", kind="int")
    add(D, a, "112", lambda: rbf()["n_clips"], RWJ, "all clips", kind="int")
    add(D, a, "0.75", rebound_beta, "runs/main_frame/ltx2 clips_rescored.jsonl via v2_rule_checks.rescore_rebound",
        "beta_in recomputed from the stored tracks (min fall 16 px)", note="rebound_window.json (literal rule) gives the same value")
    add(D, a, "0.49", lambda: rbf()["beta_in_ci"][0], RWJ, "clip CI, lower")
    a = "1.01 over clips, 0.53 to 1.00 over sweeps)."
    add(D, a, "1.01", lambda: rbf()["beta_in_ci"][1], RWJ, "clip CI, upper")
    add(D, a, "0.53", lambda: rbf()["beta_in_ci_sweep"][0], RWJ, "sweep CI, lower")
    add(D, a, "1.00", lambda: rbf()["beta_in_ci_sweep"][1], RWJ, "sweep CI, upper")
    # Claim-evidence audit Q2 (2026-12-14, exploratory, pre-registered in LOG.md 2026-12-08): v2_prompt_check.py.
    PW = lambda: J("v2", "prompt_wording.json")
    PWJ = "results_v2/prompt_wording.json (v2_prompt_check.py)"
    pwv = lambda m, v: PW()["results"][m][v]
    PWV = [(m, v) for m in ("ltx2", "hunyuan15_i2v") for v in ("terse", "verbose")]

    def pw_valid(run, model):    # recomputed from the run's rescored records, cross-checked against the file
        n = len(valid([x for x in recs(run, model) if x["system"] == "projectile"]))
        return n if n == pwv(model, {"main_text": "default", "prompt_terse": "terse"}[run])["n_valid"] else -1

    ex0 = lambda ci: bool(ci) and (ci[0] > 0 or ci[1] < 0)
    a = "models were not tested. A terse and a verbose projectile prompt (exploratory) leave LTX-2's and"
    add(D, a, "leave", lambda: not nonzero({f"{m}/{v}": pwv(m, v) for m, v in PWV}) and PW()["reading"]["outcome"] == "a"
        and all(len(recs(r, m)) == 112 and all(x.get("prompt_variant") == r.split("_")[1] for x in recs(r, m))
                for r in ("prompt_terse", "prompt_verbose") for m in ("ltx2", "hunyuan15_i2v")),
        PWJ + "; runs/prompt_terse, runs/prompt_verbose", "no slope whose clip and sweep CIs both exclude 0, in the "
        "four runs of 112 clips", kind="claim")
    a = "HunyuanVideo-1.5's slopes null (only LTX-2's verbose sweep interval, 0.005 to 0.22, excludes zero), though the"
    add(D, a, "only LTX-2's verbose", lambda: [(m, v, k) for m, v in PWV for k in ("beta_in_ci", "beta_in_ci_sweep")
                                                if ex0(pwv(m, v).get(k))] == [("ltx2", "verbose", "beta_in_ci_sweep")],
        PWJ, "the only interval (clip or sweep) excluding 0 in the four runs", kind="claim")
    add(D, a, "0.005", lambda: pwv("ltx2", "verbose")["beta_in_ci_sweep"][0], PWJ, "LTX-2 verbose, sweep CI, lower")
    add(D, a, "0.22", lambda: pwv("ltx2", "verbose")["beta_in_ci_sweep"][1], PWJ, "LTX-2 verbose, sweep CI, upper")
    a = "terse one cuts LTX-2's valid clips from 72 to 29 of 112 and removes HunyuanVideo-1.5's request share. The frame"
    add(D, a, "72", lambda: pw_valid("main_text", "ltx2"), "runs/main_text/ltx2 clips_rescored.jsonl; = " + PWJ,
        "LTX-2 projectile valid clips, default wording", kind="int")
    add(D, a, "29", lambda: pw_valid("prompt_terse", "ltx2"), "runs/prompt_terse/ltx2 clips_rescored.jsonl; = " + PWJ,
        "LTX-2 projectile valid clips, terse wording", kind="int")
    add(D, a, "112", lambda: len(recs("prompt_terse", "ltx2")), "runs/prompt_terse/ltx2 clips_rescored.jsonl",
        "clips per run", kind="int")
    add(D, a, "removes", lambda: pwv("hunyuan15_i2v", "terse")["decomposition"]["p_value"]["request"] >= 0.01
        and pwv("hunyuan15_i2v", "default")["decomposition"]["p_value"]["request"] < 0.01, PWJ,
        "HunyuanVideo-1.5 request share: p < 0.01 with the default wording, not with the terse one", kind="claim")


def main():
    ap = argparse.ArgumentParser()
    for k in ("v1", "v2", "runs", "logs_v1", "logs_v2", "prov"):
        ap.add_argument(f"--{k.replace('_', '-')}", default=None)
    ap.add_argument("--write-md", action="store_true")
    ap.add_argument("--md-path", default=os.path.join(REV, "PROVENANCE.md"))
    ap.add_argument("--recompute", action="store_true")
    ap.add_argument("--show")
    ap.add_argument("--find")
    a = ap.parse_args()
    for k in ("v1", "v2", "runs", "logs_v1", "logs_v2", "prov"):
        if getattr(a, k):
            DATA[k] = os.path.abspath(getattr(a, k))
    build_main()
    build_appendix()
    build_steps()
    build_reports_v2()
    build_frame_reports()
    build_photo_reports()
    ids = [e.id for e in REG]
    assert len(ids) == len(set(ids)), "duplicate entry ids"
    sel = REG
    if a.show:
        sel = [e for e in REG if e.id == a.show]
    elif a.find:
        sel = [e for e in REG if a.find in str(e.printed)]
    results = [check(e) for e in sel]
    by = {r["id"]: r for r in results}
    if a.show or a.find:
        for e in sel:
            rr = by[e.id]
            print(f"{e.id}  {e.doc}:{rr['line']}  printed {e.printed!r}  recomputed {fmt(rr['value'])}  -> {rr['status']}"
                  f"{'  (' + rr['detail'] + ')' if rr['detail'] else ''}")
            print(f"    source: {e.src}\n    how:    {e.how}")
            if e.note:
                print(f"    note:   {e.note}")
            for area, rel in sorted(_USED.get(e.id, [])):
                print(f"    input:  {area}:{rel}")
            if _CLIPS.get(e.id):
                print(f"    clips:  {len(set(_CLIPS[e.id]))} aggregated")
        return
    counts = collections.Counter(r["status"] for r in results)
    for e in REG:
        rr = by[e.id]
        if rr["status"] in ("MISMATCH", "ERROR", "ANCHOR", "missing") or rr["detail"]:
            print(f"{rr['status']:<10} {e.id:<14} {e.doc}:{rr['line']}  printed {e.printed!r}  recomputed {fmt(rr['value'])}"
                  f"  {rr['detail']}  {e.note[:160]}")
    print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) + f"  (total {len(results)})")
    if a.recompute:
        for name, same in recompute_v2():
            print(f"recompute {name}: {'IDENTICAL' if same else 'DIFFERS'}")
    if a.write_md:
        write_md(results, a.md_path)
        print(f"wrote {a.md_path}")


if __name__ == "__main__":
    main()

