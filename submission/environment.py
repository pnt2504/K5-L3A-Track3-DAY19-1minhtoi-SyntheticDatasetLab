"""Deterministic one-turn environment for routes on directed graphs."""

import json
import random
from collections import deque
from dataclasses import dataclass


# Vertices 0 and 5 are the start and goal before relabeling.
MAPS = {
    1: [(0, 5), (0, 1), (1, 2), (2, 5), (3, 0), (4, 3)],
    2: [(0, 1), (1, 5), (0, 2), (2, 3), (3, 1), (4, 0)],
    3: [(0, 1), (1, 2), (2, 5), (0, 3), (3, 4), (4, 0), (4, 1), (2, 0)],
}
SYSTEM = (
    "You are a route planner for one-way roads. C -> A means you can go from C to A. "
    "Use only those roads. Never revisit a city. Stop as soon as you reach the destination. "
    "Return only the ordered route as a JSON array of city names, including the start and destination."
)


@dataclass(frozen=True)
class Task:
    task_id: str
    start: str
    goal: str
    edges: tuple[tuple[str, str], ...]
    min_hops: int

    @property
    def prompt(self) -> str:
        roads = ", ".join(f"{source} -> {target}" for source, target in self.edges)
        return (
            f"Start: {self.start}\nDestination: {self.goal}\nOne-way roads:\n{roads}\n"
            f"Give a route starting at {self.start} and ending at {self.goal}."
        )


def shortest_route(task: Task) -> tuple[str, ...] | None:
    """Find a reference route with breadth-first search."""
    queue = deque([(task.start,)])
    seen = {task.start}
    while queue:
        path = queue.popleft()
        if path[-1] == task.goal:
            return path
        for source, target in task.edges:
            if source == path[-1] and target not in seen:
                seen.add(target)
                queue.append((*path, target))
    return None


def reset(seed: int, min_hops: int) -> Task:
    rng = random.Random(seed)
    names = list("ABCDEF")
    rng.shuffle(names)
    edges = [(names[source], names[target]) for source, target in MAPS[min_hops]]
    rng.shuffle(edges)
    task = Task(f"map-{seed}", names[0], names[5], tuple(edges), min_hops)
    reference = shortest_route(task)
    if reference is None or len(reference) - 1 != min_hops:
        raise ValueError(f"{task.task_id} has the wrong shortest-path length")
    return task


EXAMPLES = (
    (Task("example-2", "P", "S", (("P", "R"), ("R", "S"), ("P", "Q"), ("S", "Q")), 2),
     ["P", "R", "S"]),
    (Task("example-3", "J", "N", (("L", "M"), ("J", "K"), ("J", "L"), ("M", "N"), ("K", "J")), 3),
     ["J", "L", "M", "N"]),
)
CHAT_PREFIX = [
    {"role": "system", "content": SYSTEM},
]
for example, route in EXAMPLES:
    CHAT_PREFIX.extend([
        {"role": "user", "content": example.prompt},
        {"role": "assistant", "content": json.dumps(route)},
    ])


def verify(task: Task, response: str) -> tuple[str, list[str] | None]:
    """Return a verdict reason and the parsed route when it is valid."""
    try:
        path = json.loads(response)
    except json.JSONDecodeError:
        return "invalid_json", None
    if not isinstance(path, list) or len(path) < 2:
        return "invalid_array", None
    if any(not isinstance(city, str) for city in path):
        return "invalid_city_type", None

    cities = {city for edge in task.edges for city in edge}
    if any(city not in cities for city in path):
        return "unknown_city", None
    if path[0] != task.start or path[-1] != task.goal:
        return "wrong_endpoints", None
    if len(path) != len(set(path)):
        return "repeated_city", None
    roads = set(task.edges)
    if any(edge not in roads for edge in zip(path, path[1:])):
        return "missing_directed_edge", None
    return "valid_route", path
