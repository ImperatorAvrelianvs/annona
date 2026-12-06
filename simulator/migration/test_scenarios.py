from pathlib import Path
import json, subprocess, tempfile, sys, numpy as np, pandas as pd
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root));from annona.algorithms import load_network,lp_oracle,physical_realization
path=root/'simulator/migration'; text=(path/'migration-preview.html').read_text();payload=json.loads(text.split('<script type="application/json" id="data">',1)[1].split('</script>',1)[0]);net,s,d=load_network(root/'data/model_inputs.npz');M=payload['meta']['M'];rho=payload['meta']['rho'];lam=payload['meta']['lambda_penalty'];eta=payload['meta']['dynamic_calibrated_eta'];initial=np.array(payload['static']['pgd']);regions=np.array([n['region'] for n in payload['nodes']]);cases=[dict(region='Egypt',supplyFactor=1,demandFactor=1,kind='static'),dict(region='Gaul_Germany',supplyFactor=.6,demandFactor=1.15,kind='static'),dict(region='Egypt',supplyFactor=0,demandFactor=1.5,kind='static'),dict(region='Iberia',supplyFactor=.5,demandFactor=1.25,kind='dynamic')]
args=dict(nodes=payload['nodes'],edges=[{k:e[k] for k in ('i','j','c','capacity')} for e in payload['edges']],meta=payload['meta'],initial=initial.tolist(),cases=cases)
# Node uses the identical engine embedded in HTML.
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp);(p/'input.json').write_text(json.dumps(args));(p/'run.mjs').write_text('import fs from "node:fs";import {scenarioEngine} from '+json.dumps((path/'scenario.mjs').as_uri())+';const a=JSON.parse(fs.readFileSync(process.argv[2]));console.log(JSON.stringify(a.cases.map(options=>scenarioEngine({...a,options}))));');out=json.loads(subprocess.check_output(['node',str(p/'run.mjs'),str(p/'input.json')]))
for case,r in zip(cases,out):
 sr=s.copy();dr=d.copy();mask=regions==case['region'];sr[mask]*=case['supplyFactor'];dr[mask]*=case['demandFactor'];
 if case['kind']=='static':
  x=np.array(r['flow']);st=net.stats(x,sr,dr,M);_,opt=lp_oracle(net,sr,dr,M);assert st['violation']<1e-5 and np.isclose(st['objective'],opt,atol=1e-6);assert np.isclose(r['min_shortage'],lp_oracle(type(net)(net.n,net.src,net.dst,np.zeros(net.m),net.K),sr,dr,1)[1],atol=1e-5);print('PASS custom static',case['region'],case['supplyFactor'], 'SSP/LP objective',opt,flush=True)
 else:
  ogd=initial.copy();fixed=initial.copy();prev=initial.copy();cum={k:0. for k in ('ogd','fixed','lagged_lp','oracle')}
  for t in range(12):
   st,dt=(sr,dr) if 3<=t<8 else (s,d);assert np.allclose(st,r['supply'][t]) and np.allclose(dt,r['demand'][t]);oracle=np.array(r['oracle'][t]);_,opt=lp_oracle(net,st,dt,M);assert np.isclose(net.stats(oracle,st,dt,M)['objective'],opt,atol=1e-6)
   for k,x in dict(ogd=ogd,fixed=fixed,lagged_lp=prev,oracle=oracle).items():
    y,m=physical_realization(net,x,st,dt,M,rho);assert np.allclose(y,r[k][t],atol=1e-6);cum[k]+=m['realized_cost']-opt;assert np.isclose(cum[k],r['metrics'][k][t]['cumulative_regret'],atol=1e-5)
   ogd=net.step(ogd,st,dt,M,lam,eta);prev=oracle.copy()
  print('PASS 12-period live shock: all four strategies, 48 feasible frames, oracle/LP, online timing and Python/JS updates',flush=True)
