# Implementation plan (execute in order; test each before next)
1. env + device.py + io.py schemas
2. detection.py + tracking.py (+cache) -> tests
3. teams.py -> tests
4. calibration.py (own DLT vs cv2) -> tests
5. metrics.py -> tests (known-geometry synthetic)
6. viz.py + app.py
7. evaluation.py + train.py (dataset acquisition needs source/licence check)
8. real data run, README with measured results only
