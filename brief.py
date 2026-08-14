#!/usr/bin/env python3
"""Generate a session briefing for The World v3.

    python3 brief.py <campaign-id> [--out FILE] [--budget N]

Assembles what docs/PROTOCOLS.md section 1 specifies a checkout hands over: clock
position, lock state, the roster as it now stands, the world slice this session
needs, and the explicit must-not-break list.

Deliberately loads a slice, never the world. A briefing that does not fit
comfortably in context has failed at its job, so the tool reports its own size
and complains past --budget.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
CEILING = {
    "frontier": ("world", "canon"),
    "transfer": ("world", "canon"),
    "reactive": ("regional", "provisional"),
    "local": ("local", "canon"),
    "historical": ("regional", "canon"),
}


def load(path):
    return json.loads(path.read_text())


def load_all(pattern):
    out = {}
    for path in sorted(ROOT.glob(pattern)):
        data = load(path)
        out[data["id"]] = data
    return out


def effective_type(declared, host, holder):
    """A campaign declaring frontier authority it does not hold is not a frontier
    session. Drop it and say so, per SESSION_TYPES.md."""
    if declared in ("frontier", "transfer") and holder != host:
        return "reactive", f"lock {'held by ' + holder if holder else 'not held by anyone'}, not {host}"
    return declared, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("campaign")
    ap.add_argument("--out", help="write to file instead of stdout")
    ap.add_argument("--budget", type=int, default=6000, help="warn past this many estimated tokens")
    args = ap.parse_args()

    index = load(ROOT / "WORLD_INDEX.json")
    entities = load_all("world/entities/*.json")
    events = load_all("world/events/*.json")

    cpath = ROOT / "campaigns" / args.campaign / "campaign.json"
    if not cpath.exists():
        sys.exit(f"no campaign manifest at {cpath.relative_to(ROOT)}")
    camp = load(cpath)

    frontier = index["clock"]["frontier_world_day"]
    holder = index["authority"].get("holder")
    held_since = index["authority"].get("held_since_real")
    cday = camp["clock"]["world_day"]
    region = camp["clock"].get("region")
    sealed = camp["clock"].get("sealed", False)

    declared = camp["session_type"]
    effective, drop_reason = effective_type(declared, camp["host"], holder)
    max_radius, lands_as = CEILING[effective]

    roster_ids = [s["entity"] for s in camp.get("roster", [])]
    seen = {e for s in camp.get("sessions", []) for e in s.get("events", [])}

    # The slice: events this campaign has not seen that touch its roster or its
    # region, up to its own position on the world clock. You cannot be briefed
    # on your own future.
    new_events = sorted(
        (
            v for vid, v in events.items()
            if vid not in seen
            and v.get("world_day", 0) <= cday
            and (set(v.get("entities", [])) & set(roster_ids) or (region and v.get("region") == region))
        ),
        key=lambda v: (v.get("world_day", 0), v["id"]),
    )

    def events_for(eid):
        return [v for v in new_events if eid in v.get("entities", [])]

    L = []
    w = L.append

    w(f"# Session Briefing — {camp['name']}")
    w("")
    w(f"`{camp['id']}` · generated {date.today().isoformat()} · host **{camp['host']}**")
    w("")

    # 1. Clock ---------------------------------------------------------------
    w("## 1. Clock")
    w("")
    w(f"- Campaign sits at **world_day {cday}**{f' — {region}' if region else ''}")
    w(f"- World frontier is at **world_day {frontier}**")
    if sealed:
        w("- **Sealed past.** This campaign never contends for the frontier and may run")
        w("  concurrently with anything. It may add to the past but must never contradict a")
        w("  later canon event — play toward the known ending.")
    elif cday >= frontier - 1:
        w("- **At the frontier.** Writes here are contested space.")
    else:
        w(f"- **Behind the frontier** by {frontier - cday} day(s). The world has moved on without this campaign.")
    w("")

    # 2. Authority -----------------------------------------------------------
    w("## 2. Authority")
    w("")
    if holder:
        lock_campaign = index["authority"].get("campaign")
        since = f" since {held_since}" if held_since else ""
        via = f" (campaign {lock_campaign})" if lock_campaign else ""
        w(f"- Lock **held by {holder}**{since}{via}")
    else:
        w("- Lock **not held**. No frontier writes are permitted by anyone.")
    w(f"- Declared session type: `{declared}`")
    if drop_reason:
        w(f"- **Effective session type: `{effective}`** — {drop_reason}. Say this out loud at the")
        w("  top of the session; do not write as though the lock were held.")
    w(f"- Maximum blast radius this session: **`{max_radius}`** · writes land as **`{lands_as}`**")
    if lands_as == "provisional":
        w("- Provisional writes are canon within this campaign only, and may be bent or dropped")
        w("  at reconciliation. That is the accepted price of playing without the lock.")
    w("")

    # 3. Roster --------------------------------------------------------------
    w("## 3. Roster — as it stands now")
    w("")
    if not roster_ids:
        w("_No roster. Entities are picked up at the table._")
        w("")
    for slot in camp.get("roster", []):
        ent = entities.get(slot["entity"])
        if not ent:
            w(f"### ⚠ {slot['entity']} — **missing entity file**")
            w("")
            continue
        ag = ent.get("agency", {})
        w(f"### {ent['name']} · `{ent['id']}`")
        w("")
        w(f"- Player **{slot['player']}**{'' if slot.get('present', True) else ' — _absent_'}"
          f" · agency `{ag.get('level')}` · significance `{ent.get('significance')}`")

        arc = ent.get("significance_history", [])
        if arc:
            path = " → ".join([arc[0]["from"]] + [a["to"] for a in arc])
            w(f"- **Arc:** {path}  ")
            for a in arc:
                w(f"  - `{a['to']}` at world_day {a.get('world_day', '?')} — {a.get('reason', a.get('event', ''))}")

        st = ent.get("state", {})
        if st.get("location"):
            w(f"- Location: {st['location']} · condition: {st.get('condition', 'unrecorded')}")
        if ag.get("standing_orders"):
            w(f"- Standing orders: _\"{ag['standing_orders']}\"_")

        touched = events_for(ent["id"])
        w("")
        if touched:
            w(f"**Since this campaign last played — {len(touched)} event(s) touching them:**")
            w("")
            for v in touched:
                flag = "" if v["status"] == "canon" else f" _[{v['status']}]_"
                w(f"- `{v['id']}` (day {v['world_day']}){flag} — {v['summary']}")
        else:
            w("**Nothing has happened to them since this campaign last played.**")
        w("")

    # 4. World slice ---------------------------------------------------------
    w("## 4. World slice")
    w("")
    other = [v for v in new_events if not (set(v.get("entities", [])) & set(roster_ids))]
    if other:
        w(f"Regional events not touching the roster ({len(other)}):")
        w("")
        for v in other:
            flag = "" if v["status"] == "canon" else f" _[{v['status']}]_"
            w(f"- `{v['id']}` (day {v['world_day']}, `{v['blast_radius']}`){flag} — {v['summary']}")
            if v.get("rumor"):
                r = v["rumor"]
                w(f"  - rumor: **{r.get('accuracy')}**, known in {', '.join(r.get('known_in', [])) or '—'}")
        w("")
    else:
        w("_No regional events outside the roster since this campaign last played._")
        w("")

    in_play = {e for v in new_events for e in v.get("entities", [])} | set(roster_ids)
    nearby = [entities[e] for e in sorted(in_play - set(roster_ids)) if e in entities]
    if nearby:
        w("Other entities in play:")
        w("")
        for ent in nearby:
            loc = ent.get("state", {}).get("location")
            where = f", at {loc}" if loc else ""
            w(f"- **{ent['name']}** `{ent['id']}` — {ent.get('significance')}, "
              f"agency `{ent.get('agency', {}).get('level')}`{where}")
        w("")

    # 5. Must not break ------------------------------------------------------
    w("## 5. What must not break")
    w("")
    hard = []
    for eid in sorted(in_play):
        ent = entities.get(eid)
        if not ent:
            continue
        locked = [k for k, v in ent.get("stakes", {}).items() if v is False]
        reserved = ent.get("agency", {}).get("level") == "reserved"
        if locked or reserved:
            bits = []
            if reserved:
                bits.append("**reserved** — a player intends to return; do not spend capital that is theirs")
            if locked:
                bits.append("cannot: " + ", ".join(k.replace("can_", "").replace("_", " ") for k in locked))
            hard.append(f"- **{ent['name']}** `{eid}` — " + "; ".join(bits))
    if hard:
        w("Categorical, not merely unlikely:")
        w("")
        L.extend(hard)
        w("")

    disputes = index.get("integrity", {}).get("open_disputes", [])
    relevant = [d for d in disputes if d in events and (
        set(events[d].get("entities", [])) & in_play or events[d].get("region") == region)]
    if relevant:
        w("Open disputes in this region — both accounts stand; do not resolve them casually:")
        w("")
        for d in relevant:
            w(f"- `{d}` — {events[d]['summary']} (contradicts {', '.join(events[d].get('disputed_with', [])) or '—'})")
        w("")

    unrec = index.get("integrity", {}).get("unreconciled_provisional", [])
    if unrec:
        w(f"Unreconciled provisional writes outstanding: {', '.join(f'`{u}`' for u in unrec)}")
        w("")

    if not hard and not relevant and not unrec:
        w("_Nothing locked, disputed, or outstanding in this slice._")
        w("")

    w("---")
    w("")
    w("On check-in, produce a structured changeset — not a prose summary. See "
      "`docs/PROTOCOLS.md` section 2.")

    text = "\n".join(L) + "\n"
    est = len(text) // 4
    note = f"\nBriefing: {len(new_events)} event(s), {len(in_play)} entities, ~{est} tokens"
    if est > args.budget:
        note += f"  ⚠ over budget ({args.budget}) — narrow the roster or region"

    if args.out:
        Path(args.out).write_text(text)
        print(f"wrote {args.out}{note}", file=sys.stderr)
    else:
        sys.stdout.write(text)
        print(note, file=sys.stderr)


if __name__ == "__main__":
    main()
