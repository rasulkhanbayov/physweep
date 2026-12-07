# Resume here (paused 2026-10-28 for CVPR)

The PhysWeep revision for Image and Vision Computing is paused while you write CVPR papers. Data is
archived on Hugging Face (`rasulkhanbayov/physweep-revision-archive`, private). Weights and environments
are deleted, but their exact versions are recorded. To rebuild, see `RESTORE.md`. For where any number
comes from, see `PROVENANCE.md`.

## Where we stopped

- Steps 1–5 of `02_revision_plan.md` are done (validity layer, structured scenes, decoupled seeds,
  pilots, the main text-channel sweep on 9 models + the API-mode tier). Results are in
  `results_v2/STEP1..5_REPORT.md` and `results_v2/main_text_analysis.md`.
- Resumed 2026-11-27 (see `LOG.md`). Done since: step 6 (frame channel: pilot and main run `main_frame`,
  1,024 clips; LTX-2 follows frame-implied g, β = 0.92; `results_v2/STEP6_REPORT.md`), step 7 (raters,
  `STEP7_REPORT.md`), the shaded ablation (4/4 models, `shaded_text_vs_main_text.md`), step 10 except
  Figure 2 (`figures/fig_{teaser,scenes,failures,trackers,frame}`, `STEP10_REPORT.md`), two sensitivity checks
  (`lostframe_check.md`, `window_sensitivity.md`). STEP6/7/10 numbers are registered and `PROVENANCE.md`
  regenerated (2026-11-28: 815 entries, the same 12 known mismatches).
- Figure layout references for the rewrite: `figure_refs/` (local only, gitignored; `notes.md` maps 28 papers'
  figures onto ours).
- Step 11 started 2026-11-28: first full draft in `paper_ivc/` (elsarticle, 28 pages, compiles; open items in
  `paper_ivc/README.md`). The WACV text in `paper/` is unchanged.
- Step 9 (dataset release) done 2026-12-05: uploaded by the authors, public at
  https://huggingface.co/datasets/rasulkhanbayov/physweep (DOI 10.57967/hf/12184); re-upload after code or
  results change (`archive/release_to_hf.py --upload --reuse-staging`, then `--check`). Step 12 (final verification)
  done 2026-12-06 (`LOG.md`): the revision is ready to submit; the authors still upload it and fill in the
  declarations form. Build the upload folder with `python3 paper_ivc/make_submission.py` on the day.
- 2026-11-29: realistic-scene check prepared (`results_v2/PHOTO_CHECK.md`): photo scenes, colour tracker
  (validity amendment 4), CPU positive control passed. Pilot 1 ran and was checked the same day: the prompt
  word "large" made Wan2.2-A14B (and sometimes DynamiCrafter and Cosmos) add a big ball, so the prompt was
  amended (amendment 5, "a blue ball …") and pilot 1 moved to `runs/photo_{text,frame}_pilot1`. Pilot 2 ran
  and was checked (Wan2.2 21/28 valid; see PHOTO_CHECK.md "Pilot 2"). Main run done and analysed 2026-11-30
  (PHOTO_CHECK.md "Results"): text-channel null holds on photo scenes (3 models read, Cosmos rate only); the
  LTX-2 frame-channel slope stays above 0. Written into `paper_ivc/` 2026-12-01 (now Sec. 7.4, Table 6, Fig. 5).
  Also 2026-12-01: appendices B and D written, Table 7 restructured, every number of `paper_ivc/main.tex`
  registered (ids `ivc:NNN`). Figure display upgraded (faded strobes at generator resolution) in `v2_figure_options.py`; options
  not yet chosen.
- 2026-12-03: all seven figures of `paper_ivc/` restyled after three reference papers (PhysResponse, Motion
  Without State, Objects Slower); teaser now compares physics and generated clip at equal times; captions and
  registry updated. Later the same day all seven were redrawn again, each after one figure of the six closest
  papers (mapping and previews approved by the authors, "apply all"); drawn at the 5.6 in text width; captions,
  registry and `PROVENANCE.md` updated (`LOG.md`). `code/preview3/` (the approved side-by-side previews) stays.
- 2026-12-04: checked against the IVC guide (appendix numbering, US spelling, abstract 246 words); five close
  papers added to related work; nine cited preprints switched to their published versions. Step 9 has a
  builder, `archive/release_to_hf.py` (card `archive/release_card.md`), tested without uploading. The authors
  run the upload. HunyuanVideo-1.5: no figure shows its frames any more (Figs. 4 and 5 redrawn, captions and
  limitations say why) and its videos stay out of the release. 2026-12-05: LTX-2 treated the same way, as a
  precaution (authors' decision; no email to Lightricks): Fig. A.1 tracks on the input frame, Fig. 6(a) bottom
  row redrawn by our renderer at the tracked positions, videos not released.
  Later on 2026-12-05: graphical abstract made (`figures/graphical_abstract.{tif,pdf,png}`, `fig_graphical` in
  `v2_figures.py`), postal address added (PO Box 34110, Education City), and `paper_ivc/cover_letter.tex`
  rewritten for IVC (it was a template from another manuscript).
  Dataset released 2026-12-05 (the authors ran the upload): https://huggingface.co/datasets/rasulkhanbayov/physweep,
  public; the link is in `main.tex` (contributions, Data availability, reference [dataset]) and the cover letter.
  DOI 10.57967/hf/12184 is in the reference. Still needed for submission: the figures as separate files and
  the declarations form (`paper_ivc/README.md`).
  Scope review 2026-12-05/06: Groups A (main claims stated precisely, a selection check added), D (clarity)
  B (EG removed, Definition 1 linked to the slope, three swept systems first) and C (side material moved to
  Appendices A, D, E) done (`paper_ivc/README.md`, `LOG.md`). Second pass 2026-12-07: Group E (gap stated against
  PhysicsLENS and PhysResponse), the preprint citation, Group F (frame channel as the contrast) and Group G
  (robustness checks in their own Sec. 7.4) and Group H (in-range set defined, why the slope uses it, the
  projectile's in-range prompt words) done; the second pass is complete (`paper_ivc/README.md`).
- `paper/main.tex` is still the submitted WACV text with v1 numbers; only Table 1's ω grid is fixed. WACV rejected
  it (confirmed by the authors 2026-12-07), so the IVC cover letter's "not under consideration elsewhere" holds.
  An earlier version is public as arXiv:2609.06207 (PhysResponse cites it as its ref. 18); the IVC text and cover letter
  cite it as `khanbayov2026physweeppreprint` since 2026-12-07 (authors' decision).

## Open items found while archiving (fix during the rewrite)

`PROVENANCE.md` → "Problems found" lists 8 numbers that do not match the data, all in the WACV text in
`paper/`, which will not be resubmitted. They are all small and none changes a conclusion:
- main.tex: the three plausibility correlations are attached to the wrong models; CogVideoX's scores are
  not "1 or 5, never 2–4" (11 clips scored 3); "within-seed dispersion 0.03–0.13" excludes the paper's
  own ±0.2; "μ̂≈1.80 across the whole grid" holds in-range only.
- appendix.tex: the ω out-of-range grid still says {0.5, 1, 8, 12} (F7 was fixed only in main.tex); the
  VLM pass's "0.3 h" is 0.17 h of logged scoring time.
- STEP1/STEP5 reports: the four small slips were corrected on 2026-12-01 (correction notes at the end of
  each report).
- Unreproducible from data: the 25.3 GB / 14.25 GB VRAM figures and "A100 40 GB" (v1 never logged them;
  the Panther v1 runs used A100 80 GB PCIe), and the step 3 repeated-draw test (119/120, 0/40), which
  was never saved. To recreate it, add a fixed-seed repeated-draw mode to `v2_design_selftest.py`.
- Licenses (see the archive's README): HunyuanVideo-1.5 outputs may not be shown in the EU/UK/South
  Korea; settled 2026-12-04 (no frames in any figure, videos not released, numbers kept). LTX-2 has an
  unclear revenue clause; settled 2026-12-05 the same way as a precaution (no generated frame in any
  figure, videos not released, numbers kept). Whether HBKU may use LTX-2 without a paid licence was not asked.
  The appendix's "DynamiCrafter weights: research/non-commercial" is the model-card wording; the weight
  repos themselves carry an Apache-2.0 file.

## First commands when you are back

```bash
cd "/export/home/rakh90100/Rasul_research_ideas (2)/4-ICLR"     # after git clone/pull
bash REVISION/restore.sh data              # 9.5 GB, sha256-checked
bash REVISION/restore.sh check             # all numbers recompute; counts must match PROVENANCE.md
# for step 6 (frame-channel pilot), on a shared server:
bash REVISION/restore.sh envs
bash REVISION/restore.sh weights step6     # ~319 GB, several hours
cd REVISION/slurm/v2
sbatch --array=0-0 20_sweep_a100.sh "$PWD/pilot_frame_a100.tasks"
sbatch --array=0-2 20_sweep_h200.sh "$PWD/pilot_frame_h200.tasks"
```

Then ask Claude to check the pilot (key-frame errors first) and decide between a full frame-channel
sweep of 304 clips (~46 GPU-h) or 152 (~23 GPU-h).
