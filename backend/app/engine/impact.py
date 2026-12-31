"""Deterministic change impact detection.

Pure functions over plain data: no database, no AI. Given the current graph and a new version of
one requirement, walk the dependency graph backwards from whatever changed.
"""

from collections import deque
from dataclasses import dataclass, field

from app.engine.catalog import CAPABILITIES, EDGE_WHY, EDGES
from app.engine.text import detect


@dataclass(frozen=True)
class Node:
    key: str
    label: str
    group: str
    status: str = "suggested"


@dataclass(frozen=True)
class Link:
    """source depends on target."""

    source: str
    target: str
    kind: str = "uses"


@dataclass
class Impact:
    key: str
    label: str
    group: str
    reach: str  # changed | direct | indirect | new
    depth: int
    path: list[str]  # labels, from this component back to what changed
    reason: str
    obsolete: bool = False


@dataclass
class Analysis:
    impacts: list[Impact] = field(default_factory=list)
    new_edges: list[Link] = field(default_factory=list)


def dependents(links: list[Link]) -> dict[str, list[Link]]:
    index: dict[str, list[Link]] = {}
    for link in links:
        index.setdefault(link.target, []).append(link)
    for group in index.values():
        # 'requires' first so the strongest reason explains a component; then stable by name.
        group.sort(key=lambda link: (link.kind != "requires", link.source))
    return index


def traverse(origins: list[str], links: list[Link], skip: set[str] = frozenset()) -> dict[str, list[Link]]:
    """Breadth-first over dependents. Returns the shortest chain of links back to an origin.

    Safe on cycles: every component is visited once.
    """
    index = dependents(links)
    chains: dict[str, list[Link]] = {key: [] for key in origins}
    queue = deque(origins)
    while queue:
        current = queue.popleft()
        for link in index.get(current, []):
            if link.source not in chains and link.source not in skip:
                chains[link.source] = [link, *chains[current]]
                queue.append(link.source)
    return {key: chain for key, chain in chains.items() if chain}


def spread_obsolete(removed: set[str], links: list[Link], keep: set[str]) -> set[str]:
    """Anything that *requires* a removed component cannot exist without it."""
    gone = set(removed)
    grew = True
    while grew:
        grew = False
        for link in links:
            if link.kind == "requires" and link.target in gone and link.source not in gone | keep:
                gone.add(link.source)
                grew = True
    return gone


def analyse(
    nodes: list[Node],
    links: list[Link],
    linked_keys: set[str],
    old_text: str,
    new_text: str,
) -> Analysis:
    """linked_keys: components already tied to the requirement being changed."""
    active = {n.key: n for n in nodes if n.status != "obsolete"}
    every = {n.key: n for n in nodes}
    links = [link for link in links if link.source in active and link.target in active]

    new_detections = detect(new_text)
    wanted = {d.key for d in new_detections if d.stance == "affirmed"}
    unwanted = {d.key for d in new_detections if d.stance == "negated"}
    old_wanted = {d.key for d in detect(old_text) if d.stance == "affirmed"}

    changed = {k for k in linked_keys | old_wanted | (unwanted - wanted) if k in active}
    reasons = dict.fromkeys(changed, "")
    brought_in = [k for k in CAPABILITIES if k in wanted and (k not in active or active[k].status != "confirmed")]
    for key in brought_in:
        for other in CAPABILITIES[key].replaces:
            if other in active and other not in wanted and other not in changed:
                changed.add(other)
                reasons[other] = f"{CAPABILITIES[key].label} normally replaces it."

    removed = {k for k in changed if k not in wanted and (wanted or k in unwanted)}
    gone = spread_obsolete(removed, links, keep=wanted)
    label = {**{k: c.label for k, c in CAPABILITIES.items()}, **{k: n.label for k, n in every.items()}}

    result = Analysis()
    for key in sorted(changed, key=lambda k: (k not in linked_keys, active[k].label)):
        node = active[key]
        if key in removed:
            swap = next((w for w in brought_in if key in CAPABILITIES[w].replaces), None)
            reason = reasons[key] or (
                f"The new decision replaces it with {label[swap]}." if swap else "The new decision no longer includes it."
            )
        else:
            reason = "Its requirement is being rewritten, so its details must be checked."
        result.impacts.append(Impact(key, node.label, node.group, "changed", 0, [node.label], reason, key in removed))

    chains = traverse(sorted(changed), links)
    for key, chain in sorted(chains.items(), key=lambda kv: (len(kv[1]), label[kv[0]])):
        node, first = active[key], chain[0]
        why = EDGE_WHY.get((first.source, first.target))
        verb = "Cannot work without" if first.kind == "requires" else "Uses"
        reason = f"{verb} {label[first.target]}" + (f": {why}." if why else ".")
        if len(chain) > 1:
            reason += f" {label[first.target]} is itself affected by this change."
        if key in gone:
            reason += " It may no longer be needed."
        path = [node.label, *(label[link.target] for link in chain)]
        reach = "direct" if len(chain) == 1 else "indirect"
        result.impacts.append(Impact(key, node.label, node.group, reach, len(chain), path, reason, key in gone))

    affected = {i.key for i in result.impacts}
    introduced: dict[str, str] = {}
    for key in brought_in:
        if key not in affected:
            introduced[key] = "The new decision asks for it directly."
        for extra in CAPABILITIES[key].introduces:
            already = extra in active and active[extra].status == "confirmed"
            if extra not in affected and not already:
                introduced.setdefault(extra, f"{CAPABILITIES[key].label} normally needs it. Suggestion: confirm with the client.")
    for key, reason in introduced.items():
        cap = CAPABILITIES[key]
        result.impacts.append(Impact(key, cap.label, cap.group, "new", 0, [cap.label], reason))

    present = set(active) | set(introduced)
    known = {(link.source, link.target) for link in links}
    result.new_edges = [
        Link(e.source, e.target, e.kind)
        for e in EDGES
        if e.source in present and e.target in present and (e.source, e.target) not in known
        and (e.source in introduced or e.target in introduced)
        and e.source not in gone and e.target not in gone
    ]
    return result


def creates_cycle(links: list[Link], source: str, target: str) -> bool:
    """Would 'source depends on target' make something depend on itself?"""
    return source == target or target in traverse([source], links)
