# Session Types

A session type is the answer to four questions: **which entities, at what agency, with what
write ceiling, at what point on the timeline.** Determine yours before writing anything.

| Type | Authority | Max radius | Timeline | Writes land as |
|---|---|---|---|---|
| `frontier` | required | `world` | leading edge | `canon` |
| `reactive` | none | `regional` | leading edge | `provisional` |
| `local` | none | `local` | leading edge | `canon` |
| `historical` | none | `regional` | sealed past | `canon` |
| `transfer` | required | `world` | leading edge | `canon` |

---

## `frontier`

The main campaign advancing world time. Requires the world lock — check `authority.holder`
in `WORLD_INDEX.json` and confirm it names this session's host before writing anything at or
beyond `clock.frontier_world_day`.

May write `world`-tier facts: a king dies, a war starts, a city falls. Advances
`clock.frontier_world_day` on close.

**If the lock is held by someone else, you are not a frontier session.** Drop to `reactive`
or `local` and say so at the top of the session.

---

## `reactive`

Play without the lock. Everything written lands in `campaigns/<id>/provisional/` and is canon
*within this campaign only* until reconciled.

This exists so that nobody's session is wasted waiting for the lock. The cost is that a
provisional write may be bent or dropped at reconciliation — that is the accepted price of
having played without authority, and it is far cheaper than not playing.

Ceiling is `regional`. A reactive session must not write facts that other campaigns depend
on structurally; if the session pushes toward a `world`-tier outcome, stop at the threshold
and record it as an *intention* rather than an event.

---

## `local`

Minor-entity play. The shopkeeper, the innkeeper, the caravan guard, the harbor clerk.

Local sessions **cannot collide with anything**, need no checkout, and write straight to
canon at `local` radius. There is therefore always a playable session available, whatever the
lock state and whoever is around.

Two things this type is unusually good for:

- **Perspective.** Play the innkeeper the night the main party rides through town. You see
  your own character from outside — what the town says, which rumors have stuck.
- **Rumor.** Minor entities are where information pools. A `local` session is the natural
  place to move *knowledge* between campaigns without moving *events*. Use the `rumor` block
  on an event rather than inventing a new world fact.

Remember that radius attaches to the action. A human driving the innkeeper will attempt
things an autonomous innkeeper never would. If the session genuinely reaches past `local`,
it has become a different session type — reclassify it, don't quietly exceed the ceiling.

---

## `historical`

Set entirely in sealed past time — before `clock.frontier_world_day`, in a region already
determined. Prequels, flashbacks, or a campaign that starts months later in real time but
earlier in world time.

Because nobody else writes closed regions, **historical sessions need no lock and may run
concurrently with anything.** This is the type that lets a new campaign with new people start
at any moment without disturbing the frontier.

Constraint: a historical session may add to the past but may never contradict a later canon
event. Its outcomes are already implied by what came after. Play toward the known ending.

---

## `transfer`

Authority handed to another host, who plays and writes canon from their own model while the
owner is not present.

This is the case the lock genuinely exists for. Requirements:

1. Explicit handoff recorded in `authority.history` with `from_real` set.
2. The receiving host gets a **briefing**, not the repo — see `docs/PROTOCOLS.md`.
3. Release is explicit. A lock nobody released is the most likely failure in this whole
   system, so check `held_since_real` and question anything stale.

The lock is held by a **human**, never a model.
