"""Exact 0/1 knapsack solver for the make.fun "0/1 Knapsack Blitz" bounty.

Reads one batch file from /input/<id>.in and writes one answer per case to
/output/<id>.out. Python 3.13 standard library only, no network.

Method choice per case (every case meets at least one of the four bounds):
  * all usable items fit -> answer is their total value
  * n * W small            -> DP over capacities
  * n * total value small  -> DP over values (min weight per value)
  * n <= 30                -> meet in the middle
  * otherwise              -> Pareto-frontier DP (exact fallback)

The DP updates are written as single list comprehensions over slices so
the inner loops stay tight, with the old row read throughout (no in-place
descending loop).
"""

import os
import sys
from bisect import bisect_right

CAP_LIMIT = 2_000_000
VAL_LIMIT = 2_000_000
MITM_LIMIT = 34


def dp_capacity(items, W):
    """Max value with total weight at most W. dp[w] = best value, weight <= w."""
    dp = [0] * (W + 1)
    for wt, val in items:
        if wt > W:
            continue
        # newdp[w] = max(dp[w], dp[w - wt] + val) for w in wt..W,
        # computed from the old dp throughout (zip truncates to the
        # shorter slice, i.e. dp[0 .. W - wt]).
        dp[wt:] = [a if a >= (b := b0 + val) else b
                   for a, b0 in zip(dp[wt:], dp)]
    return dp[W]


def dp_value(items, W, total_value):
    """Min weight to reach each exact value; answer is the largest value
    whose min weight fits in W."""
    INF = 1 << 62
    dp = [INF] * (total_value + 1)
    dp[0] = 0
    for wt, val in items:
        if val == 0:
            continue
        # newdp[v] = min(dp[v], dp[v - val] + wt) for v in val..total_value
        dp[val:] = [a if a <= (b := b0 + wt) else b
                    for a, b0 in zip(dp[val:], dp)]
    for v in range(total_value, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _enumerate_half(part, W):
    """All (weight, value) subset sums of part with weight <= W, pruned to
    the Pareto frontier sorted by weight with strictly increasing value."""
    pairs = [(0, 0)]
    for wt, val in part:
        pairs += [(w + wt, v + val) for w, v in pairs if w + wt <= W]
    pairs.sort(key=lambda p: (p[0], -p[1]))
    pruned = []
    best = -1
    for w, v in pairs:
        if v > best:
            pruned.append((w, v))
            best = v
    return pruned


def mitm(items, W):
    """Meet in the middle: split, enumerate both halves, combine with
    binary search over the right half's pruned frontier."""
    half = len(items) // 2
    left = _enumerate_half(items[:half], W)
    right = _enumerate_half(items[half:], W)
    rw = [w for w, _ in right]
    rv = [v for _, v in right]
    ans = 0
    for w, v in left:
        j = bisect_right(rw, W - w) - 1
        if j >= 0:
            tot = v + rv[j]
            if tot > ans:
                ans = tot
    return ans


def pareto(items, W):
    """Exact fallback: maintain the Pareto frontier of (weight, value)
    pairs, item by item. Correct for any input, slower when the frontier
    grows large."""
    frontier = [(0, 0)]
    for wt, val in items:
        new = [(w + wt, v + val) for w, v in frontier if w + wt <= W]
        merged = sorted(frontier + new, key=lambda p: (p[0], -p[1]))
        pruned = []
        best = -1
        for w, v in merged:
            if v > best:
                pruned.append((w, v))
                best = v
        frontier = pruned
    return frontier[-1][1] if frontier else 0


def solve_case(items, W):
    """items: usable items only, as (weight, value) with weight <= W and
    value > 0. Returns the exact maximum total value."""
    n = len(items)
    if n == 0 or W == 0:
        return 0
    total_w = 0
    total_v = 0
    for w, v in items:
        total_w += w
        total_v += v
    if total_w <= W:
        return total_v

    cap_cost = n * W if n * W <= CAP_LIMIT else None
    val_cost = n * total_v if n * total_v <= VAL_LIMIT else None
    mitm_cost = (1 << (n // 2 + 1)) * 4 if n <= MITM_LIMIT else None

    costs = []
    if cap_cost is not None:
        costs.append((cap_cost, 0))
    if val_cost is not None:
        costs.append((val_cost, 1))
    if mitm_cost is not None:
        costs.append((mitm_cost, 2))
    if not costs:
        return pareto(items, W)
    costs.sort()
    method = costs[0][1]
    if method == 0:
        return dp_capacity(items, W)
    if method == 1:
        return dp_value(items, W, total_v)
    return mitm(items, W)


def solve_all(nums):
    """nums: flat iterator of all ints from the input file. Returns the
    list of answers, one per case."""
    it = iter(nums)
    t = next(it)
    answers = []
    for _ in range(t):
        n = next(it)
        W = next(it)
        items = []
        ap = items.append
        for _ in range(n):
            w = next(it)
            v = next(it)
            if w <= W and v > 0:
                ap((w, v))
        answers.append(solve_case(items, W))
    return answers


def main(argv):
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        # The harness mounts the case at /input and /output in its
        # sandbox, and names the same directories through
        # MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR (on the process driver
        # those are host paths, so the literal /input does not exist).
        in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
        out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
        names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
        in_path = os.path.join(in_dir, names[0])
        stem = names[0][:-3]
        out_path = os.path.join(out_dir, stem + ".out")
        os.makedirs(out_dir, exist_ok=True)
    with open(in_path, "rb") as fh:
        data = fh.read()
    nums = list(map(int, data.split()))
    answers = solve_all(nums)
    with open(out_path, "w") as fh:
        fh.write("\n".join(map(str, answers)))
        fh.write("\n")


if __name__ == "__main__":
    main(sys.argv)
