# ANNONA v0.2 — final interactive atlas

This is the final functional offline atlas of the validated v0.2 backend. The directory name and filename are retained for backwards-compatible build instructions. A byte-identical copy is included in the Quarto website addition. No v0.1 flow arrays or node indexes are used. Open `migration-preview.html` in a browser. It contains the user-provided Wikimedia relief image, numerical data, CSS and scripts. No external network requests are needed for playback. The footer has source links; follow the backend's `SOURCES.md` before any public redistribution.

Rebuild from the existing v0.2 data and results in the repository:

```sh
python simulator/migration/make_preview.py
```

`make_preview.py` needs the backend dependencies, plus Pillow and Shapely. It checks node/edge identities, all 384 feasible dynamic frames, both 34-checkpoint static trajectories, both Bellman–Ford traces, and original route candidate endpoints. Only the calibrated PGD trace is displayed in this component. The dynamic optimum and previous-period centralized comparator are LP solutions (not SSP replays). The displayed metric values are from the regenerated v0.2 experiments with the targeted western sensitivity scenario (22 major economic sites, supply ×0.90, demand ×1.15); frozen results remain available alongside live static and 12-period regional-shock calculations. The live custom scenario uses SSP, while the frozen dynamic comparator uses an independent LP.

Candidate road geometries are projected to the raster's 3000×1856 reference coordinates and simplified to within 0.2 reference-coordinate units. The original coordinates remain in `data/road_paths.json.gz`. At the display level site-snap connectors and non-matched links are dashed; the remaining road paths are geographical candidates, not proof of a precise AD 164 itinerary. Sea and river links are schematic. The color scale is fixed at 350 kt; the largest exported shipment is 335.638 kt. Core line width is capped at 2.4 CSS px. No numerical simulation result is altered.

Browser test:

```sh
python -m pip install playwright
python simulator/migration/test_browser.py
```

The test uses `/usr/bin/chromium` and injects the standalone HTML into a local browser page (the execution environment prohibits file-URL navigation). Desktop and mobile tests compare browser flow arrays to the source data, check labels and all modes, and verify offline operation and reduced-motion support. See `browser-results.txt` and `export-report.json`.

The completed interface includes live scenario controls, analytics, settlement inspector, CSV export, responsive layout and the approved matron and plaque. The Quarto website addition is in `website/`. Before deployment, review source rights and preview the site. The standalone atlas and same-origin `srcdoc` iframe harness passed; local HTTP navigation was blocked and Quarto itself was unavailable.

## Routing laboratory

Select Bellman–Ford, choose any source and destination in the dropdowns or arm the map-pick buttons. Play the local distance-relaxation rounds or jump to the recovered route. The blue arrows mark successful distance updates (not all messages). After convergence, the gold path follows the recovered predecessor edge IDs, with modeled distance, time and minimum edge capacity. Dijkstra verifies the cost; equal-cost alternative paths may differ. Gold particles indicate a hypothetical isolated consignment, not an optimized allocation. Over-capacity, nonpositive and invalid amounts are rejected, and a self-route has no shipment. All actual BF allocation values remain zero. The gold path has a fixed thin highlight; the optional particles use the existing fixed-scale intensity/spacing mapping. The animation is illustrative, not a historical travel-time simulation.

Run `node simulator/migration/test_renderer.mjs` and `node simulator/migration/test_routing.mjs` from the project root after building the HTML. The latter checks all 458,329 ordered endpoint pairs, including self-pairs, against the independent Dijkstra implementation, and the two frozen Python distance traces. See `routing-test-results.txt` and `browser-results.txt`. For browser tests, install Playwright and supply Chromium at `/usr/bin/chromium` (or modify the executable path).

## Live custom scenarios

Select a region, choose static or 12-period dynamic shock, and set supply/demand multipliers. The scenario engine runs in a Blob Web Worker, with cancellation and no network calls. Dynamic shock periods 4–8, otherwise baseline; initial plans are the repaired distributed baseline, and updates use current realized conditions only after commitment. The live scenario scale remains fixed at 350 kt, so values above the scale saturate visually; exact quantities remain in hover data and exported CSV. Run `python simulator/migration/test_scenarios.py` for independent Python LP and online-update comparisons and `python simulator/migration/test_live_browser.py` for desktop/mobile interactive tests. `final-test-results.txt` records the final regression run.
