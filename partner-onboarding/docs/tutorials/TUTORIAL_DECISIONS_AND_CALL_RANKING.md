# Tutorial: decisions as boxes to tick, one ranking of calls, outreach without exposing anyone

Version 1, 28 November 2026. For the coordinator of an organisation that uses AI agents to find and
prepare funding applications.

## 1. Every decision is a card with boxes to tick

A decision that waits for a person must come back to the agents. A question asked in a chat or an
e-mail is read, and nothing returns. So every question becomes a **card**:

- one small file per question (identifier, title, deadline, what is at stake, a recommendation, the
  options). One file per question means two agents never overwrite each other;
- for a draft delivered as a Word document, the card carries the call, its deadline, the verdict of the
  quality gate, the file name, and **four choices**: go on to final drafting / rework / abandon /
  later;
- one program, and only one, writes the decision register; it refuses a malformed card and says why;
- a page shows the waiting cards with large buttons. A probe turns red if a delivered draft waits more
  than 2 hours without its card;
- when the person ticks and saves, an ingestion step moves each line from "waiting" to "decided on
  <date>", copies the decision **word for word**, refuses an unknown identifier or a second decision
  on a line already decided, counts the lines before and after, and **executes nothing**: it prints
  what remains to be done.

The agents read the register, never a relayed message. For example, the night writing loop only
plays a draft whose latest decision is "go on to final drafting".

## 2. One ranking of calls, explained line by line

We had three competing rankings and none of them read the coordinator's profile or the members'
list. We replaced them with one daily ranking, **deterministic** (no AI model, no quota), out of 100:

| Criterion | Points | How |
|---|---|---|
| coordinator's profile | 30 | profile facts found in the title and keywords of the call |
| consortium capacity | 30 | members whose field touches the call, weighted by membership status; known partners; countries covered |
| eligibility | 15 | members' countries and regions against the programme's tables; out of scope = 0 and the total × 0.3 |
| deadline | 15 | under 30 days: left out; 30-44: 4; 45-59: 8; 60-89: 11; 90-300: 15; over 300: 12 |
| budget | 10 | 2-10 M: 10; 0.5-2 M: 8; over 10 M: 7; 0.1-0.5 M: 6; under 0.1 M: 3; unknown: 5 |

Each line carries **its reasons**: the profile facts touched, the members, the partners, and what is
missing (country, region, field). It is neither a legal eligibility check nor a decision.

## 3. A matrix of calls × partners

From the same ranking: the top 60 calls in rows, the coordinator, each member and each known partner
in columns, a score from 0 to 3 in each cell. For the top 30 calls, a potential consortium: the
best-placed member able to coordinate, the countries covered and missing, and 3 to 5 proposed
partners from different countries first. Only a partner's name, country, type and score enter the
matrix; contact details stay in a private file.

## 4. Writing to many members without exposing them

- Each member receives **only their own** 3 to 5 calls, with one question ("Are you interested, and
  in which role?"). No other member is named, nothing is committed.
- A personal page per member, opened by a link with a random token, without an account, valid 60
  days. The server keeps only a **hash** of the token; the page has no tracker, no external resource,
  and shows only that member's calls and answers. The overview grid is never public.
- Group e-mails go in **Bcc**: at most 50 addresses per batch, at least 10 minutes between batches,
  the coordinator in copy of each batch, each batch archived in the Sent folder, never twice to the
  same address, a dry run first, then one real test to the coordinator alone.

## Adding a success-rate estimate to the ranking (29/11/2026)

The score of a call can include its likely success rate, but only as a **range**, never as one number.
`ops/taux_succes/` reads public data only:

- the Funding & Tenders search API: per-topic counts of proposals submitted and above threshold;
- CORDIS: projects funded per topic;
- published statistics from the Commission, EACEA and national agencies.

It compares each open call with the 12 most similar past topics and writes `low / central / high`, a
confidence level and the neighbours used.

Measured on 2022-2025 Horizon topics, predicting each year from the years before:
- the average error is about 10 percentage points;
- the range contains the true rate about 4 times out of 5.

Use the range to compare calls, not to promise an outcome. Keep your own adjustments (consortium
quality, coordinator track record) separate and named. See `ops/taux_succes/README.md`.

## See also

- `AGENT_RELIABILITY_RULES.md`, rule 3: check whether the person already decided before asking.
