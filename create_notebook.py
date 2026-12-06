"""Create the portable, executed ANNONA research notebook from current audited results."""
from pathlib import Path
import os, base64
import nbformat as nbf
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output
ROOT=Path(__file__).resolve().parent
md=nbf.v4.new_markdown_cell;code=nbf.v4.new_code_cell
cells=[md('''# ANNONA — The Tyranny of the Wagon
## v0.2 · Complete ORBIS / Itiner-e backend
**Reference period: AD 150–200; demographic anchor c. AD 164.** This is an extrapolated historical scenario, not a dated agricultural census. All uploaded ORBIS vertices and arcs are used; Itiner-e candidate road paths are separate geometry data. The HYDE upload contains reference land areas, not the AD 200 economic rasters. See `SOURCES.md` and `docs/MATHEMATICS.md`.

The outputs below were executed locally in IPython using the final rebuilt and audited data. Inspect without rerunning. On Colab, upload/extract the release ZIP, install `requirements.txt`, and open this notebook in the project root. Set the optional switches below to rebuild the data or rerun the experiments.'''),code('''from pathlib import Path
import os, sys, json, importlib.metadata as meta
import numpy as np
import pandas as pd
from IPython.display import display, Image
candidates=[Path.cwd(), *Path.cwd().parents, Path.cwd()/'ANNONA_v0.2', Path('/content/ANNONA_v0.2')]
ROOT=next((p for p in candidates if (p/'annona/validate.py').is_file()), None)
if ROOT is None: raise FileNotFoundError('Extract ANNONA_v0.2 and open its root first.')
os.chdir(ROOT); sys.path.insert(0,str(ROOT))
pd.options.display.float_format=lambda v: f'{v:,.4f}'
print('Python',sys.version.split()[0]); print({p:meta.version(p) for p in ['numpy','pandas','scipy','geopandas','shapely','rasterio']})
REBUILD_DATA=False
RERUN_EXPERIMENTS=False
if REBUILD_DATA:
    from annona.data import build as build_data
    from annona.roads import build as build_roads
    build_data(ROOT); build_roads(ROOT)
if REBUILD_DATA or RERUN_EXPERIMENTS:
    from annona.experiments import run
    run(ROOT)'''),md('''## 1. Complete historical network
All ORBIS rows retained. Economic eligibility is a reviewable heuristic, not a claim about actual population or site occupation in AD 164. Agricultural and demographic weights differ; the reconstructed local balances are not historical observations. The current scenario applies a 10% reduction in available supply and a 15% increase in demand to 22 selected major sites in Gaul/Germany and Iberia only. Reference values remain in the settlement table.'''),code('''report=json.loads(Path('data/data_report.json').read_text()); display(pd.DataFrame([report]).drop(columns=['reference_audit','regions_all_same_sign']).T.rename(columns={0:'value'}))
n=pd.read_csv('data/settlements.csv'); e=pd.read_csv('data/transport_network.csv'); r=pd.read_csv('data/regional_totals.csv')
display(n.groupby(['role','economic_node']).size().rename('vertices').reset_index())
display(e.groupby('original_type').size().rename('directed arcs').reset_index())
display(r[['region','sites','population','supply_t','demand_t','surplus_sites','deficit_sites']])
display(pd.read_csv('data/western_major_adjustments.csv'))'''),md('''## 2. Road geometry crosswalk
Itiner-e geography supports mapping and route animation later. Match acceptance measures geometric plausibility under documented tolerances, not archaeological certainty. All 24 unmatched arcs are retained in ORBIS for optimization.'''),code('''roads=json.loads(Path('data/road_report.json').read_text()); display(pd.DataFrame([{k:v for k,v in roads.items() if k not in ['settings','unmatched_reasons','note']}]).T.rename(columns={0:'value'}))
match=pd.read_csv('data/road_matches.csv'); display(match.groupby(['matched','reason']).size().rename('arcs').reset_index())'''),md('''## 3. Reproducibility and validation
Recompute each exported frame and compare with the frozen metrics, source arrays and geometry endpoint identities. Unit tests include randomized minimum-cost-flow comparisons.'''),code('''from annona.validate import audit
from annona.algorithms import load_network,ssp,lp_oracle
import unittest
checks=audit(ROOT)
print(json.dumps(checks,indent=2))
res=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests')); assert res.wasSuccessful()'''),md('''## 4. Centralized SSP / discrete optimal transport
The independent LP uses local consumption quantities instead of the residual network. The figure below is an analytical graph plot of ORBIS connectivity, NOT a geographical Itiner-e rendering. Unmet consumption is allowed; physical overcommitment is not.'''),code('''display(pd.read_csv('results/static_sensitivity.csv'))
display(Image(filename='results/static_flows.png'))'''),md('''## 5. Distributed Bellman–Ford and static PGD
Bellman–Ford computes shortest-path distances through synchronous local messages, not shipments. The calibrated projected subgradient and generic theoretical step both use local scarcity signals. Averages are repaired before physical interpretation. The theoretical worst-case bound is loose; the full graph has a substantially larger gap than the old small scenario.'''),code('''bf=pd.read_csv('results/bellman_ford.csv'); display(bf.groupby('source').tail(1)); display(Image(filename='results/bellman_ford.png'))
pg=pd.read_csv('results/pgd_convergence.csv'); display(pg.groupby('method').tail(1)[['method','round','eta','realized_objective','relative_gap','planned_violation','bound']]); display(Image(filename='results/pgd_convergence.png'))'''),md('''## 6. Distributed online learning
Two 48-period synthetic harvest sequences; disjoint calibration. Realized plans are physically feasible after cancellation-only repair. The lagged centralized comparator uses the previous period's full information. The independent LP optimum is the regret reference; the independent minimum-shortage oracle measures avoidable scarcity separately.'''),code('''exp=json.loads(Path('results/experiment_report.json').read_text()); print(json.dumps(exp,indent=2))
display(pd.read_csv('results/ogd_calibration.csv')); display(pd.read_csv('results/dynamic_summary.csv'))
for fn in ['dynamic_smooth.png','dynamic_shock.png','dynamic_shortage.png']: display(Image(filename='results/'+fn))'''),md('''## 7. Interpretation
The larger network and separate production/demand weights generate western trade without prescribed shipment volumes. The online learner improves on the fixed plan, not on the stronger lagged centralized baseline. The model assumes cooperative settlements, common parameters, synchronous communication and serial physical repairs. No measured capacities, ancient annual grain observations, real travel-delay dynamics or validated historical trade shares are claimed. Itiner-e paths are not archaeological proof. Publication rights and attribution need source-specific review; see `SOURCES.md`. The simulator replays these audited outputs; final artistic and website integration are pending.''')]
nb=nbf.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.13.5'},'colab':{'provenance':[]}})
path=ROOT/'ANNONA_experiments.ipynb';os.chdir(ROOT);shell=InteractiveShell.instance();count=0
for i,cell in enumerate(nb.cells):
    if cell.cell_type!='code': continue
    count+=1;cell.execution_count=count
    with capture_output() as cap: result=shell.run_cell(cell.source,store_history=False)
    if result.error_before_exec or result.error_in_exec: raise RuntimeError(f'Cell {i} failed: {result.error_before_exec or result.error_in_exec}')
    cell.outputs=[]
    for name in ('stdout','stderr'):
        if getattr(cap,name):cell.outputs.append(nbf.v4.new_output('stream',name=name,text=getattr(cap,name)))
    for obj in cap.outputs:
        data={k:(base64.b64encode(v).decode('ascii') if isinstance(v,bytes) else v) for k,v in obj.data.items()};cell.outputs.append(nbf.v4.new_output('display_data',data=data,metadata=obj.metadata))
    print('Executed cell',i,flush=True)
nbf.write(nb,path);print('Saved',path)
