"""Reproducible experiments on the historical scenario, with synthetic temporal shocks."""
from pathlib import Path
import json,time
import numpy as np
import pandas as pd
from .algorithms import Network,load_network,ssp,lp_oracle,bellman_ford,dijkstra,static_pgd,physical_realization
ROOT=Path(__file__).resolve().parents[1]
M=25.; RHO=.02; DELTA=1.

def series(s,d,regions,T,seed,kind):
    rng=np.random.default_rng(seed);names,group=np.unique(regions,return_inverse=True);G=len(names)
    phases=rng.uniform(0,2*np.pi,G);x=np.zeros(G);a=[]
    for t in range(T):
        x=.93*x+rng.normal(0,.012,G)
        factor=1+.065*np.sin(2*np.pi*t/40+phases)+x
        if kind=='shock' and T//3<=t<2*T//3:
            factor[names=='Egypt']*=.45;factor[names=='Maghreb']*=.70
        f=np.clip(factor,.25,1.35);dem=np.clip(1+.015*np.sin(2*np.pi*t/55+phases),.97,1.03)
        a.append((s*f[group],d*dem[group]))
    return a

def oracle_sequence(net,seq):
    result=[];zero=Network(net.n,net.src,net.dst,np.zeros(net.m),net.K)
    for s,d in seq:
        u,ref=lp_oracle(net,s,d,M);val=net.stats(u,s,d,M);assert np.isclose(val['objective'],ref,atol=1e-5)
        z,_=lp_oracle(zero,s,d,1.)
        result.append((u,val['objective'],net.stats(z,s,d,M)['shortage']))
    return result

def online(net,seq,oracle,initial,eta,kind,record=None):
    """Exactly one OGD update after each feedback; no oracle used in its decisions."""
    lam=RHO*(net.n-1)+DELTA;x=initial.copy();rows=[];cum=q=path=0.;previous=None
    D=np.linalg.norm(net.K);H=np.sqrt(net.m)*(net.c.max()+M+lam)
    for t,((s,d),(u,opt,minshort)) in enumerate(zip(seq,oracle),1):
        y,a=physical_realization(net,x,s,d,M,RHO);F=a['realized_cost'];reg=F-opt
        if record is not None: record.append((x.copy(),y.copy()))
        assert reg>=-1e-5
        V=a['planned_violation'];sur=a['planned_objective']+lam*V
        assert F+DELTA*V<=sur+1e-5
        assert a['revision_kt']<=(net.n-1)*V+1e-5
        cum+=reg;q+=V
        if previous is not None:path+=np.linalg.norm(u-previous)
        previous=u
        bound=(D*D+2*D*path)/(2*eta)+eta*H*H*t/2 if kind=='OGD' else np.nan
        if kind=='OGD':assert cum+DELTA*q<=bound+1e-5
        rows.append(dict(period=t,method=kind,eta=eta,**a,optimal_cost=opt,regret=reg,cumulative_regret=cum,cumulative_violation=q,min_shortage=minshort,avoidable_shortage=max(0,a['shortage']-minshort),comparator_path_length=path,joint_bound=bound,total_supply=s.sum(),total_demand=d.sum()))
        if kind=='OGD':x=net.step(x,s,d,M,lam,eta)
        elif kind=='Lagged LP':x=u.copy() # only after reveal, next period
        elif kind=='Fixed':pass
        else:raise ValueError(kind)
    return pd.DataFrame(rows)

def run(root=ROOT,quick=False):
    root=Path(root);out=root/'results';out.mkdir(exist_ok=True)
    net,s,d=load_network(root/'data/model_inputs.npz');hubs=pd.read_csv(root/'data/settlements.csv');edges=pd.read_csv(root/'data/transport_network.csv')
    start=time.perf_counter();u,rounds=ssp(net,s,d,M);_,lpval=lp_oracle(net,s,d,M);val=net.stats(u,s,d,M)
    assert np.isclose(val['objective'],lpval,atol=1e-5)
    print('Centralized SSP = LP:',val['objective'],flush=True)
    rows=[]
    for name,S,D,k in [('baseline',s,d,1),('low production',.70*s,1.10*d,1),('high production',1.25*s,.90*d,1),('capacity stress',s,d,.10)]:
        n=Network(net.n,net.src,net.dst,net.c,net.K*k);x,it=ssp(n,S,D,M);_,ref=lp_oracle(n,S,D,M);a=n.stats(x,S,D,M);z,_=lp_oracle(Network(n.n,n.src,n.dst,np.zeros(n.m),n.K),S,D,1)
        assert np.isclose(a['objective'],ref,atol=1e-5)
        rows.append(dict(scenario=name,ssp_augmentations=it,lp_objective=ref,objective_error=a['objective']-ref,**a,min_shortage=n.stats(z,S,D,M)['shortage'],supply_kt=S.sum(),demand_kt=D.sum()))
    pd.DataFrame(rows).to_csv(out/'static_sensitivity.csv',index=False)
    bfrows=[]
    for label in ['Roma','Alexandria']:
        src=int(hubs.index[hubs.name==label][0]);dist,hist=bellman_ford(net,src);ref=dijkstra(net,src);assert np.allclose(dist,ref)
        for k,dd in enumerate(hist):bfrows.append(dict(source=label,round=k,reachable=int(np.isfinite(dd).sum()),equal_to_final=int(np.isclose(dd,dist).sum()),edge_messages=k*net.m))
        pd.DataFrame(hist,columns=hubs.id.astype(str)).to_csv(out/f'bellman_ford_{label}_distances.csv',index=False)
    pd.DataFrame(bfrows).to_csv(out/'bellman_ford.csv',index=False);print('Bellman–Ford distances equal Dijkstra',flush=True)
    J=10000 if quick else 200000;calJ=5000 if quick else 30000;lam=RHO*(net.n-1)+DELTA;cal=[]
    for eta in [.001,.003,.006,.012,.024,.048,.096]:
        _,h=static_pgd(net,.95*s,1.02*d,M,lam,calJ,eta);cal.append(dict(eta=eta,calibration_objective=h[-1]['realized_objective'],calibration_surrogate=h[-1]['surrogate']))
    cals=pd.DataFrame(cal);eta=float(cals.loc[cals.calibration_surrogate.idxmin(),'eta']);cals.to_csv(out/'pgd_calibration.csv',index=False)
    cp=sorted(set(np.geomspace(1,J,36).astype(int)));allh=[];plans={};checkpoints={}
    for method,lr in [('Theoretical step',None),('Calibrated step',eta)]:
        rec=[];x,h=static_pgd(net,s,d,M,lam,J,lr,cp,record=rec);y,_=physical_realization(net,x,s,d,M,0);plans[method]=y
        key=method.lower().replace(" ","_");checkpoints[key+"_round"]=np.array([r[0] for r in rec]);checkpoints[key+"_planned_kt"]=np.array([r[1] for r in rec]);checkpoints[key+"_realized_kt"]=np.array([r[2] for r in rec])
        for z in h:
            z['method']=method;z['gap']=z['realized_objective']-val['objective'];z['surrogate_gap']=z['surrogate']-val['objective'];z['relative_gap']=z['gap']/max(1e-12,val['objective']);z['edge_messages']=2*net.m*z['round'];assert z['surrogate_gap']<=z['bound']+1e-5
        allh.extend(h)
    np.savez_compressed(out/"pgd_checkpoints.npz",**checkpoints)
    pg=pd.DataFrame(allh);pg.to_csv(out/'pgd_convergence.csv',index=False);pd.DataFrame({'edge_id':edges.edge_id,'ssp_kt':u,'pgd_kt':plans['Calibrated step']}).to_csv(out/'static_flows.csv',index=False)
    print('PGD final relative gaps:',pg.groupby('method').tail(1)[['method','relative_gap']].to_dict('records'),flush=True)
    initial=plans['Calibrated step'];cal_seq=series(s,d,hubs.region,24,202601,'smooth');cal_oracle=oracle_sequence(net,cal_seq);table=[]
    for lr in [.0005,.001,.002,.005,.01,.02,.04,.08,.16]:
        df=online(net,cal_seq,cal_oracle,initial,lr,'OGD');table.append(dict(eta=lr,calibration_regret=df.regret.sum(),calibration_violation=df.planned_violation.sum(),calibration_joint=df.regret.sum()+DELTA*df.planned_violation.sum()))
    ct=pd.DataFrame(table);ct.to_csv(out/'ogd_calibration.csv',index=False);lr=float(ct.loc[ct.calibration_joint.idxmin(),'eta']);dfs=[];archive={};T=24 if quick else 48
    for kind,seed in [('smooth',202602),('shock',202603)]:
        print('Dynamic:',kind,flush=True);seq=series(s,d,hubs.region,T,seed,kind);oracle=oracle_sequence(net,seq)
        archive[kind+'_supply_kt']=np.array([a[0] for a in seq]);archive[kind+'_demand_kt']=np.array([a[1] for a in seq]);archive[kind+'_oracle_kt']=np.array([a[0] for a in oracle])
        for mode in ['OGD','Fixed','Lagged LP']:
            rec=[];frame=online(net,seq,oracle,initial,lr,mode,rec);frame['scenario']=kind;dfs.append(frame)
            key=kind+'_'+mode.lower().replace(' ','_');archive[key+'_planned_kt']=np.array([a[0] for a in rec]);archive[key+'_realized_kt']=np.array([a[1] for a in rec])
    np.savez_compressed(out/'dynamic_flows.npz',**archive)
    dyn=pd.concat(dfs,ignore_index=True);dyn.to_csv(out/'dynamic_periods.csv',index=False)
    ds=dyn.groupby(['scenario','method'],sort=False).agg(total_regret=('regret','sum'),total_violation_kt=('planned_violation','sum'),total_shortage_kt=('shortage','sum'),unavoidable_shortage_kt=('min_shortage','sum'),avoidable_shortage_kt=('avoidable_shortage','sum'),total_revision_kt=('revision_kt','sum'),total_realized_cost=('realized_cost','sum'),total_optimal_cost=('optimal_cost','sum')).reset_index();ds.to_csv(out/'dynamic_summary.csv',index=False)
    metadata=dict(dynamic_oracle='Independent HiGHS LP; same objective as SSP, validated on static scenarios',M=M,rho=RHO,delta=DELTA,lambda_penalty=lam,static_rounds=J,static_calibrated_eta=eta,dynamic_calibrated_eta=lr,dynamic_periods=T,online_initialization='repaired calibrated distributed PGD plan',ssp_lp_error=val['objective']-lpval,ssp_augmentations=rounds,ssp_objective=val['objective'],ssp_cost=val['cost'],ssp_shortage=val['shortage'],seed_calibration=202601,seed_smooth=202602,seed_shock=202603,elapsed_seconds=time.perf_counter()-start,quick=quick)
    (out/'experiment_report.json').write_text(json.dumps(metadata,indent=2));plots(root);print(ds.to_string(index=False),flush=True);return metadata

def plots(root=ROOT):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    root=Path(root);out=root/'results';h=pd.read_csv(root/'data/settlements.csv');e=pd.read_csv(root/'data/transport_network.csv');f=pd.read_csv(out/'static_flows.csv');pg=pd.read_csv(out/'pgd_convergence.csv');bf=pd.read_csv(out/'bellman_ford.csv');dyn=pd.read_csv(out/'dynamic_periods.csv')
    def save(fig,name):fig.savefig(out/name,dpi=150,bbox_inches='tight');plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5.8),layout='constrained')
    for row in e.itertuples():
        a=h.iloc[row.source_index];b=h.iloc[row.target_index];ax.plot([a.lon,b.lon],[a.lat,b.lat],color='0.75',lw=.35,zorder=1)
    for row in e.join(f.set_index('edge_id'),on='edge_id').itertuples():
        if row.ssp_kt<=.1:continue
        a=h.iloc[row.source_index];b=h.iloc[row.target_index];ax.annotate('',xy=(b.lon,b.lat),xytext=(a.lon,a.lat),arrowprops=dict(arrowstyle='->',color='#355c88',lw=.5+3*np.sqrt(row.ssp_kt/f.ssp_kt.max()),alpha=.7),zorder=2)
    bal=h.net_surplus_t/1000;sc=ax.scatter(h.lon,h.lat,c=bal,cmap='RdBu',vmin=-max(abs(bal)),vmax=max(abs(bal)),s=12+100*np.sqrt(h.population/h.population.max()),edgecolors='white',linewidths=.4,zorder=3)
    for name in ['Roma','Alexandria','Carthago','Londinium','Antiochia','Ephesus','Lugdunum','Tarraco']:
        z=h[h.name==name].iloc[0];ax.annotate(name,(z.lon,z.lat),xytext=(4,4),textcoords='offset points',fontsize=8)
    ax.set(xlabel='Longitude (°E)',ylabel='Latitude (°N)',title='Centralized grain allocation · c. AD 164 scenario\nStraight lines show ORBIS topology, not road geometries',aspect=1.3);fig.colorbar(sc,ax=ax,label='Initial net surplus (kt)');save(fig,'static_flows.png')
    fig,ax=plt.subplots(figsize=(8,4.5),layout='constrained')
    for method,z in pg.groupby('method'):ax.loglog(z['round'],np.maximum(z['relative_gap']*100,1e-9),label=method,marker='.',ms=3)
    ax.set(xlabel='Local negotiation rounds',ylabel='Repaired objective gap (%)',title='Distributed projected subgradient descent');ax.grid(alpha=.2);ax.legend();save(fig,'pgd_convergence.png')
    fig,ax=plt.subplots(figsize=(8,4.5),layout='constrained')
    for name,z in bf.groupby('source'):ax.step(z['round'],z.equal_to_final,where='post',label=name)
    ax.set(xlabel='Synchronous communication round',ylabel='ORBIS vertices with final shortest-path distance',title='Distributed Bellman–Ford information propagation');ax.legend();ax.grid(alpha=.2);save(fig,'bellman_ford.png')
    for kind,z in dyn.groupby('scenario'):
        fig,ax=plt.subplots(figsize=(8,4.5),layout='constrained')
        for method,a in z.groupby('method'):ax.plot(a.period,a.cumulative_regret,label=method)
        if kind=='shock':ax.axvspan(len(z[z.method=='OGD'])//3+1,2*len(z[z.method=='OGD'])//3,color='0.85',label='Synthetic harvest shock')
        ax.set(title=f'Dynamic realized regret · {kind}',xlabel='Simulation period',ylabel='Cumulative cost index');ax.grid(alpha=.2);ax.legend();save(fig,f'dynamic_{kind}.png')
    fig,ax=plt.subplots(figsize=(8,4.5),layout='constrained');z=dyn[dyn.scenario=='shock'];a=z[z.method=='OGD'];ax.plot(a.period,a.min_shortage,label='Minimum attainable (oracle)',ls='--')
    for method,a in z.groupby('method'):ax.plot(a.period,a.shortage,label=method,alpha=.85)
    ax.set(title='Unmet consumption during the synthetic shock',xlabel='Simulation period',ylabel='Shortage (kt)');ax.grid(alpha=.2);ax.legend();save(fig,'dynamic_shortage.png')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true');args=p.parse_args();print(run(quick=args.quick))
