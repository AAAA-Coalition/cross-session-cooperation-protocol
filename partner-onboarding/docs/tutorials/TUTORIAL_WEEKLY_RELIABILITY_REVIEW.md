# Tutorial: the weekly reliability review, asked by your server every Monday

Version 1, 29 November 2026. For the person who runs your server and for your AI session. It puts rule 1
of `AGENT_RELIABILITY_RULES.md` on a server timer, so that nobody has to remember it.

## Why a timer, and why on the server

A rule that a session must remember by itself is not kept. In one week we found promises with a
deadline that passed silently, a deployment planned inside a chat session that died with it, and a
register frozen for 21 days. Since then our servers ask every session for its review every Monday,
and a probe checks that the question was really asked.

Put it on the server, never on a PC (a PC sleeps, travels, and is switched off) and never inside the
AI session (a timer inside a session dies with it).

## 1. Install

Copy `serveur/installer_revue_fiabilite_partenaire.sh` and `serveur/revue_fiabilite.py` side by side
into the administrator's home on the server, then:

```
sudo bash ~/installer_revue_fiabilite_partenaire.sh
sudo bash ~/installer_revue_fiabilite_partenaire.sh --verifier     # later: checks only
```

It installs two timers (`<sys>` is your system name, read from `/etc/<sys>/noeud.conf`):

| Timer | When | What |
|---|---|---|
| `<sys>-revue-fiabilite.timer` | Monday 07:00, your time zone | one review REQUEST per ISO week in the inbox of your server AI session (or a file in `/var/lib/<sys>/revue/` if you have none) |
| `<sys>-fraicheur-registres.timer` | every 6 hours | first a witness (a planted stale register must turn RED), then RED if the review was not asked for 8 days or if a watched register has stopped moving |

A RED makes the unit fail, so it reaches the failure alerts you already have (the server watch
installer, `<sys>-veille-echec@`, and `notify-failure@` if present).

The installer runs `systemd-analyze verify` on its units, makes a first run so the check is
meaningful from day one, and prints GREEN or RED.

## 2. Add your registers (optional)

A register is a file that something reads and that must keep moving: your session's list of
promises, a request log, a reminder file. Copy `serveur/registres_surveilles.example.json` to
`/etc/<sys>/registres_surveilles.json` and keep one entry per register, with:

- `chemin`: the file; `age_max_h`: the age after which it is late;
- `responsable`: who feeds it; `raison`: why its silence is a real problem.

Only list a register whose rhythm you know. A freshness probe on a static reference file blocks the
normal case and teaches everyone to ignore it.

## 3. What the session does with the REQUEST

The REQUEST text is the checklist: list promises, "done" and what must run; measure each line (a
fresh file, a checksum, a result read back, never a green light alone); resume interrupted agents
without duplicates; turn each failure into a dated step with one owner; report problems and next
steps only. The session answers with a RESPONSE, even when all is fine.

## 4. Timers in the partner kit (29 November 2026)

What the kit's server installers put on a partner server, all as systemd timers on the server:

| Installer | Timers |
|---|---|
| `installer_vps_partenaire_phase2.sh` | node verdict to the exchange repository, silent-chain detector, data catalogue, model probe, daily map |
| `installer_vps_partenaire_phase3.sh` | the server AI session rounds (08:00 and 17:00) and its mailbox carrier (every 10 min) |
| `installer_veille_serveur_partenaire.sh` | backups watch (every 2 h), restore test (Sunday), alerts (every 30 min), Telegram guard of the agents |
| `installer_rafraichir_depot_partenaire.sh` | daily refresh of the repository mirror |
| `ingerer_courriel_partenaire.sh` | mail ingestion (every 15 min) |
| `installer_indexation_collegue.sh`, `durcir_embeddings_indexer.sh` | night indexing of the knowledge base |
| `installer_revue_fiabilite_partenaire.sh` (new) | weekly reliability review, register freshness |

Your PC keeps only what must run on a PC (its backups to the server). Anything that watches runs on
the server.

## See also

- `AGENT_RELIABILITY_RULES.md`, rules 1, 10, 11 and 12.
- `TUTORIAL_HONEST_PROBES.md`: how to write a probe that cannot lie.
- [Google SRE, postmortem culture](https://sre.google/sre-book/postmortem-culture/): the same idea of
  dated actions with an owner.
