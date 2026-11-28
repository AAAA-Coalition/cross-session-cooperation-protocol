# Tutorial: publishing from a private repository without leaking anything

Version 1, 28 November 2026. For an organisation that shares part of its internal work (scripts,
rules, guides) in a public or partner repository.

## The rule

**The public repository is never edited by hand.** Everything that leaves the private repository goes
through one export script, and only what an allow-list names can leave.

*Why:* an audit of what we had published found internal server names, a personal path and an
internal session name in public files. None was a secret, but each one had been typed or pasted by
hand into a public repository.

## How the export works

One folder per publication unit ("block"), with a small JSON file that says:

- the target repository and the commit title;
- the allow-list: `{published path: source file}`. Nothing else is copied;
- optional exact edits to existing public files (old text, new text, expected count);
- an optional README section, inserted between two markers so that a second run replaces it;
- the prior art: links to what already exists (each link must appear in the section and answer);
- the witness tests to replay in the clone before pushing.

One run, in this order, refusing at the first failure (nothing is pushed):

1. **Test the instruments first.** The secret scanner (we use
   [gitleaks](https://github.com/gitleaks/gitleaks)) must detect a planted fake AWS key, and a second
   scan by value shape must detect a planted fake Telegram bot token, which gitleaks missed in our
   audit. A blind instrument gives no verdict.
2. Clone the target repository into a throw-away folder.
3. Copy the allow-list, then apply rewrites of internal names (server names, internal paths) as a
   safety net. Sources are already written generic; the rewrite only catches what slipped through.
4. Scan **what is added** (new files whole, added lines of changed files): forbidden internal terms,
   gitleaks, value shapes (API keys, tokens, URLs with passwords, private keys, e-mail addresses
   outside an allowed list of domains, IP addresses, phone numbers, long high-entropy strings).
   Extra forbidden terms (private names, partner names) come from a file kept outside the repository.
5. Check the prior-art links and the licence.
6. Replay the witness tests in the clone; they must leave no file behind.
7. Commit under the organisation's name and push, never with force.
8. **Read back what was published**: a fresh clone, `main` equal to our commit, every file identical
   byte for byte, and the scan replayed on the published copy.

A dry-run mode does everything except the push. A read-back mode re-checks a block already published.

## What never leaves

Secrets, internal machine and session names, personal paths and addresses, partner data, private
notes, and anything about a person's private life. When in doubt, it stays private.

## Adapting it

You do not need our script to apply the rule. The minimum is: an allow-list, a secret scanner tested
on a planted fake secret before each run, a scan of the added lines only, and a read-back of the
published copy.

## See also

- Prior art for the scan: [gitleaks](https://github.com/gitleaks/gitleaks),
  [GitHub secret scanning](https://docs.github.com/en/code-security/secret-scanning/introduction/about-secret-scanning).
- `evidence-before-automation`, file `06_PUBLICATION_SAFETY.md`, in the AAAA-Coalition public repositories.
