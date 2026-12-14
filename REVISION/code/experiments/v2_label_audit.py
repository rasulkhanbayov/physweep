#!/usr/bin/env python3
"""
Blind visual audit of the validity labels (Q1, pre-registered in LOG.md on 2026-12-08). CPU only.

build  Draws a fixed-seed stratified sample of main_text clips that pass the fit gate: 120 valid clips (13 per
       generator; a generator with fewer gives all it has, the rest are drawn from the other valid clips) and 80
       invalid ones (camera 12, static 12, shape 56). Shuffles them, names them clip_001 to clip_200, and writes
         <out>/rater_materials/   videos (copied byte for byte), contact sheets, answer sheets, instructions
         <out>/key/key.json       which clip is which (generator, system, request, label); keep it from raters
       A second rater scores 50 of the 200 (fixed seed). The sample is blind to the label and the generator
       name, not to resolution, frame rate or length, which differ between generators.
score  Reads the answer sheets and the key and reports false-acceptance and false-rejection rates with Wilson 95%
       intervals and Cohen's kappa on the doubly rated clips. --write-results also writes the aggregate numbers
       (no clip-level data) to <REVISION>/results_v2/label_audit.json.

Answers: one row per clip; one_intact_ball, floor_fixed, ball_moves are y or n; other_defects is free text.
A rater accepts a clip if one_intact_ball and floor_fixed are y and, for the bouncing ball (the only system the
static check applies to), ball_moves is y. False acceptance: a valid clip the rater rejects. False rejection: an
invalid clip the rater accepts; per type, a shape clip with one_intact_ball y, a camera clip with floor_fixed y,
a static clip with ball_moves y.

Usage:  python experiments/v2_label_audit.py build --out DIR [--exclude-models m ...]
        python experiments/v2_label_audit.py score --out DIR [--write-results]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import shutil
import sys

CODE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE_DIR)

import numpy as np

from physweep.runio import load_latest, raw_files

RESULTS = os.path.join(os.path.dirname(CODE_DIR), "results_v2")
SEED = 20261208
N_VALID_PER_MODEL, N_VALID = 13, 120
N_INVALID = {"invalid_camera": 12, "invalid_static": 12, "invalid_shape": 56}
N_SECOND = 50
QUESTIONS = ("one_intact_ball", "floor_fixed", "ball_moves")
TYPE_QUESTION = {"invalid_shape": "one_intact_ball", "invalid_camera": "floor_fixed", "invalid_static": "ball_moves"}
MAX_TILES, COLS, TILE_H = 64, 8, 120

INSTRUCTIONS = """Visual audit of generated clips (internal; do not share or publish these files)

Each clip_NNN.mp4 is a short generated video of one ball: thrown (projectile), sliding down a slope, or
bouncing. clip_NNN.png shows its frames in order (every frame, or 64 evenly spaced ones for long clips; the
number in each tile is the frame index). Play the video as well; pause where needed.

For every clip, fill one row of your answer sheet (answers_rater1.csv, or answers_rater2.csv for the second
rater, who rates only the 50 clips listed in it). Write y or n:

  one_intact_ball  Is there exactly one ball, intact, in every frame? Answer n if in any frame the ball
                   splits, merges with something, disappears, gains a copy, or clearly grows or shrinks.
  floor_fixed      Does the floor line (the edge or line the ball rests on or falls toward) stay at the same
                   place in the image for the whole clip? Answer n if the camera moves, zooms or shakes.
  ball_moves       Does the ball move at all (more than about half its own width)?
  other_defects    Free text, optional: anything else wrong with the clip (e.g. the ball passes through the
                   floor, the scene changes, a second object appears). Leave empty if none.

Judge only what you see. Do not try to guess which generator made the clip, and do not open the key folder.
"""


# ----------------------------------------------------------------------------------------------------- build

def fit_passing(root):
    pools = {"valid": {}, **{k: [] for k in N_INVALID}}
    for model in sorted(os.listdir(root)):
        mdir = os.path.join(root, model)
        if not os.path.isdir(mdir) or not raw_files(mdir):
            continue
        for key, r in load_latest(mdir, prefer_rescored=True).items():
            if "error" in r:
                continue
            item = dict(model=model, record_key=str(key), system=r["system"], theta=r["theta"], split=r["split"],
                        scene_seed=r["scene_seed"], noise_seed=r["noise_seed"], label=r["label"],
                        video=os.path.join(mdir, r["video"]))
            if r["label"] == "valid" and r.get("theta_hat") is not None:
                pools["valid"].setdefault(model, []).append(item)
            elif r["label"] in N_INVALID:
                pools[r["label"]].append(item)
    return pools


def draw(pools, rng, exclude):
    valid = {m: v for m, v in pools["valid"].items() if m not in exclude}
    chosen, rest = [], []
    for m in sorted(valid):
        idx = rng.permutation(len(valid[m]))
        take = min(N_VALID_PER_MODEL, len(idx))
        chosen += [valid[m][i] for i in idx[:take]]
        rest += [valid[m][i] for i in idx[take:]]
    extra = N_VALID - len(chosen)
    if extra > 0:
        chosen += [rest[i] for i in rng.permutation(len(rest))[:extra]]
    for lab, n in N_INVALID.items():
        pool = [x for x in pools[lab] if x["model"] not in exclude]
        chosen += [pool[i] for i in rng.permutation(len(pool))[:n]]
    order = rng.permutation(len(chosen))
    sample = [dict(chosen[i], clip=f"clip_{j + 1:03d}") for j, i in enumerate(order)]
    second = sorted(rng.choice(len(sample), N_SECOND, replace=False).tolist())
    for j in second:
        sample[j]["second_rater"] = True
    return sample


def contact_sheet(video, path):
    import imageio.v2 as iio
    from PIL import Image, ImageDraw
    frames = [np.asarray(f) for f in iio.get_reader(video)]
    idx = np.unique(np.linspace(0, len(frames) - 1, min(MAX_TILES, len(frames))).round().astype(int))
    h, w = frames[0].shape[:2]
    tw = int(round(w * TILE_H / h))
    rows = int(math.ceil(len(idx) / COLS))
    sheet = Image.new("RGB", (COLS * (tw + 4), rows * (TILE_H + 4)), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for n, i in enumerate(idx):
        tile = Image.fromarray(frames[i][..., :3]).resize((tw, TILE_H), Image.LANCZOS)
        x, y = (n % COLS) * (tw + 4), (n // COLS) * (TILE_H + 4)
        sheet.paste(tile, (x, y))
        d.rectangle([x, y, x + 22, y + 11], fill=(255, 255, 255))
        d.text((x + 1, y), str(i), fill=(0, 0, 0))
    sheet.save(path)
    return len(frames)


def build(a):
    out = a.out
    mat, keyd = os.path.join(out, "rater_materials"), os.path.join(out, "key")
    for d in (mat, keyd):
        if os.path.exists(d) and os.listdir(d):
            sys.exit(f"{d} is not empty; refusing to overwrite (move it away first)")
        os.makedirs(d, exist_ok=True)
    pools = fit_passing(os.path.join(a.out_root, "main_text"))
    rng = np.random.default_rng(SEED)
    sample = draw(pools, rng, set(a.exclude_models))
    for s in sample:
        shutil.copyfile(s["video"], os.path.join(mat, s["clip"] + ".mp4"))
        s["n_frames"] = contact_sheet(s["video"], os.path.join(mat, s["clip"] + ".png"))
    for name, rows in (("answers_rater1.csv", sample), ("answers_rater2.csv", [s for s in sample if s.get("second_rater")])):
        with open(os.path.join(mat, name), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(("clip",) + QUESTIONS + ("other_defects",))
            for s in rows:
                w.writerow((s["clip"], "", "", "", ""))
    open(os.path.join(mat, "INSTRUCTIONS.txt"), "w").write(INSTRUCTIONS)
    meta = dict(seed=SEED, run="main_text", excluded_models=sorted(a.exclude_models),
                pool_sizes=dict(valid={m: len(v) for m, v in pools["valid"].items()},
                                **{k: len(v) for k, v in pools.items() if k != "valid"}),
                n_second_rater=N_SECOND, clips=sample)
    json.dump(meta, open(os.path.join(keyd, "key.json"), "w"), indent=1)
    by = lambda f: {k: sum(s[f] == k for s in sample) for k in sorted({s[f] for s in sample})}
    print(f"wrote {len(sample)} clips to {mat}; key in {keyd}")
    print("labels:", by("label"))
    print("models:", by("model"))
    print("systems:", by("system"))


# ----------------------------------------------------------------------------------------------------- score

def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    c = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    m = (p + z * z / (2 * n)) / (1 + z * z / n)
    return [max(0.0, m - c), min(1.0, m + c)]


def yn(v, clip, q):
    v = (v or "").strip().lower()
    if v in ("y", "yes", "1"):
        return True
    if v in ("n", "no", "0"):
        return False
    raise ValueError(f"{clip}: {q} must be y or n, got {v!r}")


def read_answers(path):
    if not os.path.exists(path):
        return None
    out = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if not any((row.get(q) or "").strip() for q in QUESTIONS):
                continue
            out[row["clip"]] = dict({q: yn(row.get(q), row["clip"], q) for q in QUESTIONS},
                                    other_defects=(row.get("other_defects") or "").strip())
    return out


def accepts(ans, system):
    return ans["one_intact_ball"] and ans["floor_fixed"] and (system != "bouncing_ball" or ans["ball_moves"])


def kappa(a, b):
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else (po - pe) / (1 - pe)


def rate(k, n):
    return dict(k=k, n=n, rate=k / n if n else None, wilson95=wilson(k, n))


def score(a):
    meta = json.load(open(os.path.join(a.out, "key", "key.json")))
    clips = {s["clip"]: s for s in meta["clips"]}
    mat = os.path.join(a.out, "rater_materials")
    r1 = read_answers(os.path.join(mat, "answers_rater1.csv"))
    r2 = read_answers(os.path.join(mat, "answers_rater2.csv"))
    missing = sorted(set(clips) - set(r1 or {}))
    if missing:
        sys.exit(f"rater 1 has not answered {len(missing)} clips, e.g. {missing[:5]}")
    valid = [c for c, s in clips.items() if s["label"] == "valid"]
    invalid = [c for c, s in clips.items() if s["label"] != "valid"]
    res = dict(seed=meta["seed"], n_clips=len(clips), n_valid=len(valid), n_invalid=len(invalid),
               excluded_models=meta["excluded_models"],
               false_acceptance=rate(sum(not accepts(r1[c], clips[c]["system"]) for c in valid), len(valid)),
               false_rejection=rate(sum(accepts(r1[c], clips[c]["system"]) for c in invalid), len(invalid)),
               false_rejection_by_type={lab: rate(sum(r1[c][q] for c in invalid if clips[c]["label"] == lab),
                                                  sum(clips[c]["label"] == lab for c in invalid))
                                        for lab, q in TYPE_QUESTION.items()},
               valid_failing_question={q: rate(sum(not r1[c][q] for c in valid), len(valid)) for q in QUESTIONS},
               false_acceptance_by_model={m: rate(sum(not accepts(r1[c], clips[c]["system"]) for c in valid
                                                      if clips[c]["model"] == m),
                                                  sum(clips[c]["model"] == m for c in valid))
                                          for m in sorted({clips[c]["model"] for c in valid})})
    if r2:
        both = sorted(set(r1) & set(r2))
        res["agreement"] = dict(n=len(both),
                                kappa={q: kappa([r1[c][q] for c in both], [r2[c][q] for c in both]) for q in QUESTIONS},
                                kappa_accept=kappa([accepts(r1[c], clips[c]["system"]) for c in both],
                                                   [accepts(r2[c], clips[c]["system"]) for c in both]),
                                percent_agree_accept=(sum(accepts(r1[c], clips[c]["system"]) ==
                                                          accepts(r2[c], clips[c]["system"]) for c in both) / len(both))
                                if both else None)
    json.dump(dict(res, defects={c: dict(label=clips[c]["label"], model=clips[c]["model"], text=r1[c]["other_defects"])
                                 for c in clips if r1[c]["other_defects"]}),
              open(os.path.join(a.out, "key", "score.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    if a.write_results:
        json.dump(res, open(os.path.join(RESULTS, "label_audit.json"), "w"), indent=1)
        print("wrote", os.path.join(RESULTS, "label_audit.json"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "score"))
    ap.add_argument("--out", required=True, help="audit folder (internal; not part of the release)")
    ap.add_argument("--out-root", default=os.environ.get("PHYSWEEP_OUT", os.path.join(CODE_DIR, "..", "runs")))
    ap.add_argument("--exclude-models", nargs="*", default=[])
    ap.add_argument("--write-results", action="store_true")
    a = ap.parse_args()
    build(a) if a.cmd == "build" else score(a)


if __name__ == "__main__":
    main()
