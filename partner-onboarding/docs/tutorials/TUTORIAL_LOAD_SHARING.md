# Tutorial: sharing the load between servers, and lending computing power

Version 1, 28 November 2026. For the administrator of a server that runs local AI models.

## 1. Do not overbook the processor

Keep the sum of the threads of all AI engines on a machine **at or below the number of cores minus
2**. Past the core count, total throughput drops instead of rising, and the system itself slows down.

## 2. One engine per use

Give each use its own engine, so a long night job never blocks a conversation:

- on the bigger server: an 8B model (for example Qwen3 8B) for conversation, and a separate engine for
  night batch jobs that takes one request at a time;
- on the smaller server: a small model (Qwen3 1.7B) for probes and overflow. We measured 39 to 43
  tokens per second on 4 threads.

## 3. Let the gateway spread the load

No new software is needed: the LiteLLM gateway (see `TUTORIAL_FREE_LLM_GATEWAY.md`) spreads requests
between deployments of the same name, following their `order` and weight
([routing](https://docs.litellm.ai/docs/routing)). Put the engines of both servers behind the same
usage name, the nearest first.

## 4. Measure before you move anything

A small meter, every 5 minutes, records:

- the load per core of each server;
- the queue in front of each engine;
- the p95 latency of a one-token request to each engine.

Measure the real engines only: a relay or proxy in front of an engine distorts the latency. In a
measured test, splitting one model across the processors of two machines (llama.cpp RPC) gave no
gain; two independent engines did.

## 5. Lending computing power to the shared server

A member can lend their own server for collective batch jobs on **public data only** (EU calls,
public web pages). It is optional, installed by the member, and removable at any time.

- llama.cpp with Qwen3 8B (Q4_K_M, about 7.5 GB of memory), always at the lowest priority (nice 19,
  idle disk I/O), so the member's own services come first.
- It listens only on the private network, and a firewall lets in only the shared server. Nothing is
  opened to the Internet.
- It keeps no prompt on disk and reads none of the member's files.
- The installer refuses if less than 4 GB of memory would stay free. Options: fewer threads, hours
  of the day only, a smaller model; one command removes everything.
- On the shared gateway, the lent engine is first for a dedicated public-data name, and the shared
  server's own engine is second in the same request, so a member's server switched off costs nothing.

Where this is installed with you, the installer and its full guide are in `setup/contribution/`
(`README_EN.md`). Otherwise, ask us.
