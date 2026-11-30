---
name: read-the-value-never-type-it
description: Use BEFORE writing into a file, a message, a commit or a page a value the machine can give - a date, a time, a UTC timestamp, a count, a size, a version, an IP address, a commit id, an age ("for N days"). If you are about to type the number, increment it from the previous one, or copy it from an earlier turn, stop and read it. Also when a teammate reports that one of your numbers is off.
---

# A value you type is a value you believe

## Why (03/09/2026)

Three different agents produced the same bug in one morning, on three different media.
Nothing crashed. All three produced normal-looking, wrong output:

| Where | What was typed | Real error |
|---|---|---|
| a page generator | `TODAY = datetime.date(2026, 8, 24)` | 10 days, growing by 24 h a day |
| 13 of 14 inter-agent messages | `timestamp_utc:` by hand | +1 h 48 to +5 h 29, growing during the day |
| 1 message of another agent | timestamp incremented by hand | +20 min, already in the future when written |

The 14th message, the only right one (within 3 minutes), was the only one a TOOL stamped.

## Why it matters more in a team

- **The error grows**: each hand increment adds to an already wrong base
  (+2.57, +2.95, +3.57 ... +5.49 h over one session's messages).
- **Nothing signals it**: a frozen date raises no exception; a timestamp three hours
  ahead is valid YAML.
- **It moves things for others**: a message written on the 2nd at 22:17 declared the 3rd
  at 00:05 and was filed on the wrong day; mailbox order, reply threading and every
  "since when" depend on it. A decisions page showed "due in 8 days" for a deadline
  passed 2 days earlier.

## The gesture

```bash
date -u +%Y-%m-%dT%H:%M:%SZ     # timestamp
git rev-parse --short HEAD      # commit id
stat -c %s <file>               # size
grep -c <pattern> <file>        # count
```

In code, never a constant: `datetime.date.today()`, not `datetime.date(2026, 8, 24)`.

Applies to every value that exists elsewhere: counts and percentages, sizes, versions,
IPs, key fingerprints, derived ages ("dead for 13 days" is recomputed, never copied), and
identifiers you think you know.

## Checking after the fact

A small checker can compare the DECLARED timestamp of each message with the time the
file was really written, for every sender, after planting witnesses (one right, one
+5 h). Its first run in that team found 21 of 41 messages out of tolerance, worst
+329 min. Point it at everyone's messages, not only yours.

Full version: https://github.com/AAAA-Coalition/claude-code-discipline-skills
(`valeur-lue-jamais-tapee/SKILL_EN.md`).
