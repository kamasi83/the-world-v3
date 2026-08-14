#!/usr/bin/env python3
"""List the world's entities.

    python3 npcs.py [--region R] [--kind person|place|faction|object]
                    [--agency L] [--significance S] [--arcs] [--verbose]

Reads world/entities/ and reports who exists, what they are doing, and who is
allowed to do what. Use --arcs to see only entities that have risen.
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).parent
RANK = {"minor": 0, "notable": 1, "major": 2, "world": 3}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region")
    ap.add_argument("--kind")
    ap.add_argument("--agency")
    ap.add_argument("--significance")
    ap.add_argument("--arcs", action="store_true", help="only entities with a significance history")
    ap.add_argument("--verbose", "-v", action="store_true")
    args = ap.parse_args()

    ents = [json.loads(p.read_text()) for p in sorted((ROOT / "world" / "entities").glob("*.json"))]

    events = [json.loads(p.read_text()) for p in (ROOT / "world" / "events").glob("*.json")]
    seen = {}
    for v in events:
        for e in v.get("entities", []):
            day = v.get("world_day", 0)
            if day > seen.get(e, (-1, ""))[0]:
                seen[e] = (day, v["summary"])

    rows = [
        e for e in ents
        if (not args.region or e.get("state", {}).get("location") == args.region)
        and (not args.kind or e["kind"] == args.kind)
        and (not args.agency or e.get("agency", {}).get("level") == args.agency)
        and (not args.significance or e.get("significance") == args.significance)
        and (not args.arcs or e.get("significance_history"))
    ]
    rows.sort(key=lambda e: (-RANK.get(e.get("significance"), 0), e["kind"], e["name"]))

    for e in rows:
        ag = e.get("agency", {})
        locked = [k for k, v in e.get("stakes", {}).items() if v is False]
        marks = []
        if ag.get("level") == "reserved":
            marks.append("RESERVED")
        if ag.get("level") == "driven":
            marks.append(f"DRIVEN by {ag.get('driver')}")
        if len(locked) == 5:
            marks.append("fully locked")
        elif locked:
            marks.append(f"{len(locked)} locked")

        head = f"{e['name']:<18} {e['significance']:<8} {ag.get('level', '?'):<11} ceiling:{ag.get('autonomous_tier_ceiling', '?'):<9}"
        print(head + ("  [" + ", ".join(marks) + "]" if marks else ""))

        arc = e.get("significance_history", [])
        if arc:
            path = " -> ".join([arc[0]["from"]] + [a["to"] for a in arc])
            print(f"  {'arc:':<6} {path}  (day {arc[-1].get('world_day')})")
        if e["id"] in seen:
            print(f"  {'last:':<6} day {seen[e['id']][0]} — {seen[e['id']][1]}")
        if args.verbose:
            if ag.get("standing_orders"):
                print(f"  {'orders:':<6} \"{ag['standing_orders']}\"")
            for r in e.get("state", {}).get("relationships", []):
                print(f"  {'rel:':<6} {r['standing']} -> {r['entity']}")
        if arc or e["id"] in seen or args.verbose:
            print()

    print(f"{len(rows)} entit{'y' if len(rows) == 1 else 'ies'}"
          + (f" of {len(ents)}" if len(rows) != len(ents) else ""))


if __name__ == "__main__":
    main()
