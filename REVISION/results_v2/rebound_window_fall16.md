# P1: fit window ending at a rebound above the floor (exploratory; corrected rule, a rise counts only after a fall of more than 16 px)

Pre-registered in LOG.md (2026-12-08) after the main results were seen. base = registered rule recomputed here; new = this check. CIs are 95% percentile bootstrap over clips (clip) and over whole (scene seed, noise seed) sweeps (sweep). Shares: p < 0.01.

## main_text

Base reproduces the registered analysis on 27 of 27 pairs.
Refitting stored tracks with the registered window reproduces the stored label for 1872 of 1872 projectile/slide clips (max |theta difference| 0.0064).

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | window changed / label changed |
|---|---|---|---|---|---|
| cogvideox/bouncing_ball | 1 -> 1 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| cogvideox/inclined_slide | 11 -> 11 | -0.04 -> -0.06 | [-0.24, 0.08] -> [-0.19, 0.00] | -- -> -- | 8 / 1 |
| cogvideox/projectile | 57 -> 57 | -0.05 -> -0.05 | [-0.15, 0.05] -> [-0.15, 0.05] | [-0.11, 0.01] -> [-0.11, 0.01] | 0 / 0 |
| cogvideox15_i2v/bouncing_ball | 1 -> 1 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| cogvideox15_i2v/inclined_slide | 38 -> 38 | 0.04 -> 0.03 | [-0.13, 0.21] -> [-0.10, 0.16] | [-0.00, 0.12] -> [-0.00, 0.08] | 15 / 3 |
| cogvideox15_i2v/projectile | 14 -> 20 | -0.01 -> 0.05 | [-0.02, 0.06] -> [0.00, 0.13] | [-0.03, 0.05] -> [0.01, 0.08] | 20 / 9 |
| cosmos2_2b/bouncing_ball | 5 -> 5 | -0.00 -> -0.00 | [-0.48, 0.48] -> [-0.48, 0.48] | -- -> -- | 0 / 0 |
| cosmos2_2b/inclined_slide | 44 -> 50 | -0.01 -> 0.01 | [-0.07, 0.06] -> [-0.07, 0.09] | [-0.03, 0.01] -> [0.00, 0.03] | 28 / 9 |
| cosmos2_2b/projectile | 18 -> 20 | -0.00 -> -0.00 | [-0.02, 0.02] -> [-0.01, 0.01] | [-0.01, 0.03] -> [-0.01, 0.00] | 18 / 5 |
| dynamicrafter/bouncing_ball | 0 -> 0 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| dynamicrafter/inclined_slide | 36 -> 36 | -0.16 -> -0.16 | [-2.19, 1.78] -> [-2.19, 1.78] | [-0.70, 0.06] -> [-0.70, 0.06] | 10 / 2 |
| dynamicrafter/projectile | 67 -> 67 | 0.01 -> 0.01 | [-0.02, 0.03] -> [-0.02, 0.03] | [-0.00, 0.02] -> [-0.00, 0.02] | 0 / 0 |
| hunyuan15_i2v/bouncing_ball | 8 -> 8 | -5.43 -> -5.43 | [-27.50, 4.34] -> [-27.50, 4.34] | [-37.83, 0.99] -> [-37.83, 0.99] | 0 / 0 |
| hunyuan15_i2v/inclined_slide | 96 -> 96 | 0.02 -> 0.02 | [-0.28, 0.32] -> [-0.28, 0.32] | [-0.00, 0.07] -> [-0.00, 0.07] | 5 / 0 |
| hunyuan15_i2v/projectile | 57 -> 57 | 0.08 -> 0.20 | [-0.30, 0.37] -> [-0.00, 0.41] | [-0.33, 0.42] -> [-0.01, 0.44] | 8 / 3 |
| ltx/bouncing_ball | 5 -> 5 | 3.35 -> 3.35 | [-0.07, 4.72] -> [-0.07, 4.72] | -- -> -- | 0 / 0 |
| ltx/inclined_slide | 63 -> 63 | -0.28 -> -0.21 | [-1.03, 0.43] -> [-0.89, 0.47] | [-0.91, 0.02] -> [-0.71, 0.02] | 13 / 0 |
| ltx/projectile | 18 -> 20 | -0.01 -> -0.08 | [-0.16, 0.13] -> [-0.40, 0.13] | [-0.10, 0.06] -> [-0.35, 0.03] | 39 / 4 |
| ltx2/bouncing_ball | 11 -> 11 | -0.18 -> -0.18 | [-1.80, 1.15] -> [-1.80, 1.15] | -- -> -- | 0 / 0 |
| ltx2/inclined_slide | 96 -> 96 | -0.03 -> -0.03 | [-0.78, 0.77] -> [-0.85, 0.76] | [-0.08, 0.00] -> [-0.07, 0.00] | 5 / 0 |
| ltx2/projectile | 72 -> 76 | -0.05 -> 0.04 | [-0.26, 0.15] -> [-0.31, 0.39] | [-0.16, 0.05] -> [-0.11, 0.23] | 13 / 4 |
| wan22_i2v_a14b/bouncing_ball | 47 -> 47 | 0.08 -> 0.08 | [-0.13, 0.32] -> [-0.13, 0.32] | [-0.00, 0.20] -> [-0.00, 0.20] | 0 / 0 |
| wan22_i2v_a14b/inclined_slide | 38 -> 38 | -0.05 -> -0.05 | [-1.05, 0.96] -> [-1.05, 0.96] | [-0.51, 0.37] -> [-0.51, 0.37] | 0 / 0 |
| wan22_i2v_a14b/projectile | 85 -> 91 | 0.05 -> 0.05 | [-0.10, 0.23] -> [-0.09, 0.20] | [-0.05, 0.18] -> [-0.04, 0.17] | 6 / 6 |
| wan22_ti2v_5b/bouncing_ball | 17 -> 17 | 0.71 -> 0.71 | [-0.21, 2.38] -> [-0.21, 2.38] | [-0.07, 2.33] -> [-0.07, 2.33] | 0 / 0 |
| wan22_ti2v_5b/inclined_slide | 64 -> 64 | -0.07 -> -0.11 | [-0.50, 0.37] -> [-0.58, 0.35] | [-0.18, 0.05] -> [-0.29, 0.05] | 7 / 0 |
| wan22_ti2v_5b/projectile | 38 -> 41 | -0.00 -> 0.00 | [-0.01, 0.00] -> [-0.03, 0.03] | [-0.01, -0.00] -> [-0.00, 0.01] | 5 / 3 |

| count | base | new |
|---|---|---|
| clip_contains0 | 24 | 23 |
| clip_excludes1 | 19 | 19 |
| clip_pairs | 24 | 24 |
| decomposed | 20 | 20 |
| sig_noise | 11 | 11 |
| sig_request | 2 | 2 |
| sig_scene | 3 | 4 |
| sweep_contains0 | 19 | 18 |
| sweep_excludes1 | 19 | 19 |
| sweep_pairs | 20 | 20 |

## main_frame

Base reproduces the registered analysis on 10 of 10 pairs.
Refitting stored tracks with the registered window reproduces the stored label for 832 of 832 projectile/slide clips (max |theta difference| 0.13).

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | window changed / label changed |
|---|---|---|---|---|---|
| cosmos2_2b/bouncing_ball | 0 -> 0 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| cosmos2_2b/inclined_slide | 10 -> 23 | 0.03 -> -0.12 | [-0.07, 0.17] -> [-0.30, 0.07] | [-0.05, 0.22] -> [-0.26, 0.10] | 19 / 17 |
| cosmos2_2b/projectile | 0 -> 13 | -- -> -0.49 | -- -> [-1.66, 0.12] | -- -> [-1.78, -0.17] | 39 / 15 |
| dynamicrafter/inclined_slide | 85 -> 85 | -0.53 -> -0.53 | [-1.58, 0.42] -> [-1.58, 0.42] | [-1.76, 0.48] -> [-1.76, 0.48] | 5 / 0 |
| dynamicrafter/projectile | 102 -> 102 | -0.11 -> -0.11 | [-0.47, 0.29] -> [-0.47, 0.29] | [-0.52, 0.31] -> [-0.52, 0.31] | 0 / 0 |
| ltx2/bouncing_ball | 39 -> 39 | 0.28 -> 0.28 | [0.02, 0.54] -> [0.02, 0.54] | [-0.02, 0.63] -> [-0.02, 0.63] | 0 / 0 |
| ltx2/inclined_slide | 96 -> 96 | -0.07 -> -0.07 | [-0.82, 0.65] -> [-0.82, 0.65] | [-0.46, 0.27] -> [-0.46, 0.27] | 0 / 0 |
| ltx2/projectile | 56 -> 89 | 0.92 -> 0.75 | [0.29, 1.46] -> [0.49, 1.01] | [0.23, 1.60] -> [0.53, 1.00] | 45 / 33 |
| wan22_i2v_a14b/inclined_slide | 92 -> 93 | 0.27 -> 0.26 | [0.10, 0.46] -> [0.09, 0.45] | [0.10, 0.44] -> [0.10, 0.43] | 5 / 1 |
| wan22_i2v_a14b/projectile | 97 -> 101 | -3.05 -> -2.73 | [-14.43, 10.90] -> [-12.84, 11.14] | [-16.41, 13.37] -> [-15.41, 13.64] | 6 / 4 |

| count | base | new |
|---|---|---|
| clip_contains0 | 5 | 6 |
| clip_excludes1 | 6 | 7 |
| clip_pairs | 8 | 9 |
| sweep_contains0 | 6 | 6 |
| sweep_excludes1 | 6 | 7 |
| sweep_pairs | 8 | 9 |

## api_text

Refitting stored tracks with the registered window reproduces the stored label for 728 of 728 projectile/slide clips (max |theta difference| 0.013).

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | window changed / label changed |
|---|---|---|---|---|---|
| cogvideox/bouncing_ball | 2 -> 2 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| cogvideox/inclined_slide | 19 -> 19 | -0.10 -> -0.32 | [-0.32, 0.07] -> [-1.30, 0.60] | [-0.32, 0.07] -> [-1.30, 0.60] | 7 / 0 |
| cogvideox/projectile | 23 -> 24 | -0.10 -> -0.09 | [-0.48, 0.33] -> [-0.43, 0.30] | [-0.48, 0.33] -> [-0.43, 0.30] | 4 / 1 |
| dynamicrafter/bouncing_ball | 1 -> 1 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| dynamicrafter/inclined_slide | 13 -> 13 | 0.83 -> 0.83 | [-0.50, 3.06] -> [-0.50, 3.06] | [-0.50, 3.06] -> [-0.50, 3.06] | 9 / 2 |
| dynamicrafter/projectile | 23 -> 23 | 0.04 -> 0.04 | [-0.03, 0.12] -> [-0.03, 0.12] | [-0.03, 0.12] -> [-0.03, 0.12] | 1 / 0 |
| hunyuan15_i2v/bouncing_ball | 3 -> 3 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| hunyuan15_i2v/inclined_slide | 47 -> 47 | 0.27 -> 0.27 | [0.06, 0.50] -> [0.06, 0.50] | [0.06, 0.50] -> [0.06, 0.50] | 0 / 0 |
| hunyuan15_i2v/projectile | 45 -> 45 | -0.11 -> -0.16 | [-0.52, 0.31] -> [-0.55, 0.21] | [-0.52, 0.31] -> [-0.55, 0.21] | 10 / 2 |
| ltx/bouncing_ball | 4 -> 4 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| ltx/inclined_slide | 22 -> 22 | -1.67 -> -1.67 | [-4.06, 1.88] -> [-4.06, 1.88] | [-4.06, 1.88] -> [-4.06, 1.88] | 6 / 0 |
| ltx/projectile | 7 -> 7 | -0.23 -> -0.23 | [-1.75, 0.40] -> [-1.75, 0.40] | [-1.75, 0.40] -> [-1.75, 0.40] | 12 / 0 |
| ltx2/bouncing_ball | 7 -> 7 | 0.61 -> 0.61 | [-0.29, 0.98] -> [-0.29, 0.98] | [-0.29, 0.98] -> [-0.29, 0.98] | 0 / 0 |
| ltx2/inclined_slide | 42 -> 42 | 0.40 -> 0.40 | [-0.70, 1.56] -> [-0.70, 1.56] | [-0.70, 1.56] -> [-0.70, 1.56] | 1 / 0 |
| ltx2/projectile | 35 -> 39 | 0.64 -> 0.33 | [-0.09, 1.51] -> [-0.65, 1.21] | [-0.09, 1.51] -> [-0.65, 1.21] | 9 / 4 |
| wan22_i2v_a14b/bouncing_ball | 9 -> 9 | 0.09 -> 0.09 | [-2.96, 2.04] -> [-2.96, 2.04] | [-2.96, 2.04] -> [-2.96, 2.04] | 0 / 0 |
| wan22_i2v_a14b/inclined_slide | 22 -> 22 | 0.23 -> 0.24 | [-0.90, 1.50] -> [-0.88, 1.50] | [-0.90, 1.50] -> [-0.88, 1.50] | 1 / 0 |
| wan22_i2v_a14b/projectile | 36 -> 37 | 0.10 -> 0.05 | [-0.12, 0.32] -> [-0.15, 0.29] | [-0.12, 0.32] -> [-0.15, 0.29] | 4 / 2 |
| wan22_ti2v_5b/bouncing_ball | 6 -> 6 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| wan22_ti2v_5b/inclined_slide | 34 -> 34 | 1.11 -> 0.83 | [-0.45, 2.93] -> [-0.58, 2.68] | [-0.45, 2.93] -> [-0.58, 2.68] | 4 / 1 |
| wan22_ti2v_5b/projectile | 34 -> 36 | 0.00 -> 0.01 | [-0.03, 0.05] -> [-0.04, 0.10] | [-0.03, 0.05] -> [-0.04, 0.10] | 4 / 2 |

| count | base | new |
|---|---|---|
| clip_contains0 | 15 | 15 |
| clip_excludes1 | 9 | 9 |
| clip_pairs | 16 | 16 |
| sweep_contains0 | 15 | 15 |
| sweep_excludes1 | 9 | 9 |
| sweep_pairs | 16 | 16 |

## shaded_text

Base reproduces the registered analysis on 12 of 12 pairs.
Refitting stored tracks with the registered window reproduces the stored label for 416 of 416 projectile/slide clips (max |theta difference| 0.0062).

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | window changed / label changed |
|---|---|---|---|---|---|
| cosmos2_2b/bouncing_ball | 0 -> 0 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| cosmos2_2b/inclined_slide | 27 -> 31 | -0.01 -> -0.01 | [-0.07, 0.06] -> [-0.06, 0.05] | [-0.02, 0.00] -> [-0.02, 0.00] | 11 / 4 |
| cosmos2_2b/projectile | 2 -> 4 | -- -> -- | -- -> -- | -- -> -- | 11 / 5 |
| dynamicrafter/bouncing_ball | 3 -> 3 | -- -> -- | -- -> -- | -- -> -- | 0 / 0 |
| dynamicrafter/inclined_slide | 7 -> 7 | 0.32 -> 0.32 | [-1.16, 1.70] -> [-1.16, 1.70] | -- -> -- | 4 / 4 |
| dynamicrafter/projectile | 15 -> 15 | 0.00 -> 0.00 | [-0.07, 0.05] -> [-0.07, 0.05] | [-0.11, 0.02] -> [-0.11, 0.02] | 1 / 0 |
| ltx2/bouncing_ball | 8 -> 8 | 0.21 -> 0.21 | [-0.15, 0.56] -> [-0.15, 0.56] | -- -> -- | 0 / 0 |
| ltx2/inclined_slide | 45 -> 45 | -0.08 -> -0.08 | [-0.28, 0.07] -> [-0.28, 0.07] | [-0.29, 0.04] -> [-0.29, 0.04] | 0 / 0 |
| ltx2/projectile | 31 -> 36 | -0.64 -> -0.05 | [-1.49, 0.09] -> [-0.93, 0.71] | [-1.28, -0.04] -> [-0.86, 0.68] | 18 / 5 |
| wan22_i2v_a14b/bouncing_ball | 22 -> 22 | 0.00 -> 0.00 | [-0.36, 0.39] -> [-0.36, 0.39] | [-0.00, 0.01] -> [-0.00, 0.01] | 0 / 0 |
| wan22_i2v_a14b/inclined_slide | 14 -> 14 | 0.01 -> 0.01 | [-0.04, 0.05] -> [-0.04, 0.05] | -- -> -- | 0 / 0 |
| wan22_i2v_a14b/projectile | 46 -> 49 | 0.39 -> 0.39 | [-0.72, 1.73] -> [-0.62, 1.63] | [0.04, 1.02] -> [0.05, 0.86] | 7 / 5 |

| count | base | new |
|---|---|---|
| clip_contains0 | 9 | 9 |
| clip_excludes1 | 7 | 7 |
| clip_pairs | 9 | 9 |
| sweep_contains0 | 4 | 5 |
| sweep_excludes1 | 5 | 6 |
| sweep_pairs | 6 | 6 |

## photo_text

Base reproduces the registered analysis on 4 of 4 pairs.
Refitting stored tracks with the registered window reproduces the stored label for 448 of 448 projectile/slide clips (max |theta difference| 0.024).

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | window changed / label changed |
|---|---|---|---|---|---|
| cosmos2_2b/projectile | 23 -> 39 | 0.06 -> 0.09 | [-0.03, 0.12] -> [-0.03, 0.19] | [-0.00, 0.09] -> [-0.06, 0.21] | 64 / 25 |
| dynamicrafter/projectile | 38 -> 38 | 0.27 -> 0.27 | [-0.34, 0.88] -> [-0.34, 0.88] | [-0.36, 0.86] -> [-0.36, 0.86] | 9 / 1 |
| ltx2/projectile | 34 -> 34 | -0.07 -> -0.12 | [-0.58, 0.39] -> [-0.60, 0.31] | [-0.39, 0.21] -> [-0.40, 0.07] | 7 / 0 |
| wan22_i2v_a14b/projectile | 79 -> 80 | 0.06 -> 0.04 | [-0.08, 0.21] -> [-0.08, 0.20] | [-0.04, 0.17] -> [-0.04, 0.15] | 2 / 1 |

| count | base | new |
|---|---|---|
| clip_contains0 | 4 | 4 |
| clip_excludes1 | 4 | 4 |
| clip_pairs | 4 | 4 |
| sweep_contains0 | 4 | 4 |
| sweep_excludes1 | 4 | 4 |
| sweep_pairs | 4 | 4 |

## photo_frame

Base reproduces the registered analysis on 1 of 1 pairs.
Refitting stored tracks with the registered window reproduces the stored label for 112 of 112 projectile/slide clips (max |theta difference| 0.0031).

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | window changed / label changed |
|---|---|---|---|---|---|
| ltx2/projectile | 38 -> 57 | 1.75 -> 0.96 | [0.59, 2.79] -> [0.38, 1.49] | [0.03, 3.09] -> [0.33, 1.53] | 37 / 22 |

| count | base | new |
|---|---|---|
| clip_contains0 | 0 | 0 |
| clip_excludes1 | 0 | 0 |
| clip_pairs | 1 | 1 |
| sweep_contains0 | 0 | 0 |
| sweep_excludes1 | 0 | 0 |
| sweep_pairs | 1 | 1 |

## LTX-2, frame channel, projectile: valid clips per requested g

| g | base | new |
|---|---|---|
| 1.6 | 16 | 16 |
| 5 | 10 | 15 |
| 7 | 10 | 15 |
| 9.8 | 6 | 14 |
| 12 | 6 | 14 |
| 15 | 5 | 10 |
| 25 | 3 | 5 |
