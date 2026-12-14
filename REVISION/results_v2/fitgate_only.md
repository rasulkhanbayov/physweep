# P2: fit gate alone, without the camera, shape and static checks (exploratory)

Pre-registered in LOG.md (2026-12-08) after the main results were seen. base = registered rule recomputed here; new = this check. CIs are 95% percentile bootstrap over clips (clip) and over whole (scene seed, noise seed) sweeps (sweep). Shares: p < 0.01.

## main_text

Base reproduces the registered analysis on 27 of 27 pairs.

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | added (by label) |
|---|---|---|---|---|---|
| cogvideox/bouncing_ball | 1 -> 2 | -- -> -- | -- -> -- | -- -> -- | invalid_shape 1 |
| cogvideox/inclined_slide | 11 -> 23 | -0.04 -> 0.06 | [-0.24, 0.08] -> [-0.06, 0.18] | -- -> [0.01, 0.11] | invalid_shape 12 |
| cogvideox/projectile | 57 -> 93 | -0.05 -> 0.03 | [-0.15, 0.05] -> [-0.08, 0.15] | [-0.11, 0.01] -> [-0.03, 0.13] | invalid_shape 27, invalid_camera 9 |
| cogvideox15_i2v/bouncing_ball | 1 -> 1 | -- -> -- | -- -> -- | -- -> -- | 0 |
| cogvideox15_i2v/inclined_slide | 38 -> 41 | 0.04 -> 0.04 | [-0.13, 0.21] -> [-0.13, 0.20] | [-0.00, 0.12] -> [-0.02, 0.11] | invalid_shape 3 |
| cogvideox15_i2v/projectile | 14 -> 15 | -0.01 -> -0.01 | [-0.02, 0.06] -> [-0.02, 0.06] | [-0.03, 0.05] -> [-0.03, 0.05] | invalid_shape 1 |
| cosmos2_2b/bouncing_ball | 5 -> 5 | -0.00 -> -0.00 | [-0.48, 0.48] -> [-0.48, 0.48] | -- -> -- | 0 |
| cosmos2_2b/inclined_slide | 44 -> 44 | -0.01 -> -0.01 | [-0.07, 0.06] -> [-0.07, 0.06] | [-0.03, 0.01] -> [-0.03, 0.01] | 0 |
| cosmos2_2b/projectile | 18 -> 18 | -0.00 -> -0.00 | [-0.02, 0.02] -> [-0.02, 0.02] | [-0.01, 0.03] -> [-0.01, 0.03] | 0 |
| dynamicrafter/bouncing_ball | 0 -> 27 | -- -> -0.74 | -- -> [-3.50, 1.20] | -- -> [-3.40, 0.74] | invalid_static 23, invalid_shape 4 |
| dynamicrafter/inclined_slide | 36 -> 77 | -0.16 -> 0.04 | [-2.19, 1.78] -> [-1.52, 1.70] | [-0.70, 0.06] -> [-0.19, 0.42] | invalid_shape 41 |
| dynamicrafter/projectile | 67 -> 101 | 0.01 -> -0.01 | [-0.02, 0.03] -> [-0.05, 0.03] | [-0.00, 0.02] -> [-0.03, 0.02] | invalid_shape 34 |
| hunyuan15_i2v/bouncing_ball | 8 -> 21 | -5.43 -> -2.13 | [-27.50, 4.34] -> [-7.72, 1.57] | [-37.83, 0.99] -> [-9.17, 0.56] | invalid_shape 13 |
| hunyuan15_i2v/inclined_slide | 96 -> 96 | 0.02 -> 0.02 | [-0.28, 0.32] -> [-0.28, 0.32] | [-0.00, 0.07] -> [-0.00, 0.07] | 0 |
| hunyuan15_i2v/projectile | 57 -> 102 | 0.08 -> 0.13 | [-0.30, 0.37] -> [-0.18, 0.44] | [-0.33, 0.42] -> [-0.11, 0.38] | invalid_shape 45 |
| ltx/bouncing_ball | 5 -> 8 | 3.35 -> 3.35 | [-0.07, 4.72] -> [-0.07, 4.72] | -- -> -- | invalid_static 1, invalid_shape 2 |
| ltx/inclined_slide | 63 -> 70 | -0.28 -> -0.07 | [-1.03, 0.43] -> [-0.84, 0.66] | [-0.91, 0.02] -> [-0.49, 0.26] | invalid_shape 7 |
| ltx/projectile | 18 -> 32 | -0.01 -> -0.09 | [-0.16, 0.13] -> [-0.31, 0.05] | [-0.10, 0.06] -> [-0.35, 0.02] | invalid_shape 14 |
| ltx2/bouncing_ball | 11 -> 12 | -0.18 -> -0.18 | [-1.80, 1.15] -> [-1.80, 1.15] | -- -> -- | invalid_shape 1 |
| ltx2/inclined_slide | 96 -> 96 | -0.03 -> -0.03 | [-0.78, 0.77] -> [-0.78, 0.77] | [-0.08, 0.00] -> [-0.08, 0.00] | 0 |
| ltx2/projectile | 72 -> 80 | -0.05 -> -0.04 | [-0.26, 0.15] -> [-0.24, 0.16] | [-0.16, 0.05] -> [-0.15, 0.07] | invalid_camera 7, invalid_shape 1 |
| wan22_i2v_a14b/bouncing_ball | 47 -> 49 | 0.08 -> 0.08 | [-0.13, 0.32] -> [-0.13, 0.32] | [-0.00, 0.20] -> [-0.00, 0.20] | invalid_shape 2 |
| wan22_i2v_a14b/inclined_slide | 38 -> 38 | -0.05 -> -0.05 | [-1.05, 0.96] -> [-1.05, 0.96] | [-0.51, 0.37] -> [-0.51, 0.37] | 0 |
| wan22_i2v_a14b/projectile | 85 -> 96 | 0.05 -> 0.04 | [-0.10, 0.23] -> [-0.10, 0.21] | [-0.05, 0.18] -> [-0.04, 0.14] | invalid_shape 11 |
| wan22_ti2v_5b/bouncing_ball | 17 -> 25 | 0.71 -> 2.51 | [-0.21, 2.38] -> [0.06, 6.05] | [-0.07, 2.33] -> [0.00, 6.55] | invalid_shape 7, invalid_static 1 |
| wan22_ti2v_5b/inclined_slide | 64 -> 93 | -0.07 -> 0.03 | [-0.50, 0.37] -> [-0.39, 0.45] | [-0.18, 0.05] -> [-0.07, 0.13] | invalid_shape 29 |
| wan22_ti2v_5b/projectile | 38 -> 39 | -0.00 -> -0.00 | [-0.01, 0.00] -> [-0.01, 0.01] | [-0.01, -0.00] -> [-0.01, 0.00] | invalid_shape 1 |

| count | base | new |
|---|---|---|
| clip_contains0 | 24 | 24 |
| clip_excludes1 | 19 | 19 |
| clip_pairs | 24 | 25 |
| decomposed | 20 | 23 |
| sig_noise | 11 | 14 |
| sig_request | 2 | 5 |
| sig_scene | 3 | 4 |
| sweep_contains0 | 19 | 20 |
| sweep_excludes1 | 19 | 21 |
| sweep_pairs | 20 | 22 |

## main_frame

Base reproduces the registered analysis on 10 of 10 pairs.

| pair | valid base -> new | beta base -> new | clip CI base -> new | sweep CI base -> new | added (by label) |
|---|---|---|---|---|---|
| cosmos2_2b/bouncing_ball | 0 -> 0 | -- -> -- | -- -> -- | -- -> -- | 0 |
| cosmos2_2b/inclined_slide | 10 -> 19 | 0.03 -> 0.01 | [-0.07, 0.17] -> [-0.12, 0.18] | [-0.05, 0.22] -> [-0.13, 0.18] | invalid_shape 9 |
| cosmos2_2b/projectile | 0 -> 0 | -- -> -- | -- -> -- | -- -> -- | 0 |
| dynamicrafter/inclined_slide | 85 -> 96 | -0.53 -> 0.24 | [-1.58, 0.42] -> [-0.76, 1.21] | [-1.76, 0.48] -> [-0.71, 1.12] | invalid_shape 11 |
| dynamicrafter/projectile | 102 -> 112 | -0.11 -> -0.04 | [-0.47, 0.29] -> [-0.42, 0.38] | [-0.52, 0.31] -> [-0.42, 0.35] | invalid_shape 10 |
| ltx2/bouncing_ball | 39 -> 39 | 0.28 -> 0.28 | [0.02, 0.54] -> [0.02, 0.54] | [-0.02, 0.63] -> [-0.02, 0.63] | 0 |
| ltx2/inclined_slide | 96 -> 96 | -0.07 -> -0.07 | [-0.82, 0.65] -> [-0.82, 0.65] | [-0.46, 0.27] -> [-0.46, 0.27] | 0 |
| ltx2/projectile | 56 -> 60 | 0.92 -> 0.92 | [0.29, 1.46] -> [0.35, 1.46] | [0.23, 1.60] -> [0.24, 1.58] | invalid_shape 4 |
| wan22_i2v_a14b/inclined_slide | 92 -> 92 | 0.27 -> 0.27 | [0.10, 0.46] -> [0.10, 0.46] | [0.10, 0.44] -> [0.10, 0.44] | 0 |
| wan22_i2v_a14b/projectile | 97 -> 97 | -3.05 -> -3.05 | [-14.43, 10.90] -> [-14.43, 10.90] | [-16.41, 13.37] -> [-16.41, 13.37] | 0 |

| count | base | new |
|---|---|---|
| clip_contains0 | 5 | 5 |
| clip_excludes1 | 6 | 5 |
| clip_pairs | 8 | 8 |
| sweep_contains0 | 6 | 6 |
| sweep_excludes1 | 6 | 5 |
| sweep_pairs | 8 | 8 |
