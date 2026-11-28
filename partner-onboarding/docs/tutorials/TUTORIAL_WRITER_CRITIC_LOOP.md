# Tutorial: a night loop where one model drafts and another criticises

Version 1, 28 November 2026. For teams that draft funding proposals with AI agents.

## The idea

During the night, while nobody needs the models, two agents improve a proposal draft:

- a **WRITER** revises one part of the draft;
- a **CRITIC** reads it as an evaluator would and says what is still wrong;
- they alternate for a few rounds (we use 3), until the critic says READY, the round limit is
  reached, or a step fails.

In the morning a person reads the result. The loop never submits anything and never decides.

## Which drafts may enter the loop

A draft is played only if all of these hold:

- its call is still open, and its reference sheet is complete (no unsourced fact);
- a draft in the right template exists;
- the **latest** human decision on it is "go on to final drafting" (see
  `TUTORIAL_DECISIONS_AND_CALL_RANKING.md`);
- it has not already been played this night;
- the same blocking point has not come back two nights in a row: that one needs a person, not
  another round.

## Rotation

- One pass every 30 minutes during the night window, **one draft per pass**, the one least recently
  looped first. Before we added rotation, the same draft was looped alone four nights in a row.
- Nothing starts if a loop is already running.
- The draft is cut into parts that follow the award criteria (for an Erasmus+ proposal: relevance,
  design, partnership, impact), each looped separately.

## Cost caps (if the writer and critic use paid models)

- **Per draft and per night**: 0.50 USD. At the cap the run stops, the current part is marked
  "night cap" and the next parts wait for the next night.
- **Per run: 25 tool calls at most.** We once measured one writer turn with 293 tool calls, costing
  2.70 USD on its own. Past the limit the run stops and the part is marked "tool loop".
- **Per month**: nothing starts if this month's paid spend plus one draft's cap would pass the monthly
  budget (10 USD for us), or if the hard stop of the gateway is on (see
  `TUTORIAL_FREE_LLM_GATEWAY.md`).

## The quality gate: six weaknesses

A revised section enters the draft only if it passes six checks, section by section. They are the six
weaknesses that EU evaluators name most often:

1. impact missing or vague;
2. a consortium claimed while partners are not confirmed (we tag each unconfirmed name
   `[partner to be confirmed]`);
3. a figure with no source;
4. instructions or template text left in the draft;
5. a heading with nothing under it;
6. generic text that could fit any proposal.

Telling the writer these rules before it writes matters: in our first pass, 12 revisions out of 13
were refused by the gate because the writer had never been told.

## What comes out

One verdict per part, with the blocking points sorted into "the agents can fix this" and "a person
must decide this". The draft and its verdicts go to the decision page for a human choice.

## See also

- The six weaknesses come from evaluator feedback presented by the UK National Contact Point
  (Innovate UK); check the current call's evaluation criteria before relying on them.
- `AGENT_RELIABILITY_RULES.md`, rule 8: cut long work into steps that can be resumed.
