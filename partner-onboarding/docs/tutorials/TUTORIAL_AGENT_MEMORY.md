# Tutorial: a pinned memory for your agents, and a test that proves they recall it

Version 2, 29 November 2026 (section 2 completed; version 1: 28 November). For anyone who runs an AI session (for example Claude Code) over weeks.

## The problem

A long session forgets. Its memory index loads only titles at start-up, and when the conversation is
compacted, rules said in the middle of it are lost. We measured it: the session contested a core rule
although five of its own notes held it.

## 1. A pinned core

Write the non-negotiable rules in one short file (ours: about 16 rules, about 3,600 characters).
A start-up hook re-injects it **at start, on resume and after every compaction**, capped at 10,000
characters. A pre-compaction hook can also ask the summary to copy it as is, but that is not
guaranteed; the re-injection after compaction is the guarantee.

Claude Code supports both hooks (`SessionStart`, `PreCompact`): see
[hooks](https://docs.claude.com/en/docs/claude-code/hooks).

## 2. Recall on each message

A second hook adds, to each message, the 3 notes closest to it (at most 1,000 characters):

- notes ranked by keyword relevance (BM25) on title (weight 3), description and body, with accents
  removed and words cut to 6-letter stems;
- optionally a semantic search on a server (2-second timeout, falls back to keywords), merged with the
  keyword results by reciprocal rank fusion.

What made the semantic part reliable (29 November 2026):

- compute the query vector **inside the search process** (we use `fastembed` with
  `nomic-embed-text-v1.5`: 40 to 60 ms per query), not through a shared model server: our shared
  Ollama queue (one request at a time) put each query 3 to 7 seconds behind a large model;
- index **one document at a time**: a batch of 16 took 22 GB of memory and stopped the whole server;
- run the indexer as its own systemd unit with a memory limit (`MemoryMax=4G`, `Nice=10`), never as a
  child of an ssh session;
- the client hook never waits more than 2 seconds; if the semantic side fails repeatedly, a circuit
  breaker skips it for 60 seconds and keywords answer alone.

Measured on our 42-case bench: keywords 24/42, semantic 26/42, both merged 29/42, pinned core plus
both 39/42, silence 5/5, semantic 95th percentile 0.47 s.

## 3. A recall bench: measure before you switch anything on

Collect real situations where a note should have come back (we have 42), each with the note expected,
plus messages where nothing should come back (we have 5). The bench is deterministic, and a planted
defect must lower the score by one.

Our first measures:

| Setting | Recall | Silence |
|---|---|---|
| nothing automatic | 0/42 | - |
| manual search tool | 21/42 | - |
| keyword recall | 25/42 | 5/5 |
| pinned core + keywords | 35/42 (83 %) | 5/5 |
| pinned core + keywords + semantic | 40/42 (95 %) | 5/5 |

The rule: a change to recall is switched on only if the bench score rises **and** silence stays at
5/5.

## 4. Privacy

Private or personal notes are never indexed and never sent to a server. Vectors are stored in their
own table, never in one that a cleanup job sweeps.

## See also

- `AGENT_RELIABILITY_RULES.md`, rule 8: plan for quota limits, resume from the plan, not from memory.
- [infra-aware-agent](https://github.com/AAAA-Coalition/infra-aware-agent): the recall hook (section 2)
  as open-source code.
