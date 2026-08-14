# The World v3 — Persistent Multi-Campaign RPG

AI-driven persistent world. Multiple campaigns. Same timeline. Events cascade.

This is a file-based external memory system to prevent hallucination and maintain world
consistency across multiple AI-generated campaigns.

---

## Boot Instructions

Read in this order. Do not skip ahead.

1. **`WORLD_INDEX.json`** — the manifest. Authority state, world clock, campaign registry,
   and pointers to everything else. It holds only what cannot be derived from other files.
2. **`docs/SESSION_TYPES.md`** — determine which session type you are running. This decides
   what you may write.
3. **`docs/PROTOCOLS.md`** — checkout, check-in, and conflict resolution.
4. **The campaign manifest** for this session, under `campaigns/<id>/campaign.json`.
5. **Only the world slice your session needs.** Do not load `world/` in full. The campaign
   manifest names its roster and region; load those entities and the events that touch them.

If `WORLD_INDEX.json` disagrees with a file it points at, **the pointed-at file wins**. The
index is a directory, not a source of truth. Report the drift at session end.

---

## Core Model

**Everything in the world is an NPC.** There is no player-character class. A player *takes
control of* an entity for a session and releases it afterward; the entity carries on under
its own agency settings. Absence is not a special state — it is the default state.

**Two clocks.** `world_day` (in-fiction, canonical ordering) and `real_date` (when humans
played). They come apart constantly. Every event records both.

**One writer at the frontier.** The *frontier* is the leading edge of world time — the part
not yet determined. Only the authority holder writes there. Sealed past regions are
append-only and need no lock, so campaigns set in closed time can run concurrently.

**Blast radius governs everything.** Every written fact is tagged `local`, `regional`, or
`world`. Only `world`-tier writes require authority. Radius attaches to the *action*, not the
actor — an entity's tier is only a ceiling on its **autonomous** behavior. A human at the
wheel writes up to whatever the session allows.

---

## Session Types

| Type | Authority | Max radius | Timeline | Use |
|---|---|---|---|---|
| `frontier` | required | `world` | leading edge | Main campaign advancing world state |
| `reactive` | none | `regional` (provisional) | leading edge | Play without the lock; reconciled later |
| `local` | none | `local` | leading edge | Minor-entity sessions; never contends |
| `historical` | none | `regional` | sealed past | Prequels, flashbacks, concurrent past play |
| `transfer` | required | `world` | leading edge | Authority handed to another host |

Full definitions in `docs/SESSION_TYPES.md`.

---

## Conflict Ladder

When two accounts cannot both be true, climb only as far as needed:

1. **Reconcile** — one side yields. Costs the world nothing.
2. **Absorb** — light retcon. The report was wrong; the witness lied.
3. **Dispute** — both accounts stand as `disputed`. Truth unresolved, and that is texture.

There is no fourth rung. Timeline forking was considered and rejected — see
`docs/DESIGN.md`.

Note that **git cannot detect these conflicts**. Two campaigns can write different files, on
different lines, that merge cleanly and produce an incoherent world. Reconciliation is a
semantic review, never `git merge`.

---

## Layout

```
WORLD_INDEX.json        Boot manifest — authority, clock, registries
world/
  entities/             Canon entities. One file per entity, named by id
  events/               Append-only event log. Never edit a canon event in place
campaigns/
  <id>/campaign.json    Campaign manifest: roster, clock position, session type
  <id>/provisional/     Reactive writes awaiting reconciliation
schemas/                JSON Schema for every file type above
docs/                   Design reasoning and protocols
```

---

## Briefings

```bash
python3 brief.py <campaign-id> [--out FILE] [--budget N]
```

Assembles a checkout briefing per `docs/PROTOCOLS.md` §1 — clock position, lock state, the
roster as it now stands, the world slice, and the must-not-break list — as markdown for
whatever model is running the session.

It loads a slice, never the world. It withholds events past the campaign's own position on
the world clock, because no campaign is briefed on its own future. And it **downgrades the
session type in the output** if the campaign declares `frontier` while someone else holds the
lock, rather than letting the session discover that halfway through.

Significance is earned here, not assigned: an entity's `significance_history` renders as an
arc in the briefing, so you can see the innkeeper become someone.

## Validation

```bash
python3 validate.py
```

Dependency-free. Run it before committing a session's writes. It checks the invariants that
break worlds rather than the ones that break parsers: dangling entity and event references,
a stale index, canon events written at or beyond the frontier, asymmetric disputes,
unregistered campaigns, provisional writes missing from `integrity`, and drivers set on
entities nobody is driving.

It cannot check whether the world makes *sense* — that is reconciliation's job, and it needs
a model.

## Seed Data

Files under `world/` and `campaigns/` marked `"_example": true` exist to make the schemas
concrete. Delete them when real content lands — nothing references them.
