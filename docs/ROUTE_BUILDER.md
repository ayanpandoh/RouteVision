# Multi-angle Route Builder

Open **Workspace → Route Builder**. The website now saves editable projects, generates field graphics from them and publishes a reviewed graphic to the welcome page. This is a human-assisted workflow, not automatic cross-camera identity recognition or 3D reconstruction.

## Included OBJ project

The supplied official NFL compilation, https://www.youtube.com/watch?v=818_M8gOnqQ , is downloaded as `data/videos/OBJ_Every_Angle.mp4`. The useful route-following replay at approximately 79.5–86.8 seconds is extracted into `OBJ_Route_Following_Replay.mp4` and processed with the existing fine-tuned model and BoT-SORT (`tracks_59845d869a15`). Metadata preserves exact source frame bounds and frame rate. Broadcast rights are unchanged; no Creative Commons license is asserted.

The starter project includes:
- The original broadcast's calibrated opening and linked receiver #1 / defender #13 tracklets.
- The new replay, with three manually inspected pixel-foot pairs and provisional time anchors. Jersey #13 and #39 are visible in this view. Provisional alignment is **not confirmed**, and no replay field coordinates are invented.

Cross-view automatic registration was investigated and rejected: relaxed SIFT matching produced only five RANSAC inliers. That is insufficient to trust a whole-field transformation. The replay still needs reliable landmarks and reviewed event alignment before contributing to the field graphic. The existing opening remains available; the unseen middle is not automatically filled.

## Workflow

1. Select the included project, or create a new project. Upload local footage and **Add angle**. Each view can use a different clip or a trimmed range within the same compilation.
2. Set the first and last source frames. Match two shared events (for example release and catch) and assign their common play times. Add more anchors if replay speed varies. Check **Alignment reviewed** only after verifying events. Frames outside the anchor interval are excluded.
3. At a known frame, choose **Field landmark**, enter field X/Y, and click the matching point in the image. X includes end zones: goal lines at 10 and 110; Y is 0–53.33 from a consistently chosen sideline. Save at least four non-collinear landmarks. Six or more well-spaced landmarks are preferable.
4. **Follow camera (next 120 frames)** attempts field-feature registration from that reference. It stops when matches are weak, concentrated, or leave the image. Inspect the results; the rejection rules are not an accuracy guarantee. Alternatively calibrate individual frames. Optional interpolation only uses matching landmark sets within a bounded interval and never extrapolates.
5. Choose an existing analysis, enter a track ID, and link it as receiver or defender from the current frame to the view end. Identity across cameras must be visually reviewed. Or choose receiver/defender mode and click a foot position; explicit corrections override linked tracks for that frame. **Manual field estimate** is an optional, separately labeled annotation method and never described as model output.
6. **Save & generate** writes the project and computes projections, selected-pair separation and cross-view conflict warnings. No observations means no trajectory. No simultaneous pair means no separation. Positions differing by more than 3 yd within 0.05s across views are flagged, not averaged.
7. **Publish welcome graphic** saves a snapshot used by the welcome page. Subsequent unsaved edits do not modify that snapshot. Export the generated JSON to retain source view, frame, method and timing for every sample.

## Storage and implementation

`data/cache/route_projects/<id>.json` is the editable project. `welcome.snapshot` is the published graphic. Inputs are validated and saved atomically. Endpoints live under `/api/route-projects`; `/api/route-project-propagation` computes nearby camera registrations; `/api/welcome-route` serves the published snapshot. Backend logic is separate in `routevision/multiview.py`; reusable rendering is in `RouteGraphic.tsx`.

No model weights, original evaluation metrics or archived tracker benchmark results are changed. The green graphic draws connected paths only within one source view for observations ≤0.15 seconds apart. Manual field estimates are hollow points. Multi-view samples retain provenance; cross-camera player positions are never silently averaged and receiver/defender positions from different cameras are never combined into a separation measurement.

## Limits

This workflow does not recover hidden parts of a route without observations. Moving cameras require trustworthy planar calibration. Slow motion needs event-based alignment; identical source timestamps do not mean identical play times. Foot points from bounding boxes can be wrong during occlusion or jumping. Manual estimates have unquantified error. Calibration fit residual is not physical-position accuracy. Later replay calibration remains outstanding in the seeded OBJ example.
