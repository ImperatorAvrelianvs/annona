import unittest
import numpy as np
from annona.algorithms import Network,ssp,lp_oracle,bellman_ford,dijkstra,repair,static_pgd,load_network,physical_realization

class Algorithms(unittest.TestCase):
    def test_greedy_counterexample(self):
        n=Network(4,[0,0,1,1],[2,3,2,3],[1,2,2,100],[1]*4)
        x,_=ssp(n,np.array([1,1,0,0]),np.array([0,0,1,1]),200)
        np.testing.assert_allclose(x,[0,1,1,0]);self.assertAlmostEqual(n.c@x,4)
    def test_empty_supply(self):
        n=Network(2,[0],[1],[1],[2]);x,_=ssp(n,np.zeros(2),np.ones(2),5);np.testing.assert_equal(x,[0])
    def test_shortage_and_capacity(self):
        n=Network(2,[0],[1],[2],[1]);s=np.array([3.,0.]);d=np.array([0.,2.]);x,_=ssp(n,s,d,10);self.assertAlmostEqual(x[0],1);self.assertAlmostEqual(n.stats(x,s,d,10)['shortage'],1)
    def test_random_ssp_lp_and_repair(self):
        rng=np.random.default_rng(123)
        for k in range(80):
            n=7;src,dst=np.where(~np.eye(n,dtype=bool));keep=rng.random(len(src))<.35;src,dst=src[keep],dst[keep];m=len(src)
            net=Network(n,src,dst,rng.integers(0,15,m),rng.uniform(0,9,m));s=rng.uniform(0,8,n);d=rng.uniform(0,8,n);M=20.
            x,_=ssp(net,s,d,M);_,ref=lp_oracle(net,s,d,M);self.assertAlmostEqual(net.stats(x,s,d,M)['objective'],ref,places=6)
            plan=rng.random(m)*net.K;y,steps=repair(net,plan,s);a=net.stats(plan,s,d,M);b=net.stats(y,s,d,M)
            self.assertTrue(np.all(y<=plan+1e-8));self.assertLess(b['violation'],1e-6);self.assertLessEqual(b['objective'],a['objective']+1e-7);self.assertLessEqual(np.abs(y-plan).sum(),(n-1)*a['violation']+1e-7);self.assertLessEqual(steps,m+2*n)
            _,stats=physical_realization(net,plan,s,d,M,.1);lam=.1*(n-1)+1;self.assertLessEqual(stats['realized_cost']+a['violation'],a['objective']+lam*a['violation']+1e-7)
    def test_multiedges(self):
        net=Network(2,[0,0,1],[1,1,0],[2,1,1],[4,2,5]);s=np.array([6.,0]);d=np.array([0.,5]);x,_=ssp(net,s,d,10);np.testing.assert_allclose(x,[3,2,0])
    def test_local_update(self):
        net,s,d=load_network();rng=np.random.default_rng(88);x=rng.random(net.m)*net.K;b=net.B@x;pi=25*(b>s-d)+3.3*(b>s)
        np.testing.assert_allclose(net.balance(x),b,atol=1e-10);np.testing.assert_allclose(net.local_gradient(x,s,d,25,3.3),net.c+net.B.T@pi)
    def test_bellman_ford(self):
        net,s,d=load_network()
        for src in [0,3,32,70]:
            dist,h=bellman_ford(net,src);np.testing.assert_allclose(dist,dijkstra(net,src));self.assertTrue(np.all(h[1:]<=h[:-1]));self.assertTrue(np.all(net.c+dist[net.src]-dist[net.dst]>=-1e-9))
    def test_static_bound(self):
        net=Network(3,[0,1],[1,2],[1,1],[10,10]);s=np.array([6.,0,0]);d=np.array([0,0,6.]);x,_=ssp(net,s,d,10);opt=net.stats(x,s,d,10)['objective'];a,h=static_pgd(net,s,d,10,1,1000)
        self.assertLessEqual(h[-1]['surrogate']-opt,h[-1]['bound']+1e-8)
    def test_real_network_ssp(self):
        net,s,d=load_network();x,_=ssp(net,s,d,25.);_,opt=lp_oracle(net,s,d,25.);self.assertAlmostEqual(net.stats(x,s,d,25.)['objective'],opt,places=6)

if __name__=='__main__':unittest.main()
