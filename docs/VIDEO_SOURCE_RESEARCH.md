# Video source research and manual benchmark curation

Research and visual review: 2026-11-30. This deliverable concerns footage and curation only. Competition data acquisition and trajectory ingestion remain with the main task. No credentials are stored here.

## What exists now

The manifest contains **36 source/reference records, 32 identifiable video sources, 12 local video files (11 distinct SHA-256 hashes), four locally reviewed clip candidates, 19 reviewed local frame samples, zero route-annotated clips, and zero qualified clips**. Eight additional Jefferson browser screenshots, two Diggs screenshots, one Adams screenshot and one Nabers screenshot were inspected through normal playback; these 12 remote samples are recorded separately and are not local benchmark frames. Twenty distinct Rams video candidates below are real official listings, not twenty invented or qualified play intervals. Six destinations could only be verified from their official index links.

No new footage was downloaded. The only live-verified reusable source in this scope, Baker–Benedictine, is already local and shows a kickoff. Duplicating it would not add a receiver-route example. Existing possession and a prior user-requested download do not establish footage reuse or redistribution rights.

Files:

- `data/manifests/video_benchmark.json`: rights, acquisition prerequisites, asset hashes/metadata, clip intervals, review findings and empty annotation fields.
- `data/manifests/video_benchmark.schema.json`: strict JSON Schema, version 1.0.
- `data/manifests/video_source_observations.json`: normal-browser observations and source-player timestamps.
- `data/manifests/local_decode_audit.json`: measured sequential decode counts for the four reviewed local files.
- `data/manifests/review_frames/`: contact sheets used for visual inspection; local review material, not an assertion of redistribution rights.
- `data/manifests/annotation_template.json`: blank manual review form.
- `scripts/curate_video_benchmark.py`: local annotation, inspection, validation and qualification CLI; no downloader and no automatic route labels.
- `data/manifests/test_curation_cli.py`: focused behavioral and command-line checks.

## Flagship: Jefferson at Buffalo, November 13, 2022

The supplied [xg4JFVaEBr4](https://www.youtube.com/watch?v=xg4JFVaEBr4) is playable in the normal browser despite direct web-fetch failures. Its title is *Film with Kevin O'Connell: Inside Look at Justin Jefferson’s Crazy Catch & Other Big Plays vs. Bills*. The page identifies the verified Minnesota Vikings channel and displays **7:46** duration. The description identifies the Week 10 overtime victory over Buffalo during the 2022 regular season.

The public transcript locates the fourth-and-18 discussion around **3:18–5:29**. This is a search window for a reviewer, not a verified uncut play interval. The following screenshots were actually inspected:

| Source-player time | Observed content | Consequence |
| --- | --- | --- |
| 2:19 | End-zone/line view | Receiver route is not available across the whole field in this sample. |
| 3:06 | Studio presenter | Cut away from footage. |
| 3:21 | Broadcast quarterback close-up with fourth-down caption | Not a whole-field calibration frame. |
| 3:36 | Elevated pre-snap view, Jefferson identification card and yellow coaching circles | Useful candidate calibration/identity reference, with graphic occlusion. |
| 3:53 | Studio presenters | Cannot join surrounding video as continuous motion. |
| 4:08 | Wide elevated downfield view with target circle; lines and hashes visible | Promising field context; camera movement, labels and independent geometry still need review. |
| 4:39 | Close sideline/defender replay | Separate camera/sequence; do not propagate one homography across it. |
| 6:12 | Elevated pre-snap view with route arrows; overtime discussion | Different analysis segment; arrows are publisher graphics, not measured ground truth. |

**Next prerequisite:** obtain a rights-holder-authorized downloadable file and permitted benchmark-use scope. Then isolate actual play segments, exclude studio/freeze-frame/telestration discontinuities, verify source-to-local time mapping, annotate snap/throw/arrival/end, receiver identity and visible image trajectory, and assess calibration on independent landmarks across camera motion. Neither a browser screenshot nor a route drawn by the coach establishes calibrated yard coordinates or physical speed. The supplied flagship remains an unqualified source candidate with no local asset.

## Other requested sources

- [Nabers eLeb685yxu4](https://www.youtube.com/watch?v=eLeb685yxu4): normal player displays **6:05**, and the title identifies Giants–Vikings 2024 route footage. At 0:04, the screenshot shows an elevated field view with yard markings and an NFLStudy watermark. The current page displays **Goonz Hockey** as publisher; older search metadata says NFLStudy. Preserve that discrepancy. This compilation has no reviewed per-route boundaries, route labels, or verified licensing grant.
- [Adams uEwx1FZDwig](https://www.youtube.com/watch?v=uEwx1FZDwig): title *Film Room - Davante Adams Career Route Cut-Ups*, publisher **Long Island Wide Receiver Academy**, displayed duration **17:17**. The description identifies an unordered career compilation. At 0:06, the reviewed screenshot shows close broadcast catch/end-zone footage. Each selected play would need game provenance and independent camera/interval review. No label or reuse permission is inferred.
- [Diggs T_AyI8I4O3U](https://www.youtube.com/watch?v=T_AyI8I4O3U): verified **NFL Films**, displayed source duration **6:44** after a normal skip-ad control. The title identifies the Minneapolis Miracle; the description identifies the Saints playoff game. Reviewed samples at 3:22 and 5:23 show a press conference and locker room, respectively. It is an edited narrative source, and those samples do not establish a continuous route interval.
- [Purple Insider film study](https://www.purpleinsider.football/p/film-study-breaking-down-all-10-justin): paid article dated **December 25, 2024**, about Jefferson against **Seattle**, distinct from the Buffalo flagship. The public preview identifies Q1 8:06, third-and-3 at SEA10, and Q1 4:57, first-and-10 at MIN23. Those are game clocks, not video seek positions. Only the public preview was used; no subscriber-only material was acquired. The title's ten catches do not become ten benchmark clips.
- NFL route-tree Jefferson/Diggs 2022: **exact official videos unresolved** within the bounded search. Both requests remain explicit unresolved reference records. Older Diggs route charts and 2023 target charts were not substituted or labeled as the requested 2022 videos. Supply or locate exact official URLs before acquisition review.
- [Falcons Senior Bowl receiver drills](https://www.atlantafalcons.com/video/inside-wide-receiver-drills-at-the-senior-bowl-16756526): official page describes South-team Day 2 WR/DB one-on-ones. The [official January 2016 index](https://www.atlantafalcons.com/sitemap/html/videos/2016/1) dates the item to January 27. No video frames or individual drill reps were reviewed. This is a drill-domain candidate, with rights and delivery still pending.
- [Football-Player-Tracking-Dataset](https://github.com/trevorfiez/Football-Player-Tracking-Dataset): detection/tracking annotations, no raw images; no license file is visible in the top-level listing. The README recommends an unsupported acquisition tool last described as working in May 2017. That route was not executed. Obtain annotation permission plus separately authorized matching footage; verify game identities rather than trusting old home/away descriptions. These are not receiver-route labels.

## Twenty real Rams candidates

Each row points to a distinct page linked from the [official Rams sitemap](https://www.therams.com/sitemap/A). “Page” means its destination was fetched, “index” means the destination returned a cache miss but its URL/title were present in the official sitemap. No Rams frames were viewed. All twenty require footage permission, compliant delivery, local interval selection, identity/route/event annotation and calibration review. A page title names a play, not a verified route class.

| Source ID | Identifiable source | Evidence |
| --- | --- | --- |
| `rams-kupp-49ers-2019` | [Kupp TD / Ramsey interception vs 49ers](https://www.therams.com/video/all-22-cooper-kupp-td-jalen-ramsey-int-vs-49ers) | page |
| `rams-kupp-cardinals-2019` | [Kupp touchdown / Rapp pick-six, Week 13](https://www.therams.com/video/all-22-breaking-down-the-rams-win-over-the-cardinals) | page |
| `rams-everett-seattle-2019` | [Everett 30-yard catch / Gurley TD vs Seattle](https://www.therams.com/video/all-22-gerald-everett-s-30-yard-catch-and-todd-gurley-s-td-vs-seattle) | page |
| `rams-woods-kc` | [Woods touchdown catch against Kansas City](https://www.therams.com/video/all-22-woods-td-catch-against-kansas-city) | index |
| `rams-kupp-saints` | [Kupp touchdown vs Saints, Week 9](https://www.therams.com/video/all-22-kupp-s-touchdown-vs-saints-in-week-9) | index |
| `rams-cooks-saints` | [Cooks touchdown vs Saints, Week 9](https://www.therams.com/video/all-22-cooks-touchdown-vs-saints-in-week-9) | index |
| `rams-woods-vikings` | [Robert Woods touchdown](https://www.therams.com/video/all-22-robert-woods-td) | page |
| `rams-kupp-70` | [Kupp 70-yard touchdown](https://www.therams.com/video/all-22-cooper-kupp-s-70-yard-td) | page |
| `rams-woods-falcons-38` | [Woods 38-yard reception vs Falcons](https://www.therams.com/video/all-22-breaking-down-woods-incredible-38-yard-reception-vs-falcons-20230063) | page |
| `rams-kupp-falcons-14` | [Kupp 14-yard TD vs Falcons](https://www.therams.com/video/all-22-breaking-down-kupp-s-14-yard-td-against-falcons-20230055) | page |
| `rams-kupp-titans` | [Kupp go-ahead touchdown vs Titans](https://www.therams.com/video/all-22-breaking-down-kupp-s-go-ahead-td-against-titans-20149158) | page |
| `rams-higbee-saints` | [Higbee long reception vs Saints](https://www.therams.com/video/all-22-higbee-hauls-in-long-pass-shrugs-off-saints-defenders-19865042) | page |
| `rams-reynolds-first` | [Reynolds first career touchdown](https://www.therams.com/video/all-22-breaking-down-reynolds-first-career-td-19864959) | index |
| `rams-woods-giants` | [Woods first touchdown vs Giants](https://www.therams.com/video/all-22-robert-woods-speeds-by-giants-for-first-td-19724567) | page |
| `rams-watkins-49ers` | [Sammy Watkins vs 49ers](https://www.therams.com/video/all-22-sammy-watkins-vs-49ers-19458646) | page |
| `rams-kupp-colts` | [Cooper Kupp vs Colts](https://www.therams.com/video/all-22-cooper-kupp-vs-colts-19363789) | page |
| `rams-reynolds-chargers` | [Reynolds touchdown vs Chargers](https://www.therams.com/video/all-22-josh-reynolds-td-vs-chargers-19282519) | page |
| `rams-kupp-23` | [Kupp 23-yard touchdown](https://www.therams.com/video/all-22-kupp-s-23-yard-td-catch-19241187) | page |
| `rams-britt-falcons` | [Goff to Britt vs Falcons](https://www.therams.com/video/all-22-goff-to-britt-vs-falcons-18266488) | index |
| `rams-britt-66` | [Kenny Britt 66-yard catch](https://www.therams.com/video/all-22-kenny-britt-s-big-66-yard-catch-18219135) | index |

The Rams' older `/video/all-22` collection URL redirected to the current general video page when opened. Individual official sitemap links are preserved to avoid silently treating the redirect as the requested archive.

## Local files and actual measurements

Frame counts/fps below are container metadata read from the actual files, not search snippets. Durations are estimates from container frames/fps. Sequential decoding separately measured **330 OBJ live frames, 175 OBJ replay frames, 941 Baker frames and 180 Ridley frames**. Baker's container estimates 943, but sequential decoding stops at 941; seeking nominal frame 942 also failed. The Baker clip interval therefore ends at 941. The raw and working Baker copies have identical SHA-256 hashes and count as one unique asset.

| Local asset relative to repository | Container frames | FPS | Dimensions | Estimated seconds |
| --- | ---: | ---: | --- | ---: |
| `data/videos/Kickoff_Baker_v_Benedictine_2014.webm` | 943 | 29.970030 | 1920×1080 | 31.465 |
| `data/videos/NFL_OBJ_Cowboys_2014.mp4` | 330 | 29.970000 | 640×360 | 11.011 |
| `data/videos/OBJ_Every_Angle.mp4` | 2837 | 23.976024 | 640×360 | 118.327 |
| `data/videos/OBJ_Route_Following_Replay.mp4` | 175 | 23.976000 | 640×360 | 7.299 |
| `data/videos/candidates/2018_Falcons_minicamp_highlights.webm` | 939 | 23.976024 | 1280×720 | 39.164 |
| `data/videos/candidates/Atlanta_Falcons_Calvin_Ridley_Route_2018.mp4` | 180 | 29.970000 | 1280×720 | 6.006 |
| `data/videos/candidates/Devin_Singletary_touchdown.webm` | 453 | 30.000000 | 1920×1080 | 15.100 |
| `data/videos/candidates/Justin_Bethel_interception_from_minicamp_day_3.webm` | 331 | 23.976024 | 1280×720 | 13.805 |
| `data/videos/candidates/Minicamp_day_1_highlights_of_WR_Calvin_Ridley.webm` | 577 | 29.970030 | 1920×1080 | 19.253 |
| `data/videos/candidates/NFL_Bills_Bears_Singletary_Touchdown_2021.mp4` | 285 | 30.000000 | 1920×1080 | 9.500 |
| `data/videos/candidates/OBJ_Cowboys_2014_source.mp4` | 2266 | 29.970030 | 640×360 | 75.609 |
| `data/videos/raw/Kickoff_Baker_v_Benedictine_2014.webm` | 943 | 29.970030 | 1920×1080 | 31.465 |

The four contact sheets contain these successfully reviewed local frame samples:

- OBJ live: **0, 82, 165, 247, 329**. Broadcast starts wide, later moves to the catch view. Receiver visibility across the route is inadequate in sampled stages. No unseen path is filled in.
- OBJ replay: **0, 43, 87, 131, 174**. Receiver and nearby defender appear through the sampled progression. Pan/zoom, occlusion and slow-motion timing remain unresolved. Existing source sidecar maps this 175-frame derivative to original frames **[1906, 2081)**. The nominal 23.976 fps is not a verified real-time timebase.
- Baker kickoff: **0, 235, 471, 707**. Spectator crowd occlusion, distant players and camera movement. Rejected from pass-route scope, while available for separately scoped tracking work.
- Ridley practice excerpt: **0, 45, 90, 135, 179**. Ground-level view, receiver motion and jersey 18 visible in later samples; identity comes from the saved title rather than independent verification. Stable field geometry is limited and derivative source-frame mapping is undocumented.

No manually verified receiver trajectory, route class, snap/throw/arrival timing, independent calibration error, or benchmark accuracy was produced. An existing landmark fit residual must not be reused as independent holdout accuracy.

## Rights and acquisition decisions

The manifest records rights separately from publication, local possession and visual quality. `verified_license` or `owner_permission` requires a reviewer, evidence URL and explicit permitted benchmark-use decision. `redistribution_allowed` is separate. All acquisition flags remain false because no new authorized transfer was needed or established.

- Baker: [Commons own-work description and CC BY-SA 4.0 grant](https://commons.wikimedia.org/wiki/File:Kickoff_Baker_v_Benedictine_2014.webm) verified live. Attribute **Paulmcdonald**, link the license, disclose changes, and satisfy ShareAlike for distributed adaptations. Its rights status does not make its kickoff a receiver-route example.
- Ridley/minicamp/Bethel: saved Commons sidecars report CC BY 3.0 and Atlanta Falcons attribution. These remain pending current source verification, not automatic acquisition grants. Ridley's current Commons page fetch failed.
- Singletary: saved sidecar says CC BY 2.0 but also carries a video-license-review-needed category. Rights remain pending; it is described as a rushing touchdown.
- Official NFL/team film and third-party compilations: no relevant reusable footage grant was established. Obtain written permitted use and an approved file-delivery method. [YouTube's terms](https://www.youtube.com/t/terms) constrain downloading and automated access; [NFL terms](https://www.nfl.com/legal/terms/) reserve content rights. No unrestricted ML/republication license was established.

Do not extract stream URLs, use old unsupported downloaders, bypass paid access, or interpret public viewing/subscription access as a general license. A rights holder may deliver a licensed file directly, or an already authorized local file may be registered. The CLI does not fetch footage.

## Manual curation workflow

Run from `/Users/Ayan/Desktop/Projects/RouteVisionAI` using the existing environment. OpenCV and jsonschema are available there; the CLI reports a missing dependency clearly if run in another environment. No dependency files were changed.

```sh
.venv/bin/python scripts/curate_video_benchmark.py summary
.venv/bin/python scripts/curate_video_benchmark.py list --kind sources
.venv/bin/python scripts/curate_video_benchmark.py list --kind clips
.venv/bin/python scripts/curate_video_benchmark.py show obj-replay
.venv/bin/python scripts/curate_video_benchmark.py probe data/videos/OBJ_Route_Following_Replay.mp4
```

For an authorized local source, first record the source's rights evidence and allowed use in the manifest. `add` validates that the source exists, fingerprints the actual file and creates a blank clip. It does not confer rights. The following example re-registers an existing OBJ replay interval **for review only**; it would still fail the rights gate:

```sh
.venv/bin/python scripts/curate_video_benchmark.py add --id obj-replay-review-2 --source obj-official-angles --path data/videos/OBJ_Route_Following_Replay.mp4 --start 0 --end 175
.venv/bin/python scripts/curate_video_benchmark.py frames obj-replay --frames 0 43 87 131 174 --output data/manifests/review_frames/obj-replay-check.jpg
.venv/bin/python scripts/curate_video_benchmark.py template --output data/manifests/manual-review.json
```

`--manifest PATH` goes **before** the subcommand when working on a copy. `frames` returns successful/failed extraction indexes but does not mark them human-reviewed. Its output parent directory must already exist. Review images against actual playback, then edit the blank JSON form with only supported claims. Remove fields you are not updating, especially `split`/`split_group`. Preserve same-play variants in the same group; the two existing OBJ views share `obj-dallas-2014-11-23`.

All event/frame coordinates use **zero-based local asset frames**. Intervals are `[start_frame, end_frame_exclusive)`; event `end` is an included frame, so it must be less than the exclusive interval end. Record `snap`, `throw`, `arrival`, `end` in temporal order. Game clocks and source-player seconds belong in provenance notes until mapped to local frames. Annotate a reviewer/date, receiver identifier and supporting evidence, route class and supporting evidence, with `label_origin: "manual_frame_review"`. Never fill these from filenames, source titles, model tracks or coaching arrows alone.

Create the reviewed receiver footpoint trajectory CSV inside the repository with exactly usable columns **`frame,x_px,y_px`** (additional columns are ignored). It must have finite in-image coordinates, at least two strictly increasing unique frames, cover snap through arrival, and have no gap above the configured five-frame limit. Missing/occluded observations should remain absent; choose another interval or leave the clip unqualified if continuity cannot be supported. Do not turn detector predictions into ground truth by renaming a file.

```sh
.venv/bin/python scripts/curate_video_benchmark.py annotate obj-replay --input data/manifests/manual-review.json
.venv/bin/python scripts/curate_video_benchmark.py qualify obj-replay
.venv/bin/python scripts/curate_video_benchmark.py qualify obj-replay --commit
.venv/bin/python scripts/curate_video_benchmark.py validate
```

Annotation updates preserve source and asset IDs, cannot change rights, and reset prior qualification. The patch is schema-validated before an atomic replacement; invalid patches leave the original manifest intact. Qualification returns **exit 2 and named blockers** when incomplete, including on `--commit`; unsuccessful commits leave the file unchanged. `validate` returns exit 1 for invalid structure/semantics. Success is exit 0.

“Qualified” currently means eligible for the **strict spatial pass-route benchmark**, requiring all of: cleared permitted benchmark use; matching local file hash and source; complete ordered events; manually reviewed receiver/route provenance and trajectory; reviewed continuous receiver visibility and verified real-time timing; camera-motion review; calibration covering the full interval; independently checked calibration with holdout error at or below the provisional **2-yard** threshold. These are curation thresholds, not measured detector/model accuracy. A clip can be useful for detection or route-label research while failing this stricter spatial qualification.

Use independent held-out field landmarks rather than the same clicks used to fit a homography. The calibration evidence should describe reference points, excluded regions, per-shot/frame validity, camera movement and error computation. Freeze frames, slow motion and cuts invalidate speed assumptions until timing is established. The CLI enforces recorded evidence fields and numeric gates; it cannot certify a reviewer's truthfulness or inspect a permission contract automatically.

Before assigning train/validation/test, keep all camera/replay variants of a play in the same `split_group`. The validator rejects explicit group and identical-file hash leakage. Unknown cross-source duplicates still need human game/play reconciliation; do not claim that checksum comparison detects different encodes or cropped versions of the same play.

## Validation and remaining work

Focused curation tests: **10 passed**. They cover unknown rights, event order, schema rejection, source-rights substitution, same-play split leakage, path confinement, changed-file hashes, a fully synthetic positive qualification case, sparse trajectory rejection, refusal to commit an unqualified clip, and annotation/show command behavior. The synthetic fixture is not in the real footage manifest.

Full repository snapshot test run: **193 passed, 4 failed, 1 skipped, 1 deselected** before the last two focused CLI tests were added. Failures outside this owned scope were:

- `tests/test_api.py::test_exports`: video export body empty after unavailable hardware encoder.
- `tests/test_viz.py::test_export_annotated_video_is_readable_and_honours_range`: output unreadable after the same encoder failure.
- `tests/test_calibration_quality.py::test_exact_projective_fit_and_independent_holdout_errors_are_separate`: tuple homography has no `.T` attribute.
- `tests/test_calibration_quality.py::test_holdout_does_not_influence_fit_and_reports_known_yard_errors`: same tuple/matrix interface mismatch.

These files are owned by the main task/other work and were not changed here. Git status could not run because the machine's Xcode license was not accepted; source and artifact verification used direct file reads and tests instead.

The next useful step is authorized delivery of the verified Jefferson flagship source, followed by exact cut/segment review around 3:18–5:29. Existing local OBJ replay can support manual workflow development, but it still lacks permission evidence, timing verification, annotations and independent calibration. Current competition trajectory counts reported by the main task do not imply any video route labels, video acquisition rights or qualified footage.
