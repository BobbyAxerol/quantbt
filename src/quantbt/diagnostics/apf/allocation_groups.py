"""Bound duplicate/lineage budgets without inventing independent alpha count."""
import numpy as np


def identical_columns(values):
    representatives, assignments = [],[]
    for j in range(values.shape[1]):
        found = next((i for i,k in enumerate(representatives) if np.array_equal(values[:,j],values[:,k])),None)
        if found is None:
            found = len(representatives)
            representatives.append(j)
        assignments.append(found)
    return representatives,assignments


def grouped_weights(values, lineages, recipe):
    n = values.shape[1]
    parent = list(range(n))
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i in range(n):
        for j in range(i):
            if lineages[i]==lineages[j] or np.array_equal(values[:,i],values[:,j]):
                parent[root(i)] = root(j)
    groups = {}
    for j in range(n):
        groups.setdefault(root(j),[]).append(j)
    def scores(x):
        if recipe.allocator == "equal_weight":
            return np.ones(x.shape[1])
        vol = np.std(x,axis=0,ddof=1)
        return np.divide(1.,vol,out=np.zeros(len(vol)),where=vol>0)
    group_paths,local = [],[]
    for members in groups.values():
        selected = values[:,members]
        reps,assigned = identical_columns(selected)
        s = scores(selected[:,reps])
        s = s/s.sum() if s.sum()>0 else s
        weights = np.array([s[g]/assigned.count(g) for g in assigned])
        group_paths.append(selected@weights)
        local.append((members,weights))
    group_scores = scores(np.column_stack(group_paths))
    group_budget = group_scores/group_scores.sum() if group_scores.sum()>0 else group_scores
    group_budget = np.minimum(group_budget,recipe.max_weight)
    weights = np.zeros(n)
    for budget,(members,within) in zip(group_budget,local):
        weights[members] = budget*within
    return dict(weights=weights.tolist(),cash_weight=float(max(0.,1-weights.sum())),
        policy=recipe.allocator,cap=recipe.max_weight,
        groups=list(groups.values()),status="FROZEN_RESEARCH_COMPARATOR_NOT_OPTIMUM",
        constraint_policy="LONG_ONLY_LINEAGE_OR_EXACT_TRAIN_CLONE_CAP; EXCESS_TO_CASH_NO_REOPTIMIZATION",
        grouping="TRAIN_ONLY_DECLARED_LINEAGE_OR_EXACT_RETURN_EQUIVALENCE_NOT_INDEPENDENCE_PROOF")
