[![make.fun · u-luna-dev-exact-set-cover-benchmark-python-1efc1918](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![rank](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/visioyou/exact-set-cover-benchmark/rank.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![reward](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/visioyou/exact-set-cover-benchmark/reward.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)

# Exact Set Cover Benchmark (Python)

Exact minimum set cover solver: given a batch of instances (universe of
up to 40 elements, up to 64 subsets each), it outputs per instance the
exact minimum number of subsets covering every element, or `-1` when
some element belongs to no subset. Pure Python 3 standard library.

## Algorithm

- Subsets are represented as bitmasks. Duplicate and dominated subsets
  are dropped, and essential elements (contained in a single remaining
  subset) are forced into the cover.
- A few greedy passes with different subset orderings give an upper
  bound on the optimum.
- The exact optimum is found by iterative-deepening decision search
  ("can the uncovered elements be covered with k subsets?"), starting
  from a lower bound and increasing k until a cover exists.
- The lower bound is a dual-ascent (fractional packing) bound: starting
  from uniform element weights `1/max_subset_size`, weights are raised
  greedily — elements with the smallest compatibility set first — while
  keeping the total weight inside every subset at most 1. The total
  weight lower-bounds any cover. Weights are scaled by
  `max_subset_size` so all bound arithmetic is integer arithmetic, and
  each visited mask's bound is cached.
- Search branches on the uncovered element contained in the fewest
  subsets, trying those subsets in order of most newly covered elements
  (ties broken by element rarity) and skipping candidates whose new
  coverage is contained in another candidate's. A transposition table
  records, per uncovered mask, the largest k already proven
  insufficient.

## Running

Grader mode: the program looks for the single input file in `/input`
(or `$MAKEFUN_INPUT_DIR` if set), solves it, and writes the answers to
`/output/<same-id>.out` (or `$MAKEFUN_OUTPUT_DIR`), creating the output
directory if needed.

```sh
python3 -P -s main.py
```

Local testing: if no input file is found, it reads instances from stdin
and writes answers to stdout.

```sh
printf '1\n5 4\n3 0 1 2\n2 2 3\n2 3 4\n3 0 2 4\n' | python3 -P -s main.py
# 2
```

Input format: first line `T` (number of instances); per instance a line
`U M` followed by `M` lines `k e1 ... ek` describing each subset.
Output: `T` lines, one exact minimum (or `-1`) per instance.
