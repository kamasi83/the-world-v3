# Protocols

## 1. Checkout — starting a session

The world is not handed over as a repository. It is handed over as a **briefing**, because
the receiving model may be a different model entirely, and the file format is the only real
contract between them.

A briefing contains, and contains only:

1. **Clock position** — this campaign's `world_day`, and the current
   `clock.frontier_world_day`. State plainly whether the session is at the frontier or in
   sealed past.
2. **Lock state** — who holds authority, since when. If it is not this session's host, the
   session type drops. Say so out loud.
3. **The roster, as it stands now.** Not as the player left it. Entities have been living
   without them, so lead with what changed.
4. **The world slice** — entities named in the roster and region, plus events touching them
   since this campaign's last session. Nothing else.
5. **What must not break** — an explicit list: open disputes in the region, `stakes` clauses
   set to `false` on any entity in play, and any entity reserved for an absent player.

Do not load `world/` in full. A briefing that does not fit comfortably in context is a
briefing that has failed at its job.

---

## 2. Check-in — ending a session

Produce a **structured changeset**, never a prose summary. A vibes-based "here's what
happened" is precisely what the next model will hallucinate around.

1. Write each new event as a file in `world/events/` (or `campaigns/<id>/provisional/` for
   reactive sessions), conforming to `schemas/event.schema.json`. Tag `blast_radius` and
   `provenance` honestly.
2. Update `state` on every entity touched. Append to `behavior.episodes` with the correct
   `provenance` — this is what keeps characters from drifting into house voice.
3. **Collect standing orders** from every player releasing an entity. Diegetic and specific:
   *"Hold the pass; if I'm not back by the new moon, fall back to the abbey."* Set
   `agency.level` to `reserved` for entities a player intends to return to.
4. Advance `clock.frontier_world_day` if this was a `frontier` or `transfer` session.
5. Increment `counters.next_event_seq`.
6. Update `integrity` — add new disputes, clear resolved ones, list unreconciled provisional
   writes.
7. Release the lock if the session held it. **Explicitly.**

---

## 3. Reconciliation

Runs when a reactive campaign next takes authority, and never continuously.

Read the campaign's provisional events against canon written since it diverged, and ask of
each pair: *can both of these be true?* This is a semantic review conducted by a model. It is
**not** `git merge` — two campaigns can write different files, on different lines, that merge
cleanly and produce an incoherent world. Git's conflict detection is worthless here and its
history is invaluable; use it for the second thing only.

For each surviving conflict, climb the ladder only as far as needed.

### The ladder

**1. Reconcile.** One side yields. The provisional side normally yields, because it was
written without authority. Cheapest option — costs the world nothing.

**2. Absorb.** A light retcon that keeps both sessions intact. The report was wrong, the
messenger lied, the body was never identified. Mark the bent event `absorbed`.

**3. Dispute.** Both accounts stand, tagged `disputed` and pointed at each other via
`disputed_with`. The world does not resolve which is true — sources conflict, chronicles
disagree, legends differ. This is texture, not debt.

There is no fourth rung. See `docs/DESIGN.md` for why forking was rejected.

### What the ladder cannot do

Rung 3 holds disagreements **about the record** — who held the pass, whether the duke
betrayed the city. The disagreement is epistemic and the world never has to resolve it.

It cannot hold a disagreement about the **live state of an entity a session must interact
with**. If the king is dead in one account and alive in another, and next week's session has
dinner with him, "disputed" is unplayable — he either walks in or he does not. Those cases
resolve at rung 1 or 2, always. The frontier lock exists to keep them rare.

**Retcons on absent-entity actions are deliberately cheap.** No ceremony, no ratification. A
player must be able to wave away something they hated about how their entity was run, or they
will never be willing to leave it in the world at all.

---

## 4. Autonomy between sessions

Entities with `agency.level: autonomous` act while nobody plays them. This is what makes the
world self-advancing — cascade stops depending on humans showing up.

Rules:

- Autonomous action is capped by `agency.autonomous_tier_ceiling`, never by what would make
  a better story.
- **World-tier autonomous action requires the authority holder to ratify it in session.**
  Without that, the world outruns the players and burns plot with nobody at the table.
- `stakes` clauses set to `false` are categorically impossible, not merely unlikely.
- Entities at `reserved` act to survive and hold position. They do not spend capital that
  belongs to a returning player.

Tune `reserved` entities toward **eventful but not committal**. "While you were gone, you
waited" is stasis with extra steps and makes returning feel dead. A rumor picked up, a small
debt owed, a changed mood in the town — texture that gives the returning player hooks without
spending anything that was theirs to spend.

The write chain: an entity in `reserved` or `autonomous` state is written by **whoever holds
authority that session**, acting under that entity's `standing_orders`.

---

## 5. Anti-drift

Every entity's `behavior.episodes` carries a `provenance` tag. When inferring how an entity
acts, **weight `player_driven` episodes far above `model_driven` ones.**

The reason: model-driven episodes are the model's own prior output. Treating them as equal
signal means the model increasingly imitates itself imitating the player, and drift compounds
toward model priors — more agreeable, more articulate, more narratively tidy than anyone
actually plays. Left unchecked, every entity in the world converges on the same voice inside
a year.

Model **the entity**, informed by how it has been played. Do not model the player. If you
model the player, two entities driven by the same human start converging on each other.
