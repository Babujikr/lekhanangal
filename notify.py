#!/usr/bin/env python3
"""Mail Babuji (the sender Gmail itself) when articles.csv changes: which articles were added/changed + total count."""
import csv, os, smtplib, ssl, subprocess, sys
from email.message import EmailMessage
SITE = "https://babujikr.github.io/lekhanangal/"
def rows(txt): return {r["no"]: r for r in csv.DictReader(txt.splitlines())} if txt else {}
cur = rows(open("articles.csv", encoding="utf-8-sig").read().lstrip("﻿"))
try: old = rows(subprocess.run(["git", "show", "HEAD~1:articles.csv"], capture_output=True, text=True, check=True).stdout.lstrip("﻿"))
except Exception: old = {}
new = [r for k, r in cur.items() if k not in old]
chg = [r for k, r in cur.items() if k in old and r != old[k]]
if not new and not chg and "--force" not in sys.argv: print("no list change"); sys.exit(0)
def line(r): return f"- {r['title']}\n  {r['publisher']} · {r['date']}\n  {r['link'] or 'വെബ് ലിങ്ക് ലഭ്യമല്ല'}"
body = f"ബാബുജീ, ലേഖന പേജ് പുതുക്കി.\n\nആകെ ലേഖനങ്ങൾ: {len(cur)}\n"
if new: body += "\nപുതുതായി ചേർത്തത്:\n" + "\n".join(line(r) for r in new) + "\n"
if chg: body += "\nമാറ്റം വരുത്തിയത്:\n" + "\n".join(line(r) for r in chg) + "\n"
if "--force" in sys.argv and not new and not chg: body += "\n(പരീക്ഷണ മെയിൽ)\n"
body += f"\nപേജ്: {SITE}\n(മാറ്റം ഓൺലൈനിൽ കാണാൻ ഒന്നോ രണ്ടോ മിനിറ്റ് എടുക്കും.)\n"
me = os.environ["GMAIL_USER"]
m = EmailMessage(); m["From"], m["To"], m["Subject"] = me, me, f"ലേഖന പട്ടിക പുതുക്കി ({len(cur)} ലേഖനങ്ങൾ)"; m.set_content(body)
with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as s:
    s.login(me, os.environ["GMAIL_APP_PASSWORD"]); s.send_message(m)
print("notified")
