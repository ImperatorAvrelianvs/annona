# Mathematical specification

## Common problem

For a directed graph with incidence matrix B (+1 at origin, −1 at destination), physical edge flow x, production s≥0, demand d≥0, costs c≥0, and finite capacities K≥0, let X=[0,K]. Define

- remaining grain z=s−Bx;
- shortage U(x)=Σᵢ[(Bx)ᵢ−sᵢ+dᵢ]₊ (a provisional quantity if infeasible);
- overcommitment V(x)=Σᵢ[(Bx)ᵢ−sᵢ]₊;
- objective F(x)=cᵀx+M U(x), M>0.

Minimize F(x) over X subject to Bx≤s. Feasibility means no negative stock; it does not imply all demand is met. For any feasible x, actual consumption is min(d,z) and unused grain is [z−d]₊. Units in code: kilotonnes; c is a relative cost index per kt. All stocks and flows refer to one aggregate planning period.

## 1. Centralized static optimal transport / SSP

In the balanced, uncapacitated special case, route costs are shortest-path distances and discrete OT is a transport coupling of source and sink masses. Shared edge capacities require a graph formulation. In the full shortage-permitting problem, connect a virtual source S to every i with capacity sᵢ and cost zero. Each i has a zero-cost consumption edge to T of capacity dᵢ and a disposal edge to T of cost M and capacity Σs. Send Σs units. With consumption vector a, the objective cᵀx+M(Σs−Σa) differs from F(x) by the constant M(Σs−Σd). The minimum cost is attained by consuming min(d,s−Bx), since M>0.

The residual graph contains forward arcs of capacity Kₑ−xₑ and cost cₑ, and reverse arcs of capacity xₑ and cost −cₑ. The reverse arc cancels planned flow; it is not a physical road. A feasible flow is optimal iff its residual graph contains no negative-cost cycle: a negative cycle supplies a cost-reducing feasible circulation; conversely any cheaper feasible flow differs by a residual circulation decomposable into cycles, one of which must have negative cost. Starting with zero flow and nonnegative initial costs, shortest-path augmentation preserves minimum cost for the current flow value (decompose any alternative increase into paths plus cycles), hence is optimal at the target flow value. The code uses successive shortest paths with reduced-cost Dijkstra and supports distinct parallel arcs. Integer flow yields pseudo-polynomial worst-case augmentation complexity; floating quantities are handled with explicit tolerance, not a strong-polynomial guarantee.

## 2. Distributed Bellman–Ford, not distributed SSP

Starting from source o, D⁰(o)=0 and D⁰(i)=∞ for i≠o. Each synchronous round computes

Dᵏ⁺¹(j)=min(Dᵏ(j), minᵢ→ⱼ (Dᵏ(i)+cᵢⱼ)).

Induction: Dᵏ(j) is the cheapest walk using ≤k edges. If there is no reachable negative cycle, shortest paths can be chosen simple, hence N−1 rounds suffice. Each update uses messages from incoming neighbours; no global network or demand table is necessary. The demonstration uses nonnegative original edge costs and compares independently with Dijkstra. It computes routes only; independent shipments along cheapest routes do not solve capacitated allocation.

For finite shortest-path potentials D, reduced costs ĉᵢⱼ=cᵢⱼ+Dᵢ−Dⱼ≥0. Reweighting adds Dᵢ−Dⱼ to any i→j path, preserving shortest-path ordering. Thus SSP can apply Dijkstra on residual edges with suitable maintained potentials. The same inequalities are complementary slackness conditions for the transport problem: for optimal scarcity potentials π, cᵢⱼ+πᵢ−πⱼ is ≥0 when unused, 0 at an interior flow, ≤0 when saturated (ignore zero-capacity arcs). Summing over a residual path telescopes the intermediate potentials. This is the connection to OT duality and the distributed gradient update. See standard network-flow texts and Zinkevich below.

## 3. Cancellation repair and distributed static projected subgradient descent

**Repair lemma.** For any x∈X, there exists y∈X with 0≤y≤x, By≤s, ||y−x||₁≤(n−1)V(x), and F(y)≤F(x).

Proof: an overcommitted node has positive net outflow. In the subgraph of positive-flow arcs, its reachable set has no positive flow leaving it and therefore nonpositive total net outflow. It must contain a net importer. Choose a simple positive-flow path from the overcommitted node to such a net importer. Cancel Δ along the path, where Δ is the minimum of source overcommitment, destination net import, and path bottleneck. Intermediate balances do not change. The provisional shortage at the source falls by Δ and at the destination rises by at most Δ. Transportation costs cannot increase. No new overcommitment is created. Each cancellation eliminates one overcommitment, one net-import terminal or one positive edge; no such eliminated class reappears in this process. At most m+2n serialized transactions occur. The total cancelled mass at source endpoints is V(x); each simple path has ≤n−1 edges. This proves both the repair bound and objective monotonicity. The implementation uses a deterministic scheduler and BFS as a model of serialized search/reservation messages. This is not a deployed asynchronous distributed system.

**Exact penalty.** Φ(x)=F(x)+λV(x). For λ>0, a physically infeasible minimizer could be strictly improved by its cancellation repair. Thus argmin_X Φ is exactly the original constrained argmin. This avoids the graph-coupled Euclidean projection associated with affine equality-constrained PGD: P_kerB=I−Bᵀ(BBᵀ)^†B. In the uncapacitated quadratic signed-flow model the solution is C⁻¹Bᵀ(BC⁻¹Bᵀ)^†b, giving the weighted-Laplacian/electrical-potential analogy. Here capacities, asymmetric costs and real shortages motivate the different, exact penalty.

A valid scarcity subgradient is πᵢ=M 1{(Bx)ᵢ>sᵢ−dᵢ}+λ 1{(Bx)ᵢ>sᵢ}. At a kink choose zero; this is a valid selection, not a claim that all optimal scarcity subgradients equal that selection. The edge gradient is hᵢⱼ=cᵢⱼ+πᵢ−πⱼ. Hence

xᵢⱼ⁺=clip_[0,Kᵢⱼ](xᵢⱼ+η(πⱼ−πᵢ−cᵢⱼ)).

Each edge needs only its own cost/capacity and endpoint signals. A node computes its signals from its own s,d and incident agreed flows. No global demand table is used. A synchronous round requires agreed edge state, bidirectional communication for physical-link endpoints, common penalty/step schedule, and at most two scalar signal messages per edge (a conservative count, without bundling). Serialized physical repair is performed on the final averaged plan, not during the gradient update. Strictly this is projected **subgradient** descent because Φ is nonsmooth.

Let D=||K||₂ and H=√m(c_max+M+λ). Projection is nonexpansive; for any u∈X and subgradient h at x,

Φ(x)−Φ(u) ≤ (||x−u||²−||x⁺−u||²)/(2η)+ηH²/2.

Telescoping and Jensen yield Φ(x̄_J)−F*≤D²/(2ηJ)+ηH²/2. Choosing η=D/(H√J) yields DH/√J. For repaired average y, F(y)−F*+λV(x̄_J) is bounded by the same RHS. No last-iterate convergence claim. Experiments include this worst-case step and a calibration-selected fixed step. The bound is loose on the reconstructed scenario.

## 4. Distributed dynamic OGD

At round t commit x_t before observing s_t,d_t; after revelation compute Φ_t and its subgradient and perform the same clipped update to get x_(t+1). All methods start from a repaired static distributed plan. Let y_t be cancellation repair and C_t=F_t(y_t)+ρ||x_t−y_t||₁. Select λ=ρ(n−1)+δ, δ>0. By repair monotonicity and the norm bound,

C_t+δV_t(x_t)≤Φ_t(x_t).

Compare against any instantaneous feasible optimal u_t*. Define R_T=Σ(C_t−F_t(u_t*)), Q_T=ΣV_t(x_t), P_T=Σ_(t≥2)||u_t*−u_(t−1)*||₂. All realized regret terms are nonnegative up to numerical tolerance. Summing the one-step inequality with moving comparator, the squared distances telescope with additional error ≤2DP_T, because | ||x−u||²−||x−v||² |≤2D||u−v||. Therefore

**R_T+δQ_T ≤ (D²+2DP_T)/(2η)+ηH²T/2.**

For η=D/(H√T), the bound is H(D+P_T)√T. It is sublinear for bounded variation, and more generally P_T=o(√T) for fixed graph constants. With a known path-length upper bound P̄, η=√[(D²+2DP̄)/(H²T)] gives H√[T(D²+2DP̄)]. No sublinear guarantee under arbitrary unpredictable variation. In the experiment η is selected only on a separate synthetic calibration sequence and the general fixed-step inequality is checked. Static convergence is the constant-loss, fixed-comparator (P_T=0) special case of the same argument.

Unavoidable shortage is the minimum achievable U over feasible plans; avoidable shortage is realized U minus that minimum. If M>(n−1)c_max, one can prove F(y)−F*≥[M−(n−1)c_max](U(y)−U_min) by simple residual source-to-consumption augmentations improving total consumption, so the objective is lexicographic in shortage and cost. This sufficient condition is deliberately NOT imposed in the experiments (it is very conservative); instead minimum shortage is measured by a separate zero-transport-cost LP. The dynamic theorem bounds the chosen economic objective, not historical famine mortality or unavoidable scarcity.

## References and limitations

- M. Zinkevich, [Online Convex Programming and Generalized Infinitesimal Gradient Ascent](https://www.cs.cmu.edu/~maz/publications/ICML03.pdf), ICML 2003.
- A. Sinha & R. Vaze, [Constrained Online Convex Optimization](https://arxiv.org/abs/2310.18955), NeurIPS 2024.
- S. Supantha & A. Sinha, [Universal Dynamic Regret and Constraint Violation Bounds for Constrained Online Convex Optimization](https://proceedings.mlr.press/v313/supantha26a.html), ALT 2026. General COCO surrogate idea; our exact network penalty and elementary OGD specialization are derived here, not an implementation of their full algorithm. The present problem has a common feasible point x=0 but a time-varying optimal comparator.

There is no novelty claim for standard shortest path, network-flow, convex duality, error-bound or OGD machinery. The model assumes cooperative agents, common policy parameters, synchronous messages, capacity-constrained proposals, cancellation-only recourse, and aggregate-period physical feasibility; it does not model transport already in transit, storage, strategic merchants, observed ancient trade, asynchronous conflict resolution, or time-varying capacities. Information propagates at most one communication edge per synchronous message round, so a k-round state depends only on its k-hop initial neighborhood. The experiment models communication counts, not actual ancient message-delivery times.
