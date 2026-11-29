# Tutorial: one AI gateway, free models first, paid last

Version 2, 29 November 2026 (section 7 added; version 1: 28 November). Builds on the note *INFO - FREE LLM PROVIDERS FOR PARTNERS* (sent by
e-mail on 28 November 2026), which lists the free providers and gives a minimal configuration. This
tutorial adds what we learned running it every day on two servers: quotas per use, a fallback that
does not depend on one provider, a hard spending cap, and a daily choice of models.

Free offers change often. Every figure below was measured on our servers in November 2026.

## 1. One gateway

Every tool and agent calls one OpenAI-compatible [LiteLLM](https://docs.litellm.ai/docs/simple_proxy)
proxy on its own machine, listening on `localhost:4000` (or the private network only, never the
Internet). Tools ask for a **usage name** (`free-chat`, `free-batch`, `writer`), never for a provider.
The configuration holds no key: it reads `os.environ/NAME`, and the keys sit in a file readable by
root only (mode 600), loaded by the service.

## 2. Free first, local last

Each usage name has several deployments in priority order (`order: 1` first). LiteLLM moves to the
next one in the same request when one is slow, out of quota or down
([fallbacks](https://docs.litellm.ai/docs/proxy/reliability)). The chain always ends on a **local open
model** (llama.cpp or Ollama, for example Qwen3 8B) that has no quota and no key, so the answer is
slower but never missing. Image (vision) names have no local fallback.

## 3. Daily buckets per use

A free quota (for example 1,000 requests per UTC day on one key, shared by two servers) runs out by
mid-morning if nobody counts. Split it into named buckets: conversation, batch jobs, probes, tests.

- A small hook counts each request under its usage name before routing it.
- Past its bucket, the request is **rewritten to a fallback** instead of failing.
- The provider's `X-RateLimit-Remaining` and `-Reset` headers are the truth: at 0, every bucket
  overflows until the reset.
- Failed attempts are counted too, because the provider counts them.
- A monitoring probe over its limit gets an immediate canned answer: a probe must never load the
  queue it measures.

Our hook is public: `daily_buckets.py` in
[group-bot-gateway](https://github.com/AAAA-Coalition/group-bot-gateway) (section 5 of its README).

## 4. A fallback outside the main provider

When a bucket is full, send the request first to an `<name>-outside` chain on **other** free providers
(for us: Gemini Flash-Lite, Cloudflare Workers AI, a Cohere trial key, and Z.ai GLM-4.7-Flash for
batch work only, because it takes 18 to 100 seconds per answer). Only then go to the local model. One
provider's quota is then never the only pipe.

## 5. A hard monthly stop on paid models

If you use paid models (we keep them for the drafting and critique roles), give each paid name a
budget per UTC month (we use 10 USD) with a small margin (0.10 USD).

- Spend is read from LiteLLM's `response_cost` after each call and **saved on disk**, so a restart
  does not reset it.
- Past the budget, the paid name is silently rewritten to its free fallback: the work goes on.
- A separate probe compares the **provider account's real spend** with the decided budget (orange at
  80 %, red at 100 %). On one day the account showed 10 USD spent while our own counters saw 4: the
  account is the truth, not your counter.

## 6. Choose the models once a day, with a way back

Once a day per server, a short script:

1. lists newly available free models and **only reports** them (it never adds one by itself);
2. calls each deployment directly on one or two real tasks per use: drafting, critique, chat with one
   tool call, extraction;
3. scores each one: quality from your own checks, minus a latency penalty (heavy for chat, light for
   batch); free first, then quota or credit tiers, paid last;
4. rewrites only the `order` lines it is allowed to touch, restarts the gateway, and tests each
   reordered name with fallbacks switched off;
5. if anything fails, **rolls back** to the saved copy.

At most one reorder per day. Any other difference between the running configuration and your
repository is a drift, and an alarm.

A deployment that was **not really measured** (the answer came from a fallback, the spending cap
rewrote the call, or the gateway refused it) is marked NOT MEASURED and keeps yesterday's score. It is
never scored as a success, and never as a zero. After a provider answers "429, quota reached", the
script stops calling it for the day and reads the quota from that answer.

## 7. What we learned on 28 and 29 November 2026

- **A daily cap in front of the monthly one.** A paid name also has a daily budget. Past it, the call
  goes first to the `<name>-outside` chain (other free providers), and only then to the local model.
  The daily cap counts only what the paid provider really bills, not the free calls that went through
  the same name.
- **Say when paid is unavailable.** The night drafting loop reads the paid account balance before it
  starts; if the balance cannot cover one run (we use 0.50 USD), its report says "PAID UNAVAILABLE"
  instead of silently producing free-model drafts. On one night every paid call got HTTP 402 (account
  empty) and the free fallback answered everything, unnoticed, while small probes still passed.
- **Probes have their own small bucket**, and call each name at most once an hour, so they never eat
  the quota of real work.
- **Providers that gave a free key without a card in November 2026:** Google Gemini (AI Studio),
  Z.ai (GLM-4.7-Flash, slow, for batch work), Cloudflare Workers AI (token plus account id), Cohere
  (trial key, 1,000 calls a month, not for production). Dead ends that day: Groq (sign-in failed),
  NVIDIA NIM (SMS check never arrived), Scaleway and Cerebras (card required), Mistral (no free API),
  Alibaba Model Studio (card or phone), Moonshot (paid top-up). A free Hugging Face token answers
  only if the account has credits. Check again before relying on any of these.

## 8. Checks that tell you it works

- The gateway answers on each usage name (a one-token request per name, every few minutes).
- Bucket counters and the provider headers agree.
- Spend per paid name, and on the provider account.
- The running configuration equals the one in your repository, except the daily `order` lines.

## See also

- `TUTORIAL_LOAD_SHARING.md`: the local models behind the last step of every chain.
- [LiteLLM proxy budgets and rate limits](https://docs.litellm.ai/docs/proxy/users): spend limits in
  dollars per key or team; our buckets add request counts on a free ($0) quota.
