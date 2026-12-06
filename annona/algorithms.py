"""Stage III. Central SSP, distributed Bellman–Ford, projected subgradient descent and OGD.
All flow variables are kilotonnes per planning period. Local steps act on proposed
shipments, NOT physical deliveries; the cancellation routine makes them feasible.
"""
from dataclasses import dataclass
from pathlib import Path
from collections import deque
import heapq
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, eye, hstack

@dataclass
class Network:
    n: int
    src: np.ndarray
    dst: np.ndarray
    c: np.ndarray
    K: np.ndarray
    def __post_init__(self):
        self.src=np.asarray(self.src,int); self.dst=np.asarray(self.dst,int)
        self.c=np.asarray(self.c,float); self.K=np.asarray(self.K,float)
        self.m=len(self.src)
        assert len(self.dst)==len(self.c)==len(self.K)==self.m
        assert np.all((self.src>=0)&(self.src<self.n)&(self.dst>=0)&(self.dst<self.n)) and np.all(self.src!=self.dst)
        assert np.isfinite(self.c).all() and np.isfinite(self.K).all() and (self.c>=0).all() and (self.K>=0).all()
        self.B=coo_matrix((np.r_[np.ones(self.m),-np.ones(self.m)],(np.r_[self.src,self.dst],np.tile(np.arange(self.m),2))),shape=(self.n,self.m)).tocsr()
        self.out=[[] for _ in range(self.n)]
        for e,i in enumerate(self.src):self.out[i].append(e)
    def balance(self,x): return np.bincount(self.src,weights=x,minlength=self.n)-np.bincount(self.dst,weights=x,minlength=self.n)
    def local_gradient(self,x,s,d,M,lam):
        b=self.balance(x)
        pi=M*(b>s-d)+lam*(b>s)
        return self.c+pi[self.src]-pi[self.dst]
    def step(self,x,s,d,M,lam,eta):return np.clip(x-eta*self.local_gradient(x,s,d,M,lam),0,self.K)
    def stats(self,x,s,d,M):
        z=s-self.balance(x);q=np.maximum(d-z,0);v=np.maximum(-z,0)
        return dict(cost=float(self.c@x),shortage=float(q.sum()),violation=float(v.sum()),objective=float(self.c@x+M*q.sum()))

def load_network(path=None):
    p=Path(path) if path else Path(__file__).resolve().parents[1]/'data/model_inputs.npz'
    with np.load(p) as a:
        return Network(len(a['s']),a['source'],a['target'],a['c'],a['K']),a['s'],a['d']

@dataclass
class Arc:
    to:int
    rev:int
    cap:float
    cost:float

class Residual:
    def __init__(self,n):self.g=[[] for _ in range(n)]
    def add(self,i,j,cap,cost):
        idx=len(self.g[i]);self.g[i].append(Arc(j,len(self.g[j]),float(cap),float(cost)));self.g[j].append(Arc(i,idx,0.,-float(cost)));return i,idx,float(cap)
    def flow(self,handle):
        i,k,cap=handle;return cap-self.g[i][k].cap
    def send(self,s,t,F,tol=1e-9):
        """SSP using reduced-cost Dijkstra; all initial forward costs nonnegative."""
        n=len(self.g);pot=np.zeros(n);sent=0.;cost=0.;rounds=0
        while sent<F-tol:
            dist=np.full(n,np.inf);dist[s]=0.;pred=[None]*n;heap=[(0.,s)]
            while heap:
                du,u=heapq.heappop(heap)
                if du>dist[u]+1e-10:continue
                for k,a in enumerate(self.g[u]):
                    if a.cap<=tol:continue
                    rc=a.cost+pot[u]-pot[a.to]
                    if rc < -1e-7:raise ArithmeticError(f'Negative reduced cost {rc}')
                    nd=du+max(0.,rc)
                    if nd<dist[a.to]-1e-11:
                        dist[a.to]=nd;pred[a.to]=(u,k);heapq.heappush(heap,(nd,a.to))
            if not np.isfinite(dist[t]):raise ValueError('Infeasible required flow')
            reach=np.isfinite(dist);pot[reach]+=dist[reach]
            delta=F-sent;v=t;path=[]
            while v!=s:
                if pred[v] is None or len(path)>n:raise ArithmeticError('Invalid predecessor path')
                u,k=pred[v];a=self.g[u][k];delta=min(delta,a.cap);path.append((u,k));v=u
            if delta<=tol:raise ArithmeticError('Degenerate augmentation')
            for u,k in path:
                a=self.g[u][k];a.cap-=delta;self.g[a.to][a.rev].cap+=delta;cost+=delta*a.cost
            sent+=delta;rounds+=1
        return sent,cost,rounds

def ssp(net,s,d,M):
    """Send all produced grain to consumption or disposal; objective differs by M*(sum(s)-sum(d))."""
    s=np.asarray(s,float);d=np.asarray(d,float);assert len(s)==len(d)==net.n and (s>=0).all() and (d>=0).all() and M>=0
    S=net.n;T=S+1;r=Residual(net.n+2)
    handles=[r.add(int(i),int(j),k,c) for i,j,k,c in zip(net.src,net.dst,net.K,net.c)]
    total=float(s.sum())
    for i in range(net.n):
        r.add(S,i,s[i],0);r.add(i,T,d[i],0);r.add(i,T,total,M)
    _,aug_cost,rounds=r.send(S,T,total)
    x=np.clip(np.array([r.flow(h) for h in handles]),0,net.K)
    stat=net.stats(x,s,d,M);assert stat['violation']<1e-6
    assert np.isclose(stat['objective'],aug_cost-M*(s.sum()-d.sum()),atol=1e-5,rtol=1e-8)
    return x,rounds

def lp_oracle(net,s,d,M):
    """Independent LP with consumed amounts z_i, rather than residual network."""
    A=hstack([net.B,eye(net.n)],format='csr')
    opt=linprog(np.r_[net.c,np.full(net.n,-M)],A_ub=A,b_ub=s,bounds=list(zip(np.zeros(net.m),net.K))+list(zip(np.zeros(net.n),d)),method='highs')
    if not opt.success:raise RuntimeError(opt.message)
    x=opt.x[:net.m];return x,float(opt.fun+M*d.sum())

def bellman_ford(net,source,round_limit=None):
    """Synchronous neighbor-only relaxations: snapshot messages, one edge/round.
    This finds distances; it does NOT allocate grain. No distributed SSP.
    """
    dist=np.full(net.n,np.inf);dist[source]=0.;hist=[dist.copy()]
    for k in range(net.n-1 if round_limit is None else round_limit):
        nxt=dist.copy();np.minimum.at(nxt,net.dst,dist[net.src]+net.c);hist.append(nxt.copy())
        if np.array_equal(nxt,dist):break
        dist=nxt
    return hist[-1],np.asarray(hist)

def dijkstra(net,source):
    dist=np.full(net.n,np.inf);dist[source]=0;heap=[(0.,source)]
    while heap:
        du,u=heapq.heappop(heap)
        if du>dist[u]:continue
        for e in net.out[u]:
            v=net.dst[e];z=du+net.c[e]
            if z<dist[v]:dist[v]=z;heapq.heappush(heap,(z,v))
    return dist

def repair(net,x,s,tol=1e-8):
    """Cancel path flows from overcommitted source to net importer. Serial path
    transactions simulate neighbor search/reservation, not a central optimizer.
    Returns repaired x and count. Numerical tolerance applies only to kt-scale dust.
    """
    y=np.clip(np.asarray(x,float),0,net.K).copy();b=net.balance(y);count=0
    while True:
        over=np.flatnonzero(b-s>tol)
        if len(over)==0:break
        i=int(over[0]);parent=np.full(net.n,-1,int);seen=np.zeros(net.n,bool);seen[i]=True;queue=deque([i]);j=-1
        while queue and j<0:
            u=queue.popleft()
            for e in net.out[u]:
                if y[e]<=tol:continue
                v=net.dst[e]
                if seen[v]:continue
                seen[v]=True;parent[v]=e
                if b[v]<-tol:j=v;break
                queue.append(v)
        if j<0:
            # Rounding-sized residual may be composed of many individually tiny links.
            if b[i]-s[i]<=tol*(net.m+1):break
            raise ArithmeticError('No cancellation path despite overcommitment')
        path=[];u=j
        while u!=i:
            e=parent[u];path.append(e);u=net.src[e]
        delta=min(b[i]-s[i],-b[j],min(y[path]));y[path]-=delta;b[i]-=delta;b[j]+=delta;count+=1
        if count>net.m+2*net.n:raise ArithmeticError('Cancellation termination bound exceeded')
    if np.maximum(net.balance(y)-s,0).sum()>1e-5:raise ArithmeticError('Repair infeasible')
    return y,count

def static_pgd(net,s,d,M,lam,J,eta=None,checkpoints=(),record=None):
    """Projected subgradient (exact hinge). Local edge averages, no global projection."""
    D=np.linalg.norm(net.K);H=np.sqrt(net.m)*(net.c.max()+M+lam)
    if eta is None:eta=D/(H*np.sqrt(J))
    x=np.zeros(net.m);total=np.zeros(net.m);history=[];cp=set(checkpoints)|{J}
    for k in range(1,J+1):
        total+=x
        if k in cp:
            avg=total/k;y,r=repair(net,avg,s);a=net.stats(avg,s,d,M);b=net.stats(y,s,d,M)
            if record is not None: record.append((k,avg.copy(),y.copy()))
            history.append(dict(round=k,eta=eta,surrogate=a['objective']+lam*a['violation'],planned_violation=a['violation'],realized_objective=b['objective'],shortage=b['shortage'],repair_transactions=r,bound=D*D/(2*eta*k)+eta*H*H/2))
        x=net.step(x,s,d,M,lam,eta)
    return total/J,history

def physical_realization(net,x,s,d,M,rho):
    y,k=repair(net,x,s);a=net.stats(x,s,d,M);b=net.stats(y,s,d,M);revision=float(np.abs(y-x).sum())
    return y,dict(**b,planned_violation=a['violation'],planned_objective=a['objective'],revision_kt=revision,realized_cost=b['objective']+rho*revision,repair_transactions=k)
