"""Dependency graph built on adjacency lists.

Edge direction: ``depends_on`` edges point from prerequisite -> dependent
(i.e. ``A depends_on B`` produces edge ``B -> A``). This makes Kahn's
algorithm naturally produce an order where prerequisites are processed
first.

Complexity notes
----------------
- Construction:        O(V + E)  time, O(V + E) space
- Topological order:   O(V + E)  time (Kahn's algorithm + heap for
  deterministic ordering); O(V + E) space
- Cycle detection:     O(V + E)  (same pass as topological sort)
"""

from __future__ import annotations

import heapq
from typing import Iterable

from .models import Task


class DependencyGraph:
    """Directed dependency graph over task IDs."""

    def __init__(self, task_ids: Iterable[str] | None = None):
        self._nodes: set[str] = set(task_ids or [])
        # adjacency[u] = nodes that depend on u  (edge u -> v)
        self._adj: dict[str, list[str]] = {n: [] for n in self._nodes}
        # predecessors[v] = nodes that v depends on
        self._pred: dict[str, list[str]] = {n: [] for n in self._nodes}

    # ------------------------------------------------------------------ build
    @classmethod
    def from_tasks(cls, tasks: list[Task]) -> "DependencyGraph":
        """Build a graph from tasks.

        ``t.depends_on`` entries create edges ``dep -> t.task_id``.
        """
        g = cls(t.task_id for t in tasks)
        for t in tasks:
            for dep in t.depends_on:
                g.add_node(dep)
                g.add_node(t.task_id)
                g._adj[dep].append(t.task_id)
                g._pred[t.task_id].append(dep)
        return g

    def add_node(self, node: str) -> None:
        if node not in self._nodes:
            self._nodes.add(node)
            self._adj[node] = []
            self._pred[node] = []

    def add_edge(self, prerequisite: str, dependent: str) -> None:
        """Add edge prerequisite -> dependent."""
        self.add_node(prerequisite)
        self.add_node(dependent)
        self._adj[prerequisite].append(dependent)
        self._pred[dependent].append(prerequisite)

    # -------------------------------------------------------------- properties
    @property
    def nodes(self) -> set[str]:
        return set(self._nodes)

    def successors(self, node: str) -> list[str]:
        return list(self._adj.get(node, ()))

    def predecessors(self, node: str) -> list[str]:
        return list(self._pred.get(node, ()))

    def edges(self) -> list[tuple[str, str]]:
        return [(u, v) for u, vs in self._adj.items() for v in vs]

    def indegree(self, node: str) -> int:
        return len(self._pred.get(node, ()))

    def all_indegrees(self) -> dict[str, int]:
        return {n: len(self._pred.get(n, ())) for n in self._nodes}

    # ------------------------------------------------------------- algorithms
    def _kahn(self) -> tuple[list[str], set[str] | None]:
        """Kahn's algorithm with a min-heap for deterministic ordering.

        Returns ``(order, unresolved)`` where ``unresolved`` is None when the
        graph is acyclic, otherwise the set of nodes that could not be
        topologically ordered (a superset of the cycle members).
        """
        indeg = {n: len(self._pred.get(n, ())) for n in self._nodes}
        heap = [n for n, d in indeg.items() if d == 0]
        heapq.heapify(heap)
        order: list[str] = []

        while heap:
            u = heapq.heappop(heap)
            order.append(u)
            for v in self._adj.get(u, ()):
                indeg[v] -= 1
                if indeg[v] == 0:
                    heapq.heappush(heap, v)

        unresolved = set(self._nodes) - set(order)
        return order, (unresolved or None)

    def topological_order(self) -> list[str]:
        """Return nodes in dependency order (prerequisites first).

        Raises ``ValueError`` if the graph contains a cycle.
        """
        order, cycle = self._kahn()
        if cycle is not None:
            raise ValueError(
                "dependency graph contains a cycle involving: "
                + ", ".join(sorted(cycle))
            )
        return order

    def find_cycle_nodes(self) -> set[str] | None:
        """Return nodes left unresolved by Kahn's algorithm, or None."""
        _, cycle = self._kahn()
        return cycle

    def has_cycle(self) -> bool:
        return self.find_cycle_nodes() is not None
