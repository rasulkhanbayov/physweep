# REVISION log

## 2026-10-15 — Phase 1: review analysis

**Done:** split the meta-review and three reviews into 14 weakness points and
7 strengths, and checked each against the paper source, code and data. Output:
`01_review_analysis.md`.

**Verified (how):**
- The submitted version is `VERSION3/main.tex`: the reviewers' quoted phrases
  are at lines 751 and 882, and SDI/FDI appear only there.
- Seed confound: one seed drives both the renderer (`render.py:103`) and the
  generator (e.g. `e0_pilot.py:139`). A scratch script showed frame 0 is
  identical across θ and differs across seeds for all six axes.
- Tracker disagreement: recomputed per seed from
  `results/e5a_cotracker_comparison.json`; jointly gated r = −0.975
  (DynamiCrafter projectile), −0.60 (slide).
- Inspected frames of 5 clips with ffmpeg: fragmentation (DC projectile seed 1),
  duplicated object (DC slide seed 0), ballooning/splitting (LTX projectile
  seed 4). Single clean objects: DC seed 3, CogVideoX g=25 stills.
- Figure 2 label read at full resolution: "untrusted/video", not "ideo".
- Literature check on seed→motion: Go-with-the-Flow, Open-Sora 2.0, LatSearch.

**Not modified:** `VERSION3/` and all other originals are untouched. No git
commands were run. Only `REVISION/01_review_analysis.md` and this log were
created.

**Open:** submitted PDF not on disk; venue, deadline and GPU budget are needed
before Phase 2.

## 2026-10-15 — Phase 2: workspace + plan

**Done:**
- Read the submitted PDF (`submitted/2935_PhysWeep_Does_a_Video_Gen.pdf`).
  Its line numbers match the reviewers' (L412-413, L510-511). Figure 2's
  embedded raster reads "untrusted/ideo", so T5 was changed to *accurate* in
  `01_review_analysis.md`. The PNG in VERSION3 was regenerated after
  submission.
- Created the workspace by copying (originals untouched): `submitted/`
  (PDF, reviews, VERSION3 source snapshot), `paper/` (working copy),
  `code/` (physweep, experiments, metrics; VERSION3's metrics module copied as
  `physweep/metrics_v3.py` to avoid the name clash), `results_v1/` (all 134
  JSON + 630 videos + debug frames), `slurm/reference_v1/` (old jobs). The
  DynamiCrafter checkout and venv were not copied (33 GB, re-creatable).
- Compared the three journals (aggregator impact factors disagree; Pattern
  Recognition length of 20–35 pages from its guide). Recommended Image and
  Vision Computing.
- Checked compute: `/export/hbku-research/rakh90100` is writable with 4.1 TB
  free; home is 89% full. Queues gpu-A100 (`a100_hbku`) and gpu-H200
  (`h200_hbku`) are taken from the user's 3-ACL jobs.
- Confirmed the new candidate models exist on HF (Wan2.2 I2V-A14B and TI2V-5B,
  HunyuanVideo-I2V, CogVideoX1.5-5B-I2V, LTX-2, Cosmos-Predict2 Video2World,
  which is gated).
- Wrote `02_revision_plan.md` and `figure2_paperbanana_prompt.md`.

**Not done (waiting for approval):** any Phase 3 work.

## 2026-10-15 — Plan approved

**Decisions:** journal = Image and Vision Computing; add LTX-2; the user will
accept the Cosmos license; GPU budget approved. API services are pending.

**Verified:** `Lightricks/LTX-2` is not gated and has bf16/fp8/fp4 weights.
`nvidia/Cosmos-Predict2-2B-Video2World` is gated "auto" and has a
`model_index.json` (diffusers). API prices: Veo 3.1 from Google's Gemini API
pricing page; Kling and Runway from aggregators (marked as such in the plan).

## 2026-10-15 — No API budget: open-source only

**Decision:** closed models dropped. T2/M6 is now answered by a two-tier
protocol: a seed-free tier, validated in "API mode" on open models with fresh
seeds, plus a seed-resolved tier. "Model-agnostic" is removed from the text.
HunyuanVideo-1.5 I2V replaces HunyuanVideo-I2V, MAGI-1 is added as optional,
and the plausibility rater is Qwen3-VL-30B-A3B.

**Verified on HF:** `hunyuanvideo-community/HunyuanVideo-1.5-Diffusers-720p_i2v`
(diffusers, not gated), `sand-ai/MAGI-1` (not gated),
`Qwen/Qwen3-VL-30B-A3B-Instruct` (not gated).

## 2026-10-15 — Phase 3, step 1: measurement validity layer (DONE)

**Done:** wrote `code/physweep/validity.py` (single object, stable size,
static flag, tracker agreement, plus amendment 1: static is invalid for
bounce/oscillation systems), `code/experiments/v2_validity_injection.py` and
`code/experiments/v2_validity_reanalysis.py`. Report:
`results_v2/STEP1_REPORT.md`.

**Verified:**
- Injection test: artifacts pass the fit gate at median R² ≈ 1.0 with 50–540%
  error; 0 pass the new checks; clean and still clips pass 100%.
- 630 saved clips: 95 pass the old gate, 38 are valid (33 confirmed by
  CoTracker3), 50 have broken objects and 7 are static/unidentifiable.
- 5 rejections checked visually (fragments, second ball, ballooning, camera
  zoom); all correct.
- Valid clips: in-range slope ≈ 0. All 19 valid projectile clips have
  |ĝ| < 0.5; 7/9 valid DC slide clips sit at the zero-acceleration value
  tan 60°.
- Saved clips are a replication run: not bit-identical to the paper's runs,
  but per-seed means reproduce closely.

**Amendment logged:** amendment 1 was added after the first pass (after seeing
sub-pixel "bounces"); both passes are recorded in the report.

**Open:** CogVideoX projectile (Figure 1a) can't be validated without
regeneration (step 5). The headline needs rewriting (see report §5).

## 2026-10-15 — Phase 3, step 2: scenes with visible physics (DONE)

**Done:** added `style` (minimal | structured | shaded) to all five simulators
in `code/physweep/render.py`: slope wedge, pendulum mount and rod, wall with
spring and table, plus a shaded variant. Wrote
`code/experiments/v2_positive_control.py`. Exported reference frames to
`figures/refs/`. Fixed the Table 1 pendulum-ω grid in `paper/main.tex` (F7).
Report: `results_v2/STEP2_REPORT.md`.

**Verified:**
- `minimal` is bit-identical to the original renderer (5/5 simulators,
  `np.array_equal`).
- Slope geometry: the ball stays 8.9–9.05 px from the surface (radius + 1)
  across frames.
- Positive control passes for all three styles (pooled PRE_in ≈ 0.0035–0.0039,
  slope 1.0002); 0 correct clips rejected by the validity checks.
- The bouncing ball measured through the tracker has slope 1.076
  [1.003, 1.181]; reported as is.

**Open:** none for this step.

## 2026-10-15 — Phase 3, step 3: scene seed / noise seed separated (DONE)

**Done:** new harness modules `code/physweep/{design,conditioning,prompts,decomposition}.py`
and `code/experiments/v2_design_selftest.py`. Report:
`results_v2/STEP3_REPORT.md`. The v1 scripts are left unchanged (a deviation
from the plan's wording, made for reproducibility).

**Verified:**
- Design: 304 clips per model; seed ranges disjoint; API-mode seeds unique.
- Conditioning depends on the scene seed only; the frame channel varies with θ.
- Decomposition: 119/120 synthetic runs within ±0.10 of the realized true
  shares; 0/40 false positives at p < 0.01; v1 coupled design flagged as
  confounded.

**Corrections, made after seeing failures:**
1. Self-test criteria changed from fixed thresholds to the realized true
   shares and p-values.
2. Chance correction changed from the shuffled-null mean (biased: 0.89 vs
   1.00) to adjusted-R²/ω² style.
3. Plan corrected: 304 clips per model, not 336.

**Open:** none for this step.

## 2026-10-15 — Phase 3, step 4: pilot jobs written (waiting for user to submit)

**Done:** `code/physweep/{fits,generators}.py`,
`code/experiments/{v2_run,v2_pilot_summary,v2_check_env}.py`, two
requirements files, and `slurm/v2/{cluster.env,00_setup_envs.sh,01_download_models.sh,10_pilot_a100.sh,11_pilot_h200.sh}`.
Report: `results_v2/STEP4_REPORT.md`.

**Verified (CPU):** fits reproduce the v1 refit on 630/630 trajectories;
simulator dry run 12/12 valid with θ within 2%; resume and API mode work;
env checker works; bash syntax OK.
**Checked against sources, not guessed:** pipeline classes and `__call__`
signatures from installed diffusers 0.39.0; each repo's `model_index.json`;
LTX repo file lists (allow-lists skip ~270 GB of unused checkpoints);
cosmos-guardrail requirements on PyPI (transformers ≥ 5, hence a separate env).

**New finding F8:** v1 fitted CogVideoX with dt = 1/24 although it plays at
8 fps (ĝ 9× too large); added to `01_review_analysis.md`.

**Decisions:** MAGI-1 dropped (no diffusers pipeline); the Cosmos guardrail
is kept on (license).

**Open:** nothing has run on a GPU yet. The user runs setup → download →
pilots; then `v2_pilot_summary.py`.

## 2026-10-15 — HF token wired in

- The user accepted the Cosmos license and put `HF_TOKEN` in `4-ICLR/.env`.
- Verified without printing it: the token is valid (user rasulkhanbayov,
  fine-grained); Cosmos gated files return HTTP 200 with it and 401 without.
- `slurm/v2/cluster.env` now reads ONLY the `HF_TOKEN` line from `.env`. It
  does not source the file, because `.env` also sets `HF_HOME` to the old v1
  cache in the 89% full home dir. Checked: jobs get a 37-char token and
  `HF_HOME` on `/export/hbku-research`.
- `.env` permissions changed 644 → 600 (was readable by all users on the
  shared filesystem); `.env` added to `4-ICLR/.gitignore`.

## 2026-10-16 — Phase 3, step 4: pilot results checked

**Ran (user):** env setup, download (8/8 repos, 455 GB), pilot arrays
425708 (A100 ×5) and 425709 (H200 ×4). 8/9 models produced 12 clips each.
Cosmos failed: its guardrail needs a second gated repo,
`nvidia/Cosmos-1.0-Guardrail` (403; verified with curl).

**Found by inspecting frames and stored tracks, then fixed (post-pilot, logged):**
1. Fit window: landing and resting frames corrupted fits (Wan2.2-A14B
   ĝ −0.92 → ~0 after the fix). Projectile and slide now fit pre-contact only.
2. Amendment 2: `invalid_camera` (HunyuanVideo clip with the floor line
   drifting 17–25 px). Added a camera-drift artifact to the injection test
   (65/65 rejected).
3. Runner: retry errored clips; DynamiCrafter timeout 1800 s; shard index fix.
4. New `v2_rescore.py`; the pilot was re-scored.

**Verified after the fixes:** positive control PASS ×3 styles, 0 false
rejections; injection unchanged; dry run 12/12.

**Open (user):** (1) accept the `nvidia/Cosmos-1.0-Guardrail` license; (2)
choose cost option A or B for CogVideoX1.5 / HunyuanVideo-1.5 (STEP4_REPORT.md).

## 2026-10-16 — Option B chosen; Cosmos guardrail license accepted

**Verified:** `nvidia/Cosmos-1.0-Guardrail` now returns HTTP 200 with the
user's token (was 403). The 480p HunyuanVideo-1.5 I2V repo uses the same
pipeline class and transformer architecture (54 layers) as 720p; only
target_size differs (640 vs 960). The pipeline sizes its output from the input
aspect ratio and crops, so an 848×480 canvas is used.

**Changed:** `generators.py` sets cogvideox15_i2v to 49 frames (was 81), and
hunyuan15_i2v to the 480p_i2v repo, 848×480, 33 frames (was 720p, 61).
`01_download_models.sh` lists the 480p repo.
**New jobs:** `02_download_extra.sh` (480p Hunyuan, Cosmos guardrail files,
Qwen3Guard), `12_repilot_a100.sh` (CogVideoX1.5), and `13_repilot_h200.sh`
(Hunyuan 480p, Cosmos); all write to run `pilot_b`.

**Verified (CPU):** canvas round trip at 848×480 and 1360×768: projectile and
slide within 1–3%; bouncing ball ~10% low (0.63–0.64 vs 0.70), the known
few-bounce precision floor; all labelled valid.

## 2026-10-17 — Option-B re-pilot checked (jobs 426446-426448)

**Results (re-scored with the current rules):**
- HunyuanVideo-1.5 480p/33 frames: 116 s/clip (was 1200), 8/12 valid (was 4).
  All 4 projectile clips valid and confirmed (ĝ 5.7/8.4 at g = 5; 10.2/10.2 at
  g = 15): the first within-scene response to the request seen so far.
  Preliminary (n = 4).
- CogVideoX1.5 at 49 frames: 493 s/clip (was 1021), but 1/12 valid (was 4/12
  at 81). Frames show the ball sliding, growing, then disappearing, so the
  shortened clip changes the model's output. Recommend reverting to its native
  81 frames.
- Cosmos: loaded with the guardrail, but all 12 clips errored
  (`_execution_device`).

**Fixed (post-pilot, logged):**
1. cosmos-guardrail 0.3.2 bug: CosmosSafetyChecker.device reads `.device`
   from plain nn.Module wrappers. Reproduced on CPU, then fixed by answering
   device/dtype from parameters (`generators._fix_cosmos_guardrail_device`);
   the guardrail still runs (verified). New job `14_repilot_cosmos.sh`.
2. Amendment 3: HunyuanVideo draws contact shadows inside the floor strip
   (verified: thin dark components in rows 235–243 under the ball), which
   counted as a second object. The object mask and the v2 blob tracker
   (`centroid_track_above`) now ignore rows at or below the floor line.
   Injection test gained a "shadow" case: 65/65 valid, median error
   0.1–3.5%. Positive control unchanged (PASS ×3); all artifacts still rejected.

**Guardrail prompt check (CPU, the exact text guardrail):** 1/19 design
prompts is blocked — g = 25 ("...violent rapid acceleration downward"), a
false positive: the blocklist fuzzy-matched "violet". Needs a user decision.

**Open (user):** (1) CogVideoX1.5 back to 81 frames? (2) The g = 25 prompt for
Cosmos: reword for all models, or record the cell as blocked? (3) Submit
`14_repilot_cosmos.sh`.

## 2026-10-17 — User decisions applied

1. CogVideoX1.5 reverted to its native 81 frames (`generators.py`). Projected
   main sweep ≈ 140 GPU-h + Cosmos.
2. g > 16 gravity prompt reworded for ALL models: "violent rapid acceleration
   downward" → "very rapid acceleration downward" (`prompts.py`; the only v1
   wording change). Verified on CPU with the exact Cosmos text guardrail:
   0/57 prompts blocked (default, terse and verbose variants).
3. The user is submitting `14_repilot_cosmos.sh`.

## 2026-10-17 — Cosmos re-pilot (job 426941): second device bug, fixed

Clip 1 generated (317 s) with the guardrail running, so the first fix works.
Clips 2–12 failed: "index is on cpu, ... cuda:0" in the T5 text encoder.
Cause, checked in the installed source: `pipeline_cosmos2_video2world.py`
moves the safety checker to CPU after every check (lines 615, 790), and
`DiffusionPipeline.device` returns the first module of the SORTED component
names (`_get_signature_keys` returns `sorted(...)`), which is
`safety_checker`. So after the first call, inputs were created on CPU.
Fix: `generators._pin_execution_device` pins the Cosmos pipeline's execution
device to the GPU it was loaded on (single GPU, no offload); the guardrail is
untouched. Mechanism tested on CPU with a toy pipeline. Needs one more
re-pilot: `14_repilot_cosmos.sh` (resumes; retries the 11 errored clips).

## 2026-10-18 — Phase 3, step 4 DONE (Cosmos re-pilot job 426984)

Cosmos: 11/11 retried clips generated (~290 s/clip), no errors, guardrail on
and blocking nothing, camera shift 0. All 12 invalid on genuine output
problems (teleporting/swelling ball, vanishing slide ball, drifting ball with
specks), checked by frame inspection. Final per-model settings and costs are
in STEP4_REPORT.md: ≈ 164 GPU-h for the 304-clip text-channel sweep of all
9 models. Next: step 5 (main sweep jobs).

## 2026-10-18 — Phase 3, step 5: main sweep jobs written (waiting for user to submit)

**Done:** `physweep/runio.py` (per-shard files), `experiments/v2_analyze.py`,
task files + `20_sweep_{a100,h200}.sh` + `submit_sweep.sh` + `30_analyze.sh`.
Report: `results_v2/STEP5_REPORT.md`.
**Verified (CPU):** sharded dry run (3 concurrent shards, 304 records, resume
OK); task parsing; shards cover each design exactly once (3800 clips);
analysis on the simulator gives β ≈ 1 and request share 1.00, and API mode
matches the seeded run.
**Estimate:** ≈ 190 GPU-h (main 164 + API 27); < 15 GB disk.
**Open:** the user submits `submit_sweep.sh`; afterwards `30_analyze.sh`.

## 2026-10-21 — Phase 3, step 5 DONE: main sweep results

**Ran (user):** `submit_sweep.sh`: main 9 × 304 and API 7 × 152 clips, 0
errors. Measured 192.5 GPU-h.
**Done (me):** rescored all 3800 clips on CPU (16 parallel processes); ran
`v2_analyze.py` (+ the new `--confirmed-only` option); frame-checked the
extreme valid values (real behaviours: decelerating falls, energy-gaining
bounces).
**Headline:** no model faithful in-range (β CI ∋ 0 in 24/24 pairs). Noise
share significant in 14/22 pairs, scene in 6/22, request in 4/22; the same
picture on confirmed-only clips. API vs seeded β CIs overlap 16/16. Details
in `results_v2/STEP5_REPORT.md`.
**Next:** step 6, the frame-implied channel (E-C).

## 2026-10-21 — Phase 3, step 6: frame channel written (pilot not yet run)

**Done:** `conditioning.py` (neutral prompts, pair/prefix modes,
model-rate prefix rendering, `prefix_clip_frames`); `generators.py`
(per-model frame settings, `LTX2ConditionPipeline` conditions, simulator
pair/prefix stand-ins); `v2_run.py` (key-interval dt, prefix exclusion,
`key_frame_err_px`); `v2_rescore.py` (uses the stored dt and n_given); sweep
workers accept extra arguments; pilot task files. Report:
`results_v2/STEP6_REPORT.md`.
**Design decision (mine, stated in the report):** neutral prompt in the frame
channel, so θ enters only through the frames.
**Verified (CPU):** text, pair and prefix dry runs all 12/12 valid
(projectile and slide ≤ 3% error, ball within its known floor); 2 timing
bugs caught and fixed before any GPU run.
**Open:** the user submits the frame-channel pilot.

## 2026-10-28 — Pause for CVPR: storage plan, provenance, archive, restore kit

**User decisions:** pause with the step 6 pilot unfinished (it was never submitted); HF archive repo
private for now. No deletions, no upload, no git commands this session.
**Done:**
- Inventory of both filesystems: `STORAGE_PLAN.md` (hbku-research 96% full; ~579 GiB of this project
  can go: HF cache 546G, envs 22G, runs 10.6G; home 45G: DynamiCrafter 34G, v1 env 11G). Other projects
  only measured (fwf_data 590G, somw 288G, fwf_ckpts 127G).
- `code/experiments/reproduce_numbers.py` + `PROVENANCE.md` (generated): 622 numbers from `paper/main.tex`,
  `paper/appendix.tex` and the six step reports, each recomputed from archived files. 582 match,
  12 MISMATCH, 6 superseded, 11 qualitative, 9 unarchived, 2 external. Recreated the unsaved VERSION3
  Tier-0 analyses inside it (SDI, Holm, label-permutation null with rng seed 0, TOST, GPU-hours) and the
  seeded-vs-API valid-rate test (Fisher exact; the original test was not saved, it gives 5/21 as reported).
- Mismatches found (none changes a conclusion): main.tex's three plausibility correlations are attached
  to the wrong models (data: LTX 0.019, DC -0.164, CogVideoX 0.075); CogVideoX's scores are not "1 or 5"
  (11 clips scored 3); dispersion range 0.03–0.13 excludes the paper's own ±0.2; "μ̂≈1.80 across the whole
  grid" holds in-range only; appendix still has the old ω grid {0.5,1,8,12}; VLM time 0.17 h not 0.3 h;
  STEP1 46/65 → 45/65 (injection re-run for amendment 3) and 360 → 345; STEP5 label changes 0–11, Hunyuan
  median at g=25 3.65.
- Pinned every model: `generators.REVISIONS` (12 repos, each = the only cached snapshot = refs/main),
  passed as `revision=` to `from_pretrained`; `v2_run.py` records it in run_meta.
- `env/`: conda + pip lock files of physweep2, physweep2-cosmos, dynamicrafter_venv and the v1 env;
  `hf_snapshots.json` (commit + every file, size, blob id per repo); `weights_sha256.txt`; DynamiCrafter
  commit 859021927d8e and its patched `inference.py` (3 lines vs upstream, checked against GitHub).
- Copied the step 4–6 CPU dry runs from the session scratchpad to `results_v2/dryruns/` (they were only
  in /tmp); froze the v1 VLM-scoring file times in `provenance/v1_file_times.json`.
- Archive tooling `archive/` (layout, upload with `--upload` only, data restore, weights restore),
  `restore.sh`, `RESTORE.md`, `RESUME.md`, `archive/dataset_card.md` (license table from a fetched check:
  HunyuanVideo-1.5 bars showing outputs in EU/UK/KR; LTX-2 revenue clause unclear; DynamiCrafter weight
  repos carry Apache-2.0). START HERE + number rule added at the top of `CLAUDE.md`.
**Verified:**
- DynamiCrafter checkpoints' sha256 = HF LFS oids at the pinned commits; all 12 HF snapshots verify
  against the recorder; all three lock files resolve in a pip dry run (66/66, 84/84, 87/87).
- Staging build (symlinks, no upload): 5,574 files, 9.47 GB, manifest 12 min; snapshot tarball has no
  .env/external/results/caches.
- Restore test from staging into scratch (sample: all small files + LTX-2's 304 main-run videos): 1,945
  files sha256-verified, re-run skips all; `v2_rescore.py` on the restored videos gives a byte-identical
  `clips_rescored.jsonl`; `v2_analyze.py` on restored data byte-identical (4 files); the full number check
  on restored data gives an identical ledger (622 entries, same input hashes), also in a minimal
  conda helper env (11 s).
- Found and fixed while testing: system python3 has no ensurepip, so the restore uses conda envs; the
  old dynamicrafter_venv depends on the v1 env's Python (deleting one breaks the other).
**Not done (needs the user):** git commit/push; the HF upload (`archive/upload_to_hf.py --upload`), its
full-download verification, and every deletion group in `STORAGE_PLAN.md`.

## 2026-10-28 (evening): HF upload done; verification against HF

- The user ran `archive/upload_to_hf.py --upload` (an earlier attempt on panther-login was killed in its
  first seconds; nothing had been hashed or sent). upload_large_folder's cache records all 5,576 files
  (5,574 + README.md + MANIFEST.sha256) as committed: 5,105 LFS/Xet, 471 in git.
- The full download back (`restore_data.py --source hf`) stopped on HTTP 429: a free account allows 1,000
  API calls per 5 minutes and each file costs about one (one Xet read token per file). Fixed:
  `archive_lib.hf_retry` waits out a 429 (also when wrapped, as on a HEAD call) and resumes;
  `restore_data.py` pins the archive commit hash first, so a retry skips finished files without a request.
- New `archive/check_hf.py`: lists the repo (about 10 API calls) and compares every file with its local
  original: size, plus HF's sha256 for LFS/Xet files and the git blob id for files in git. Read-only.
  Tested offline against a listing built from the upload cache: clean listing matches 5,576/5,576;
  planted faults (missing, wrong sha256, wrong blob id, wrong size, extra file, changed local file) are
  all caught. `slurm/v2/40_archive_upload.sh` now runs upload → check_hf → full download → number check.
- `/export/hbku-research` free space fell from 476G (morning) to 293G; not from this work (staging is
  symlinks). Not investigated: other projects are on that filesystem.
**Not done (needs the user):** run `check_hf.py` and the full download/number check; git commit/push;
every deletion group in `STORAGE_PLAN.md`.
- Checked before deletion, without git commands: GitHub `ivc-revision` = local = `f14e1f9` (pushed 15:36;
  repo is public, `.env` not in that commit, all of `REVISION/env/` and the code in it); 8 archive files
  changed after it (6 edited, `check_hf.py` and `40_archive_upload.sh` new) still need a commit/push.
  `check_hf.py --no-rehash`: HF dataset private, commit bd83fb66, 5,576/5,576 files match the manifest.
  The user chose to skip the full download test. Added the 429'd partial download (`verify_restore.dl`)
  to group 1 and the staging folder to group 3.

## 2026-11-27: resumed after the CVPR pause

- Restore started on 10.4.64.27 (this is the shared server the envs were first built on; no SLURM here, and
  panther-login is not reachable over ssh, so GPU jobs are submitted by the user):
  data from HF (5,572 files), step-6 weights (319 GB), the three conda envs from the lock files, and the
  step-7 rater weights. Logs: `slurm/v2/logs/restore_*.log`.
- Fixed while restoring:
  - `restore_data.py`: snapshot_download(allow_patterns=<4,000 paths>) spent ~10 min per call in fnmatch
    (22 M pattern tests, Python 3.10 caches only 256 compiled patterns), and again after every 429 pause.
    Now downloads the exact file list with hf_hub_download, 8 at a time, each waiting out 429s itself.
  - `restore.sh`: `weights step7` (any step name) is passed as a step; the helper Python is physweep2 only
    once it can import huggingface_hub (a half-built physweep2 broke the step-7 download).
  - `20_sweep_a100.sh`, `20_sweep_h200.sh`: `HF_HUB_OFFLINE=1`, as RESTORE.md requires.
- Step 7 (plausibility rater, plan E-D), new:
  - Raters pinned and recorded in `env/hf_snapshots.json` with the new `restore_weights.py --record`
    (existing entries checked byte-identical after the rewrite): Qwen3-VL-30B-A3B-Instruct @ 9c4b90e1
    (62.2 GB, Apache-2.0) and v1's Qwen2.5-VL-7B-Instruct @ cc594898 (16.6 GB), re-run on the v2 clips for
    a like-for-like comparison. `restore_weights.py --step step7`.
  - `experiments/v2_rate_plausibility.py`: v1's prompt verbatim (self-check compares it with
    e3_plausibility_gap.py); frames decoded from the saved mp4, min(T,32) uniform even indices, long side
    448 px, real timestamps (Qwen3-VL via video_metadata, Qwen2.5-VL via fps); records the digit, the
    renormalized probabilities of "1".."5" and their expected value. Checked against the transformers
    4.57.6 source: Qwen3-VL samples 2 fps by default (4–12 frames for these clips), hence explicit frames.
  - `experiments/v2_plausibility_analysis.py`: per rater x model histogram, AUROC (valid vs not), rho with
    fit R^2, rho with relative parameter error on valid clips, rater agreement. Helpers unit-tested.
  - `slurm/v2/21_rate_a100.sh` (array 0 = Qwen3-VL-30B-A3B, 1 = Qwen2.5-VL-7B).
- Shaded-style ablation (plan step 2, review T3), new task files `shaded_a100.tasks`, `shaded_h200.tasks`:
  text channel, style "shaded", 4 scene x 2 noise seeds = 152 clips per model on the step-6 models, each
  clip paired with its main_text twin (same scene seed, noise seeds 1000/1001, request; checked in
  design.py). ~22 GPU-h estimated from the main sweep's per-clip times.
- LaTeX: no TeX on the server; `envs/tex` (conda-forge tectonic 0.17.0, user level) compiles the paper.
**Not done yet:** step-6 pilot and sweep, shaded ablation, step-7 rating (all wait for the downloads and
a GPU submission by the user); figures (step 10), dataset release (9), rewrite (11), verification (12).

## 2026-11-27 (evening) — step 7 done, step-6 pilot done, shaded ablation 3/4 models

- **Step 7** (job 482581): both raters scored all 9 × 304 main_text clips, 0 errors. Analysis
  `results_v2/main_text_plausibility.{json,md}`, write-up `results_v2/STEP7_REPORT.md`. The claim
  generalizes: Qwen3-VL-30B-A3B does not track parameter error on any of the 9 generators (Qwen2.5-VL-7B:
  2 weak exceptions), separates valid from invalid clips inconsistently (AUROC 0.31–0.70, below 0.5 for 3
  generators), and the two raters agree poorly (weighted κ −0.13 to 0.43).
- **Step-6 pilot** (jobs 482639, 482640), run `pilot_frame`, 12 clips per model, 0 errors, rescored. All
  four models reproduce the given frames (≤ 0.5 px, one 2.2 px prefix frame). New ideal-observer check on
  the inputs: the bouncing ball's first/last key frames carry no restitution information, so the ball is
  left out for the pair models in the main run. Readings and caveats (pair mode measures timing between
  fixed endpoints; Wan2.2's inserted bounce at g = 5) in `results_v2/STEP6_REPORT.md`, "Pilot on the GPU".
  Main-run task files written: `slurm/v2/frame_a100.tasks`, `frame_h200.tasks` (run `main_frame`, ≈ 41
  GPU-h).
- **Shaded ablation** (job 482644): Wan2.2-A14B, LTX-2, Cosmos done (152 clips each, 0 errors, rescored);
  the DynamiCrafter job (`shaded_a100.tasks`) has no log yet. New `experiments/v2_style_compare.py` pairs
  each shaded clip with its structured twin in main_text (McNemar on validity, β per style, θ̂ agreement on
  pairs valid in both); McNemar and Spearman checked against scipy. Result so far
  (`results_v2/shaded_text_vs_main_text.md`, `results_v2/shaded_text_analysis.md`): β's CI includes 0 for
  every model × system in both styles; shading lowers projectile validity for Cosmos (10 → 2 of 56,
  p = 0.008) and LTX-2 (43 → 31, p = 0.036); on pairs valid in both styles θ̂ stays seed-linked across
  styles for the projectile (ρ = 0.83 LTX-2, 0.58 Wan2.2).

## 2026-11-28 — shaded ablation complete, main frame run mostly done, step-10 figures

- Duplicate shaded DynamiCrafter job: 482641 and 483549 both ran `shaded_a100.tasks`; 483549 cancelled
  before it started (no log). 482641 finished, 152 clips, 0 errors.
- **Shaded ablation complete** (4 models; `results_v2/shaded_text_vs_main_text.md`, `shaded_text_analysis.md`):
  β's CI includes 0 for every model × system in both styles. Shading lowers validity in 4 of 12 cells,
  most for DynamiCrafter (slide 25 → 7 of 48, p < 0.001; projectile 28 → 15, p = 0.024), and for the
  Cosmos (10 → 2) and LTX-2 (43 → 31) projectile.
- **main_frame** (jobs 483547, 483548): Wan2.2 (208), LTX-2 (304) and Cosmos shard 0 done, 0 errors;
  Cosmos shards 1–2 and DynamiCrafter still running. Wan2.2 and LTX-2 rescored.
- New `experiments/v2_frame_analysis.py`: key-frame fidelity, frame vs. text channel (valid rate, β, ρ),
  pair-mode timing against physics and linear references along the fitted coordinate (height; distance
  along the slope), inserted bounces. Checked on the CPU dry run (simulator output: 0.2–0.6 px from the
  physics reference). First version compared 2-D positions; the model's horizontal motion (which carries no
  θ) then hid the comparison, so it now uses only the fitted coordinate.
- **Step 10 figures** (`results_v2/STEP10_REPORT.md`): `experiments/v2_figures.py` → `figures/fig_teaser`,
  `fig_scenes`, `fig_failures`, `fig_trackers` (.pdf/.png) and `figures/figures_manifest.json` (selection
  rules, clip ids, every printed number). New env `envs/fig` (matplotlib; lock in `env/fig.*`), so the
  pinned physweep2 env is unchanged. Finding while building the tracker figure: of the 5 valid clips (of
  1,007) where the two trackers disagree, 2 differ only in the frame where floor contact is detected (same
  window: 7.87 vs 7.68, 0.84 vs 0.84), 1 is two near-zero estimates, 2 are bouncing-ball clips with real
  peak-height differences.

## 2026-11-28 (morning) — Cosmos frame run done; frame channel carries θ for LTX-2; two sensitivity checks

- **Cosmos main_frame** shards 1–2 finished (304 clips, 0 errors), rescored (0 label changes). Valid: 10 of
  304 (all slides); projectile 0 of 112, ball 0 of 96. DynamiCrafter still running (147/208 at 08:57).
- **Frame channel, registered measurement** (LTX-2 and Wan2.2 complete): LTX-2 projectile (9-frame prefix)
  β = 0.92, clip CI [0.29, 1.46], sweep CI [0.23, 1.60], ρ = 0.54, on 56 of 112 valid clips; the same model
  in the text channel: β = −0.05 [−0.26, 0.15]. First cell in the study whose slope CI excludes 0. Valid rate
  falls with g (16/16 at g = 1.6, 3–6/16 at g ≥ 9.8). Wan2.2 slide (pair) β = 0.27 [0.10, 0.46], small;
  LTX-2 ball β = 0.28 clip CI [0.02, 0.54] but sweep CI [−0.02, 0.63], so not claimed.
- New: `v2_frame_analysis.py` reports a sweep-level CI (resampling whole (scene, noise) sweeps) next to the
  clip-level one; a slope is called nonzero only if both exclude 0. Either can be the wider one.
- New: `early_rebound` count (rule defined after seeing main_frame; changes no label). Many invalid_fit
  frame-channel projectile clips fall to 10–25 px above the drawn floor line and rebound without touching
  it; the fit window ends only at contact with the drawn floor, so it runs into the rebound. LTX-2: 48/112
  clips (43 of its 52 invalid_fit); Cosmos 77/112; Wan2.2 6/112; DynamiCrafter 0. Text channel: LTX-2 13,
  Cosmos 16, Wan2.2 8 of 112.
- **Lost-frame rule check** (`v2_lostframe_check.py`, new). `fit_theta` rejects a track lost in any frame and
  checks this before cutting at floor contact, so a ball lost after landing (leaves the frame, dips below
  the floor line) makes a clip invalid_fit although its fitted frames are clean. Restricting the check to
  the fitted frames, same stored tracks: main_text +4 valid (of 1,007), shaded_text +4 (of 220), none lost;
  212 and 50 clips move invalid_fit → invalid_shape (the shape check counts the same lost frames). Kept the
  registered rule; the paper must define invalid_fit as "no fit, R² < 0.8, or the object lost in some frame".
- **Scene-duration window** (`v2_window_sensitivity.py`, new, exploratory, defined after seeing main_frame):
  same rules, only frames up to t = 1 s (the rendered scene's length; pair clips: whole clip). Checked: pair
  clips reproduce the registered labels and θ̂ exactly. Text channel: all 18 main_text and 8 shaded pairs
  keep a β CI that includes 0, so the text null is not an artefact of long clips. Frame channel (blob-only
  preview, full run pending): Cosmos's projectile follows the prefix for the first second (median ĝ 0.56 →
  10.84 for g = 1.6 → 15), then the ball shrinks and fades, so no clip passes the registered checks.
- STEP7 numbers registered in `reproduce_numbers.py` (`build_reports_v2`).

## 2026-11-28 (midday) — frame run complete; frame figure; figure reference sheet

- DynamiCrafter frame job (483547) finished: `main_frame` complete, 1,024 clips, 0 errors, all rescored
  (0 label changes for Cosmos and DynamiCrafter). Final analyses written: `main_frame_analysis.md`,
  `main_frame_frame.md`, `lostframe_check.md`, `window_sensitivity.md` (all three runs). Results and readings
  in `STEP6_REPORT.md`, "Main run complete". Headline unchanged from the morning: LTX-2 projectile frame
  β = 0.92, both CIs exclude 0; DynamiCrafter adds no nonzero slope (projectile −0.11, slide −0.53).
- `figures/fig_frame` built (`v2_figures.py frame`); caption in `STEP10_REPORT.md`.
- Figure reference sheet (user request): `figure_refs/` (gitignored: PDFs and crops of other authors'
  figures). 28 papers verified against OpenAlex/arXiv, 462 figures cropped with captions and pages, typed
  (keyword rules + 197 hand corrections), `figure_refs.pdf` (342 pages), `sources.csv`, `notes.md` (strongest
  figures per type and how to map them onto ours), rebuild scripts in `figure_refs/tools/`. EatSense (IVC)
  replaced by FRoundation (IVC 2025): its repository is behind a bot challenge and it has no arXiv copy.
- Bibliography item for step 11: Morpheus (arXiv 2504.02918) has a new title in its latest version
  ("Evaluating Newtonian Mechanics in Video Generative Models with Real Physical Systems"); our entry has the
  v1 title and no arXiv ID.
- Corrections found while registering the step-6 numbers (2026-11-28, afternoon), fixed in STEP6_REPORT.md:
  the pair key frames of the bouncing ball are identical only for e = 0.2–0.6 (not 0.2–0.8; 0.2–7.3 px
  differences above, not monotone); the pilot Wan2.2 g = 15 profile is 1.2 px from physics (2.1 px was a 2-D
  comparison); LTX-2's frame-channel rebounds stop a median 5.7 px above the floor line (not "10–25 px", which
  the morning entry above also says).

## 2026-11-28 (afternoon) — step-6, step-7 and step-10 numbers registered; PROVENANCE.md regenerated

- `reproduce_numbers.py`: `build_reports_v2` (STEP7, 35 entries) and `build_frame_reports` (STEP6 pilot and main
  run, STEP10 frame caption, 158 entries). Sources: run records (counts, θ̂, key-frame errors, timings,
  rebound heights), `physweep.conditioning` (gate-2 ideal observer, means over scene seeds 0–3), archived
  analysis outputs (`main_frame_frame.json`, `main_frame_analysis.json`, `lostframe_check.json`) and the
  per-clip window records (`window_sensitivity_clips.jsonl`). Check: 815 entries, 775 match, the same 12
  MISMATCH as before (all in main.tex/appendix.tex/STEP1/STEP5, fixed during the rewrite); none of the new
  entries has a warning. `PROVENANCE.md` regenerated with `--write-md` (only new rows, the status counts and
  the registry's own hash changed).
- Registering found four errors in STEP6_REPORT.md, corrected there with the old value stated: the ball's
  pair key frames (identical for e = 0.2–0.6 only), the pilot Wan2.2 profile (1.2 px, not 2.1), the
  rebound height (median 5.7 px, not "10–25 px"), and Cosmos's prefix difference (1.4 px as a mean over
  scene seeds; 1.5 px was seed 0 alone).

## 2026-11-28 (afternoon) — step 11 started: first IVC draft

- New `paper_ivc/` (the WACV `paper/` is untouched): `main.tex` (elsarticle preprint, elsarticle-num, 28 pages,
  compiles with tectonic, no undefined references), `refs.bib`, `highlights.txt`, generated `tables/`, README
  with open items. Structure: introduction (problem, three measurement problems, findings, contributions),
  related work, problem and metrics (faithfulness, β/ρ/PRE/EG, request/scene/noise decomposition), protocol
  (systems, two channels, crossed design, recovery, validity layer), validation (positive control, artifact
  injection, two trackers, rule sensitivity), setup, results (validity, text channel, decomposition, seed-free
  tier, scene style, frame channel, raters), discussion and limitations, conclusion, declarations, appendices.
- New `code/experiments/v2_paper_tables.py`: every results table is generated from the archived JSON outputs.
- Bibliography: three placeholder author lists filled from the arXiv API; `newtonianreal2026` was the same
  paper as `zhang2025morpheus` (arXiv 2504.02918, cited twice in the WACV paper); merged under the current
  title and author order. New: VBench++, CoTracker3, WorldModelBench, Physion-Eval, CRONOS, PhysGen, PAC-NeRF,
  LTX-2, HunyuanVideo 1.5, Qwen3-VL (IDs and authors from arXiv, venues from OpenAlex).
- Not reported in any step report before, now in the draft: in the seed-free tier one slope interval excludes
  zero (HunyuanVideo-1.5 slide, 0.27 [0.06, 0.50]). The decomposition's repeated-draw accuracy (±0.05/±0.14 in
  STEP3) is not cited because that test was never saved.
- IVC Guide for Authors: not readable by automated fetch (403); Elsevier general conventions used.

## 2026-11-29 — figure display upgrade; photo-scene check built and validated on CPU (no GPU job yet)

Asked: our frames look weak next to other papers; how much work to look like them; user chose "better display
now + a realistic-scene check (projectile, the shaded ablation's four models + LTX-2 frame channel), CPU parts
first, nothing submitted before review".

- Display (Level 0): `v2_figure_options.py` strobes now fade earlier positions (median background, opacity
  0.2 → 1) instead of the per-pixel minimum that merged the ball into a dark stick, and `show_clip` draws the
  generator's own resolution in analysis coordinates (overlays and crops unchanged). All 36 options rebuilt
  (`figures/options/figure_options.pdf`). Comparison sheet with four reference papers:
  `figures/options/display_compare.png`.
- Photo scenes (`physweep/photo.py`, style "photo", projectile only): same trajectory, ball size, floor row and
  px/m as the structured scenes; 4 rooms (CC0 Poly Haven wall + floor photos tiled at real size, provenance in
  `physweep/configs/photo_assets.json`, downloader `experiments/v2_photo_assets.py`, files in
  `$BASE/assets/photo`), shaded blue ball, floor and wall shadows, rendered at 1536 × 768 and Lanczos-scaled to
  each model's canvas. Two textures were swapped before any clip existed (blue-painted brick; a plaster wall
  with visible tile repetition over a brown "concrete" floor).
- Validity amendment 4 (photo only): colour mask (hue 190–265°, S ≥ 0.40, V ≥ 0.12); every other rule unchanged.
  CoTracker3 tracks colour frames from the colour mask's frame-0 centroid. Photo prompts change only the scene
  words. `v2_run.py`, `v2_rescore.py`, `generators.to_canvas/to_analysis_rgb`, `prompts.py`, `conditioning.py`,
  `render.py` (dispatch), `track.py` (colour option) extended; old paths unchanged: all 645 rows of
  `positive_control.json` reproduce exactly. Also fixed: `v2_run.py` imported torch for `simulator_prefix` and
  `simulator_pair` (only `simulator` was exempt), which fails on a CPU-only node.
- Positive control (`experiments/v2_photo_control.py` → `results_v2/photo_control.json`): 144 clips through
  each model's canvas and an MP4 round trip, all valid, in-range PRE 0.0016, slope 0.9969 (0.3 % low, CI
  excludes 1; structured control has no offset), floor row exact, no stray mask pixels. Injection: duplicate,
  camera drift and fading ball are all rejected; a still ball is valid and flagged static.
- Plan and pre-committed reading rules: `results_v2/PHOTO_CHECK.md`. Task files: `slurm/v2/photo_pilot_*.tasks`
  (28 clips per model, ~4.2 GPU-h) and `photo_*.tasks` (main, ~12.8 GPU-h more); `submit_sweep.sh photo_pilot`
  / `photo`. Not submitted.
- Registry: `build_photo_reports()` in `reproduce_numbers.py` (PHOTO_CHECK.md numbers); photo files added to
  CODE_FILES.

## 2026-11-29 (later) — photo pilot 1 checked; amendment 5 (prompt wording); pilot to be redone

Pilot 1 (jobs 484640 A100, 484641 H200, submitted by the user) finished all five rows, 28 clips each, with no
generation error. Frames inspected (last frame of every clip; five frames plus the colour mask at g = 9.8). No
slope, ρ or PRE computed. The old photo prompt said "a large blue rubber ball"; the image shows a small ball, and
the models followed the word: Wan2.2-A14B dropped a frame-filling ball into 27/28 clips (1/28 valid, against
28/28 for its structured twins); DynamiCrafter added a second, larger ball in every room-1 clip; Cosmos brought
in a large ball on a string in four clips. The colour mask behaved as designed. LTX-2 (text) froze the ball in
all 14 room-0/room-2 clips; DynamiCrafter placed the ball ~31 px from its given position in frame 0 (2 px on the
structured twins). Full table and notes: `results_v2/PHOTO_CHECK.md`, "Amendment 5".

- Amendment 5 (user approved): photo prompts now "a blue ball falling in a room …, realistic video" and "a blue
  ball moving under gravity in a room, realistic video" (`prompts.photo_gravity_prompt`,
  `conditioning.PHOTO_NEUTRAL_PROMPTS`); only the colour and scene words differ from the structured prompts.
  Simulator dry run (text and frame, CPU, scratch) writes the new prompt.
- Pilot-1 clips moved (user approved): `runs/photo_text` → `runs/photo_text_pilot1`, `runs/photo_frame` →
  `runs/photo_frame_pilot1` (nothing deleted; 5 × 28 rows and videos). Kept only as the record for amendment 5.
- Found while checking: the `static` flag measures displacement only on frames where the ball is found, so a
  ball that vanishes after frame 0 is flagged static (one LTX-2 clip; its label is invalid_fit either way). Not
  changed; "frozen" in PHOTO_CHECK.md also requires the ball in every frame.
- Registry: `build_photo_pilot1()` in `reproduce_numbers.py` (amendment-5 numbers from the archived pilot-1 rows
  and their structured twins).
- Next: `bash slurm/v2/submit_sweep.sh photo_pilot` again (same task files, ~4.2 GPU-h), check it, then
  `submit_sweep.sh photo`.

## 2026-11-29 (evening) — photo pilot 2 checked; main photo run cleared

Pilot 2 (jobs 484847 A100, 484848 H200; amended prompt in every record): 140 clips, no generation error. Valid:
DynamiCrafter 6/28, Wan2.2-A14B 21/28 (1/28 in pilot 1), LTX-2 text 5/28, Cosmos 4/28, LTX-2 frame 14/28. The giant
ball is gone. Remaining failures are model behaviour seen in the frames: DynamiCrafter adds or enlarges balls,
LTX-2 (text) freezes or loses the ball, Cosmos keeps it near its start with blue specks on textured walls. One
measurement interaction: Wan2.2's room-3 landings roll onto the perspective floor below the floor line, where
the mask ignores pixels, so 5 clips fail the size check although their flights fit (R² ≥ 0.99). Decided before
the main run (`PHOTO_CHECK.md`, "Pilot 2"): no further amendment; a fit-window shape check is reported as a
sensitivity; all five rows run in full. No slope, ρ or PRE computed. Registry: `build_photo_pilot2()`.
Next: `bash slurm/v2/submit_sweep.sh photo` (~12.8 GPU-h).

## 2026-11-30 — photo-scene check: main run analysed (T3 answered)

Jobs 485259/485260 (user-submitted): 5 rows × 112 clips, no error, amended prompt throughout. Rescored (4 of 560
labels change at a threshold edge). Analysed exactly as fixed in `PHOTO_CHECK.md`; results in its new "Results"
section. Text channel on photo scenes: every in-range slope interval (clip and sweep) contains 0 and excludes 1
for DynamiCrafter (0.27 [−0.34, 0.88]), Wan2.2-A14B (0.06 [−0.08, 0.21]) and LTX-2 (−0.07 [−0.58, 0.39]);
Cosmos is 23/112 valid (< 25 %), so only its rate is reported. Valid rates fall for DynamiCrafter (67 → 38) and
LTX-2 (72 → 34), McNemar p < 0.001. Frame channel (LTX-2): β = 1.75 [0.59, 2.79], sweep [0.03, 3.09], both
exclude 0: the channel finding holds on photo scenes (direction, not size). Fit-window shape sensitivity
changes no reading.

- New: `experiments/v2_photo_sweep.py` (sweep CIs, photo rows and structured twins → `photo_sweep_ci.json`),
  `experiments/v2_photo_window.py` (fit-window shape sensitivity → `photo_window_sensitivity.json`).
- Fixed: `v2_style_compare.py` printed "shaded" as the style name for any run; the markdown now takes the style
  from the run name (JSON keys unchanged; `shaded_text_vs_main_text.md` regenerates byte-identical).
- Registry: `build_photo_results()`.

## 2026-12-01 — photo-scene check written into paper_ivc

Sec. 7.3 "Photographed rooms" (text channel: null holds for the three readable generators; Cosmos below the 25 %
floor; validity falls for DynamiCrafter and LTX-2; frame channel: LTX-2 slope still above 0, direction not
size), Table 6 (`tab_photo()`, generated), Figure 6 (`fig_photo`, rooms, three Wan2.2 photo clips, medians), and
short changes in the abstract, introduction, Sec. 4.1, validity layer, positive control, runs paragraph,
limitations and conclusion. Compiles with tectonic (30 pages; the two overfull-box warnings predate this).
Corrected while writing: photo GPU time follows the draft's convention (generation + model load): 18.6 h for
the photo runs and 5.6 h for the discarded pilot 1, not the generation-only 18.1 and 4.5 first drafted.
`v2_style_compare.py --run photo_frame --base main_frame` added the frame row's paired test (56 → 38 valid,
p = 0.008). Registry: `build_ivc_photo()` (first registered lines of paper_ivc/main.tex).

## 2026-12-01 — paper_ivc: appendices B and D written, Table 7 restructured, every number registered

- Appendix B (variance decomposition): LMG shares, chance correction, permutation and bootstrap settings,
  confounding flag, and the synthetic self-test (new generated Table B.9). The text states that the self-test
  criterion and the chance correction were set after a first self-test run (LOG step 3), not before.
- Appendix D (generator settings): how inputs are fitted to each canvas, revisions and DynamiCrafter commits,
  negative prompt, frame-rate source; generated tables of sampling settings (D.10) and the verbatim prompts (D.11,
  grouped by template). HunyuanVideo-1.5 takes guidance from its repository's guider config (6.0 at 5a700ee8;
  fetched from the public repo since the weights are deleted locally), recorded in `v2_paper_tables.py`.
- Table 7 (frame vs text channel) restructured: one heading line per model and system, five columns, normal
  size. `array` package added to the preamble (ragged-right table columns).
- Registry: `build_ivc_main()` registers every number in `paper_ivc/main.tex` outside the photo lines (286 IVC
  entries in total: 283 match, 1 external, 2 qualitative). Compiles with tectonic, 35 pages, only the two
  pre-existing overfull-box warnings.

## 2026-12-01 (later) — authors, Appendix C proof, step-report slips, highlights

- Authors entered in `paper_ivc/main.tex`: Rasul Khanbayov, Hasan Kurban (affiliations, corresponding author and
  CRediT roles still open; elsarticle does not accept \todo inside \affiliation, so the placeholder is plain text).
- Appendix C: full proposition and proof. (i)-(iii) adapted from the WACV appendix Sec. S3 without the PRI /
  leave-one-out selection-rule parts the IVC draft does not use; new part (iv) derives the population LMG shares
  under the seed-conditional model (noise share sigma_c^2 / (sigma_c^2 + sigma_eps^2), request share 0), which
  is what links the proposition to the decomposition. Sign-off by the authors still open.
- Fixed in the draft: seven `Appendix~\ref{...}` printed "Appendix Appendix X" (elsarticle's \ref already
  includes the word); now `\ref{...}`.
- STEP1/STEP5 reports: the four registered slips corrected (45/65, 345, 0–11, 3.65), with correction notes at the
  end of each report; registry entries updated, so the known mismatches drop from 12 to 8 (all in `paper/`).
- Highlights: bullet 3 now mentions the photographed-room check (84 characters).

## 2026-12-03 — paper_ivc: shared affiliation

Both authors: College of Science and Engineering, Hamad Bin Khalifa University, Doha, Qatar (one shared
\affiliation). Corresponding author and CRediT roles still open.

Same day: corresponding author Rasul Khanbayov (\corref/\ead); CRediT roles as given by the authors (written with
CRediT's official role names); competing interests: none (Elsevier standard wording); funding: no specific grant
(Elsevier standard wording); no acknowledgements section.

## 2026-12-03 — AI declaration confirmed; Appendix C proposition checked

- AI-use declaration: wording confirmed by the authors; TODO marker removed, text unchanged.
- Appendix C, at the authors' request ("do 2"): every step of (i)-(iv) re-derived; one condition made explicit
  in the check: (iv) needs the conditional mean given each factor set to be additive in those factors, which holds
  because it is c(z) or a constant. Numerical check `experiments/v2_prop_check.py` -> `results_v2/prop_check.json`:
  crossed 7 x 4 x 4 design, r = 1, 10, 100 clips per cell, 20 repetitions, seed-locked and pure-noise cases;
  slope, intercept and implied default (minus mean c), leave-one-value-out R^2 and the uncorrected LMG shares all
  reach their limits (within 0.02 at r = 100, closer than at r = 1). At r = 1 the uncorrected shares sit
  0.01-0.05 above their limits by chance, the bias Appendix B's correction addresses. TODO removed.

## 2026-12-03 — Figure 2 (pipeline) from option P1

The placeholder box is replaced by `figures/fig_pipeline.pdf` (`fig_pipeline` in `v2_figures.py`), built on option
P1 of `v2_figure_options.py`: seven stage bands (request, renderer, generator, tracker, validity, fit, metrics),
each with a real image or plot of the teaser's g = 1.6 clip (Wan2.2-I2V-A14B, scene seed 0, noise seed 1000).
Changed from P1: both conditioning channels named, scene seed and noise seed shown at the renderer and generator,
the validity list follows the paper's checks (P1 listed "moving", which applies to the bouncing ball only), and the
metrics band names the variance shares. Caption extended; its clip claim registered (`build_ivc_main`).
The PaperBanana prompt (`figure2_paperbanana_prompt.md`) is kept in case a drawn diagram is preferred.

## 2026-12-03 — all seven figures restyled after three reference papers

At the authors' request ("do exactly like them"), the seven figures of `paper_ivc/` were redrawn in the style of
PhysResponse, Motion Without State and "Objects in Generated Videos Are Slower Than They Appear" (local copies in
`figure_refs/pdfs/` and the scratchpad). Code: `code/experiments/v2_figures.py` only; data and selection rules
unchanged. House style: STIX serif, bold-italic panel letters with a title, one colour and marker per generator
(`MSTYLE`, the same in every figure), light-to-dark faded strobes, badges inside images (request dark, recovered
value gold), pill tags for rows, italic labels written on reference lines, grey in-range band.

- Figure 1 (teaser): new top row = the request read literally (the first frame's ball dropped from rest under g,
  40 px per m), bottom row = the generated clip, both at eight equal times over 0.71 s (time to the floor under
  9.8). Physics reaches the floor at 1.77 / 0.71 / 0.45 s, the generated ball at 1.81 / 1.25 / 1.31 s.
- Figure 2 (pipeline): four numbered panels (PhysResponse Fig. 3 layout) replacing the seven bands; shows
  1,007 of 2,736 valid and the chance-corrected shares for Wan2.2-I2V-A14B / projectile.
- Figure 3 (scenes): simulator clips as strobes with dashed paths; bouncing-ball panels get a height-vs-time inset
  (its drop is 15 px, so the strobe alone is unreadable).
- Figures 4-7 (trackers, failures, photo, frame): same content, new style; failures now full width; frame (c, d)
  label the physics and constant-speed lines on the lines; frame (a) adds the simulator's own 1 s path.
- Manifest (`figures/figures_manifest.json`): every existing value unchanged (checked by diff); new keys
  teaser.{window_s, snapshot_times_s, others_range, clips[].floor_time_*}, pipeline.{n_clips_text, n_valid_text,
  shares_corrected_wan_projectile}.
- Captions of all seven figures rewritten to describe the new panels; registry anchors updated and the new
  caption numbers registered (physics floor times recomputed from the renderer constants, not read from the
  manifest). `PROVENANCE.md` regenerated.
- Note: figures are drawn at 7.0 in (the two-column journal width); in the 12pt preprint layout (text width
  5.6 in) they print at 80%, so the smallest labels are about 5 pt.

## 2026-12-03 (later) — all seven figures redrawn after the six closest papers

The authors asked for the figures to be redone after the closest published work. Six papers were chosen and
approved: Motion Without State, Physics-IQ, Kang et al. 2025, PhysResponse, "Objects in Generated Videos Are
Slower Than They Appear" and PhyParam. Every figure of each paper was rendered and its style described; in the
end no figure of ours copies PhyParam. A mapping (one reference figure per figure of ours) was approved. Side-by-side previews (ours
next to the reference) were made in `code/preview3/`, and the authors approved all seven ("apply all").
None of these papers was added to `refs.bib` or the paper; they are named only in code comments.

- Mapping (from the section comments in `code/experiments/v2_figures.py`):
  - teaser: Motion Without State Fig. 1 (clips) and Fig. 3 (plot)
  - pipeline: Physics-IQ Fig. 2
  - scenes: Kang et al. Fig. 2
  - trackers: PhysResponse Fig. 6
  - failures: PhysResponse Fig. 7
  - photo: Objects Slower Figs. 15/3 (tiles) and Fig. 2 (plot)
  - frame: Kang et al. Fig. 10 (clips) and Motion Without State Fig. 3 (plots)
- Figure width: all figures are now drawn at 5.6 in, the preprint text width. The earlier 7.0 in drawing printed
  at 80% (see the previous entry).
- Data and selection: unchanged. Every printed number and every count word ("nine generators", "seven values",
  "five frames") now comes from the data and is written to the manifest.
- New manifest keys:
  - teaser: `others_n`, `others_excluded`, `others_excluded_spread`. The call-out's excluded model is now
    chosen by a rule (the largest spread of medians; `selection_rules.teaser_callout`), not by name. That
    model is HunyuanVideo-1.5 (spread 8.37); the other eight stay between −1.06 and 0.88.
  - pipeline: `grid`, `n_models`, `n_given_frame_channel` [5, 9], `sim_end_s` 0.9583.
  - scenes: `frame_rate`, `n_frames`, `times_s`, `frames_shown`, `crop_zoom`.
  - `selection_rules.failure_reference`.
- Correction found while porting:
  - The pipeline label said the frame channel gives "5 or 9" frames, but pair mode gives a second key frame
    instead. The label now reads "Given frames (frame channel)", and the caption says "a second key frame, or
    the first 5 or 9 frames".
  - The scenes caption said "nine" frames; the redrawn figure shows five equal times from 0 to 0.96 s (24
    frames at 24 fps, last frame at 0.96 s, not 1 s).
- Code fix: `v2_figure_options.py` imports `v2_figures` and sets its own rcParams (160 dpi, 8 pt). v2_figures
  now imports it lazily through `options()`, which re-applies the house `STYLE`. Before this fix, the PNGs of
  the pipeline and scenes figures came out at 160 dpi.
- Checks:
  - The rendered teaser, trackers, failures, photo and frame figures are pixel-identical to the approved
    previews.
  - The pipeline and scenes figures differ only in the corrected labels, checked by eye.
- Captions: all seven rewritten.
- Registry:
  - Anchors were updated in place.
  - The new caption numbers were appended at the end of `build_ivc_main()`, so existing `ivc:` ids are kept.
  - The 0.96 s value is recomputed from the renderer, with a manifest cross-check.
  - LTX-2's 0.92 is recomputed from the frame-channel fan, with a manifest cross-check.
  - One new check ("1.6 to 25") first failed on a bug in the check itself: `theta_grid` returns
    (value, split) pairs. It was fixed to compare the values.
  - `PROVENANCE.md` was regenerated: 1,379 entries, 1,335 match. All `ivc:` entries pass. The only MISMATCHes are
    the same 8 known ones in the WACV `paper/`.
- `paper_ivc/main.pdf` rebuilt: 37 pages, no undefined references; the two overfull boxes (lines 65 and 410)
  existed before.
- Backups of the previous figures, manifest, `v2_figures.py`, `main.tex` and `reproduce_numbers.py` are in the
  session scratchpad (`backup_figures_before_port/`); they are lost on reboot. Git holds the committed versions.

## 2026-12-04 — guide check, references, release builder

- Checked `paper_ivc/` against the IVC guide (`4-ICLR/guidelines_ivc.txt`) and fixed:
  - Appendix tables and figures are now numbered per appendix (Table B.1, D.1, D.2, E.1), as Elsevier asks.
  - US spelling: grey → gray (3), colour → color (2), centre → center (1).
  - The abstract is shortened from 269 to 246 words (the guide allows at most 250). Its numbers are unchanged.
  - The main text is about 5.5k words, inside the 4,500–7,500 range.
- Still needed for submission (in `paper_ivc/README.md`): a graphical abstract (required), the affiliation's
  postal address, a link to the research data, figures uploaded as separate files, and the declarations form.
- Related work: five uncited close papers added: PhysResponse (positioned in its own passage: prompted g,
  friction or speed, a single sampling seed, no validity layer), PhysicsLENS, SCENARIO, Principia and Motion
  Without State. Their five entries in `refs.bib` use arXiv metadata and the preprint DOI.
- References (an agent's sweep of every arXiv-only cited entry; every venue checked on the proceedings page,
  PhysChoreo on its Crossref record only):
  - Nine are now cited as their published versions, with the published author lists:
    - Kang et al. and PhyGenBench (ICML 2025);
    - Morpheus and Embodied World (ICML 2026);
    - CoTracker and DynamiCrafter (ECCV 2024);
    - CoTracker3 (ICCV 2025);
    - CogVideoX (ICLR 2025);
    - PhysChoreo (ECCV 2026).
  - WorldModelBench names the NeurIPS Datasets and Benchmarks Track.
  - `elsarticle-num` lower-cases titles, so model and benchmark names are braced (LTX-Video, Qwen2.5-VL, …).
  - 15 cited entries have no published version yet.
  - The Sora report (the only web reference) now has its current URL and "Accessed 4 December 2026", as the
    guide asks for web references.
- `paper_ivc/README.md`: the figure width now reads 5.6 in (was 7.0 in), and the guide check and reference
  updates are recorded.
- Licences, read at the pinned revisions:
  - HunyuanVideo-1.5: the licence excludes the EU, the UK and South Korea, and §5(c) forbids using or
    displaying outputs outside the licensed territory. Its frames appear in Fig. 5 (failures) and Fig. 4
    (trackers).
  - LTX-2: entities with at least $10M annual revenue (including affiliates) need a paid licence to use the
    model, and outputs must be disclosed as machine-generated. LTX-2 frames appear in Figs. 4 and 7 (frame
    channel).
- Release builder for step 9 (`archive/release_to_hf.py`, card template `archive/release_card.md`):
  - It builds a staging folder of symlinks to the six paper runs (5,992 clip records), `results_v2` (without
    step reports and dry runs), the code (without `preview3`), the lock files, the pinned model revisions and
    the photo textures, plus a generated dataset card and `MANIFEST.sha256`.
  - Videos of HunyuanVideo-1.5 and LTX-2 are held back by default; their records are included.
  - Two cluster default paths in the released code are rewritten in the staged copy.
  - The build stops if a staged text file contains the account name, a cluster path or a token.
  - Build-only test, nothing uploaded:
    - Staging: 4,567 files, 18.5 GB (4,400 videos), at `$BASE/hf_release_staging`.
    - Records: 5,992 clips in 29 run/model folders.
    - The private-string scan was clean.
  - A bug found in the test and fixed: the manifest hashed the original of the two rewritten code files, not the
    staged copy. The builder now hashes the staged files. `--refresh-card` rewrites the card and re-hashes those
    lines without re-hashing 18 GB.
  - After the fix, all 167 non-video files and a sample of videos pass `sha256sum -c`.
  - The upload commands are for the authors to run.
- `code/preview3/` stays (authors' decision).
- Registry: anchors updated for the abstract and spelling lines. `PROVENANCE.md` regenerated: 1,379 entries,
  1,335 match, all `ivc:` entries pass, and only the 8 known MISMATCHes in the WACV `paper/` remain.
  `paper_ivc/main.pdf` rebuilt: 38 pages, no undefined references, the same two overfull boxes (lines 64, 425).

## 2026-12-04 (later) — HunyuanVideo-1.5 frames removed from the figures (authors: "okay fix")

- Why: the Tencent Hunyuan Community License does not cover the EU, the UK or South Korea, and §5(c) forbids
  displaying outputs outside that territory. A journal paper is read there, so no figure may show its frames.
- `v2_figures.py`: new `NO_FRAMES = {"hunyuan15_i2v"}` and selection rule `no_frames`.
  - Fig. 5 (failures): models in `NO_FRAMES` are never picked. The extra-objects example is now DynamiCrafter,
    inclined slide, μ = 0.2, up to six objects in a frame (clip 892d31453914; was HunyuanVideo-1.5, seven). The
    other four examples are unchanged.
  - Fig. 4 (trackers): all five disagreeing clips are still shown. HunyuanVideo-1.5's tracks are drawn on our own
    input frame (labelled "input frame") instead of its generated frames. The input frame's ball sits within
    0.5 px of both tracks' first point. The manifest records `background` for every clip.
- `main.tex`: both captions say so; the limitations sentence replaces the TODO: its license does not cover the
  EU, the UK or South Korea, no figure shows its frames, its videos are left out of the data release, and its
  numbers are reported like every other generator's.
- Release builder: the card now gives the reason each model's videos are held back (HunyuanVideo-1.5: licence
  territory; LTX-2: confirming with the licensor). `--refresh-card` now re-stages and re-hashes every file except
  the videos (4 s), so code edits reach the staging without re-hashing 18 GB. All 167 non-video files pass
  `sha256sum -c`; the private-string scan is clean.
- Fixed a slip from earlier today: the Sora URL ran 90 pt into the margin of the references; URLs now break at
  hyphens (one preamble line).
- Registry: the Fig. 5 entry (same id) now checks "six" for the DynamiCrafter clip; four claim checks appended at
  the end of `build_ivc_main` (so no other id moves): tracker background, no HunyuanVideo-1.5 clip in Fig. 5, no
  figure shows its generated frames, and its videos are in the builder's default hold list.
- LTX-2 is unchanged: its frames stay in Figs. 4 and 7 and its videos stay held back until the HBKU office and
  Lightricks answer.
- Backups of every changed file: scratchpad `before_hunyuan/` (session-only).
- Result: `PROVENANCE.md` regenerated: 1,383 entries, 1,339 match, no errors, all `ivc:` entries pass, only the 8
  known MISMATCHes in the WACV `paper/`. `paper_ivc/main.pdf` rebuilt: 38 pages, no undefined references, the
  URL overflow gone, the same two small overfull boxes (2.6 and 3.9 pt). Staging refreshed after the registry
  edit; all non-video files pass `sha256sum -c`.

## 2026-12-05 — LTX-2 frames removed from the figures too (authors: "no, remove it as well")

- The authors chose not to write to Lightricks or the HBKU office and to treat LTX-2 like HunyuanVideo-1.5, as a
  precaution: no figure shows its generated frames, its videos are not released, its numbers stay.
- `v2_figures.py`: `NO_FRAMES = {"hunyuan15_i2v", "ltx2"}`; rule `no_frames` extended.
  - Fig. 4: the LTX-2 slide clip's tracks are drawn on our input frame, as for HunyuanVideo-1.5. The "input frame"
    label moved to the right, clear of the tracks.
  - Fig. 7(a): LTX-2 stays the subject (the frame channel's one faithful model). The bottom row is drawn by our
    renderer at the ball positions tracked in each clip (row label "generated, tracked"); the given-frame shading
    still uses the clip's own frame indices. The manifest records `generated_row: redrawn_from_track`.
  - Fig. 5: unchanged (no LTX-2 clip was picked).
- `main.tex`: Fig. 4 and Fig. 5 captions name both models; Fig. 7's caption says the bottom row is redrawn; the
  limitations add "As a precaution, LTX-2 is treated the same way. The numbers of both are reported like those of
  every other generator."
- Release card: LTX-2's reason now reads "withheld as a precaution regarding its licence terms" (no longer says
  we are asking the licensor). Staging refreshed; non-video files verified.
- Registry: the two caption checks now cover both models (same ids); two claim checks appended after the last
  existing entry (LTX-2 treated the same way; Fig. 7 bottom row redrawn).
- Open, not asked: whether HBKU may use LTX-2 at all without a paid licence (the revenue clause). Removing frames
  does not answer that question.
- Backups: scratchpad `before_ltx2/` (session-only).
- Result: `PROVENANCE.md` regenerated: 1,385 entries, 1,341 match, no errors, all `ivc:` entries pass, only the 8
  known MISMATCHes in the WACV `paper/`. `paper_ivc/main.pdf` rebuilt: 38 pages, no undefined references.

## 2026-12-05 (later) — graphical abstract, postal address, cover letter

- Graphical abstract (IVC requires one): `fig_graphical` in `v2_figures.py` writes
  `figures/graphical_abstract.{pdf,png,tif}`, 13 x 6 cm, 3071 x 1417 px at 600 dpi (IVC: at least 1328 px wide,
  readable at 13 cm; TIFF/EPS/PDF preferred). Three panels:
  1. the input frame and the two ways of asking (text, frames). The quoted words "…acceleration 25.0 meters per
     second squared…" are asserted to be in the shown clip's own prompt;
  2. physics vs generated strobe for the teaser's Wan2.2-I2V-A14B clip (765150c12cf2) at g = 25, recovered 0.17;
  3. the teaser medians of the nine text-channel models and LTX-2's frame-channel medians (beta = 0.92).
  All values are read from the `teaser` and `frame` manifest entries; the manifest gets a `graphical` key. It
  asserts that the shown clip's model is not in `NO_FRAMES` (no HunyuanVideo-1.5 or LTX-2 frames). First render
  fixed for overlaps (label on the floor strip, values on the strobes, the "eight of nine" note on the
  HunyuanVideo-1.5 line, which is now labeled "one partial exception", the paper's wording).
- `main.tex` affiliation: `addressline={PO Box 34110, Education City}` (authors). PDF now 39 pages (was 38).
- `paper_ivc/cover_letter.tex` held a template from another manuscript (a glaucoma scoping review for BMJ Health
  & Care Informatics). Rewritten for IVC in the same layout: title, both authors, postal address, the protocol and
  findings, fit to the journal, data release (the URL is a red TODO, like `main.tex`'s), the declarations
  (original, not under consideration elsewhere, no competing interests, no funding, AI use declared in the
  manuscript). Every number is copied from the abstract. One page. The WACV rejection is not mentioned.
  Original backed up in scratchpad `before_coverletter/` (session-only).
- Result: `PROVENANCE.md` regenerated: 1,385 entries, 1,341 match, no errors, all `ivc:` entries pass, only the
  8 known MISMATCHes in the WACV `paper/`. Staging refreshed (167 non-video files re-hashed, all pass
  `sha256sum -c`).

## 2026-12-05 (later) — dataset released; link in the paper and the cover letter

- The authors ran the upload (`release_to_hf.py --upload --reuse-staging`, `--check`: missing 0, extra 0, size
  differs 0; `--publish`). Public at https://huggingface.co/datasets/rasulkhanbayov/physweep (checked: not
  private, not gated). HF holds one more file than the manifest lists (its own `.gitattributes`).
- `main.tex`: contribution 4 cites the release; Data availability gives the URL, says the HunyuanVideo-1.5 and
  LTX-2 videos are not included but their per-clip records are, and keeps the model-weights sentence.
- `refs.bib`: data reference `khanbayov2026physweepdata` (authors, title + "[dataset]", Hugging Face, 2026, URL),
  the format of the IVC guide's example. No DOI yet; add a `doi` field if one is generated in the HF settings.
- URL breaking: `xurl` fixed a 40 pt overflow in Data availability but broke references mid-word ("physwee|p",
  "as-w|orld"); reverted to the hyphen hack and moved the URL so the paragraph breaks at a slash. Overfull boxes:
  the same two small old ones. PDF 39 pages, no undefined references.
- `cover_letter.tex`: dataset URL filled in (still one page).
- Registry: one claim check appended (`ivc:331`, "are not included"): the uploaded manifest has no `.mp4` of
  either model and has both models' `clips.jsonl`.
- Staging refreshed (the registry change is in the released `code/`), so HF is one file behind
  (`code/experiments/reproduce_numbers.py`) until the authors re-run the upload.
- Result: `PROVENANCE.md` regenerated: 1,386 entries, no errors, all `ivc:` entries pass, only the 8 known
  MISMATCHes in the WACV `paper/`.
- Later: the authors re-ran the upload (HF now has the staged `reproduce_numbers.py`, same size; new revision
  13626ed) and generated DOI 10.57967/hf/12184 (checked: it resolves to the dataset page). `refs.bib`: the data
  reference now has `doi` instead of `url` (renders "doi:10.57967/hf/12184", like the other DOI references); the
  URL stays in Data availability. PDF 39 pages, the same two small overfull boxes. `main.tex` unchanged, so
  `PROVENANCE.md` needs no rerun.

## 2026-12-05 (later) — scope review, Group A: main claims stated precisely (authors: "yes, start with group A")

From a reviewer-style pass over research direction and scope (question, insight, method, story unchanged).
Group A sharpens the main claims; Groups B (leftover apparatus), C (side material) and D (clarity) await approval.
- A1, the headline is no longer absence of evidence only: the abstract and the first introduction bullet add that
  19 of the 24 slope intervals also exclude a faithful slope of one; the bullet and Sec. 7.2 say the other five
  are too wide to exclude either value (Sec. 7.2: four of them on the bouncing ball). The abstract's photo
  sentence is shortened ("the intervals still contain zero"); abstract 248 words (limit 250).
- A2, units: Sec. 3.2 says that a wrong length or time scale (unknown pixel scale or frame rate) multiplies
  $\beta$ by a positive factor (restitution has no scale), so $\beta\approx0$ means no response at any scale; the
  prompts state the value in numbers and words (Table D.2), and within the in-range grids of the ball and the
  slide only the number changes.
- A3, selection by validity (new check, marked as defined after the main analysis): `experiments/
  v2_selection_check.py` -> `results_v2/selection_check.json`. Per main-text pair, chi-square statistic of the
  valid x request table against 10,000 label permutations (seed 0 per pair). 24 of 27 pairs testable (the others
  are all or none valid: DynamiCrafter ball, HunyuanVideo-1.5 slide, LTX-2 slide); none below 0.01, one below
  0.05 (HunyuanVideo-1.5 projectile, p = 0.040; its Moon request is 14/16 valid, 4-8/16 elsewhere). Written into
  Sec. 7.2 as its own paragraph, with LTX-2's frame-channel medians at g = 15 and 25 (14.78, 20.29) to show that
  the pipeline does measure fast falls.
- A4, wording that said more than the data: conclusion "raters see none of this" -> "do not detect any of this
  consistently", "depends mostly on the sampling noise" -> "follows the sampling noise more often than the
  request" (also intro bullet 2); Sec. 7.3 retitled "The recovered value follows the sampling noise more often than
  the request"; the discussion no longer says generators follow what they see more readily than what they are
  told, only that LTX-2 continues a shown fall. Highlights 3-5 softened the same way (72-81 characters).
- `cover_letter.tex`: the findings sentence matches the new abstract (still one page).
- Registry: anchors of ivc:001, 002, 051, 070, 151 moved in place (ids kept); 14 entries appended (ivc:332-345:
  the 19s, the fives, four, eight, nine, the two prompt claims, the selection check's 24, 27, "no p below 0.01",
  0.04, and 14.78/20.29). All match on `--find`.
- PDF: 39 pages, the same two small overfull boxes as before (checked against a build of the previous text).
  Backups of main.tex, highlights, cover letter and the registry in scratchpad `before_groupA/` (session-only).
- Result: `PROVENANCE.md` regenerated: 1,400 entries, 1,356 match, no errors or missing anchors, all `ivc:` entries
  pass, only the 8 known MISMATCHes in the WACV `paper/`. Staging refreshed (169 non-video files re-hashed, all
  pass `sha256sum -c`; the new script and `selection_check.json` are in), so HF is behind until the authors
  re-run the upload.

## 2026-12-05 (later) — scope review, Group D: clarity (authors: "yes, start group D")

- Wrong referent fixed (Sec. 7.4, "Continuation of a prefix"): "Its valid rate falls with gravity …" is about
  LTX-2's frame-channel projectile but followed a sentence ending on HunyuanVideo-1.5. It now follows the LTX-2
  result directly and names the model ("LTX-2's valid rate …"); the Wan2.2/HunyuanVideo sentence comes after it.
- Contribution 3 rewritten around the findings instead of listing the side items: text values not realized,
  the realized value follows the sampling noise more often than the request, one model follows a value shown in
  frames, two plausibility raters do not detect this consistently; the text-channel result does not depend on
  seed control and holds in shaded scenes and in photographed projectile scenes.
- Header comment of `main.tex` corrected (it still said the numbers were not registered against the file and
  that red TODOs were open; no `\todo` is used).
- Registry: one anchor moved in place ("LTX-2's valid rate falls …", id kept); two entries appended (ivc:346
  "nine", ivc:347 "two" in contribution 3). Both match.
- PDF: 39 pages, the same two small overfull boxes. Backups in scratchpad `before_groupD/` (session-only).
- Result: `PROVENANCE.md` regenerated: 1,402 entries, 1,358 match, no errors or missing anchors, all 347 `ivc:`
  entries pass, only the 8 known MISMATCHes in the WACV `paper/`. Staging refreshed (169 non-video files, all
  pass `sha256sum -c`).

## 2026-12-06 — scope review, Group B: leftovers from the earlier story removed (authors: "yes, start group B")

- Extrapolation gap (EG) removed: it was defined in Eq. 1 next to PRE and never reported. Eq. 1 now defines PRE
  only, said to be reported for the positive control and in Table E.1 (new label `tab:full`); `\EG` macro
  deleted. $S_\text{out}$ stays (Spearman's rho over the full grid, PRE out of range in Table E.1).
- Definition 1 linked to the slope (Sec. 3.2): if G is epsilon-faithful on $S_\text{in}$, the expected
  $\hat\theta$ is $\theta_i+d_i$ with $|d_i|\le\epsilon$, so the slope of the expected $\hat\theta$ on the grid
  differs from one by at most $\epsilon\sum_i|\theta_i-\bar\theta|/\sum_i(\theta_i-\bar\theta)^2$ (Jensen, then
  the slope's linearity; for the projectile's in-range grid the factor is 0.24). New label `def:faithful`.
- Sec. 4.1 now opens with the three swept systems; the pendulum (frequency, damping) and spring-mass system are
  named as the rest of the released suite, used only in the positive control (checked: they are in
  `positive_control.json` and in no sweep). Two periods at the lowest pendulum frequency take 6.3 s, longer than
  every generator's clip (0.7-6.1 s).
- "metre(s)" -> "meter(s)" in two places (American spelling, as the guide asks).
- Registry: anchors of four entries moved in place (sweep scenes line, 40 px per meter, the projectile recovery
  line, the "1--2 s" durations entry); three entries appended (ivc:348 "three", ivc:349 periods vs clip lengths,
  qualitative; ivc:350 "only in the positive control"). All match.
- PDF: 39 pages, the same two small overfull boxes, no undefined references. Backups in scratchpad
  `before_groupB/` (session-only).
- Result: `reproduce_numbers.py --write-md` 1,405 entries, 1,360 match, 17 qualitative; the 8 mismatches are the
  known ones in the old WACV `paper/` files; every ivc entry passes. Release staging refreshed, hashes verified.

## 2026-12-06 — scope review, Group C: side material demoted to the appendices (authors: "yes, start group C")

Nothing was deleted: every number that left the main text moved to an appendix with its registry entry (no
registry entry removed, so no id changed).
- Two trackers (Sec. 5): one sentence now (973 of 1,007 confirmed, five disagree, pointer to Appendix A). The
  case-by-case text and the five-clip figure moved verbatim to a new paragraph "Tracker disagreements" in
  Appendix A (now Fig. A.1). Main-text figures after it renumber: failures Fig. 4, photo Fig. 5, frame Fig. 6.
- Photo pilot (Sec. 7.3): one clause ("its wording was corrected after a discarded pilot"); the "large blue
  rubber ball" story with Wan2.2-I2V-A14B's 27 of 28 clips moved to Appendix D, Prompts. The limitation sentence
  on the corrected prompt stays.
- Wan2.2-I2V-A14B bouncing-ball request share (0.82 at e=0.2, 0.96 to 0.99 elsewhere), the seed-free tier's
  valid-rate comparison (5 of 21 pairs at p<0.01; the text now names the test, Fisher's exact, as the registry
  records) and the raters' scale use (6 of 2,736 "2", 53% "5", 25 "5") moved to Appendix E, renamed "Further
  text-channel results", as three short paragraphs.
- Cosmos-Predict2-2B first second (Sec. 7.4): shortened ("exploratory" kept, pointer to Fig. 6e); numbers kept.
- Main text (Introduction to Conclusion, source words) 6,738 -> 6,459. PDF 40 pages (39 before; the appendix
  grew by the moved figure), same two small overfull boxes, no undefined references.
- Registry: 10 anchor strings moved in place, covering 21 entries (trackers, Wan, seed-free, Cosmos, raters,
  photo pilot). README and RESUME
  figure numbers updated (Fig. 4 -> A.1 for the tracker figure, Fig. 7(a) -> 6(a), photo Fig. 6 -> 5).
- Result: `reproduce_numbers.py --write-md` 1,405 entries, 1,360 match, 17 qualitative, no anchor errors; the 8
  mismatches are the known ones in the old WACV `paper/` files; every ivc entry passes. Release staging
  refreshed, hashes verified.

## 2026-12-06 — submission package and step 12, final verification (authors: "yes, do 4 and 5")

- Figure files (IVC guide: vector EPS/PDF with fonts embedded, embedded images at least 300 dpi, one file per
  figure named Figure_1, ...): all seven figure PDFs meet it (one page each, every font embedded, every embedded
  image at 300 dpi at the drawn width of 5.6 in).
- Editorial Manager keeps no subfolders, so the new `paper_ivc/make_submission.py` builds a flat
  `paper_ivc/submission/`: main.tex with the 11 tables inlined and the figures renamed Figure_1 to Figure_6 and
  Figure_A1 (the tracker figure), refs.bib, main.bbl, the figure files, main.pdf built from the package alone,
  Highlights.txt, Graphical_abstract.tif and Cover_letter.pdf (compiled at build time, since it prints the
  date). The package's main.pdf is pixel-identical to `paper_ivc/main.pdf` on all 40 pages (the inlining
  reproduces the two spaces `\input` leaves after a table; a first version shifted four tables by 1.8 pt).
- Step 12, result files: the 23 files in `results_v2/` that the analysis scripts write were regenerated from
  the per-clip records into the scratchpad and compared field by field (floats to 1e-9). 21 are identical.
  `photo_control.json` is identical apart from the CoTracker fields (the committed run used `--cotracker`, the
  check did not). `validity_reanalysis.json`, the step 1 record of the 630 v1 clips (2026-10-15), gives 45 shape
  failures instead of 50 under the current validity code; no IVC number uses it, so it stays as the step 1
  record.
- Step 12, tables and figures: all 11 tables regenerate byte-identical; all seven figures and the graphical
  abstract regenerate pixel-identical, with an identical manifest.
- Step 12, guide: Figure 2 (pipeline) was never cited in the text; one sentence now opens Sec. 4 and cites it.
  Every other figure and table is cited. Abstract 248 words, 6 keywords, 5 highlights (longest 81 characters),
  main text about 5,450 words (limit 4,500-7,500); README counts updated (246 -> 248, about 5,500 -> 5,450).
- Step 12, compile: the master and the package build with no undefined reference or citation and the same two
  small overfull boxes. BibTeX warns of empty pages for four references: three are ICLR or NeurIPS papers, which
  have no page numbers; PhysGen (ECCV 2024) could get its LNCS pages.
- Step 12, registry (rerun 2026-12-07 after the Figure 2 sentence; the 2026-12-06 run was cut off): 1,405
  entries, 1,360 match, 17 qualitative, no anchor errors; all 350 ivc entries pass; the 8 mismatches are the
  known ones in the old WACV `paper/` files. Release staging refreshed, hashes verified; package rebuilt.

## 2026-12-07 — scope review, second pass, Group E: the gap stated against the concurrent work (authors: "start with Group E")

A second reviewer-style pass (same instruction as Groups A-D) proposed Groups E-H. Group E: the introduction said
existing readouts measure "a model's default behavior, not its response to a requested value", which Sec. 2's own
PhysicsLENS and PhysResponse passages contradict (checked against the PhysResponse PDF: ten image-to-video models,
gravity, friction and speed in the prompt, seed 0 only, Table 2 titled "No model follows the prompted physics";
it never asks what the recovered value follows).
- Abstract: "yet physics benchmarks ask" -> "yet most physics benchmarks ask" (249 words).
- Introduction, paragraph 2: the readouts sentence ends at "default behavior"; new: "Concurrent studies have begun to
  test the response to a stated value, with human raters [PhysicsLENS] or a fitted simulator [PhysResponse], and
  report that the stated physics is largely ignored. Neither asks what the realized value follows instead."
- Limitations: "Concurrent work on rendered household scenes reaches the same conclusion for prompted gravity,
  friction and speed [PhysResponse]."
- `cover_letter.tex`: the same correction (still one page).
- No number added and no anchored line changed. PDF 40 pages, the same two small overfull boxes, no undefined
  references; two "float too large" warnings (frame table 15.9 pt, full table 13.4 pt) are old: a build of the
  pre-edit text gives the same. Package rebuilt, pixel-identical to the master. Backups in scratchpad
  `before_groupE/` (session-only).
- The authors confirmed (2026-12-07) that WACV rejected the earlier version, so the cover letter's "not under
  consideration elsewhere" holds (`RESUME.md`).
- Result: `reproduce_numbers.py --write-md` 1,405 entries, 1,360 match, 17 qualitative, no anchor errors; the 8
  mismatches are the known ones in the old WACV `paper/` files; every ivc entry passes.

## 2026-12-07 — earlier version cited; scope review Group F: the frame channel as the contrast (authors: "yes, cite the preprint, then start group F")

- Preprint: `refs.bib` gains `khanbayov2026physweeppreprint` (arXiv:2609.06207, DOI 10.48550/arXiv.2609.06207;
  record checked on arxiv.org: title "PhysWeep: Does a Video Generator Realize the Physics You Ask For?", both
  authors, v1 only, 5 Sep 2026, cs.CV, three generators and six sweep axes; PhysResponse cites it as ref. 18). The
  introduction ends with "An earlier version of this study, with three generators and a fit-quality gate in place
  of the validity layer, is available as a preprint" (the earlier text in `paper/` names the R^2 gate as the only
  rejection). Appendix D: "the WACV version" -> "the earlier version [preprint]"; a source comment likewise.
  `cover_letter.tex` names the preprint; to stay on one page the gap sentence and the AI sentence were shortened
  (content unchanged).
- Group F, intro bullet 3: LTX-2 follows the shown acceleration "although it ignores the same value stated in
  text"; "Models conditioned on a first and a last frame" -> "on two key frames" (the projectile's second key frame
  is the middle one, Sec. 4.2).
- Group F, Discussion: "The same model ignores the value when it is stated in text, so for LTX-2 the failure is not
  that it cannot render falls of different accelerations, but that the stated value does not reach the motion."
- Group F, Sec. 7.4: "It is the only slope near one in the study" -> "No other generator and system has a slope
  interval that excludes zero and contains one" (checked over every slope interval in `results_v2/`: only LTX-2's
  projectile, frame channel, in the structured and photo runs and both fit windows). "Two other slopes have
  intervals that exclude zero ... and HunyuanVideo-1.5 on the slide in the seed-free tier (0.27)" -> "One other
  frame-channel slope excludes zero over both clips and sweeps, and it is small: Wan2.2-I2V-A14B ... LTX-2 on the
  bouncing ball excludes zero over clips but not over sweeps" (its clip interval is 0.02 to 0.54, its sweep
  interval -0.02 to 0.63; the HunyuanVideo-1.5 seed-free slope is a text-channel result, already in Sec. 7.3).
- Registry: anchors of four entries moved in place (ivc ids kept: the 0.92 bullet, the 0.19/0.004 line, the Wan2.2
  slide line, the prompt-wording claim); the seed-free 0.27 claim re-anchored on the seed-free paragraph; seven
  entries appended (ivc:351 "three" from the v1 pilot files, ivc:352 the gate-only claim, ivc:353-357 the
  Group F claims). All match.
- PDF 41 pages (40 before; the added text moves a float), the same two small overfull boxes and the same two old
  float warnings, no undefined references. Main text (Introduction to Conclusion, source words) 6,619 before Group
  E -> 6,749 now; README estimate updated to about 5,600. Backups in scratchpad `before_groupF/` (session-only).
- Result: `reproduce_numbers.py --write-md` 1,412 entries, 1,367 match, 17 qualitative, no anchor errors; the 8
  mismatches are the known ones in the old WACV `paper/` files; all 357 ivc entries pass. Release staging refreshed
  (169 non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all
  41 pages, cover letter one page.

## 2026-12-07 — scope review Group G: the robustness checks get their own subsection

- The two robustness checks of the text-channel result (no seed control; the shaded and photo scenes) now sit
  under their own subsection, "The text-channel result without seed control and in other scenes"
  (`\label{sec:robust}`), placed after the noise-share table, with one opening sentence: "The following checks ask
  whether the text-channel result depends on seed control or on the drawn scenes." Results now run 7.3 noise, 7.4
  robustness, 7.5 frame channel, 7.6 raters; the pointer in Sec. 4.1 reads "Section 7.4". No number changed and no
  registry entry was added (the heading and sentence carry no numbers).
- PDF 41 pages, the same two small overfull boxes and two old float warnings, no undefined references. Source words
  (Introduction to CRediT) 6,749 -> 6,777. Backups in scratchpad `before_groupG/` (session-only).
- Result: `reproduce_numbers.py --write-md` 1,412 entries, 1,367 match, 17 qualitative, no anchor errors; the 8
  mismatches are the known ones in the old WACV `paper/` files; all 357 ivc entries pass. Package rebuilt,
  pixel-identical to the master on 41 pages, cover letter one page.

## 2026-12-07 — scope review Group H: the in-range set and the prompt words (second pass complete)

- Sec. 3.2: "an in-range set $S_\text{in}$, values common in everyday video, and an out-of-range set" (only 9.8 of
  the five gravity values is common) -> "an in-range set $S_\text{in}$ around an everyday value (Earth's gravity, a
  normal bouncy ball, a surface with moderate friction) and an out-of-range set $S_\text{out}$ of extreme values
  (Table 1)". The wording follows the prompts (`physweep/prompts.py`): the in-range prompts say "normal Earth-like
  gravity" (at 7 and 9.8), "a normal bouncy ball", "a normal surface with moderate friction"; every out-of-range
  value lies outside the in-range interval and its prompt says "extremely", "almost frictionless" or "barely
  bounces".
- Sec. 3.2, new sentence after the scale argument: "The slope uses only $S_\text{in}$, so that a flat slope cannot
  be put down to extrapolation; $S_\text{out}$ enters through Spearman's $\rho$ and the recovery error" (Table E.1
  reports rho and PRE_out).
- Sec. 3.2, new sentence after "only the number changes": "For the projectile the words change as well, from
  ``weak gravity, slow floaty fall'' at the lowest in-range value to ``strong gravity, fast falling speed'' at the
  two highest, so a generator that followed only the words, on any scale, would also give a positive slope."
  (In-range words: 5 weak; 7 and 9.8 normal Earth-like; 12 and 15 strong. The least-squares slope of that word
  level on g is positive.)
- Registry: the anchor of the "only the number changes" entry moved in place (id kept); seven entries appended
  (ivc:358-364: the everyday values, the extreme out-of-range values, S_out in rho and PRE_out, the weak words at
  the lowest value, "two" and "the two highest" strong values, the positive word-only slope). A first version of
  the extreme-values check required "extremely" in every out-of-range prompt and failed on e = 0.2 ("a dead,
  unbouncy ball that barely bounces at all"); the check, not the text, was too narrow and was rewritten as above.
- PDF 41 pages, the same two small overfull boxes and two old float warnings, no undefined references. Source words
  (Introduction to CRediT) 6,778 -> 6,863; README estimate of counted words now about 5,700. Backups in scratchpad
  `before_groupH/` (session-only).
- Result: `reproduce_numbers.py --write-md` 1,419 entries, 1,374 match, 17 qualitative, no anchor errors; the 8
  mismatches are the known ones in the old WACV `paper/` files; all 364 ivc entries pass. Release staging refreshed
  (169 non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all
  41 pages, cover letter unchanged (one page). The scope review's second pass (Groups E-H) is complete.

## 2026-12-07 — literature audit Group I: how close work is described

- Audit (closest work read in full from arXiv/proceedings PDFs; texts kept in the session scratchpad): six groups
  planned, I-N (`paper_ivc/README.md`). Group I corrects descriptions only; no claim of ours changes.
- Related Work, quantitative readouts: Morpheus now says it fits conservation laws "after automatically discarding
  clips in which objects do not persist, their number changes, or little moves" (its pre-fit filter, relevant to
  our validity layer). Thozhiyoor et al. (CVPR Findings): added "a prompt that states 9.8 m s^-2 does not
  significantly change it" (their Table 2 and the "Expanded Prompt" appendix). CRONOS: "tests whether predictions
  change consistently under counterfactual interventions" -> "compares how much counterfactual interventions change
  the quality of generated rollouts with how much resampling the seed does". Kang et al. (ICML 2025): "probe in- and
  out-of-distribution generalization ... with models trained from scratch" -> they "train models from scratch on
  synthetic 2D physics, condition them on the first three frames, and find that out of distribution the generated
  motion mimics the closest training example instead of following the law".
- Related Work, physics-aware generation: new sentence on PhyParam's benchmark, which gives existing generators the
  physical parameters of simulated scenes and scores their videos against the simulated references by motion
  statistics, mask overlap and VLM questions, without recovering the parameter.
- refs.bib: Principia's entry says "accepted to NeurIPS 2026" (project page principiabench.github.io, read
  2026-12-07; OpenReview returned 403, so track and proceedings are not confirmed and it stays an arXiv entry). The
  status is in the journal field: elsarticle-num printed it as "arXiv:2609.04200Accepted" when it was a note.
- Registry: two external entries appended (the quoted 9.8 and "three" frames), so external 3 -> 5.
- PDF 41 pages, the same two small overfull boxes and two old float warnings, no undefined references. Source words
  +93 (Introduction to CRediT); README estimate of counted words now about 5,800. Backups in scratchpad
  `before_groupI/` (session-only).
- Result: `reproduce_numbers.py --write-md` 1,421 entries, 1,374 match, 5 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files. Release staging refreshed (169
  non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all 41
  pages; cover letter unaffected. Groups J-N await approval.

## 2026-12-07 — literature audit Group J: five concurrent works added, contribution 3 narrowed

- References added after re-reading each record and text on 2026-12-07: PhysEval (NeurIPS 2026 Evaluations and
  Datasets Track; camera-ready PDF and OpenReview venue, forum 26VREDvTyr; no arXiv version), PhysQ2QBench
  (arXiv:2611.40807), PhysEditWorld (arXiv:2606.26694v2), GAUGE (arXiv:2608.05948), WorldBench (arXiv:2601.21282v2).
  Author lists from the arXiv API that day (PhysEval's from its PDF).
- Introduction: WorldBench and GAUGE added to the quantitative readouts; the concurrent tests of a stated value
  now include "measurements of text-to-video clips against target values" (PhysEval), "largely ignored" -> "largely
  not realized", "Neither asks" -> "None of them asks".
- Related Work: after Physics-IQ, WorldBench (gravity, friction and viscosity from continuations of recorded and
  simulated experiments; high variance between rollouts of the same scene) and GAUGE (first frame of motion-captured
  experiments; expected form of the law, wrong accelerations, momentum transfer and oscillation timing). After the
  PhysResponse comparison, PhysEval (500 text-to-video prompts with target values, clips that pass its tracking and
  physics gates, no model reliably meets the targets) and PhysQ2QBench (ratios between objects in image-to-video
  clips; objects in one scene respond more alike than the law predicts); both generate one clip per input (PhysEval
  limitations and App. E.5; PhysQ2QBench "one generated video per model and input with seed 42"), so neither measures
  how the response varies with the sampling noise.
- Contribution 3: leads with the noise attribution and the frame contrast (LTX-2 follows in frames the value it
  ignores in text); "That a value requested in text is not realized agrees with concurrent reports" (PhysicsLENS,
  PhysResponse, PhysEval), and here also holds without seed control and in shaded and photographed scenes.
- Limitations: the corroboration sentence now also cites PhysEditWorld (rendered game scenes, gravity written in
  the prompt; zero-shot Wan2.2-TI2V-5B insensitive to it) and PhysEval (text-to-video, stated target values).
- Registry: the two contribution-3 anchors ("nine", "two") moved in place (ids kept); one external entry appended
  (PhysEval's 500 prompts), external 5 -> 6.
- PDF 42 pages (was 41); the same two overfull boxes, two float warnings and two underfull bibliography lines
  (Sora URL, LTX-Video authors; a build of the pre-J text gives the same ones); no undefined references. Source
  words +178; README estimate of counted words now about 6,000. Backups in scratchpad `before_groupJ/`.
- Result: `reproduce_numbers.py --write-md` 1,422 entries, 1,374 match, 6 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files. Release staging refreshed (169
  non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all 42
  pages; cover letter unchanged (one page). Groups K-N await approval.

## 2026-12-07 — literature audit Group K: the validity claim narrowed against earlier pre-fit filters

- Precedents re-read 2026-12-07: Morpheus discards clips whose objects do not persist, change in number or barely
  move (already in Related Work, Group I); PhysEval's hard Tracking Quality and Physics Status gates; PhysResponse's
  VLM and human screening; Motion Without State's integrity rule (flags for a second ball blob, a missing ball,
  apparatus changes), checked on 208 exact renders (no flag) and on injected deflector shifts and turns (read as
  intended). So rule-based pre-fit checks, including injection-checked ones, are not new; what is ours is the result
  that a law fit accepts broken objects (fragments, a second object, a growing object pass the fit gate in most
  clips with median errors of 50 to 538 percent).
- Related Work, end of "Physical parameters from video": "Earlier readouts decide this with filters before the fit:
  Morpheus, PhysEval and PhysResponse discard or screen clips, and Motion Without State checks an integrity rule on
  exact renders and on injected perturbations of the scene. Our validity layer follows the same idea; the
  artifact-injection test adds direct evidence that the fit cannot make this decision itself, because clips with
  broken objects fit the law almost perfectly (Section 5)."
- PhysResponse comparison: "it validates rule-based measurement checks by artifact injection" -> "it replaces the
  screening with rule-based checks and shows by artifact injection that a law fit alone accepts broken objects".
- Contribution 1: "a validity layer that rejects clips ..., validated by a simulator positive control, artifact
  injection and two independent trackers" -> validated by the positive control and two trackers; "Its validity layer
  rejects clips on which a physical fit is not a measurement, and an artifact-injection test shows why such checks
  are needed: a law fit accepts clips with broken objects". Cover letter and highlights state the result, not
  novelty, and are unchanged.
- Registry: three claim entries appended (the restated injection result in Related Work, the PhysResponse comparison
  and contribution 1; same check as the abstract's: fit-gate passes above half for drip, duplicate and balloon).
- PDF 43 pages (was 42): page 41 now holds only the three-line "Rater scale use" paragraph, because Tables D.2 and
  E.1 float to their own pages; layout only. Warnings unchanged; no undefined references. Source words +95; README
  estimate of counted words now about 6,100. Backups in scratchpad `before_groupK/`.
- Result: `reproduce_numbers.py --write-md` 1,425 entries, 1,377 match, 6 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files. Release staging refreshed (169
  non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all 43
  pages; cover letter unchanged (one page). Groups L-N await approval.

## 2026-12-07 — literature audit Group L: the sampling-seed paragraph states the claim as attribution

- Re-checked 2026-12-07 (arXiv API, Crossref, OpenReview): FreeInit (arXiv:2312.07537; ECCV 2024, LNCS pp. 378-394);
  FreeTraj (arXiv:2406.16863; published in IJCV 134(4), article 165, 2026, as "Tuning-Free Trajectory Control via
  Noise Guided Video Diffusion", same six authors); Go-with-the-Flow (arXiv:2501.08331; CVPR 2025 pp. 13-23);
  ANSE (arXiv:2505.17561; ICLR 2026 poster, OpenReview 11dzFZ2UM1); Seeking Physics in Diffusion Noise
  (arXiv:2603.14294 v3, no venue found). Each paraphrase follows the abstract: low-frequency components of the
  initial noise strongly influence denoising; modifying the noise steers trajectories without training; flow-warped
  noise as motion control; different seeds for one prompt give drastically different results, exploited by noise
  selection; DiT features partly separate plausible from implausible videos even at high noise levels.
- Also re-read: WorldBench reports "extremely high variance between rollouts ... even between rollouts with the
  same object and object trajectory"; CRONOS (arXiv abstract) measures how prediction quality changes under
  visual interventions, not a recovered parameter. Motion Without State says nothing about seeds and is not cited
  here.
- Related Work, "The sampling seed": was two sentences (Xu et al. and "our decomposition asks the analogous
  question"). Now: the five noise papers, Xu et al., WorldBench and CRONOS ("neither divides a recovered parameter
  among its causes"), then "That the noise matters is therefore known. Our decomposition measures how much of the
  recovered parameter it accounts for next to the request and the scene; because every noise seed is crossed with
  every scene seed, its share is not confounded with the input." Five bib entries added (wu2024freeinit,
  qiu2026freetraj, burgert2025gowiththeflow, kim2026anse, tang2026seekingphysics), cited as [42]-[46].
- Cover letter and highlights report the noise result, not its novelty, and are unchanged. No new numbers, so no
  registry entries.
- PDF 43 pages; warnings unchanged (BibTeX adds the usual "empty pages" note for the ICLR entry); no undefined
  references. Source words +115; README estimate of counted words now about 6,200. Backups in scratchpad
  `before_groupL/`.
- Result: `reproduce_numbers.py --write-md` 1,425 entries, 1,377 match, 6 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files. Release staging refreshed (169
  non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all 43
  pages; cover letter unchanged (one page). Groups M-N await approval.

## 2026-12-07 — literature audit Group M: the frame channel positioned against WorldBench and Kang et al.

- Re-read WorldBench (arXiv:2601.21282, HTML): "video-to-video models receive enough input frames for the model to
  estimate the correct gravitational acceleration, viscosity, or friction coefficient"; image-to-video models get one
  frame. Its ground-truth table lists 9.81 for both gravity setups (free fall, parabolic); friction and viscosity
  vary by material. It also finds that models "rely heavily on training priors". So with Earth gravity as the only
  gravity ground truth, a continuation at that value cannot tell following the frames from a learned default.
- Re-read Kang et al. (arXiv:2411.02385v2, ICML 2025): models trained from scratch, "the first three frames are
  provided as conditioning"; Fig. 5 plots the velocity of the conditioned frames against the generated velocity, so
  they already sweep the frame-implied value. The planned wording ("our sweep separates following the frames from a
  default") is therefore stated for WorldBench only; for Kang et al. the difference named is frozen pretrained
  generators and the comparison with the same value stated in text. (Their Fig. 13 adds a text description of the
  initial state to the frames, in their own trained models; it is not cited here.)
- Related Work, "Quantitative physics readouts", after "it adds a frame channel in which the parameter is shown
  rather than named": "Frames as input are not new. WorldBench gives its video-to-video models enough frames to
  infer the parameter, but all its gravity scenes have Earth gravity as ground truth, so a continuation at that
  value could follow either the frames or a learned default [17]; sweeping the value the frames show separates the
  two. Kang et al. [29] sweep the velocity their frames show, in models trained from scratch; ours are frozen
  pretrained generators, compared with the same value stated in text." No new references; numbering unchanged.
- Cover letter and highlights report the frame result, not the frame input as new, and are unchanged. No new
  numbers, so no registry entries.
- PDF 43 pages; warnings unchanged; no undefined references. Source words +81 (planned about 60); README estimate
  of counted words now about 6,300. Backups in scratchpad `before_groupM/`.
- Result: `reproduce_numbers.py --write-md` 1,425 entries, 1,377 match, 6 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files. Release staging refreshed (169
  non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all 43
  pages; cover letter unchanged (one page). Group N awaits approval.

## 2026-12-07 — literature audit Group N: the raters positioned against earlier VLM-judge work; probing sentence

- Re-read (2026-12-07): Physics-IQ (arXiv:2501.09038v3 PDF): visual realism is the accuracy of Gemini 1.5 Pro at
  picking the generated video in a real/generated pair (2AFC), and across models "physical understanding is
  severely limited, and unrelated to visual realism". TRAVL (arXiv API 2510.07550v1; OpenReview lists only CoRR
  2025): "existing VLMs struggle to identify physics violations". PhysicsLENS (arXiv:2610.01162, Table 4 and
  Section 4.4): ten open-weight VLMs, Qwen2.5-VL-7B among them, against 439 human-judged videos; on their own their
  mean AUC is 0.53 for overall plausibility and 0.57 for adherence to the stated property (0.5 is chance), and the
  best single VLM reaches 0.57 on adherence. The audit's note "near chance as plausibility judges" was loose; the
  text says "agree with the human judgments little better than chance" and quotes no number, so no external
  registry entry.
- Probing papers: Kneifl et al. (arXiv API 2610.03154v1; OpenReview: withdrawn ICLR 2027 submission) decode
  gravitational acceleration and launch angle of simulated projectiles (Genesis, 200 videos per scenario) from
  Wan 2.1, CogVideoX-1.5 and Open-Sora 2.0, conditioned on the first ground-truth frame with an empty prompt, after
  forward-diffusing the videos; for gravity "the clean latent carries little information (R2 = 0.07-0.12), while
  the corresponding activations reach R2 = 0.41-0.81". Esmati et al. (The Invisible Hand of Physics, arXiv API
  2606.05328v2) decode physical plausibility (IntPhys, InfLevel) from DiT states along inverted trajectories of
  real videos. Both read values the model is shown, not a value stated in text; the sentence says so.
- Related Work, "Physical plausibility of generated video": the last sentence ("Our rater experiment ... tests
  directly whether plausibility scores carry information about parameter error") becomes: "That automatic judges
  of physics are unreliable is also known: across generators, physical understanding in Physics-IQ is unrelated to
  visual realism as judged by a multimodal model [13], existing VLMs struggle to identify physics violations [26],
  and in PhysicsLENS ten VLMs, among them the smaller of our two raters, agree with the human judgments little
  better than chance [19]. Our rater experiment (Section 7.6) tests plausibility scores against a measured
  reference instead: the parameter error of each clip and whether the clip is a valid measurement."
- Discussion, "What the generators follow", after "the stated value does not reach the motion": "Probing studies
  show that video diffusion transformers represent physical quantities they are shown: gravitational acceleration
  is linearly decodable from their activations on noised videos of simulated projectiles [57], and physical
  plausibility from their states on real videos [58]. Whether a value stated in text is encoded and then lost, or
  never encoded, cannot be told from the outputs; the same probes applied to text-conditioned generation could
  tell."
- refs.bib: travl2025 title fixed ("{TRAVL:} A Recipe for Making Video-Language Models Better Judges of Physics
  Implausibility", was "Travl: A recipe ...") and DOI added; invisiblehand2026 DOI added (both were in refs.bib but
  not cited before); kneifl2026activations added. Three new references ([26], [57], [58]); later numbers shift.
- Cover letter and highlights report the rater result, not its novelty, and are unchanged. No new numbers.
- PDF now 44 pages (was 43; the three references lengthen the list), warnings unchanged; no undefined references.
  The nearly empty appendix page ("Rater scale use") is now page 42. Source words +138 (Related Work +71,
  Discussion +67; planned about 60 plus the optional sentence); README estimate of counted words now about 6,500.
  Backups in scratchpad `before_groupN/`.
- Result: `reproduce_numbers.py --write-md` 1,425 entries, 1,377 match, 6 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files. Release staging refreshed (169
  non-video files re-hashed, all pass `sha256sum -c`); package rebuilt, pixel-identical to the master on all 44
  pages; cover letter unchanged (one page). The literature audit (Groups I-N) is complete.

## 2026-12-07 — layout: `\clearpage` before Appendix E

- Cause: Table D.2 (prompts) did not fit on the page with Table D.1, floated past the Appendix E heading, and left
  the last paragraph of Appendix E ("Rater scale use", three lines) alone on page 42 of 44.
- Fix (authors' request): `\clearpage` before `\section{Further text-channel results}`. Now page 41 holds Table D.1
  and the end of the Prompts paragraph, page 42 Table D.2, page 43 all of Appendix E with Table E.1. PDF 43 pages;
  warnings unchanged; package rebuilt (the `\clearpage` is copied), pixel-identical on all 43 pages; cover letter
  one page. No text changed. Backups in scratchpad `before_clearpage/`.
- Result: `reproduce_numbers.py --write-md` 1,425 entries, 1,377 match, no anchor errors, the 8 known WACV
  mismatches; PROVENANCE.md line numbers refreshed. Release staging refreshed (169 non-video files, all pass
  `sha256sum -c`).

## 2026-12-07 — second novelty pass: one introduction sentence narrowed

- Cause: the second literature pass found arXiv:2609.14833 (Zollicoffer et al., One Model, Two Physical Stories,
  13 Sep 2026). It states restitution, friction, launch speed or pendulum length in the prompt of one multimodal
  world model (one conditioning frame per mechanism, 8 noise seeds) and reports that most seeds keep one outcome
  class across the sweep. The introduction's "None of them asks what the realized value follows instead" was
  therefore no longer true.
- Fix (authors' choice, item 1 of 2): the sentence now reads "None of them measures how much of the realized
  value the request, the scene and the sampling noise each explain." No reference added. The proposed Groups O-Q
  (citing One Model and Simulate, Render, Measure arXiv:2612.03471, Bhat et al. 2002, Galileo 2015, a Discussion
  sentence) were dropped: the authors judged that the paper had grown too much (main text 6,194 words before
  Group I, 6,904 after Group N; Related Work 652 to 1,241). Condensing Related Work was offered, not approved.
- Checks: PDF 43 pages, warnings unchanged, no undefined references; the new sentence adds one line on page 2 and
  shifts later line numbers, no figure or table moved (19 captions on the same pages); counted words 6,929 to
  6,939. Package rebuilt, pixel-identical to the master on all 43 pages. Backups in scratchpad `before_item1/`.
- Result: `reproduce_numbers.py --write-md` 1,425 entries, 1,377 match, 6 external, 17 qualitative, no anchor
  errors; the 8 mismatches are the known ones in the old WACV `paper/` files; PROVENANCE.md line numbers
  refreshed. Release staging refreshed (169 non-video files re-hashed, all pass `sha256sum -c`).

## 2026-12-07 — story and contributions audit: Groups R, S, T

- Cause: the central finding was not stated in one place (four result bullets, then repeated in contribution 3);
  contribution 1 was headed "a measurement protocol", which concurrent work also offers; the data release was
  listed as a scientific contribution; the abstract ended without the implication. Checking the variance table
  showed that "does not follow the request" (abstract, cover letter) and "does not reach the generated motion"
  (Discussion) overstate: four request shares are significant (HunyuanVideo-1.5 projectile and slide,
  CogVideoX1.5-5B projectile, Wan2.2-I2V-A14B bouncing ball), none a faithful response.
- R (introduction): the result bullets and the four-item list were replaced by a central-finding paragraph ("a
  value stated in text is not realized in the generated motion"; slope indistinguishable from zero in every
  measurable pair, noise more often than request, LTX-2 follows frames) and three contributions: the validity
  layer with the injection evidence and the 37% valid rate; the crossed design and decomposition (Appendix C);
  the evidence (24/19 slopes, agreement with concurrent reports, seed-free/shaded/photo checks, 14 vs 4 shares,
  LTX-2 0.92 [0.29, 1.46] vs -0.05, raters). The release is a sentence after the list. Dropped from the
  introduction (kept in Results): two-key-frame models interpolate at nearly constant speed. No new numbers.
- S (abstract, cover letter): abstract 249 -> 245 words, "a value stated in text is not realized", photo result
  next to the slopes, last sentence "so a requested physical value has to be measured; its appearance does not
  show it." Cover letter: the same wording; "do not ask what the realized value follows instead; PhysWeep
  measures both" became "PhysWeep also measures how much of the realized value the request, the scene and the
  sampling noise each explain" (left over from the item-1 change). Still one page.
- T (Discussion): "does not reach the generated motion" -> "is not realized in the generated motion".
- Checks: PDF 43 pages, warnings unchanged, no undefined references; counted words 6,939 -> 6,906; Figure 2 and
  Tables 1, 3, 6 now one page earlier, no page less than 40% full. Package rebuilt, pixel-identical to the master
  on all 43 pages; cover letter one page. Highlights unchanged. Backups in scratchpad `before_groupRST/`.
- Registry: the rewrite left 23 anchors pointing at removed lines (ivc:001-003, 046-051, 069-075, 332-334,
  346, 347, 356, 370). Each was repointed in place to the new line that prints the same number, so no id moved;
  ivc:075 ("63" invalid) now checks the "37" valid share it was replaced by, and ivc:334 ("five" wide intervals)
  points to the Results sentence that still states it. Ten entries appended (ivc:371-380) for numbers the new
  text prints that had none: abstract "nine"; contribution 1 "50", "538", "2,736"; contribution 3 "two" channels,
  "nine" frames, "0.29", "1.46", "-0.05", "a 7B and a 30B model". Result: 1,435 entries, 1,387 match, 0 ANCHOR,
  8 known WACV `paper/` mismatches. PROVENANCE.md regenerated with --write-md. Not registered, as before this
  change: "three" systems (introduction) and "Two" raters (abstract). Release staging refreshed, 169 checksums
  OK; the staged reproduce_numbers.py now differs from the uploaded one.

## 2026-12-07 — Related Work condensed (Group U)

- Cause: Related Work had grown from 652 to 1,241 words in the literature audit (Groups I-N), mostly sentence-by-
  sentence comparisons with recent preprints. Approved by the authors after the story audit.
- Change: 1,239 to 807 counted words (main text 6,906 to 6,474). Each cited work keeps one clause; the same five
  paragraphs. Kept: PhysicsLENS as the closest plausibility benchmark, the unreliable-judge evidence (Physics-IQ,
  TRAVL, ten VLMs in PhysicsLENS), Thozhiyoor's 9.8 prompt result, Kang et al.'s three frames, PhysResponse as the
  closest work with its screening, single seed and the three ways PhysWeep differs, PhysEval's 500 prompts, the
  one-clip-per-input point, the WorldBench/Kang frame-channel contrast, the validity-layer paragraph with the
  injection evidence, the seed paragraph's attribution claim. Dropped detail: PhysResponse's fine-tuning and
  household objects, GAUGE's first frame and momentum transfer, Motion Without State's fixed law and state,
  PhysEval's gates (still cited for screening), PhyParam's scoring metrics, SCENARIO's comparison, "even at high
  noise levels", and the sentence "We share the readout ... what it follows instead". Morpheus's discard rule moved
  to "Physical parameters from video" and is attributed to Morpheus alone. All 42 citations kept; refs.bib and
  the bibliography unchanged. No new claim, number or reference.
- Registry: five anchors repointed in place (ivc:365 "9.8", 366 "three", 367 "500", 368 and 369 the injection
  claim). Result: 1,435 entries, 1,387 match, 0 ANCHOR, 8 known WACV `paper/` mismatches; PROVENANCE.md
  regenerated. Release staging refreshed, 169 checksums OK (reproduce_numbers.py changed again).
- Checks: PDF 42 pages (was 43), warnings unchanged, no undefined references; every float one page earlier, no
  page less than 40% full. Package rebuilt, pixel-identical to the master on all 42 pages. Abstract, highlights
  and cover letter unchanged. Backups in scratchpad `before_rwU/`; old and new section in `rwU/`.


## 2026-12-08 — method audit: Groups V, W, X, Y

- Cause: a method audit (what, why, how, alternatives and reproducibility of every component) found (V) text that
  disagreed with the code, (W) settings an expert needs and the paper did not give, (X) a permutation test that is
  not exact on the unbalanced design, and (Y) assumptions and checks worth one clause. Approved by the authors
  ("fix all", option 1 for X).
- X, the decomposition test (`physweep/decomposition.py`, `variance_shares`): a factor's labels are now permuted
  only within the cells of the other two factors (e.g. requests within one (scene, noise) sweep), which is exact
  under "no effect of this factor"; ties count; permutation and bootstrap use separate random streams
  (SeedSequence(seed).spawn(2)). The old test permuted labels over all clips; on the real cell patterns it
  rejected a true null at p < 0.01 in up to 9 of 200 simulated draws (within-cell: 0 of 200 in all six cases
  tried). Shares and corrected shares are unchanged; only p-values and the share bootstrap intervals moved.
  Re-run: `v2_design_selftest.py` (all six mechanisms still pass; Table B.1 p-values updated), `v2_analyze.py`
  for main_text (--compare api_text), main_text --confirmed-only, main_frame, shaded_text, photo_text and
  photo_frame; every seed-free metric is unchanged. Main sweep: noise share significant in 11 of 22 pairs
  (was 14), scene 3 (was 6; all three on the projectile: DynamiCrafter, Wan2.2-I2V-A14B, Wan2.2-TI2V-5B),
  request 2 (was 4; HunyuanVideo-1.5 projectile and slide remain, CogVideoX1.5-5B projectile p = 0.020 and
  Wan2.2-I2V-A14B ball p = 0.030 drop out). LTX-2 frame-channel request share 0.19, p 0.004 -> 0.002. The large
  but small-sample scene shares of LTX-Video (0.42, n = 18) and CogVideoX-5B (0.50, n = 11) are no longer
  significant, so "the scene matters mainly for the three oldest models" was replaced by "all on the projectile";
  the Appendix E paragraph on Wan2.2-I2V-A14B's ball request share was removed. Note: 500 permutations give a
  Monte Carlo error near the 0.01 line (DynamiCrafter's request p is 0.012 and 0.022 here; a scratch run with
  one shared random stream put them below 0.01). Text: Sec. 3.3, App. B, introduction, Sec. 7.3, Sec. 7.5,
  Table 5 caption. Tables regenerated (`text_shares.tex`, `selftest.tex`; no other table changed).
  Other runs (not printed in the paper): photo text, Cosmos-Predict2-2B's request share 0.16 is now significant
  (p = 0.002; its slope interval [-0.03, 0.12] contains zero), so PHOTO_CHECK.md's "not detectable for all four"
  no longer holds; photo frame, LTX-2's request share 0.38 has p = 0.010 (was 0.002). Shaded text: request
  significant in 2 of 6 pairs (was 1), scene 1 (was 3), noise 1 (unchanged).
- V, text vs code: the recovery-error equation is now the clip mean with delta = 1 that `pre()` computes (it was
  written as a mean over values with an unnamed delta); floor contact is the tracked centroid within the rendered
  radius (8 px) plus 2 px of the floor line (the text said the ball's lowest pixel within radius plus 2 px); the
  ball's fit gate is disclosed: R^2 of a geometric decay through the peaks, 1 with exactly two peaks, as in 72 of
  the 95 valid ball clips; e-hat is the mean of the ratios.
- W, settings added: grayscale and bilinear resize to the analysis frame; the ball's gray level (20 of 255) next
  to the 30-level tolerance; an object is a connected region of at least 4 px and 10% of the first-frame area;
  the tracker agreement rule (0.5 / 0.05 / 0.10 plus 15% of the mean magnitude); the floor line is the row whose
  mean brightness drops most from the row above, searched 40 px above to 20 px below the rendered floor;
  g_r = 300 px s^-2; a slope needs three valid in-range clips at two or more values, and bootstrap resamples with
  one value are skipped.
- Y, clarity: Definition 1's expectation is over valid clips; Appendix C states that the model, applied to valid
  clips, assumes validity does not depend on the request (supported by the selection check). Two new archived
  checks (defined after the main analysis, reported as such): `experiments/v2_text_sweep_ci.py` ->
  `results_v2/text_sweep_ci.json` (sweep-level text-channel intervals: no slope nonzero under the both-intervals
  rule; the 17 slopes with both intervals that exclude one over clips also do over sweeps; 4 pairs have < 4
  sweeps; one sweep interval, Wan2.2-TI2V-5B projectile [-0.007, -0.001], excludes zero while its clip interval
  does not) and `experiments/v2_threshold_sensitivity.py` -> `results_v2/threshold_sensitivity.json` (one
  validity threshold changed at a time; the paper setting reproduces 1,007 valid clips; every interval contains
  zero except at a fit gate of 0.9, where CogVideoX1.5-5B's projectile interval from 7 clips excludes zero at
  beta = 0.06 [0.059, 0.065]; a fit gate of 0.7 gives 20 instead of 19 intervals excluding one).
- Word cost: main text 6,474 -> 6,607 counted words (+133: Problem and metrics +73, Protocol +33, Validating +46,
  Results -19); appendices +79. PDF 42 pages, warnings unchanged, no undefined references; package rebuilt and
  pixel-identical to the master on all 42 pages. Abstract, highlights and cover letter unchanged (their claim,
  noise more often than request, holds at 11 vs 2). Backups in scratchpad `before_groupVWXY/`.
- Registry: the edits moved seven anchors (ivc:077, 097, 098, 129, 289, 294, 360); each was repointed in place to
  the new line, so no id moved. 28 entries appended (ivc:381-408) for the numbers and claims the new text prints,
  recomputed from code constants, the archived records and the two new result files. The three entries that
  checked the removed Wan2.2-I2V-A14B paragraph now check the ball disclosure ("72", "95", "is 1"); the qualitative
  entry for "the three oldest models" now checks "all on the projectile". Nine entries in STEP5_REPORT.md,
  STEP6_REPORT.md and PHOTO_CHECK.md print p-values from the old test; the reports were left as records and the
  entries marked superseded (note PERM_NOTE; the legend's "superseded" now also covers a value computed with a
  method changed later). Result: 1,463 entries, 1,407 match, 15 superseded, 0 ANCHOR, 8 known WACV `paper/`
  mismatches; PROVENANCE.md regenerated with --write-md.
- Release staging refreshed: 173 non-video files re-staged (was 169: the two new scripts and their two result
  files), checksums OK. Not uploaded.

## 2026-12-08 — theory audit: Groups Z1 and Z2 (Z3 skipped)

- Cause: a theory audit (purpose, correctness and accessibility of every definition, bound and proposition) found
  that the slope bound summed over grid values although beta is fitted on valid clips with unequal counts per
  value; that Appendix C's proposition kept two parts serving only the earlier version's prior-reversion model
  selection, which this paper neither uses nor defines; that the proposition did not say what grows in its limits;
  and that Appendix C gave its conclusion only at the end. Kept unchanged: Definition 1, the scale argument
  (checked for all three estimators: g and mu-hat scale by a positive factor, restitution is scale-free), the
  recovery-error equation, the additive model and Appendix B. Approved by the authors ("apply Z1 and Z2, skip Z3").
- Z1 (Sec. 3.2): "differs from one by at most eps sum|theta_i - mean| / sum(theta_i - mean)^2" became "the slope of
  E theta-hat on theta over the valid clips differs from one by at most eps/sigma_theta, with sigma_theta the
  standard deviation of their requests" (Cauchy-Schwarz; it holds with unequal clip counts and is at most 17% looser
  than the old equal-weight form on the three in-range grids: 0.28 vs 0.24 for the projectile, 8.9 vs 8.0 for ball and
  slide; never exceeded in 20,000 random designs). The intermediate step "|E theta-hat - theta| <= eps" was left
  out so that the sentence keeps its length: the reviewed wording ran one line longer and moved Tables 1 and 4
  two pages past their first citation.
- Z2 (Appendix C, Sec. 3.3): Appendix C opens with its conclusion (moved from its closing paragraph); the model
  states that limits are taken as the number of clips grows, drawn uniformly over the cells of the design, and
  that sigma_c^2 is the variance over the design's noise seeds (the regime `v2_prop_check.py` simulates). The
  proposition has two parts: (i) the slope converges to 0 and every function of theta has population R^2 = 0,
  (ii) the noise seed explains sigma_c^2/(sigma_c^2 + sigma_eps^2) and the request none; "only (ii) separates the
  two cases" is kept. Removed: the prior-reversion default theta_0 = b/(1 - alpha) and the leave-one-value-out
  R^2 (old parts ii and second half of iii) with their proof steps; "such as a prior-reversion model" in Sec. 3.3.
  `results_v2/prop_check.json` still checks the removed parts; code unchanged.
- Word cost: main text 6,607 -> 6,604 counted words; appendices 1,861 -> 1,798. No number, reference or claim
  added.
- Checks: PDF 42 pages, warnings unchanged (one "h changed to ht" fewer), no undefined references. Main-text
  layout identical to before except pages 7-8 (the edited paragraphs); in the appendix Table D.1 moved from page
  40 to 39, and page 40 now ends Appendix D's text at about a third of the page before the full-page Table D.2
  (before, page 40 held Table D.1 alone). Package rebuilt, pixel-identical to the master on all 42 pages.
  Abstract, highlights and cover letter unchanged (none mentions the proposition). Release staging not affected
  (it holds code and results, neither changed). Backups in scratchpad `before_groupZ/`.
- Registry: no entry anchors on the edited lines (static check: 408 ivc entries, 0 problems). Full run: 1,463
  entries, 1,407 match, 15 superseded, 0 ANCHOR, 8 known WACV `paper/` mismatches (unchanged); PROVENANCE.md
  regenerated with --write-md (line numbers only).

## 2026-12-08 — math verification: Groups M1 to M4 (M5 skipped)

- Cause: a check of every formula, estimator, bound and proof against first principles and the code found five
  small errors in the text (M1), one boundary case in the decomposition that reached Table 5 (M2), one
  overstatement (M3) and two reused symbols (M4). Checked and correct: the restitution and friction formulas, the
  geometric-decay R^2 (1 with two peaks, already disclosed), the floor-contact rule, the pair-mode time step, the
  Appendix A displacements (projectile 23 and 69 px, slide 112 and 92 px), the LMG weights, the p-value formula,
  the scale argument per estimator, Spearman's invariance and the 304 clips per model. Flagged, not edited:
  Definition 1 is undefined at a value with no valid clips; the chance correction is exact in expectation only
  for the factor entering last; the within-cell test assumes exchangeable valid clips; the proposition is
  elementary; LTX-2's ball cell keeps one residual degree of freedom. Approved by the authors ("apply M1 to M4,
  skip M5"; M5 was a units note on the recovery error's "+1").
- M1 (text errors):
  1. Sec. 3.2: the slope bound epsilon/sigma_theta needs the population standard deviation (with n - 1 it fails by
     sqrt(n/(n-1))): "the standard deviation" became "the population standard deviation".
  2. Appendix A: the projectile estimator is minus twice the quadratic coefficient (height positive upward; the
     code computes g-hat = -2 coef[2]); "twice its curvature, with upward positive height" became "minus twice its
     quadratic coefficient, with height positive upward".
  3. Proposition (i): "every measurable predictor h(theta) has population R^2 = 0" is false (a poor predictor has
     negative R^2); it now reads "no measurable predictor h(theta) has population R^2 above 0", and the proof's
     last step "is 0" became "is at most 0".
  4. Appendix C model: the crossing sentence names the scene seed ("every requested value and scene seed is run
     with every noise seed, so z is independent of (theta, s)"), epsilon is independent of (theta, s, z), and the
     proof says "in every order" (twice) since three factors have six orders of entry.
  5. Proof of (ii): the population R^2 of a set of factors equals the variance of the conditional mean only
     because every conditional mean here is additive in the factors; the clause now says so.
- M2 (saturated decompositions): two pairs of Table 5 had no more clips than model parameters (CogVideoX-5B slide,
  n = 11, q = 11; HunyuanVideo-1.5 ball, n = 8, q = 10). The additive model then fits every clip exactly and the
  chance correction (k-1)/(n-q) is undefined; the code floored n - q at 1, so their shares were uncorrected.
  `physweep/decomposition.variance_shares` now returns no shares when n <= q, and `v2_analyze.py` stores a
  decomposition only when shares exist. Six analyses rerun (main_text with the api_text comparison,
  main_text --confirmed-only, main_frame, shaded_text, photo_text, photo_frame): every other pair's entry is
  identical to before; the confirmed-only run loses CogVideoX-5B slide (n = 8, q = 8); the seed-free api_text
  comparison loses all its decompositions (one noise seed per clip, so n <= q; nothing reads them). Tables
  regenerated: only `tables/text_shares.tex` changed (the two cells are "--", the caption's "too few valid clips"
  still holds). Text: Appendix B's inclusion rule adds "and more clips than model parameters"; "11 of 22 pairs"
  became "11 of 20" in the introduction and Sec. 7.3. Counts unchanged otherwise: noise 11, scene 3, request 2.
- M3 (Sec. 3.2): "so beta ~ 0 means no response at any scale" became "beta = 0": a strongly compressed response
  also gives beta near 0 and only Spearman's rho shows it (HunyuanVideo-1.5: 0.47 projectile, 0.40 slide).
- M4 (notation): the grand mean of Eq. 2 is m (mu is the friction coefficient); the conditioning is x(s_0, theta)
  in Sec. 3.1 and Definition 1 (c is the noise-seed effect c_z, c(z)). Left as they are: epsilon/varepsilon,
  Appendix B's S and s_f.
- Word cost: main text 6,604 -> 6,605 counted words; appendices 1,798 -> 1,824. No number, reference or claim added.
- Checks: PDF 42 pages, the same warnings as before the theory audit (two "h changed to ht", two floats too large,
  the known overfull and underfull boxes), no undefined references. Main text: page 7 ends one word later; no
  float moves. Appendix: the longer Appendix C proof moves Appendix D's heading from page 38 to 39, so page 39
  holds Appendix D's text and Table D.1 moves to page 40 (one page after its citation); Table D.2 stays on page 41.
  Package rebuilt, pixel-identical to the master on all 42 pages. Abstract, highlights and cover letter unchanged
  (none states the count of decomposed pairs). Backups in scratchpad `before_groupM/` (its root LOG, RESUME and
  PROVENANCE were overwritten; the literature Group M's main.tex and README.md there are intact).
- Registry: the two "22" entries (introduction, Sec. 7.3) and the "nine" entry on the introduction line were
  repointed to the new text and print "20"; one entry added (Appendix B: the code returns no shares when n <= q,
  v2_analyze stores only real decompositions, and n > q holds for every decomposed pair). Static check: 409 ivc
  entries, 0 problems. Full run: 1,464 entries, 1,408 match, 15 superseded, 0 ANCHOR, 8 known WACV `paper/`
  mismatches (unchanged); PROVENANCE.md regenerated with --write-md.
- Release staging refreshed: 173 non-video files re-staged (the changed code and analysis results included),
  checksums OK. Not uploaded.

## 2026-12-08 — claim-evidence audit: pre-registration of P1, P2 and Q1 (written before any of them was run)

Approved: O1-O4 (wording), P1, P2 (CPU re-analyses) and Q1 (blind visual audit of the validity labels). Not
approved: Q2 (prompt-wording rerun), P3, O1b, O5. All three analyses below are exploratory (defined after the
results were seen); none changes a registered label or number, and every result is reported whatever it shows.

P1, rebound-ending fit window (question: is LTX-2's frame-channel projectile slope, 0.92, an artifact of a fit
window that runs through rebounds above the drawn floor, i.e. of request-dependent validity?)
- Rule, projectile and inclined_slide only. The track is the stored blob track after the copied prefix
  (`blob_cx/blob_cy[n_given:]`, negative = lost). If any frame is lost, the fit fails as now. If the ball comes
  within radius + 2 px of the floor (`contact_index` < length), the window is unchanged (ends at contact).
  Otherwise: a = the highest point (smallest image row) before the lowest point of the track; from a on, keep the
  lowest point reached so far; at the first frame that is >= 2 px above that lowest point, the window ends at the
  lowest point (inclusive). No such frame: the whole track, as now. The window must keep >= 6 frames
  (MIN_FIT_FRAMES), else the fit fails. The same rule is applied to the CoTracker3 track. Labels are recomputed
  with `classify` from the stored shape and camera statistics; nothing else changes.
- Scope: every clip of the six analysed runs (main_text, main_frame, api_text, shaded_text, photo_text,
  photo_frame); pilots excluded. A check first: refitting the stored tracks with the current window must
  reproduce the stored labels.
- Metrics per run, model and system: valid clips (total and per requested value), in-range beta with the
  clip-level and the sweep-level 95% interval, Spearman rho; for main_text also the variance shares (same
  `variance_shares` call and inclusion rule as `v2_analyze.py`).
- Reading, fixed now: (a) LTX-2 frame projectile beta stays near 1 with both intervals excluding 0: the frame
  claim stands, one sentence added (about +25 words). (b) beta drops and an interval includes 0: the frame claim
  is narrowed to clips that reach the floor. (c) Any text-channel conclusion changes (a pair's interval moves
  across 0 or 1, or a count of significant shares changes): reported in the text.

P2, fit gate alone (question: does the validity layer change any conclusion compared with the fit gate alone?)
- Clips: every clip of main_text (1,304) and main_frame that passes the fit gate (finite theta_hat, R^2 >= 0.8),
  ignoring the camera, shape and static labels. Same metrics as P1 (main_text decompositions included).
- Reading, fixed now: same conclusions (per-pair interval classes, counts of significant shares): the null result
  does not depend on the layer, one sentence. Spurious slopes or changed shares: direct real-data evidence that
  the checks are needed, one sentence naming them. Either way about +25 words.

Q1, blind visual audit of the validity labels (the user rates; I build the sample, sheets and scoring)
- Sample, fixed seed 20261208, from main_text clips that pass the fit gate: 120 valid clips (13 per generator;
  a generator with fewer gives all it has and the rest are drawn at random from the other valid clips) and 80
  invalid ones (camera 12, static 12, shape 56; the label pools hold 16, 25 and 256). Shuffled; files named
  clip_001 to clip_200; no label, generator name or requested value visible. Each clip: its video and a contact
  sheet of its frames. A second rater scores 50 of the 200 (fixed seed) for agreement.
- Questions per clip, yes/no: Q-a one intact ball in every frame (not split, merged, vanished, or changing size);
  Q-b the floor line stays fixed (no camera motion); Q-c the ball moves. Free text: other defects.
- Scoring: a rater accepts a clip if Q-a and Q-b are yes and, for the bouncing ball, Q-c is yes (the pipeline's
  static check applies only there). False acceptance = valid clips the rater rejects; false rejection = invalid
  clips the rater accepts, overall and per type (shape: Q-a yes; camera: Q-b yes; static: Q-c yes). Wilson 95%
  intervals; Cohen's kappa per question and for accept/reject on the 50 doubly rated clips.
- Reading, fixed now: false acceptance up to about 5%: one sentence in Sec. 5 (about +30 words). Higher: revise
  the rules and rerun, or narrow Contribution 1. Many false rejections: the 37% valid share is a lower bound on
  usable clips (the checks are conservative); the sentence says so.
- Materials and key live in /export/hbku-research/rakh90100/physweep_revision/label_audit/ (not staged for the
  release). HunyuanVideo-1.5 and LTX-2 clips are included for internal viewing only.

## 2026-12-08 — claim-evidence audit: O1-O4 applied; P1 and P2 run; Q1 materials built (ratings pending)

O1-O4 (wording, -14 words): Sec. 1 "and a second tracker confirms it" -> "; a second tracker checks the track" (the
second tracker labels valid clips, it does not gate them); "validate the measurement before any generator is run"
-> "validate the measurement" (tracker agreement is measured on generated clips); Contribution 3 drops "without
seed control," (seed-free: 15 of 16 intervals contain 0 but only 9 exclude 1); the abstract ends "so plausibility
scores cannot replace measuring the requested value."

P1 (`experiments/v2_rule_checks.py --check rebound`, results_v2/rebound_window.{json,md}), literal rule as
pre-registered. Base (registered window, recomputed from the stored tracks) reproduces the stored label of every
projectile/slide clip (main_text 1,872 of 1,872, main_frame 832 of 832, ...) and the registered analysis files
(n_valid, beta, clip CI, p-values) on every pair. Deviation found on reading the result: the literal rule also cuts
tracks that never fall (lowest point at the start, e.g. pair-mode clips that rise from launch to the apex key
frame) at their first upward step, to one or a few frames. Measured: of the cut windows, the fall before the cut is
under 2 px in 111 of 112 DynamiCrafter and 69 of 75 Wan2.2-A14B frame-channel projectile clips and in 25, 27, 29,
14 and 14 text-channel projectile clips of LTX-Video, LTX-2, Cosmos, Wan2.2-5B and DynamiCrafter; it is over 16 px
in all 40 cut LTX-2 frame-channel projectile clips. So the literal rule sends DynamiCrafter's frame projectile
from 102 valid clips to 0 and Wan2.2-A14B's from 97 to 32 for a reason unrelated to rebounds. Corrected rule
(defined after this, `--min-fall-px 16`, results_v2/rebound_window_fall16.{json,md}): a rise ends the window only
once the ball has fallen more than one disk diameter (16 px, the fall `early_rebound` uses) below the highest
point; earlier rises are ignored. Both files are kept; the paper reports the corrected rule.
- LTX-2, frame channel, projectile (identical under both rules): valid 56 -> 89 of 112 (per g 1.6 ... 25:
  16,10,10,6,6,5,3 -> 16,15,15,14,14,10,5); beta 0.92 -> 0.75, clip CI 0.49 to 1.01, sweep CI 0.53 to 1.00,
  rho 0.79. Reading (a): the frame claim stands; one sentence added to Sec. 7.5 (+28 words).
- Text channel, corrected rule (reading (c), reported): main_text CogVideoX1.5-5B projectile becomes nonzero
  (valid 14 -> 20, beta 0.05, clip CI 0.004 to 0.13, sweep CI 0.011 to 0.077), the only pair with both intervals
  excluding 0; Cosmos slide's sweep CI excludes 0 (clip CI does not) and its scene share becomes significant
  (p 0.58 -> 0.006), so scene 3 -> 4 of 20; request 2 and noise 11 unchanged; Wan2.2-5B projectile's sweep CI now
  contains 0. Shaded: LTX-2 projectile's sweep CI now contains 0; Wan2.2-A14B projectile's now excludes 1.
  api_text, photo_text, photo_frame: no change of interval class. Frame: Cosmos projectile 0 -> 13 valid,
  beta -0.49, clip CI contains 0, sweep CI excludes 0. One sentence added to Sec. 5 (+36 words).
- Literal rule, text channel, for the record: CogVideoX1.5-5B projectile also nonzero (beta 0.03); LTX-Video
  projectile 18 -> 7 valid, loses its sweep CI and its decomposition; share counts 2/3/11 of 19; photo_text
  DynamiCrafter projectile nonzero (beta 0.24); api_text LTX-Video projectile's CI now contains 1. None of these
  occur under the corrected rule.

P2 (`v2_rule_checks.py --check fitgate`, results_v2/fitgate_only.{json,md}): all 1,304 main_text clips that pass
the fit gate (adds 256 shape, 25 static, 16 camera). Wan2.2-TI2V-5B bouncing ball: beta 0.71 -> 2.51, clip CI
0.065 to 6.05 and sweep CI 0.002 to 6.55, both excluding 0 (7 shape and 1 static clips added); CogVideoX slide's
sweep CI excludes 0; decomposed pairs 20 -> 23; significant shares request 2 -> 5 (adds CogVideoX slide,
DynamiCrafter projectile, Wan2.2-A14B ball), scene 3 -> 4 (HunyuanVideo-1.5 projectile), noise 11 -> 14. Frame:
DynamiCrafter slide beta -0.53 -> 0.24, both intervals now contain 1. Reading: the checks change conclusions;
one sentence added to Sec. 5 (+35 words).
- Consequence found by the registry: P1's base recomputation is the first archived sweep-level interval for the
  shaded run, and Wan2.2-A14B's shaded projectile has 0.04 to 1.02 over sweeps (-0.72 to 1.73 over clips). Sec.
  7.5's "No other generator and system has a slope interval that excludes zero and contains one" was therefore
  literally false for one interval, though that slope is not nonzero under the paper's rule (both intervals must
  exclude zero). Narrowed to "has a nonzero slope whose intervals contain one" (-2 words). The registry check now
  applies the both-intervals rule and skips fitgate_only.json's validity-off branch (Sec. 5 reports it).
- Registry bug fixed on the way: the new entries reused the helper name `lf` inside build_ivc_main, which the
  four lost-frame entries (ivc:125-128) also call lazily, so they read the wrong object (KeyError); the new
  helpers are renamed (rbf, rbc, rbm, fgm). The now unused `slope_ci_hits` was removed.
- Word cost: main text 6,605 -> 6,688 (O1-O4 -14, P1 +64, P2 +35, Sec. 7.5 narrowing -2). Abstract, highlights,
  cover letter: only O4.

Q1 (`experiments/v2_label_audit.py`): built, not rated. 200 clips (120 valid: 13 per generator plus 3 drawn from
the rest; 80 invalid: camera 12, static 12, shape 56) in
/export/hbku-research/rakh90100/physweep_revision/label_audit/rater_materials (videos copied byte for byte,
contact sheets, INSTRUCTIONS.txt, answers_rater1.csv, answers_rater2.csv with 50 clips; 609 MB); key in
label_audit/key/key.json. Seed 20261208. Blind to label and generator name, not to resolution, frame rate or length.
All nine generators included (HunyuanVideo-1.5 and LTX-2 for internal viewing only); not staged for release.
Scoring: `python experiments/v2_label_audit.py score --out <label_audit folder> [--write-results]` once the sheets
are filled; no paper text until then. The script has no path default (`--out` is required): the release refuses
code that names the cluster account.

Checks: PDF 42 pages, no undefined references; warnings: two floats too large, three "h changed to ht" (was two:
Table B.1 now also gets it), the known overfull and underfull boxes. Layout: page 4 onward reflows; Table 6 moves
from page 19 to 20 (one page after its citation), Table B.1 from 37 to 38 (one page after its citation);
appendices still start on page 34; Tables D.1 and D.2 stay on pages 40 and 41. Package rebuilt, pixel-identical to
the master on all 42 pages. Backups in scratchpad `before_groupOPQ/`.
- Registry: 20 entries added (P1 and P2 numbers in Sec. 5 and 7.5; LTX-2's 0.75 recomputed from the stored tracks
  via v2_rule_checks.rescore_rebound), three anchors repointed. Static check: 429 ivc entries, 0 problems. Full
  run: 1,484 entries, 1,428 match, 15 superseded, 0 ANCHOR, 0 ERROR, 8 known WACV `paper/` mismatches;
  PROVENANCE.md regenerated with --write-md. PDF and package rebuilt after the Sec. 7.5 narrowing: 42 pages, no
  undefined references, package pixel-identical on all 42 pages; layout as above.
- Release staging refreshed: 181 non-video files (8 new: v2_rule_checks.py, v2_label_audit.py and the six
  rebound_window / fitgate_only results), checksums OK, no audit material staged. The first refresh was refused by
  the private-string scan (v2_label_audit.py had the cluster path as default); fixed by making --out required. Not
  uploaded.

## 2026-12-08 — claim-evidence audit: pre-registration of Q2, prompt wording (written before any clip was generated)

Approved 2026-12-08 ("give me jobs to submit"). Question: does the text-channel null (claim #9, "a value stated in
text is not realized") depend on the one prompt family used? Exploratory (defined after the main results were
seen); reported whatever it shows. No registered label, rule or number changes.
- Design: runs `prompt_terse` and `prompt_verbose`, generators LTX-2 (follows the frame channel; text projectile
  beta -0.05, request share 0.04, p 0.16) and HunyuanVideo-1.5 (the one text-channel request share that is
  significant on the projectile: 0.37, p 0.002; beta 0.08, interval -0.30 to 0.37). Projectile only, crossed
  design 7 g x 4 scene seeds x 4 noise seeds = 112 clips per generator and wording, the same cells as main_text
  (clip IDs differ because the wording is part of the hash; clips are paired by g, scene seed and noise seed).
  Same model-card settings, negative prompt, frame count, H200 queue and pinned weights as main_text; only the
  prompt changes. Tasks: `slurm/v2/prompt_h200.tasks` (4 lines, about 10 GPU-hours).
- Wordings, the v1 templates unchanged (`physweep/prompts.py`). Terse: "a dark ball, acceleration 9.80 meters per
  second squared" (no motion word, no qualifier). Verbose: the default prompt followed by ", precise physically
  accurate simulation, exact numerical value, photorealistic rendering, laboratory measurement setup". The verbose
  suffix also asks for a photorealistic look, so it changes appearance words as well as emphasis; the result is
  read as one alternative wording, not as an isolated emphasis effect.
- Labels: the registered validity rules (contact window), not the exploratory rebound window.
- Metrics per generator and wording: valid clips (total and per g); in-range beta with the clip-level and the
  sweep-level 95% interval; Spearman rho over the full grid; variance shares (same `variance_shares` call and
  inclusion rule as `v2_analyze.py`) with permutation p; valid fraction against main_text on the paired cells
  (McNemar exact test).
- Reading, fixed now:
  (a) No slope is nonzero under the paper's rule (both intervals exclude 0) in any of the four runs: the null holds
      across three wordings; the Limitations sentence on "one prompt family" says so (about +20 words).
  (b) Any slope is nonzero under that rule: the central claim is narrowed to the default wording, and the run, its
      beta and both intervals are reported (about +30 words).
  (c) A request share becomes significant (p < 0.01) for LTX-2, or HunyuanVideo-1.5's request share is no longer
      significant, or a valid fraction changes (McNemar p < 0.01): reported in the same sentence; no other change.
  An interval that excludes 0 at one level only counts as null under the paper's rule and is named in the sentence.
- HunyuanVideo-1.5 videos are internal only (no frames in figures, videos not released; settled 2026-12-04).
- Before the jobs: restore HunyuanVideo-1.5's weights (54.2 GB; `restore.sh weights hunyuan15_i2v`; LTX-2's are on
  disk and verified). Shared filesystem has 413 GB free before the restore.

## 2026-12-14 — Q2, prompt wording: results (paper not yet changed)

- Jobs: weight restore 502621 (cpu-all; HunyuanVideo-1.5-480p_i2v @5a700ee8, verified OK; the first restore on
  2026-12-08 had stopped after 632 MB), sweeps 502622 (LTX-2, tasks 0-1) and 502623 (HunyuanVideo-1.5, tasks 2-3),
  all on H200, HF_HUB_OFFLINE=1. 4 x 112 clips, 0 errors; every clip carries its run's wording (checked).
- Rescored with the current rules (`v2_rescore.py`): one label changed, prompt_terse/HunyuanVideo-1.5 clip at g=25
  (scene 1, noise 1003), invalid_fit -> valid (R^2 0.791 -> 0.804 on the re-read video); out of range, so not in beta.
- Analysis: `experiments/v2_prompt_check.py` -> results_v2/prompt_wording.{json,md} (it computes everything
  pre-registered; `v2_analyze.py` was not run on these runs). Default rows reproduce
  main_text_analysis.json (LTX-2 beta -0.054 [-0.26, 0.15]; HunyuanVideo-1.5 0.076 [-0.30, 0.37], request 0.30,
  p 0.002).

| generator | wording | valid | beta | clip CI | sweep CI | rho | request (p) | McNemar vs default |
|---|---|---|---|---|---|---|---|---|
| LTX-2 | default | 72 | -0.054 | -0.26, 0.15 | -0.16, 0.05 | -0.07 | 0.02 (0.164) | |
| LTX-2 | terse | 29 | 0.055 | -0.14, 0.25 | -0.0008, 0.17 | 0.08 | 0.00 (0.287) | 54 vs 11, p 6e-8 |
| LTX-2 | verbose | 79 | 0.088 | -0.17, 0.31 | 0.0048, 0.22 | 0.01 | 0.00 (0.836) | 11 vs 18, p 0.27 |
| HunyuanVideo-1.5 | default | 57 | 0.076 | -0.30, 0.37 | -0.33, 0.42 | 0.47 | 0.30 (0.002) | |
| HunyuanVideo-1.5 | terse | 71 | -0.012 | -0.13, 0.10 | -0.10, 0.06 | -0.13 | 0.00 (0.788) | 22 vs 36, p 0.087 |
| HunyuanVideo-1.5 | verbose | 72 | 0.282 | -0.12, 0.69 | -0.04, 0.72 | 0.44 | 0.11 (0.002) | 10 vs 25, p 0.017 |

- Pre-registered reading: (a), no slope is nonzero under the paper's rule in any of the four runs. One interval
  excludes 0 at one level only: LTX-2 verbose, sweep interval 0.0048 to 0.22 (clip interval -0.17 to 0.31).
  (c) items: LTX-2 terse makes 29 of 112 clips valid, not 72 (McNemar p 6e-8; 52 fail the fit, 31 the shape
  check; the terse prompt has no motion word); HunyuanVideo-1.5's request share is not significant under the
  terse wording (0.00, p 0.79) and stays significant under the verbose one (0.11, p 0.002).
- Not pre-registered as (c) items, recorded here: under terse, HunyuanVideo-1.5's noise share becomes significant
  (0.40, p 0.002) and LTX-2's noise share drops below significance (0.47, p 0.018); under verbose,
  HunyuanVideo-1.5's scene share becomes significant (0.20, p 0.002).
- Paper edit (Limitations, about +36 words) proposed to the authors; not applied yet.
