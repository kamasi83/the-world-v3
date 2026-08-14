#!/usr/bin/env python3
"""Reconciliation harness for The World v3.

    python3 reconcile.py <campaign> --plan [--out FILE]
    python3 reconcile.py <campaign> --apply verdicts.json [--dry-run]

Runs when a reactive campaign next takes authority. Splits the work along the
only line that makes sense: **a model decides, this tool does the bookkeeping.**

--plan  gathers the campaign's provisional writes, pairs them against canon
        written since divergence, flags mechanical violations code *can* judge,
        and emits a review packet plus a verdict template.

--apply takes the filled-in verdicts and executes them deterministically —
        moving files, setting statuses, wiring disputes symmetrically, and
        registering everything in the index so validate.py stays green.

Asking whether two accounts can both be true is the model's job. It is not
git's job: two campaigns can write different files, on different lines, that
merge cleanly and produce an incoherent world.
"""

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
LADDER = """\
1. **reconcile** — one side yields. The provisional side normally yields, having been
   written without authority. Cheapest; costs the world nothing.
2. **absorb** — a light retcon keeping both sessions intact. The report was wrong, the
   messenger lied, the body was never identified. Requires a note: what the retcon *is*.
3. **dispute** — both accounts stand, pointed at each other. The world does not resolve
   which is true. Texture, not debt.

Plus **promote** for provisional writes that conflict with nothing, and **drop** to discard
a provisional write outright.

Climb only as far as needed. Rung 3 cannot hold a disagreement about the live state of an
entity a session must interact with — if the king is dead in one account and alive in the
other and next week's session dines with him, resolve at rung 1 or 2."""


def load(p):
    return json.loads(p.read_text())


def write(p, data):
    p.write_text(json.dumps(data, indent=2) + "\n")


def gather(campaign_id):
    index = load(ROOT / "WORLD_INDEX.json")
    cpath = ROOT / "campaigns" / campaign_id / "campaign.json"
    if not cpath.exists():
        sys.exit(f"no campaign manifest at {cpath.relative_to(ROOT)}")
    camp = load(cpath)

    entities = {}
    for p in sorted((ROOT / "world" / "entities").glob("*.json")):
        entities[load(p)["id"]] = load(p)

    canon = {}
    for p in sorted((ROOT / "world" / "events").glob("*.json")):
        canon[load(p)["id"]] = load(p)

    prov = {}
    for p in sorted((ROOT / "campaigns" / campaign_id / "provisional").glob("*.json")):
        prov[load(p)["id"]] = (load(p), p)

    return index, camp, cpath, entities, canon, prov


def divergence(camp):
    """When this campaign last agreed with the world."""
    if camp.get("last_reconciled_real"):
        return camp["last_reconciled_real"]
    sessions = camp.get("sessions", [])
    return min((s["real_date"] for s in sessions), default="0000-00-00")


def contact(p_ev, c_ev):
    """How likely these two accounts are to be talking about the same thing.
    A ranking signal for the reviewer, never a verdict."""
    shared = set(p_ev.get("entities", [])) & set(c_ev.get("entities", []))
    same_region = p_ev.get("region") and p_ev.get("region") == c_ev.get("region")
    gap = abs(p_ev.get("world_day", 0) - c_ev.get("world_day", 0))
    if shared and gap <= 2:
        return "high", shared, gap
    if shared:
        return "medium", shared, gap
    if same_region and gap <= 2:
        return "low", shared, gap
    return None, shared, gap


def violations(p_ev, entities):
    """Mechanical breaches code can judge without a model. A stakes clause set to
    false is categorical — a provisional write that broke one is invalid on its
    face, whatever the narrative reason."""
    out = []
    for eid in p_ev.get("entities", []):
        ent = entities.get(eid)
        if not ent:
            out.append(f"references unknown entity `{eid}`")
            continue
        stakes = ent.get("stakes", {})
        locked = [k for k, v in stakes.items() if v is False]
        if locked:
            out.append(
                f"`{eid}` has locked clauses ({', '.join(locked)}) — confirm this write "
                f"did not breach them"
            )
        if ent.get("agency", {}).get("level") == "reserved":
            out.append(f"`{eid}` is reserved for an absent player — confirm no capital was spent")
    return out


def plan(campaign_id, out_path, show_all=False):
    index, camp, _, entities, canon, prov = gather(campaign_id)
    since = divergence(camp)

    # Canon this campaign has not seen: written after divergence, by someone else.
    fresh = {
        vid: v for vid, v in canon.items()
        if v.get("real_date", "") > since and v.get("campaign") != campaign_id
    }

    L = []
    w = L.append
    w(f"# Reconciliation Packet — {camp['name']}")
    w("")
    w(f"`{campaign_id}` · generated {date.today().isoformat()} · diverged from canon after **{since}**")
    w("")
    w(f"- Provisional writes awaiting ruling: **{len(prov)}**")
    w(f"- Canon events written since divergence: **{len(fresh)}**")
    w("")
    if not prov:
        w("_Nothing provisional. This campaign is already reconciled._")
        text = "\n".join(L) + "\n"
        (Path(out_path).write_text(text) if out_path else sys.stdout.write(text))
        return

    w("## The ladder")
    w("")
    w(LADDER)
    w("")
    w("## Candidates")
    w("")
    w("Pairings below are **proximity, not judgement**. Two accounts can share every entity "
      "and not conflict at all; two that share none can still contradict each other. Read both "
      "and ask: *can both of these be true?*")
    w("")

    template = []
    for pid, (p_ev, _) in sorted(prov.items()):
        w(f"### `{pid}` — {p_ev['summary']}")
        w("")
        w(f"- world_day {p_ev.get('world_day')} · `{p_ev.get('blast_radius')}` · "
          f"entities: {', '.join(f'`{e}`' for e in p_ev.get('entities', [])) or '—'}")
        if p_ev.get("detail"):
            w(f"- {p_ev['detail']}")

        v = violations(p_ev, entities)
        if v:
            w("")
            w("**Mechanical checks:**")
            for item in v:
                w(f"- ⚠ {item}")

        pairs = []
        for cid, c_ev in sorted(fresh.items()):
            level, shared, gap = contact(p_ev, c_ev)
            if level:
                pairs.append((level, cid, c_ev, shared, gap))
        order = {"high": 0, "medium": 1, "low": 2}
        pairs.sort(key=lambda t: (order[t[0]], t[4]))

        # Region-only proximity is weak evidence and there is a lot of it. Showing
        # every event within two days of the same village buries the real candidates
        # and makes the packet no cheaper to read than the world. Keep it only when
        # nothing shares an entity, and cap it even then.
        strong = [p for p in pairs if p[0] != "low"]
        weak = [p for p in pairs if p[0] == "low"]
        if not show_all:
            pairs = strong if strong else weak[:3]
            suppressed = len(weak) if strong else max(0, len(weak) - 3)
        else:
            suppressed = 0

        w("")
        if pairs:
            w("**Possible conflicts:**")
            w("")
            for level, cid, c_ev, shared, gap in pairs:
                bits = f"contact `{level}`"
                if shared:
                    bits += f", shares {', '.join(f'`{s}`' for s in sorted(shared))}"
                bits += f", {gap} day(s) apart"
                w(f"- `{cid}` (day {c_ev.get('world_day')}) — {c_ev['summary']}  ")
                w(f"  _{bits}_")
            if suppressed:
                w("")
                w(f"_{suppressed} region-only match(es) suppressed — no shared entities. "
                  f"Use `--all-contacts` to see them._")
        else:
            w("**No canon written since divergence touches this.** Likely a `promote`.")
        w("")

        template.append({
            "provisional": pid,
            "verdict": "promote" if not pairs else "TODO: promote|reconcile|absorb|dispute|drop",
            "against": [c[1] for c in pairs[:1]] if pairs else [],
            "bends": None,
            "note": "",
        })

    w("## Verdict template")
    w("")
    w("Fill in and apply with `python3 reconcile.py " + campaign_id + " --apply verdicts.json`.")
    w("")
    w("- `reconcile` — set `bends` to `provisional` (drop it) or `canon` (provisional supersedes)")
    w("- `absorb` — set `bends` to the side being retconned, and `note` to what the retcon is")
    w("- `dispute` — set `against` to the canon event ids; both sides end up `disputed`")
    w("- `promote` / `drop` — `against` and `bends` ignored")
    w("")
    w("```json")
    w(json.dumps({"campaign": campaign_id, "rulings": template}, indent=2))
    w("```")

    text = "\n".join(L) + "\n"
    if out_path:
        Path(out_path).write_text(text)
        print(f"wrote {out_path} — {len(prov)} provisional, {len(fresh)} canon since divergence",
              file=sys.stderr)
    else:
        sys.stdout.write(text)


def apply(campaign_id, verdicts_path, dry_run):
    index, camp, cpath, entities, canon, prov = gather(campaign_id)
    verdicts = load(Path(verdicts_path))
    rulings = {r["provisional"]: r for r in verdicts.get("rulings", [])}

    missing = set(prov) - set(rulings)
    if missing:
        sys.exit(f"no ruling for: {', '.join(sorted(missing))}")
    unknown = set(rulings) - set(prov)
    if unknown:
        sys.exit(f"ruling cites non-provisional event(s): {', '.join(sorted(unknown))}")

    actions, touched_canon = [], {}
    disputes = set(index.get("integrity", {}).get("open_disputes", []))

    for pid, (p_ev, ppath) in sorted(prov.items()):
        r = rulings[pid]
        verdict = r.get("verdict")

        if verdict == "drop":
            actions.append(("delete", ppath, None))
            continue

        if verdict == "promote":
            p_ev["status"] = "canon"

        elif verdict == "reconcile":
            bends = r.get("bends")
            if bends == "provisional":
                actions.append(("delete", ppath, None))
                continue
            if bends != "canon":
                sys.exit(f"{pid}: reconcile requires bends = 'provisional' or 'canon'")
            targets = r.get("against") or []
            if not targets:
                sys.exit(f"{pid}: reconcile with bends='canon' requires 'against'")
            p_ev["status"] = "canon"
            p_ev["supersedes"] = sorted(set(p_ev.get("supersedes", [])) | set(targets))
            for t in targets:
                c = touched_canon.setdefault(t, dict(canon[t]))
                c["status"] = "superseded"

        elif verdict == "absorb":
            if not r.get("note"):
                sys.exit(f"{pid}: absorb requires a note describing the retcon")
            bends = r.get("bends")
            if bends not in ("provisional", "canon"):
                sys.exit(f"{pid}: absorb requires bends = 'provisional' or 'canon'")
            if bends == "provisional":
                p_ev["status"] = "absorbed"
                p_ev["detail"] = (p_ev.get("detail", "") + f"\n\nAbsorbed: {r['note']}").strip()
            else:
                p_ev["status"] = "canon"
                for t in r.get("against") or []:
                    c = touched_canon.setdefault(t, dict(canon[t]))
                    c["status"] = "absorbed"
                    c["detail"] = (c.get("detail", "") + f"\n\nAbsorbed: {r['note']}").strip()

        elif verdict == "dispute":
            targets = r.get("against") or []
            if not targets:
                sys.exit(f"{pid}: dispute requires 'against'")
            p_ev["status"] = "disputed"
            p_ev["disputed_with"] = sorted(set(p_ev.get("disputed_with", [])) | set(targets))
            disputes.add(pid)
            for t in targets:
                if t not in canon:
                    sys.exit(f"{pid}: disputes unknown canon event {t}")
                c = touched_canon.setdefault(t, dict(canon[t]))
                c["status"] = "disputed"
                c["disputed_with"] = sorted(set(c.get("disputed_with", [])) | {pid})
                disputes.add(t)

        else:
            sys.exit(f"{pid}: unknown verdict {verdict!r}")

        if r.get("note") and verdict != "absorb":
            p_ev["detail"] = (p_ev.get("detail", "") + f"\n\nReconciliation: {r['note']}").strip()

        actions.append(("promote", ppath, p_ev))

    today = date.today().isoformat()
    summary = {"promoted": 0, "dropped": 0, "canon_touched": len(touched_canon)}

    for kind, path, data in actions:
        dest = ROOT / "world" / "events" / path.name
        if kind == "delete":
            summary["dropped"] += 1
            print(f"  drop     {path.relative_to(ROOT)}")
            if not dry_run:
                path.unlink()
        else:
            summary["promoted"] += 1
            print(f"  {data['status']:9s} {path.relative_to(ROOT)} -> {dest.relative_to(ROOT)}")
            if not dry_run:
                data.pop("_example", None)
                write(dest, data)
                path.unlink()

    for cid, c in touched_canon.items():
        print(f"  {c['status']:9s} world/events/{cid}.json")
        if not dry_run:
            write(ROOT / "world" / "events" / f"{cid}.json", c)

    if not dry_run:
        # Promoted events keep the ids they were written with, so the global counter
        # must never lag behind what just landed in canon — a later write reusing an
        # id would silently overwrite a reconciled event.
        import re as _re
        promoted_seqs = [
            int(m.group(1)) for _, path, data in actions
            if data is not None and (m := _re.fullmatch(r"evt\.(\d{6})", data["id"]))
        ]
        counters = index.setdefault("counters", {})
        if promoted_seqs:
            counters["next_event_seq"] = max(counters.get("next_event_seq", 1), max(promoted_seqs) + 1)

        integ = index.setdefault("integrity", {})
        integ["open_disputes"] = sorted(disputes)
        remaining = [p.stem for p in (ROOT / "campaigns" / campaign_id / "provisional").glob("*.json")]
        others = [u for u in integ.get("unreconciled_provisional", [])
                  if u not in prov and u not in remaining]
        integ["unreconciled_provisional"] = sorted(others + remaining)
        integ["last_reconciliation_real"] = today
        write(ROOT / "WORLD_INDEX.json", index)

        camp["last_reconciled_real"] = today
        camp["authority_state"] = "authoritative"
        write(cpath, camp)

    tag = " (dry run)" if dry_run else ""
    print(f"\n{summary['promoted']} promoted, {summary['dropped']} dropped, "
          f"{summary['canon_touched']} canon event(s) amended{tag}")
    if not dry_run:
        print("Run `python3 validate.py` to confirm the world is still coherent.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("campaign")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--apply", metavar="VERDICTS")
    ap.add_argument("--out")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--all-contacts", action="store_true",
                    help="include region-only proximity matches")
    args = ap.parse_args()

    if args.apply:
        apply(args.campaign, args.apply, args.dry_run)
    elif args.plan:
        plan(args.campaign, args.out, args.all_contacts)
    else:
        ap.error("choose --plan or --apply")


if __name__ == "__main__":
    main()
