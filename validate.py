#!/usr/bin/env python3
"""Consistency check for The World v3.

Dependency-free. Run before committing a session's writes:

    python3 validate.py

JSON Schema validates shape; this validates the invariants that actually break
worlds — dangling references, a stale index, frontier writes made without the
lock, asymmetric disputes. Exits non-zero on error.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
errors: list[str] = []
warnings: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def load(path: Path):
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        err(f"{path.relative_to(ROOT)}: invalid JSON — {e}")
        return None


def main() -> int:
    index = load(ROOT / "WORLD_INDEX.json")
    if index is None:
        print("WORLD_INDEX.json failed to parse; cannot continue.")
        return 1

    entities = {}
    for path in sorted((ROOT / "world" / "entities").glob("*.json")):
        data = load(path)
        if data is None:
            continue
        eid = data.get("id")
        if eid != path.stem:
            err(f"{path.relative_to(ROOT)}: id {eid!r} does not match filename")
        entities[eid] = (data, path)

    events = {}
    for path in sorted((ROOT / "world" / "events").glob("*.json")):
        data = load(path)
        if data is None:
            continue
        vid = data.get("id")
        if vid != path.stem:
            err(f"{path.relative_to(ROOT)}: id {vid!r} does not match filename")
        events[vid] = (data, path)

    campaigns = {}
    for path in sorted((ROOT / "campaigns").glob("*/campaign.json")):
        data = load(path)
        if data is None:
            continue
        campaigns[data.get("id")] = (data, path)

    # --- references resolve -------------------------------------------------
    for eid, (data, path) in entities.items():
        for rel in data.get("state", {}).get("relationships", []):
            target = rel.get("entity")
            if target not in entities:
                err(f"{path.relative_to(ROOT)}: relationship points at unknown entity {target!r}")
        for ep in data.get("behavior", {}).get("episodes", []):
            if ep.get("event") not in events:
                err(f"{path.relative_to(ROOT)}: episode cites unknown event {ep.get('event')!r}")
            if ep.get("provenance") not in ("player_driven", "model_driven"):
                err(f"{path.relative_to(ROOT)}: episode missing valid provenance")

        arc = data.get("significance_history", [])
        for i, step in enumerate(arc):
            if step.get("event") not in events:
                err(f"{path.relative_to(ROOT)}: significance_history cites unknown event {step.get('event')!r}")
            if i and arc[i - 1].get("to") != step.get("from"):
                err(f"{path.relative_to(ROOT)}: significance_history is not contiguous at step {i}")
        if arc and arc[-1].get("to") != data.get("significance"):
            err(
                f"{path.relative_to(ROOT)}: significance {data.get('significance')!r} does not match "
                f"end of significance_history ({arc[-1].get('to')!r})"
            )

        agency = data.get("agency", {})
        level, driver = agency.get("level"), agency.get("driver")
        if level == "driven" and not driver:
            err(f"{path.relative_to(ROOT)}: agency.level 'driven' requires a driver")
        if level != "driven" and driver:
            err(f"{path.relative_to(ROOT)}: driver set while agency.level is {level!r}")
        if level == "reserved" and not agency.get("standing_orders"):
            warn(f"{path.relative_to(ROOT)}: reserved entity has no standing orders")

    for vid, (data, path) in events.items():
        for ref in data.get("entities", []):
            if ref not in entities:
                err(f"{path.relative_to(ROOT)}: references unknown entity {ref!r}")
        for ref in data.get("supersedes", []):
            if ref not in events:
                err(f"{path.relative_to(ROOT)}: supersedes unknown event {ref!r}")
        if data.get("campaign") and data["campaign"] not in campaigns:
            err(f"{path.relative_to(ROOT)}: unknown campaign {data['campaign']!r}")

    # --- disputes are symmetric and declared --------------------------------
    declared = set(index.get("integrity", {}).get("open_disputes", []))
    for vid, (data, path) in events.items():
        peers = data.get("disputed_with", [])
        if peers and data.get("status") != "disputed":
            err(f"{path.relative_to(ROOT)}: has disputed_with but status is {data.get('status')!r}")
        for peer in peers:
            if peer not in events:
                err(f"{path.relative_to(ROOT)}: disputes unknown event {peer!r}")
            elif vid not in events[peer][0].get("disputed_with", []):
                err(f"{path.relative_to(ROOT)}: dispute with {peer} is not symmetric")
        if data.get("status") == "disputed" and vid not in declared:
            err(f"{path.relative_to(ROOT)}: disputed but not listed in index integrity.open_disputes")
    for vid in declared:
        if vid not in events:
            err(f"WORLD_INDEX.json: open_disputes cites unknown event {vid!r}")

    # --- the index is not stale ---------------------------------------------
    seqs = [int(m.group(1)) for v in events if (m := re.fullmatch(r"evt\.(\d{6})", v))]
    if seqs:
        nxt = index.get("counters", {}).get("next_event_seq")
        if nxt is None or nxt <= max(seqs):
            err(f"WORLD_INDEX.json: next_event_seq ({nxt}) must exceed highest event ({max(seqs)})")
        missing = sorted(set(range(1, max(seqs) + 1)) - set(seqs))
        if missing:
            warn(f"event sequence has gaps: {', '.join(f'evt.{n:06d}' for n in missing)}")

    for entry in index.get("campaigns", []):
        if entry.get("id") not in campaigns:
            err(f"WORLD_INDEX.json: campaign {entry.get('id')!r} has no manifest")
        elif not (ROOT / entry.get("path", "")).exists():
            err(f"WORLD_INDEX.json: campaign path {entry.get('path')!r} does not exist")
    for cid, (_, path) in campaigns.items():
        if cid not in {e.get("id") for e in index.get("campaigns", [])}:
            err(f"{path.relative_to(ROOT)}: campaign {cid!r} is not registered in WORLD_INDEX.json")

    # --- the frontier is respected ------------------------------------------
    frontier = index.get("clock", {}).get("frontier_world_day")
    holder = index.get("authority", {}).get("holder")
    if frontier is not None:
        for vid, (data, path) in events.items():
            if data.get("status") != "canon":
                continue
            day = data.get("world_day")
            if day is None:
                continue
            if day >= frontier:
                err(
                    f"{path.relative_to(ROOT)}: canon event at world_day {day} is at or beyond "
                    f"the frontier ({frontier}); advance the frontier on check-in"
                )
            if day >= frontier and data.get("blast_radius") == "world" and not holder:
                err(f"{path.relative_to(ROOT)}: world-tier frontier write with no authority holder")

    # --- campaign rosters ----------------------------------------------------
    for cid, (data, path) in campaigns.items():
        for slot in data.get("roster", []):
            if slot.get("entity") not in entities:
                err(f"{path.relative_to(ROOT)}: roster cites unknown entity {slot.get('entity')!r}")
        for session in data.get("sessions", []):
            for ref in session.get("events", []):
                if ref not in events:
                    err(f"{path.relative_to(ROOT)}: session {session.get('id')} cites unknown event {ref!r}")

    provisional = list((ROOT / "campaigns").glob("*/provisional/*.json"))
    unreconciled = set(index.get("integrity", {}).get("unreconciled_provisional", []))
    for path in provisional:
        data = load(path)
        if data and data.get("id") not in unreconciled:
            err(f"{path.relative_to(ROOT)}: provisional write not listed in index integrity")

    # --- report --------------------------------------------------------------
    for w in warnings:
        print(f"warn  {w}")
    for e in errors:
        print(f"ERROR {e}")

    counts = f"{len(entities)} entities, {len(events)} events, {len(campaigns)} campaigns"
    if errors:
        print(f"\n{len(errors)} error(s), {len(warnings)} warning(s) — {counts}")
        return 1
    print(f"\nok — {counts}, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
