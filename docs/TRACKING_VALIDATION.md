# Tracking benchmark and manual validation

**Scope.** One clip (*Kickoff Baker v Benedictine 2014*, Wikimedia Commons, CC BY-SA 4.0, 943 frames, 1080p, **handheld camera**), one detector (the football fine-tuned YOLO11s at imgsz 1280). The detector ran **once** (about 14.7 frames/s on Apple MPS, including warm-up), its raw detections (score >= 0.05) were cached, and every tracker configuration below replays those identical detections. Reproduce with `scripts/benchmark_trackers.py`.

**What this is not.** There are no ground-truth identities, so none of this measures tracking accuracy (no MOTA/IDF1). The columns are behavioural proxies:
- *Tracks*: IDs created. About 22 players are on the field, so hundreds of tracks means heavy fragmentation, junk tracks (crowd, bench, flicker), or both.
- *Median len / >=30f / >=100f*: how long tracks live.
- *Tracks / concurrent*: tracks created divided by median simultaneous tracks. Lower is "less fragmented-looking".
- *Late births*: tracks that start after frame 30 (re-acquisitions or new people).
- *Tracker ms/frame*: association cost only. Detection cost is separate and constant across rows.

**A lower track count is not automatically better.** It can mean fewer ID switches, or distinct players merged into one track, or detections dropped. See the manual check below, which found a duplicate-ID artefact in the "best" configuration.

## Results (measured)
| Config | Tracks | Median len | >=30f | >=100f | Median concurrent | Tracks / concurrent | Late births | Tracker ms/frame |
|---|---|---|---|---|---|---|---|---|
| byte_legacy_conf0.25 | 438 | 7.0 | 80 | 22 | 14.0 | 31.3 | 416 | 0.7 |
| byte_default | 424 | 10.0 | 94 | 27 | 16.0 | 26.5 | 400 | 0.8 |
| byte_low_conf | 486 | 8.0 | 88 | 26 | 15.0 | 32.4 | 453 | 1.0 |
| byte_high_conf | 315 | 12.0 | 83 | 29 | 15.0 | 21.0 | 293 | 0.7 |
| byte_buf15 | 440 | 10.0 | 91 | 30 | 16.0 | 27.5 | 416 | 0.8 |
| byte_buf60 | 398 | 10.5 | 92 | 30 | 16.0 | 24.9 | 374 | 0.9 |
| byte_buf90 | 387 | 11.0 | 92 | 34 | 16.0 | 24.2 | 363 | 1.0 |
| bot_gmc_none | 408 | 11.0 | 99 | 30 | 16.0 | 25.5 | 385 | 0.8 |
| bot_gmc_sparse | 305 | 15.0 | 95 | 41 | 17.0 | 17.9 | 285 | 7.1 |
| bot_gmc_orb | 299 | 14.0 | 95 | 43 | 17.0 | 17.6 | 280 | 57.5 |
| bot_gmc_sparse_buf60 | 277 | 17.0 | 99 | 43 | 17.0 | 16.3 | 257 | 7.1 |
| bot_gmc_sparse_reid | 352 | 12.0 | 100 | 44 | 18.0 | 19.6 | 331 | 59.0 |
| bot_gmc_sparse_reid_buf60 | 327 | 13.0 | 104 | 46 | 18.0 | 18.2 | 306 | 63.6 |
| bot_gmc_sparse_buf90 | 272 | 17.0 | 101 | 44 | 17.0 | 16.0 | 252 | 7.0 |
| byte_default+ROI_v1_TOO_TIGHT | 228 | 11.0 | 57 | 17 | 8.0 | 28.5 | 220 | 0.5 |
| bot_gmc_sparse+ROI_v1_TOO_TIGHT | 143 | 18.0 | 57 | 26 | 9.0 | 15.9 | 137 | 6.6 |
| bot_gmc_sparse_buf60+ROI_v1_TOO_TIGHT | 134 | 18.5 | 55 | 26 | 9.0 | 14.9 | 128 | 6.6 |
| byte_default+ROI | 286 | 10.0 | 64 | 19 | 11.0 | 26.0 | 277 | 0.6 |
| bot_gmc_sparse+ROI | 191 | 17.0 | 70 | 32 | 11.0 | 17.4 | 184 | 6.7 |
| bot_gmc_sparse_buf90+ROI | 178 | 18.0 | 72 | 33 | 11.0 | 16.2 | 171 | 6.8 |

Rows marked `ROI_v1_TOO_TIGHT` used a first region of interest whose bottom edge was too high: it dropped real on-field players when the handheld camera tilted (seen at frame 60). They are kept as a record of that mistake and are **not** results. `+ROI` rows use the corrected polygon (`data/rois/Kickoff_Baker_v_Benedictine_2014.json`).

## What the numbers suggest (for this one clip)
1. **ByteTrack's low-score pass was silently off in my first runs.** I fed the tracker only detections with score >= 0.25, so its second association pass (scores 0.10 to 0.25) never saw any boxes. Enabling it (`byte_default`) gives 424 tracks vs 438 and more long tracks (>=100 frames: 27 vs 22). A real but small effect. A unit test (`test_low_score_pass_bridges_weak_detections`) demonstrates the mechanism on synthetic boxes.
2. **Camera-motion compensation helps on a handheld clip.** BoT-SORT without GMC behaves like ByteTrack (408 tracks). With sparse optical-flow GMC it drops to 305 (-25%) at about +6 ms/frame. ORB GMC is similar (299) but about 8x slower.
3. **Longer track buffers help modestly**: ByteTrack 440 (15 frames) to 387 (90 frames); BoT-SORT+GMC 305 to 272 (90 frames).
4. **Appearance ReID did not help here.** With an ImageNet classifier as the embedding backbone (not football-specific), BoT-SORT+GMC+ReID produced *more* tracks (352 vs 305) and was about 8x slower, with slightly more long tracks. A football-specific ReID model might behave differently; untested.
5. **Lowest fragmentation proxy:** BoT-SORT + sparse-optical-flow GMC + 90-frame buffer (272 tracks, 7 ms/frame). The app suggests it as the "moving camera" preset and ByteTrack (default) as the "fixed camera" preset.
6. **The ROI removes stationary bench and sideline people**, as intended (long tracks >=30 frames fall from 101 to 72, concurrent detections from 17 to 11). A static polygon on a moving camera is only approximate and cannot separate a bench line that sits at the same depth as the field edge (frames 550 and 700).

## Manual continuity check (human judgement, small sample)
Reproduce the images with `scripts/render_continuity.py`. Frames 400 to 520 (every 15th frame, 9 samples), legacy ByteTrack vs BoT-SORT+GMC (buffer 90) + ROI. I followed identifiable players by eye in `docs/validation/continuity_legacy.jpg` and `continuity_botsort_gmc.jpg`:

| Player (how identified) | Legacy ByteTrack | BoT-SORT + GMC |
|---|---|---|
| White jersey #97, front of the left group | one ID throughout (9/9 samples; the label is partly overlapped by neighbouring boxes, read as constant) | one ID throughout (9/9) |
| White player in the middle of that group | one ID for 8 samples, lost at the last (frame 520, motion blur) | one ID throughout (9/9) |
| White player at the top of that group | one ID for 7 samples, then lost | one ID for 7 samples, then briefly unlabelled |
| Small distant orange player (right of the lineup) | **ID changed** between frames 415 and 430 | **ID changed** between frames 415 and 430 |
| Orange upright player at the right | one ID while visible (frames 400 to 475) | one ID while visible (400 to 475, and the same ID again at 520) |

Other observations:
- **Duplicate concurrent IDs on one player** appear in the BoT-SORT run (two IDs on the top-left white player at frames 415 to 445) and, briefly, in the legacy run (frame 430). This is exactly the kind of error a lower "tracks" count hides.
- Players are lost during the motion blur around frames 505 to 520 in both runs.
- For the stable lineup players both configurations kept identities across these 4 seconds; the configurations differ most in total track count, not in these examples.

**Limits of this check:** 5 players, 9 sampled frames, one 4-second window, judged by me from images. It shows the failure modes that exist; it does not estimate a rate.
