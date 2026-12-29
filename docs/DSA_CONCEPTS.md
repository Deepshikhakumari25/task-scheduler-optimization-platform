# DSA Concepts

Every structure below is used because it solves a real problem in the
scheduler — none are decorative.

## 1. Directed graph + adjacency lists (`graph.py`)

**Purpose:** represent task dependencies.
**Principle:** `depends_on` edges are stored as prerequisite -> dependent
adjacency lists plus predecessor lists; indegrees are maintained for Kahn's
algorithm.
**Complexity:** build O(V+E) time / O(V+E) space; neighbor lookup O(1)
list access, O(deg) traversal.
**Best case:** sparse graphs (typical project plans) — memory proportional
to edges only.
**Worst case:** dense graphs O(V^2) edges.
**Limitations:** adjacency lists use more pointer overhead than matrices
for dense graphs; irrelevant at scheduling scale (V typically < 10^4).
**Use:** dependency validation, cycle detection, releasing dependents when
a task is scheduled.

## 2. Kahn's topological sort (`graph.py::topological_order`)

**Purpose:** linearize tasks so prerequisites precede dependents; detect
cycles.
**Principle:** repeatedly remove zero-indegree nodes; a min-heap keyed by
task_id makes the emitted order deterministic. If nodes remain, they are
involved in (or downstream of) cycles.
**Complexity:** O((V+E) log V) time with the heap, O(V+E) space.
**Best case:** already-ordered graph — each node pushed/popped once.
**Worst case:** same bound; heap adds only a log factor over the O(V+E)
floor.
**Limitations:** detects *that* a cycle exists and which nodes are
unresolved, but not a minimal cycle witness.
**Use:** input validation (reject cyclic plans) and deterministic
ordering guarantees.

## 3. Binary min-heap priority queue (`priority_queue.py`)

**Purpose:** always schedule the most important *ready* task next.
**Principle:** `heapq` over keys `(-priority, deadline or +inf, task_id)` —
a total order, so results are deterministic.
**Complexity:** push/pop O(log n); peek O(1); bulk build O(n) via heapify.
**Best case:** small ready sets — near O(1) effective.
**Worst case:** large ready sets — O(log n) per operation, n operations.
**Limitations:** no decrease-key; tasks whose priority changes must be
reinserted (not needed in Phase 1's static priorities).
**Use:** the engine's ready set; guarantees high-priority/early-deadline
tasks get first pick of slots.

## 4. Interval lists + gap scanning (`engine.py::_earliest_on_resource`)

**Purpose:** find the earliest slot where a task fits a resource's
calendar without overlap.
**Principle:** per resource, bookings are kept as a sorted list of
`(start,end)` intervals; availability blocks are merged in per query and
the gaps between them are scanned for a window large enough.
**Complexity:** per query O(B log B + W) where B = bookings+blocks in the
scanned days and W = windows examined; commit insert O(log B) via
`bisect.insort`.
**Best case:** task fits the first gap of the first day — O(B).
**Worst case:** scans all horizon days — O(days * (B+W)).
**Limitations:** recomputes merged intervals per candidate evaluation;
acceptable at Phase 1 scale, a candidate for caching in Phase 2.
**Use:** all placement decisions — enforces shifts, capacity, availability,
and non-overlap uniformly.

## 5. Sorting (`priority_queue.sort_tasks`, engine candidate `min`)

Deterministic orderings everywhere: priority key for tasks, `(load, end,
id)` / `(end, load, id)` for resource choice. Sorting is used for
*candidate selection*, not bulk re-sorting — each evaluation sorts only
the small candidate list.

## 6. Dictionaries, sets, deques

- `dict` task/resource lookup: O(1) ID resolution.
- `set` for visited/failed tracking and skill-set subset tests.
- `defaultdict` for per-day capacity loads.
- No explicit queue structure is needed beyond the heap; Kahn's ready set
  is a heap for determinism (a plain deque would be faster but
  nondeterministic).

## 7. What is deliberately NOT used

- No graph matrices — adjacency lists suffice.
- No balanced BST / segment tree — interval counts are small.
- No artificial "use a trie/stack" additions — nothing in scheduling
  benefits from them at this scale.
