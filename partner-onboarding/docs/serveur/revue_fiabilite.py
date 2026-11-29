#!/usr/bin/env python3
"""revue_fiabilite.py -- weekly reliability review and register freshness, for a partner server.

Version 1, 29 November 2026 (partner counterpart of the weekly review timer AAAA runs on its own servers).
Installed by installer_revue_fiabilite_partenaire.sh (same folder), run by
two systemd timers on the SERVER (never on a PC, never inside an AI session: a timer inside a session dies
with it).

  revue_fiabilite.py demande     Monday morning: writes ONE review REQUEST per ISO week into the inbox of
                                 the server AI session (or into the state folder if there is no session).
  revue_fiabilite.py fraicheur   every 6 h: RED (exit 1) if a register listed in the configuration has not
                                 moved for longer than its maximum age, or if the weekly review itself has
                                 not been asked for 8 days.
  revue_fiabilite.py --temoin    witness: plants a stale register and a fresh one in a temporary folder;
                                 the check must say RED on the first and GREEN on the second (exit 0), else
                                 the instrument is blind (exit 1). The fraicheur unit runs it first.

Why (our own failures, November 2026): a request register froze for 21 days while a hook kept serving
its old lines; promises "before 18:00 UTC" passed silently; a deployment planned inside a chat session
never ran. Nobody went back to MEASURE what had been announced. The rule: every week, and after any
interruption longer than 24 h, the session re-measures its promises, its "done", and what must run.

Configuration (environment, set by the installer in the unit):
  REVUE_SYS            system name (<sys>), used in file and message names
  REVUE_ETAT           state folder (default /var/lib/<sys>/revue)
  REVUE_CLONE          clone of the exchange repository used by the server session (may be empty)
  REVUE_IDENT          the session's mailbox id in that clone (may be empty)
  REVUE_REGISTRES      JSON file listing registers to watch (may be absent: then only the review is watched)
     [{"chemin": "/home/x/work/PROMISES.md", "age_max_h": 48, "responsable": "server session",
       "raison": "the session updates it every round"}]
     Only list a register whose cadence is KNOWN: a probe on a static reference blocks the normal case.
Exit codes: 0 GREEN, 1 RED, 2 configuration unreadable.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import sys
import tempfile

SEMAINE_MAX_H = 8 * 24  # the review REQUEST must be younger than this


def maintenant():
    return datetime.datetime.now(datetime.timezone.utc)


def conf():
    sys_ = os.environ.get("REVUE_SYS", "").strip()
    if not re.fullmatch(r"[a-z0-9-]+", sys_ or ""):
        print("REVUE_SYS is missing or not a plain lowercase name", file=sys.stderr)
        sys.exit(2)
    return {
        "sys": sys_,
        "etat": os.environ.get("REVUE_ETAT") or "/var/lib/%s/revue" % sys_,
        "clone": os.environ.get("REVUE_CLONE", ""),
        "ident": os.environ.get("REVUE_IDENT", ""),
        "registres": os.environ.get("REVUE_REGISTRES", ""),
    }


TEXTE = """Weekly reliability review, week {semaine}. Do it BEFORE any new task (rule 1 of
setup/AGENT_RELIABILITY_RULES.md), and also after any interruption longer than 24 hours.

1. List every promise you made with a deadline, every item you reported as "done" or "deployed", and
   everything that must keep running (timers, registers, monitors, backups).
2. Measure each line: a fresh output file, a checksum equal to the source, a real result read back.
   Never a green light, an exit code 0 or a "completed" status alone. A probe that could not measure
   says NOT MEASURED, never OK.
3. Resume every agent or job that an interruption stopped, after checking what was already sent or
   published (no duplicates).
4. Each failing line becomes a dated repair step with one owner, written in your plan. Repair now what
   is yours.
5. Send the result to ARCHITECT (or your coordinator) in plain language: problems and next steps only.

Answer this REQUEST with a RESPONSE in your outbox, even if everything measured is fine.
"""


def demande(c):
    """Write the weekly REQUEST once per ISO week. Returns 0 (written or already written), 1 on failure."""
    now = maintenant()
    an, sem, _ = now.isocalendar()
    semaine = "%d-W%02d" % (an, sem)
    os.makedirs(c["etat"], mode=0o755, exist_ok=True)
    marque = os.path.join(c["etat"], "derniere_demande.json")
    try:
        with open(marque, encoding="utf-8") as f:
            if json.load(f).get("semaine") == semaine:
                print("GREEN review already asked for %s" % semaine)
                return 0
    except (OSError, ValueError):
        pass
    ts = now.strftime("%Y%m%dT%H%M%SZ")
    corps = TEXTE.format(semaine=semaine)
    ident, clone = c["ident"], c["clone"]
    if ident and clone and os.path.isdir(os.path.join(clone, ".git")):
        boite = os.path.join(clone, "mailboxes", ident, "inbox")
        os.makedirs(boite, mode=0o755, exist_ok=True)
        nom = "%s_REQUEST_MSG-%s-REVIEW_conv-%s-revue-fiabilite_to_%s.md" % (ts, ts, c["sys"], ident)
        entete = ("---\nmessage_id: MSG-%s-REVIEW\ncorrelation_id: CORR-REVIEW-%s\n"
                  "sender_conversation_id: conv-%s-revue-fiabilite\nrecipient_conversation_id: %s\n"
                  "message_type: REQUEST\nresponds_to_message_id: \"\"\n"
                  "subject: \"Weekly reliability review %s\"\n---\n\n" % (ts, semaine, c["sys"], ident, semaine))
        cible = os.path.join(boite, nom)
        st = os.stat(clone)
    else:
        entete = "# Weekly reliability review %s\n\n(no server AI session found: give this to your session)\n\n" % semaine
        cible = os.path.join(c["etat"], "REVIEW_%s.md" % semaine)
        st = None
    with open(cible, "w", encoding="utf-8") as f:
        f.write(entete + corps)
    os.chmod(cible, 0o644)
    if st is not None and getattr(os, "geteuid", lambda: -1)() == 0:
        for q in (cible, os.path.dirname(cible)):
            try:
                os.chown(q, st.st_uid, st.st_gid)
            except OSError:
                pass
    # read it back: a write that cannot be read back is not a write
    with open(cible, encoding="utf-8") as f:
        if "Weekly reliability review" not in f.read():
            print("RED review REQUEST written but not read back: %s" % cible, file=sys.stderr)
            return 1
    tmp = marque + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"semaine": semaine, "quand": now.isoformat(timespec="seconds"), "fichier": cible}, f)
    os.replace(tmp, marque)
    print("GREEN review REQUEST written: %s" % cible)
    return 0


def age_h(chemin, now):
    try:
        return (now.timestamp() - os.stat(chemin).st_mtime) / 3600.0
    except OSError:
        return None


def fraicheur(c, now=None):
    """0 if every watched register is fresh, 1 if one is stale or missing, 2 if the config is unreadable."""
    now = now or maintenant()
    rouges = []
    marque = os.path.join(c["etat"], "derniere_demande.json")
    a = age_h(marque, now)
    if a is None:
        rouges.append("the weekly review was never asked (%s missing)" % marque)
    elif a > SEMAINE_MAX_H:
        rouges.append("the weekly review was last asked %.0f h ago (max %d h)" % (a, SEMAINE_MAX_H))
    entrees = []
    if c["registres"] and os.path.exists(c["registres"]):
        try:
            with open(c["registres"], encoding="utf-8") as f:
                entrees = json.load(f)
            assert isinstance(entrees, list)
        except (OSError, ValueError, AssertionError) as e:
            print("configuration unreadable: %s (%s)" % (c["registres"], e), file=sys.stderr)
            return 2
    for e in entrees:
        chemin, maxi = e.get("chemin", ""), float(e.get("age_max_h", 0) or 0)
        if not chemin or maxi <= 0 or not e.get("raison"):
            print("configuration entry refused (chemin, age_max_h and raison are required): %r" % e, file=sys.stderr)
            return 2
        a = age_h(chemin, now)
        qui = e.get("responsable", "no owner named")
        if a is None:
            rouges.append("%s is missing (owner: %s)" % (chemin, qui))
        elif a > maxi:
            rouges.append("%s has not moved for %.0f h, max %.0f h (owner: %s)" % (chemin, a, maxi, qui))
        else:
            print("fresh: %s (%.1f h, max %.0f h)" % (chemin, a, maxi))
    if rouges:
        for r in rouges:
            print("RED " + r, file=sys.stderr)
        return 1
    print("GREEN %d register(s) and the weekly review are fresh" % len(entrees))
    return 0


def temoin():
    """The check must turn RED on a planted stale register and stay GREEN on a fresh one."""
    with tempfile.TemporaryDirectory() as d:
        etat = os.path.join(d, "etat")
        os.makedirs(etat)
        marque = os.path.join(etat, "derniere_demande.json")
        with open(marque, "w") as f:
            f.write("{}")
        reg = os.path.join(d, "registre.md")
        with open(reg, "w") as f:
            f.write("x")
        cfg = os.path.join(d, "registres.json")
        with open(cfg, "w") as f:
            json.dump([{"chemin": reg, "age_max_h": 24, "responsable": "witness", "raison": "witness"}], f)
        c = {"sys": "temoin", "etat": etat, "clone": "", "ident": "", "registres": cfg}
        vieux = maintenant().timestamp() - 30 * 3600
        frais = fraicheur(c)
        os.utime(reg, (vieux, vieux))
        perime = fraicheur(c)
        os.utime(reg, None)
        os.utime(marque, (maintenant().timestamp() - 9 * 24 * 3600,) * 2)
        revue_vieille = fraicheur(c)
    ok = (frais, perime, revue_vieille) == (0, 1, 1)
    print("WITNESS %s (fresh=%d stale_register=%d stale_review=%d, expected 0 1 1)"
          % ("OK" if ok else "BLIND", frais, perime, revue_vieille))
    return 0 if ok else 1


def main(argv):
    if argv[1:] == ["--temoin"]:
        return temoin()
    if argv[1:] == ["demande"]:
        return demande(conf())
    if argv[1:] == ["fraicheur"]:
        return fraicheur(conf())
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
