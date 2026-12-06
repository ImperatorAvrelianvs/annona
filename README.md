# ANNONA · The Tyranny of the Wagon

**v0.2 — complete research and interactive atlas release**

ANNONA studies how a cooperative logistical network can allocate grain with limited local information. Its historically anchored Roman-world scenario uses c. AD 164 within AD 150–200. The project moves from centralized discrete optimal transport to distributed shortest paths, local static optimization, and constrained online learning. This is a clean replacement for v0.1, not a patch. The complete offline atlas and the Quarto Projects-page files are included. Public deployment and source-rights clearance remain the repository owner’s responsibility.

## Start here

- **Open the atlas:** `website/projects/annona/atlas.html` in a desktop or mobile browser. Everything is embedded, including the historical map and the live solver.
- **Inspect the experiments:** `ANNONA_experiments.ipynb` contains seven executed code cells and six plots, with frozen results.
- **Publish on Otiose Ruminations:** follow `website/INSTALL.md` after reviewing `SOURCES.md`. The article is `website/projects/annona/methodology.qmd`.
- **Reproduce:** follow the commands below. Browser validation logs are in `simulator/migration/final-test-results.txt`.

## What is new

- All 677 ORBIS vertices and 2,208 original directed arcs are imported from the uploaded gorbit archive, including 978 road, 882 coastal, 138 overseas, 204 river and 6 ferry arcs. No hand-drawn optimization corridors remain. Parallel modes and direction-specific expenses are preserved.
- The entire node list is classified in `data/node_classification.csv`: 566 eligible economic sites, 111 routing-only or excluded sites. Role, scope, confidence, raw and corrected coordinates, and the basis of each classification are explicit. Most classifications are heuristic, not individually verified archaeological claims.
- Independent agricultural and demographic weights, 31 selected historical urban estimates, and 15 regional population groups address v0.1's artificially uniform local self-sufficiency. Regional aggregate population, crop-area and production assumptions are preserved as scenario anchors, not as verified historical values. HYDE's provided general reference grids supply available land area, **not dated cropland or population observations**.
- All 14,769 Itiner-e road segments are ingested. 954 of 978 ORBIS road arcs have accepted candidate geographical paths (97.55%); 24 failures are documented. Unknown chronology, conjectured alignments, inferred joins and endpoint connectors remain explicit. These paths are a separate visualization layer and do not alter the optimization graph.

## Targeted western sensitivity scenario

At the user’s request, the current scenario reduces available grain by 10% and increases demand by 15% at 22 major economic sites in Gaul/Germany and Iberia (11 each). Major sites are selected using ORBIS rank 90–100, with Augustodunum and Massilia explicitly included. The rank is a cartographic proxy, not an independently verified city-size classification. The other 655 vertices are unchanged. The original site-level estimates, explicit factors and selection reasons are retained in the data and `inputs/western_major_adjustments.csv`. This is an illustrative sensitivity assumption, not a new historical calibration.

## The mathematical sequence

1. **Centralized static SSP:** solve capacitated minimum-cost flow via residual paths and reduced-cost Dijkstra; verify with an independent consumption-variable LP.
2. **Distributed Bellman–Ford:** propagate shortest-path information through local synchronous messages, compare with Dijkstra. This does not allocate grain; there is **no distributed SSP**.
3. **Distributed static PGD:** clipped projected subgradient updates from local scarcity signals, exact hinge penalties, averaged iterates, cancellation-only repair. Strictly nonsmooth rather than smooth PGD.
4. **Distributed OGD / COCO:** the same local update in a changing environment, advance plans before observation, physically feasible repaired deliveries, joint dynamic-regret/violation bound. Compare with fixed plan and centralized previous-period LP. The latter is an equivalent full-information static solver, not a distributed method.

See [MATHEMATICS.md](docs/MATHEMATICS.md) for derivations, assumptions, proofs and literature. The algorithms model cooperative settlements, not a historical market equilibrium. Repair is a serialized path protocol simulated with a deterministic scheduler; only the gradient and distance updates are strictly local synchronous computations.

## Frozen results (full run)

| Quantity | Result |
|---|---:|
| Scenario population | 61.2 million |
| Available annual grain production | 14.577 Mt |
| Consumption requirement | 12.368 Mt |
| Centralized SSP objective | 1162.03283093 |
| Absolute SSP–LP discrepancy | 3.46 × 10⁻¹⁰ |
| Baseline unmet consumption | zero to numerical tolerance |
| 90% capacity reduction: shortage | 28.056 kt |
| Low production / high demand: shortage | 3,401.024 kt |
| Bellman–Ford final rounds incl. stability check | Roma 31; Alexandria 29 |
| Calibrated static PGD gap, 200,000 rounds | 16.32% |
| Generic theoretical-step PGD gap | 376.91% |

Costs are relative index units, flows in kilotonnes (kt). The generic step bound is very conservative; the calibrated algorithm remains materially suboptimal, despite correct convergence guarantees. 200,000 logical rounds are not a plausible measured Roman communication duration. The full graph makes the distributed problem harder. Do not equate passing numerical checks with empirical historical accuracy.

**Western grain flows:** Gaul/Germany has 61 economic sites (9 deficit sites), and Iberia 43 (11 deficit sites). The revised centralized optimum uses 16 and 19 active internal arcs respectively, up from ten in each before the targeted adjustment. Internal edge throughputs rise from 41.539 to 149.277 kt and 81.519 to 299.569 kt; these are edge-flow sums, not unique tonnes of grain. Both regions retain positive aggregate surpluses. Cross-region outbound edge throughputs are 30.871 and 50.549 kt. No individual shipment is prescribed.

| Synthetic test, 48 periods | OGD regret | Fixed regret | Lagged centralized LP regret |
|---|---:|---:|---:|
| Smooth variation | 88,214.19 | 111,405.75 | 37,767.74 |
| Harvest shock | 283,462.37 | 310,281.40 | 60,640.58 |

The OGD reduces regret relative to a fixed plan by 20.8% and 8.6%, respectively, but the lagged centralized benchmark is stronger. Learning rates use disjoint calibration instances/sequences. All dynamic methods initialize from the same repaired distributed static plan. There are two synthetic sequences, not a statistical superiority claim. Both sequences remain physically capable of feeding the population under the chosen capacities (minimum-shortage oracle ~0); avoidable shortages are distinct from unavoidable scarcity. The finite policy penalty M=25 does not in general guarantee lexicographic minimum shortage; the separate zero-cost oracle measures it.

### Interactive atlas

The self-contained [interactive simulator](simulator/migration/migration-preview.html) now uses the complete v0.2 backend. In Bellman–Ford mode select any of the 677 vertices as origin and destination, replay local distance relaxations in blue, then highlight the recovered shortest path in gold. A capacity-checked hypothetical consignment can be animated along the path. Its flow is separate from all optimization results: it neither reserves capacity nor asserts availability of grain. Dijkstra independently checks the final cost; no distributed SSP is implemented. The browser computes a fresh synchronous BF trace for a newly selected source (bounded in-memory cache for repeated choices). It is a simulated message scheduler, not an asynchronous network protocol.

The static, PGD and OGD research modes retain frozen v0.2 numerical results. The live scenario controls recompute a centralized SSP solution, or a 12-period regional shock with OGD, a fixed plan, lagged centralized SSP and an instantaneous oracle. Live scenarios run in an embedded browser worker; the 48-period frozen comparator uses the independent LP. The live dynamic shock applies to periods 4–8. The regional accounts, current route rankings, timeline, settlement inspector and CSV export all follow the currently selected allocation. The decorative matron and plaque use the approved template artwork. The default display hides shipments smaller than 1 kt; enable **Show inactive network** to inspect the available links. Of 170 internal directed Gaul/Germany links and 136 internal Iberian links, 16 and 19 carry grain in the centralized optimum (15 and 17 at or above 1 kt). There are ten directed cross-region links, four road and six sea; only Emporiae → Narbo (21.659 kt, maritime) carries grain in the baseline SSP solution. All four cross-region road links are unused. These are scenario outcomes, not evidence that Roman commerce was absent. The optimization graph remains ORBIS; Itiner-e supplies candidate road geometry, not extra optimization edges.

## Inspect and reproduce

Open **`ANNONA_experiments.ipynb`** for frozen executed tables, figures and diagnostics. It uses the final exported data by default, with optional rerun switches. Outputs were actually executed locally in IPython, not on Google Colab servers. It is portable to Colab from the extracted project root.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m annona.validate
```

Full offline rebuild from the three included raw uploads (requires the geospatial dependencies and memory for the Itiner-e graph):

```sh
python rebuild.py
python -m unittest discover -s tests -v
```

Or regenerate only numerical experiments with `python -m annona.experiments`. After changing the input scenario, refresh the audited results, executed notebook and browser atlas with `python -m annona.validate`, `python create_notebook.py` and `python simulator/migration/make_preview.py`. Copy the regenerated HTML to `website/projects/annona/atlas.html` before any website refresh. Use the full run, not `--quick`, for the release notebook. `requirements-tested.txt` records the actual environment. The release audit recomputes all 68 PGD checkpoint metrics and 384 feasible dynamic frames (96 oracle frames and 288 strategy frames), checks online update timing, data/edge alignment, source hashes, capacity, mass conservation, road endpoint orientation, and objective and theorem inequalities. The unit tests include 80 randomized SSP/LP comparisons and repair checks. See `results/consistency_report.json` and `results/test_results.txt`.

## Repository guide

- `annona/`: site classification, reference-grid preprocessing, data reconstruction, road matching, four algorithm implementations, experiments and audit.
- `inputs/`: regional scenario parameters and historical anchors (legacy name denotes source register, not a restriction to 116 sites).
- `data/`: complete classified ORBIS network, economy and road geometry crosswalk, model arrays, provenance and diagnostics.
- `results/`: frozen numeric tables and figures, PGD checkpoint arrays and dynamic plans/realized shipments; indexed by `data/model_inputs.npz` and `data/transport_network.csv`.
- `docs/MATHEMATICS.md`: theoretical foundations.
- `docs/SIMULATOR_DESIGN.md`: approved artistic and functional specification implemented in the final atlas.
- `docs/PUBLISHING.md`: installation, Git and publication instructions.
- `raw/`: original uploaded source files, retained in the private ZIP, ignored by Git.
- `tests/`: regression and release-integrity tests.
- `simulator/migration/`: standalone offline v0.2 atlas, exporter, route solver, live scenario worker, map and ornamental assets, browser/unit tests and screenshots. See its README for build/test instructions.
- `website/`: Projects landing page, Quarto atlas wrapper, standalone atlas, accompanying mathematical article and precise installation instructions for Otiose Ruminations.

## Limitations and attribution

Read [SOURCES.md](SOURCES.md) before using or redistributing these data. This is an algorithmically validated reconstruction scenario, not a measured AD 164 grain economy. Dates and historical site roles remain uncertain; route capacities, urban fractions, cultivated hectares, crop yields, retention and synthetic shocks are modelling assumptions. The geography still lacks a precise imperial boundary and agricultural suitability mask. Itiner-e's accepted paths are candidates, not proof of exact routes or dates; most segments are conjectural and date fields are often unknown. Three evident coordinate transpositions are corrected and six distance anomalies retained and flagged. Non-road geometries and 24 unmatched road arcs must not be drawn as archaeologically traced paths.

Start with a **private GitHub repository**. The raw uploads are ignored by Git, but even derived data require source-specific redistribution review (particularly gorbit's API-derived fields). Do not assume that a complete technical release is automatically cleared for public distribution. No historical evidence or numerical claims from the earlier v0.1 outputs should be mixed with v0.2. The final atlas includes live custom harvest optimization and the approved ornamental layout. Quarto integration files are ready to copy; the existing site has not been modified, and Quarto rendering itself has not been executed here. See `website/INSTALL.md` for the short installation procedure.
