# Tutorial: probes that cannot lie

Version 1, 29 November 2026. For whoever writes monitoring scripts or asks an AI session to write
them. Everything here comes from probes of ours that were green while the thing they watched was
broken, found in one audit on 28 and 29 November 2026.

## 1. Three answers, not two

A probe answers GREEN (measured, good), RED (measured, bad) or **NOT MEASURED** (it could not
measure). Use a distinct exit code for the third (we use 2) and never display it as green.

Typical NOT MEASURED cases:

- the call was answered by a fallback (a free model behind a paid name, a cache), so you measured the
  fallback, not the target;
- a quota or a spending cap was hit: the probe saw the cap, not the service;
- the source could not be read (network, permissions).

When a daily scoring job meets NOT MEASURED, it **keeps yesterday's value** instead of writing a
zero or a fresh "OK".

*Our case:* a model probe said OK every hour while every real drafting call failed, because the paid
account was empty and a free fallback answered the small probe requests.

## 2. Fresh is not enough: check the size

A file probe checks age **and** a minimum size. A backup that ran but wrote an empty or truncated
file is RED. Match the exact file family, not a broad pattern.

*Our case:* a pattern `*.dump` matched a 6 MB side dump, so the probe stayed green while the 1 GB main
database dump was missing.

## 3. Exit codes mean something

A job's exit code must separate "nothing to do" from "crashed". If `1` is both "Python exception" and
"empty input", every crash looks like a quiet day. Give each state its own code (for example: 0 done,
3 waiting for a human, 4 nothing to do, 2 a stage failed), and tell systemd which ones are success
(`SuccessExitStatus=0 3 4`).

## 4. The witness plants the real failure

Each probe has a witness: a test that plants the failure the probe exists for, and checks that the
probe turns RED, then that it turns GREEN again on a good case. Plant the **real** failure (an empty
dump, a crash with code 1, a register 30 hours old), not a convenient one. Run the witness before
each measurement, in the same unit (`ExecStartPre=... --temoin`), so a blind probe fails loudly.

## 5. Registers have a freshness probe

Any file that a hook, a probe or a session reads and that must keep moving gets an owner and a
freshness probe on a server timer, and the reader shows the age of each line it serves. The
`installer_revue_fiabilite_partenaire.sh` of the kit installs one (see
`TUTORIAL_WEEKLY_RELIABILITY_REVIEW.md`).

## 6. Where probes run

On a server, as systemd timers, with `OnFailure=` wired to your alert. Never on a PC and never inside
an AI session: both stop without telling anyone.

## 7. A result is read back where it lives

"Recorded", "sent", "deployed" are claims. Read the database row, the archived copy, the running
file's checksum. And read the copy that runs or that the person opens, not your own source.

## See also

- `AGENT_RELIABILITY_RULES.md`, rules 9, 11, 12 and 13.
- `TUTORIAL_SERVER_AUTONOMY_AND_ALERTS.md`: witness twins and alert de-duplication.
- [systemd.service, SuccessExitStatus](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)
