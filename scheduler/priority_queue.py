"""Heap-based priority queue for task selection.

Ordering (highest priority first):
    1. Higher ``priority`` value wins.
    2. Earlier ``deadline`` wins (tasks without a deadline sort last).
    3. ``task_id`` ascending breaks remaining ties -> deterministic order.

Complexity
----------
- push:    O(log n)
- pop:     O(log n)
- peek:    O(1)
- build:   O(n) via heapify when seeded in bulk
- space:   O(n)

Best case: n independent ready tasks -> O(n log n) total selection cost.
Worst case: same bound; heapq is not a balanced structure so no pathological
case beyond constant factors.
"""

from __future__ import annotations

import heapq
from typing import Iterable, Optional

from .models import Task

INF = float("inf")


def task_sort_key(task: Task) -> tuple:
    """Canonical priority key: (-priority, deadline, task_id)."""
    deadline = task.deadline if task.deadline is not None else INF
    return (-task.priority, deadline, task.task_id)


class TaskPriorityQueue:
    """Min-heap of tasks ordered by ``task_sort_key``."""

    def __init__(self, tasks: Iterable[Task] = ()):
        self._heap: list[tuple] = [(task_sort_key(t), t) for t in tasks]
        heapq.heapify(self._heap)

    def __len__(self) -> int:
        return len(self._heap)

    def __bool__(self) -> bool:
        return bool(self._heap)

    def push(self, task: Task) -> None:
        heapq.heappush(self._heap, (task_sort_key(task), task))

    def pop(self) -> Task:
        """Remove and return the highest-priority task."""
        if not self._heap:
            raise IndexError("pop from empty TaskPriorityQueue")
        return heapq.heappop(self._heap)[1]

    def peek(self) -> Optional[Task]:
        if not self._heap:
            return None
        return self._heap[0][1]

    def extend(self, tasks: Iterable[Task]) -> None:
        for t in tasks:
            self.push(t)


def sort_tasks(tasks: Iterable[Task]) -> list[Task]:
    """Return tasks sorted by the canonical priority key."""
    return sorted(tasks, key=task_sort_key)
