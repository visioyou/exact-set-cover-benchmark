#!/usr/bin/env python3
"""Exact minimum set cover solver.

Reads a batch of instances and writes, per instance, the exact minimum
number of subsets covering every element (or -1 when some element belongs
to no subset).

Method
------
Subsets are bitmasks.  Duplicate and dominated subsets are dropped and
essential elements (those contained in a single remaining subset) are
forced.  A few greedy passes give an upper bound.  The exact optimum is
then found by iterative-deepening decision search ("can the uncovered
elements be covered with k subsets?") starting from a lower bound.

The lower bound is a dual-ascent (fractional packing) bound: starting
from uniform element weights 1/max_subset_size, weights are raised
greedily -- elements with the smallest compatibility set first -- while
keeping the total weight inside every subset at most 1.  The resulting
total weight lower-bounds any cover.  Weights are kept scaled by
max_subset_size so all bound arithmetic is integer arithmetic.

Search branches on the uncovered element contained in the fewest
subsets, trying those subsets in order of most newly covered elements
(ties broken by element rarity), skipping candidates whose new coverage
is contained in another candidate's.  A transposition table records,
per uncovered mask, the largest k already proven insufficient, and the
ascent bound of each visited mask is cached.
"""

import os
import sys


def _dedupe_dominated(masks):
    """Drop empty masks, duplicates, and masks contained in another mask."""
    uniq = list({m for m in masks if m})
    uniq.sort(key=int.bit_count, reverse=True)
    kept = []
    for m in uniq:
        for k in kept:
            if m & ~k == 0:
                break
        else:
            kept.append(m)
    return kept


def solve_one(universe, masks):
    """Exact minimum cover size, or -1 if some element is in no subset."""
    full = (1 << universe) - 1
    union = 0
    for m in masks:
        union |= m
    if union != full:
        return -1
    if full == 0:
        return 0

    sets = _dedupe_dominated(masks)

    # Essential-element reduction: an element in exactly one remaining
    # subset forces that subset into every cover.
    uncovered = full
    forced = 0
    while uncovered:
        freq = [0] * universe
        owner = [-1] * universe
        for i, s in enumerate(sets):
            rest = s & uncovered
            while rest:
                bit = rest & -rest
                e = bit.bit_length() - 1
                freq[e] += 1
                owner[e] = i
                rest ^= bit
        take = set()
        rest = uncovered
        while rest:
            bit = rest & -rest
            e = bit.bit_length() - 1
            if freq[e] == 1:
                take.add(owner[e])
            rest ^= bit
        if not take:
            break
        for i in take:
            uncovered &= ~sets[i]
            forced += 1
    if not uncovered:
        return forced

    # Restrict to what is still uncovered and clean up again.
    sets = _dedupe_dominated([s & uncovered for s in sets])
    sets_t = tuple(sets)

    elem_sets = [[] for _ in range(universe)]
    elem_idx = [[] for _ in range(universe)]
    compat = [0] * universe
    for i, s in enumerate(sets):
        rest = s
        while rest:
            bit = rest & -rest
            e = bit.bit_length() - 1
            elem_sets[e].append(s)
            elem_idx[e].append(i)
            compat[e] |= s
            rest ^= bit
    freq = [len(elem_sets[e]) for e in range(universe)]
    elems = [e for e in range(universe) if (uncovered >> e) & 1]
    elem_order = sorted(elems, key=lambda e: freq[e])
    max_size = max(s.bit_count() for s in sets)

    # Rarity score per subset, used for greedy tie-breaking and for
    # ordering branch candidates.
    rarity = {}
    for s in sets:
        rest = s
        tot = 0.0
        while rest:
            bit = rest & -rest
            tot += 1.0 / freq[bit.bit_length() - 1]
            rest ^= bit
        rarity[s] = tot
    elem_bits = [
        (1 << e, [(s, rarity[s]) for s in elem_sets[e]]) for e in elem_order
    ]

    # Upper bound: greedy passes with different subset orderings.
    def greedy(order):
        unc = uncovered
        cnt = 0
        while unc:
            gains = [(s & unc).bit_count() for s in order]
            unc &= ~order[gains.index(max(gains))]
            cnt += 1
        return cnt

    upper = min(
        greedy(order)
        for order in (
            sets,
            sorted(sets, key=int.bit_count, reverse=True),
            sorted(sets, key=lambda s: -rarity[s]),
        )
    )

    # Dual-ascent order: elements whose compatibility set is smallest
    # first (they are the hardest to pack weight onto).
    ascent_order = [
        (1 << e, tuple(elem_idx[e]))
        for e in sorted(elems, key=lambda e: compat[e].bit_count())
    ]

    def ascent_total(unc, limit):
        """Scaled dual-ascent bound for `unc`.

        Returns a total > limit as soon as the bound proves that more
        than limit / max_size subsets are needed; otherwise returns the
        exact ascent total (<= limit).
        """
        slack = [max_size - (s & unc).bit_count() for s in sets_t]
        total = unc.bit_count()
        for bit, idx in ascent_order:
            if unc & bit:
                add = min(map(slack.__getitem__, idx))
                if add > 0:
                    total += add
                    if total > limit:
                        return total
                    for i in idx:
                        slack[i] -= add
        return total

    bound_cache = {}
    root_total = ascent_total(uncovered, upper * max_size)
    bound_cache[uncovered] = root_total
    lower = -(-root_total // max_size)
    if lower >= upper:
        return forced + upper

    fail = {}  # uncovered mask -> largest room proven insufficient
    sys.setrecursionlimit(10000)

    def can(unc, room, pos):
        """True if `unc` can be covered with at most `room` subsets.

        `pos` is an index into elem_bits: every element before it is
        already covered, so the branching element search starts there.
        """
        if not unc:
            return True
        if room <= 0:
            return False
        cnt = unc.bit_count()
        if (cnt + max_size - 1) // max_size > room:
            return False
        seen = fail.get(unc)
        if seen is not None and seen >= room:
            return False
        limit = room * max_size
        cached = bound_cache.get(unc)
        if cached is None:
            total = ascent_total(unc, limit)
            bound_cache[unc] = total
            if total > limit:
                fail[unc] = room
                return False
        elif cached > limit:
            fail[unc] = room
            return False
        while not (unc & elem_bits[pos][0]):
            pos += 1
        cands = sorted(
            (-(s & unc).bit_count(), -rar, s & unc)
            for s, rar in elem_bits[pos][1]
        )
        tried = []
        for _neggain, _negrar, cov in cands:
            for t in tried:
                if cov & ~t == 0:
                    break
            else:
                tried.append(cov)
                if can(unc & ~cov, room - 1, pos + 1):
                    return True
        fail[unc] = room
        return False

    k = lower
    while k < upper:
        if can(uncovered, k, 0):
            return forced + k
        k += 1
    return forced + upper


def solve_text(data):
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    pos = 0
    total = nums[pos]
    pos += 1
    out = []
    for _ in range(total):
        universe = nums[pos]
        count = nums[pos + 1]
        pos += 2
        masks = []
        for _ in range(count):
            k = nums[pos]
            pos += 1
            mask = 0
            for _ in range(k):
                mask |= 1 << nums[pos]
                pos += 1
            masks.append(mask)
        out.append(str(solve_one(universe, masks)))
    return "\n".join(out) + "\n"


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    try:
        for entry in sorted(os.listdir(in_dir)):
            if os.path.isfile(os.path.join(in_dir, entry)):
                name = entry
                break
    except OSError:
        name = None
    if name is None:
        sys.stdout.write(solve_text(sys.stdin.buffer.read()))
        return
    with open(os.path.join(in_dir, name), "rb") as fh:
        result = solve_text(fh.read())
    os.makedirs(out_dir, exist_ok=True)
    stem = name[:-3] if name.endswith(".in") else os.path.splitext(name)[0]
    with open(os.path.join(out_dir, stem + ".out"), "w") as fh:
        fh.write(result)


if __name__ == "__main__":
    main()
