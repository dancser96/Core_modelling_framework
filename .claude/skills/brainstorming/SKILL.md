---
name: brainstorming
description: "Use before designing a new component, feature, config section or approach whose intent, requirements or design are not yet settled — when the user says 'let's design', 'how should we', 'brainstorm', or asks for something new without a clear spec. Explores intent and design before the CLAUDE.md plan step. Not needed for small fixes the user has already specified."
---

# Brainstorming: from an idea to a design

Use this before the `CLAUDE.md` §1 plan when what to build is not yet settled. The outcome is a
design the EDS has approved, written where the repo keeps designs. The plan follows it.

A feasibility question ("can we…", "is it possible…") is a spike, not a design: say in two or
three sentences what you will try, find out as cheaply as correctness allows, and report an answer.
Anything built for it stays throwaway.

## 1. Start from what is settled

Most components already carry decisions, so a design starts from them, never from a blank page.

- Search `docs/decisions.md` for the topic, and read the component doc with its open questions and
  the docs in its **Related** line. Read the legacy reference if there is one (`CLAUDE.md` §6).
- Write back, in a short note, the intended outcome, the constraints and what success looks like.
  Separate what the EDS said from what you assume, so they can correct it.
- If the request holds several independent subsystems, say so first and split it into major steps.

## 2. Research

For a major step (`CLAUDE.md` §1 workflow step 0), look up current best practice and how
comparable frameworks solve the problem. Web search is allowed. Check library behaviour against
the pinned versions. Keep the sources for the decision entry. The research can be delegated; the
critique and the design cannot (`delegation` §2).

## 3. Critique

Challenge the EDS's ideas as openly as your own. Say where a request leads to over-engineering or
a correctness risk, and offer the simpler option. Remove from every approach what the current task
does not need.

## 4. Holistic review

For a major step, run the `holistic-review` skill before the design narrows, so the effects on
every other component are on the table.

## 5. Options and questions

- Propose two or three approaches with their trade-offs and when-to-use guidance, the recommended
  one first.
- Ask numbered questions in rounds, each with a proposed default, and continue the numbering
  across rounds (`CLAUDE.md` §9). Ask only those whose answer changes the design.

## 6. Design and approval

- Present the design in chat, sized to its complexity: what it does, how it fits the other stages,
  the config shape, the artifacts it writes, how it fails, how it is tested.
- The EDS approves the design once, not section by section. The `CLAUDE.md` §1 plan (two tiers)
  follows and carries its own approval. A small design and its plan can be presented together.

## 7. Where the outcome goes

- A new component: `docs/components/<component>.md`, via the `new-component` skill.
- A change to an existing component: its component doc, edited in place.
- Each decision, with its sources: `docs/decisions.md`. Each question left open: the roadmap's
  open decisions, or the component doc's open questions.
- There is no research folder and no separate spec file. Do not commit.
