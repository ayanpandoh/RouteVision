# RouteVision design system

Product register (see `PRODUCT.md`): the interface serves an analyst in the middle of a task. Direction from the brief: minimal, functional, data-dense, closer to Linear, Hudl and PFF than to a marketing dashboard.

## Why the previous frontend looked generated
- A vertically scrolling Streamlit document: no persistent workspace, no toolbar, controls far from what they affect.
- Many near-identical blocks of label, number and caption; stat strips, pill chips and tinted callouts on every page.
- Streamlit's own widgets (selects, sliders, tabs, data grid) only recoloured, with a system font and no tabular figures.
- The video, field and charts were separate widgets, each rerunning the whole script. Nothing was synchronized.

## Why Streamlit was replaced
Streamlit cannot do what the product needs: `st.video` has no programmable clock, so overlays, field positions and charts cannot follow playback; a pinned toolbar, a no-scroll workspace, a dense sortable table with in-row editing and canvas click interactions would all be iframe components or CSS fighting the framework. The frontend is therefore React + TypeScript + Tailwind with a thin FastAPI layer over the unchanged `routevision` modules. No mock data: every screen reads real files through the API.

## Tokens (`frontend/src/index.css`, `@theme`)
Authored in OKLCH; the single source of truth. A backend test reads the CSS and fails if the annotated-video colours drift from it, if any text or status colour drops below WCAG AA on the panel colour, if any UI neutral or accent reads blue or purple, or if radii leave 4 to 6 px.
- **Neutrals:** charcoal surfaces carrying a trace of the accent hue: side < bg < panel < raised, with hairline borders (`line`, `line2`). No shadows, no gradients, no glow.
- **Accent:** one muted turf green, used for the primary action, selection and the primary chart series.
- **Status:** a 6 px square plus a word (validated, measured, heuristic, experimental). Never colour alone.
- **Teams:** Team A warm orange, Team B pale cyan; used only on football data (boxes, field dots, track rows). The route highlight is a separate yellow.
- **Type:** Geist (variable, bundled locally, no CDN) at 13 px base; sizes 11, 12, 13, 14, 16; Geist Mono for code-like values; `tabular-nums` on every statistic.
- **Spacing and shape:** 4 and 8 px steps; radii 4 and 6 px; 1 px borders.

## Layout
Left sidebar (compact wordmark, Film Room, Player Analysis, Model Evaluation, Settings) and a top toolbar (footage, upload, detector, tracker, region, run, processing status, analysis, export).
- **Film Room:** the video is the primary element, sized exactly to its aspect ratio. A canvas overlay draws boxes from the cached tracking payload on every video frame; the top-down field, timeline, playhead, route trails and the separation and speed charts are driven by the same clock. A detection-density sparkline sits behind the timeline scrubber; the bright span is the play window (draggable). Detection, tracking and calibration live in a collapsible side panel; Calibrate and Region are modes of the video stage, so nothing leaves the screen.
- **Player Analysis:** a sortable table with in-row team correction on the left; the selected player's route, separation and speed on the right; small inline stats instead of cards; experimental measurements carry a subtle label.
- **Model Evaluation:** a numbered research-style document with a sticky section list, grouped bars with direct value labels, an evaluation table, the tracker benchmark, dataset information and the limitations.
- **Settings:** recorded analyses (open any), footage, models, system.

## Charts
Custom SVG components (`components/charts.tsx`): one visual vocabulary (hairline grid, tabular ticks, crosshair readout, shared playhead), no chart-library look, no legends where values can be printed directly.

## Visual QA (what was actually checked)
Screens inspected in a real browser at 1440x900 and 1920x1080: Film Room (review, calibrate, settings panel, selection, playback sync, export menu), Player Analysis, Model Evaluation, Settings. Fixes that came from the screenshots: toolbar crowding, dead black bands around the video, a Player Analysis header that wrapped, an empty right column (now an In frame list), a sparkline path error on empty data, first timeline label clipping. A synthetic calibration fixture was used only to see the field and chart layout and was removed afterwards; numbers on those screens meant nothing.

## Not done or not verified
- Not inspected below 1280 px wide: this is a desktop-first workspace.
- The browser console and a calibration click-through were checked manually; there is no automated end-to-end browser test.
- Keyboard focus styling is present, but a full accessibility audit has not been run.
