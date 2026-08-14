# Design

Why the system is shaped this way. Written because the *reasoning* is the part that gets
lost — the mechanisms are recoverable from the schemas, the arguments are not.

## The actual problem

The premise is one constant host (Karl) playing with a rotating cast of friends across
several campaigns that share a world. Not a large user group. Not adversarial. The failure
mode to design against is **accident and forgetfulness**, not malice — so cheap recovery
beats strict prevention, and git provides the recovery.

The obvious risk is two campaigns writing the world at once. That is not the real risk. With
a handful of friends, sessions almost never overlap in wall-clock time. The failure that
actually happens is slower: two campaigns each play legitimately for months, never once
writing simultaneously, and drift into contradiction anyway.

**Mutual exclusion is therefore not the load-bearing mechanism. Reconciliation cadence is.**
The lock is real and worth having, but it earns its keep in a narrower case than it first
appears — see *transfer* below.

## Frontier locking, not world locking

Two clocks come apart constantly: real time (when people played) and world time (when it
happened in-fiction). A campaign started months later in real time may sit earlier in world
time.

Determined past is immutable and append-only, so nobody contends for it. Only the leading
edge — the not-yet-determined present — needs exclusive access. Locking the frontier instead
of the world means campaigns in sealed past regions run concurrently and freely, which is
what makes "start a new campaign with new people at any moment" work at all.

## Blast radius

Most of what happens in a session is inert: a tavern brawl in a village nobody else visits. A
small fraction is world-shaking. If every fact needed authority, the system would be
bureaucratic and abandoned by session five.

Radius attaches to the **action**, not the actor. An entity's tier is only a ceiling on its
*autonomous* behavior. This correction matters because a human driving a minor NPC will punch
far above that NPC's tier — an autonomous innkeeper never blackmails the magistrate; a player
might, session one. Pinning radius to the entity would either straitjacket the session or
quietly let local entities write regional facts.

## Everything is an NPC

The earlier design had player-characters that *degraded* into an NPC state when their player
was absent. Inverting it — everything is an NPC, and a human takes control temporarily —
deleted an entire entity class and all the transition logic with it.

It works because the autonomous-behavior engine has to exist anyway for the world's actual
NPCs. Reusing it for played entities means absence handling falls out of a system already
being built, rather than being a second special-cased one.

Consequences worth keeping:

- Any entity is playable. A dead character means picking up someone else. A session with the
  wrong people available means playing townspeople.
- Character consistency becomes a property of the world rather than of anyone's memory.
- Sessions can happen with whoever shows up, which for a rotating cast is close to the whole
  point.

## Significance is earned, not assigned

The everything-is-an-NPC model turned out to be dramatically correct, not just structurally
convenient — and this is worth protecting deliberately.

Most RPGs hand you a protagonist by fiat. You are an adventurer, you have a class, the world
is arranged around you, and the ordinary people are scenery. Here an entity starts as an
ordinary part of the world — an innkeeper, a lender, a caravan guard — and becomes
significant because a human took the wheel and circumstances escalated. That is the hero's
story in its actual shape: an ordinary person, extraordinary circumstances, a changed world.

Mechanically this means:

- `significance` is a **record of what has happened**, not a character-creation choice.
  Promotions are recorded in `significance_history`, each naming the event that caused it, so
  an arc is readable as data rather than remembered.
- The `local` session type is not filler for nights when the main campaign can't run. It is
  where protagonists come from. Chapter one is the innkeeper's ordinary evening.
- **Resist locking `stakes` as significance rises.** The instinct will be to protect an
  entity once it starts to matter — but blanket protection is exactly the protagonist-by-fiat
  the model just escaped. An ordinary person who *can* die is why the rise means anything.
  Lock clauses because a player is absent and their capital isn't yours to spend, not because
  a character has become important.
- The autonomous simulation earns its keep here too: it keeps a stock of ordinary entities
  with texture, debts and grudges already accumulated, so there is something real to rise
  from when someone picks one up.

## Self-imitation drift

The one thing that will quietly ruin this. An entity's behavioral context accumulates from
both human-driven and model-driven sessions. Weight them equally and the model is
increasingly imitating itself imitating the player; drift compounds toward model priors,
and every entity in the world converges on one agreeable, articulate house voice.

Hence `provenance` on every episode and event, and the explicit weighting rule in
`PROTOCOLS.md §5`. Cheap to build in now, effectively unfixable later once the history is
polluted.

Related distinction: model **the entity**, informed by how it has been played — not the
player. Modeling the player makes two entities driven by the same human converge.

## Git is the substrate, not the mechanism

History, diff, blame and revert are enormously valuable here. Use all of them.

But **git cannot detect the conflicts this system cares about.** One campaign kills a king;
another has dinner with him next week. Different files, different lines — git merges cleanly
and produces a broken world with no warning. Every conflict that matters is semantic, and
detection is a model reading both accounts and asking whether both can be true.

This is the strongest argument for keeping an explicit lock and an explicit reconciliation
step rather than leaning on branching alone.

## The index must stay thin

`WORLD_INDEX.json` is the boot manifest, so a stale index inverts the entire anti-hallucination
premise: it becomes a confident source of wrong facts, read first, trusted most.

It therefore carries only what cannot be derived elsewhere — the lock, the frontier day, the
counters, the pointers. Everything else is a reference. When the index disagrees with the file
it points at, the file wins.

---

## Rejected: multiverse forking

An early version had a fourth conflict rung: contradictions that could not be reconciled would
fork the timeline into traversable parallel lines. Structurally elegant — an unmergeable
branch simply *stays* a branch, and the data model and the fiction agree.

Rejected, because rung 3 (`disputed`) already absorbs nearly everything it was reaching for,
with a far smaller device. The specific arguments:

1. **The escape hatch is cheaper than the correct path.** Splitting is one commit and a good
   story beat; reconciling is a hard conversation about whose session gets bent. The cheap
   option wins at 1am, every time, and a year later there are eleven realities and no shared
   world — the exact opposite of the project's premise.
2. **Every split costs cascade, by construction.** Campaigns in different lines stop affecting
   each other; that is what the split is *for*. Each one shrinks the surface where the
   interesting thing happens.
3. **Traversal re-couples what the split isolated.** The moment a character crosses lines
   carrying knowledge or objects, the branches are causally linked again — which was the best
   content in the idea and also the thing that undid its purpose.

What replaced it: the frontier lock keeps live-state conflicts rare in the first place, and
when one occurs it resolves at rung 1 or 2 by bending a provisional session slightly. That is
a much smaller cost than a permanent fork.

Nothing in the current design forecloses adding forking later. If it ever returns, do it as
copy-on-write over a shared world — fork the contested subtree, not reality — so that
geography, distant nations and everything before the divergence stay single-copy and cascade
keeps working for the ~95% of the world that never diverged.

## Rejected: freezing absent characters

Pretending state was saved — characters standing in stasis until their player returns. Broke
immersion, made returning players out of sync with a world that had moved months without
them, and required a full roster present for any session to happen. Superseded by the
everything-is-an-NPC model.
