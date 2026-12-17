#!/usr/bin/env python3
"""Link checker + editor mails (free: GitHub Actions + Gmail SMTP).
Daily run: (1) every 60 days do a full check of all article links; broken ones -> mail to the publisher's editor
(cc Babuji). (2) every run: if a broken link got no fix 3 days after the last mail -> reminder (max 3 reminders,
then only Babuji is told). Links that work again are cleared. Env: GMAIL_USER, GMAIL_APP_PASSWORD, DRY_RUN=1 (default: no sending)."""
import csv, json, os, re, smtplib, ssl, sys, time, datetime as dt
from email.message import EmailMessage
from pathlib import Path
import requests
W = Path(__file__).resolve().parent
ROOT = W.parent if (W.parent/"ലേഖന-പട്ടിക.csv").exists() else W
CSV = (ROOT/"ലേഖന-പട്ടിക.csv") if (ROOT/"ലേഖന-പട്ടിക.csv").exists() else W/"articles.csv"
ST, MS = W/"link-status.json", W/"mail-state.json"
DRY = os.environ.get("DRY_RUN", "1") != "0"
FULL_EVERY, REMIND_AFTER, MAX_REM = 60, 3, 3
H = {"User-Agent": "Mozilla/5.0 (compatible; ArticleLinkCheck/1.0; author archive)"}
BAD = re.compile(r"(page not found|404|പേജ് കണ്ടെത്താനായില്ല|not found|no longer available)", re.I)
today = dt.date.today()
PUB = {"Chintha":"ചിന്ത","ചിന്ത വാരിക":"ചിന്ത","ചിന്ത വീക്കിലി":"ചിന്ത","The Cue":"ദി ക്യൂ","Left Views":"ദി ലെഫ്റ്റ് വ്യൂസ്","The Left Views":"ദി ലെഫ്റ്റ് വ്യൂസ്"}
rows = list(csv.DictReader(CSV.open(encoding="utf-8-sig")))
ed = ({k: {"editor_email": v} for k, v in json.loads(os.environ["EDITORS_JSON"]).items()} if os.environ.get("EDITORS_JSON")
      else {r["publisher_group"]: r for r in csv.DictReader((W/"publishers.csv").open(encoding="utf-8"))})
st = json.loads(ST.read_text()) if ST.exists() else {}
ms = json.loads(MS.read_text()) if MS.exists() else {"last_full": "", "broken": {}}

def check(url):
    try:
        r = requests.get(url, headers=H, timeout=30, allow_redirects=True)
        if r.status_code >= 400: return False, f"HTTP {r.status_code}"
        if len(r.text) < 1500 or (BAD.search(r.text[:6000]) and "<title>" in r.text and BAD.search(re.search(r"<title>(.*?)</title>", r.text, re.S|re.I).group(1) if re.search(r"<title>(.*?)</title>", r.text, re.S|re.I) else "")):
            return False, "പേജ് ശൂന്യം / 'not found' പേജ്"
        return True, "ok"
    except Exception as e:
        return False, type(e).__name__

def send(to, subj, body, cc=None):
    me = os.environ.get("GMAIL_USER", "")
    if DRY or not me:
        print(f"[DRY] to={to} cc={cc}\n  {subj}\n{body}\n"); return True
    m = EmailMessage(); m["From"], m["To"], m["Subject"] = me, to, subj
    if cc: m["Cc"] = cc
    m.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ssl.create_default_context()) as s:
        s.login(me, os.environ["GMAIL_APP_PASSWORD"]); s.send_message(m)
    return True

def mail_body(items, reminder):
    lines = "\n".join(f"- {a['title']} ({a['date']})\n  {a['link']}  [{ms['broken'][a['no']]['why']}]" for a in items)
    head = ("ഓർമ്മപ്പെടുത്തൽ (Reminder): " if reminder else "")
    return (f"പ്രിയ എഡിറ്റർ,\n\n{head}താഴെ പറയുന്ന ലേഖനങ്ങൾ മുമ്പ് ഈ വെബ് വിലാസങ്ങളിൽ ലഭ്യമായിരുന്നു; ഇപ്പോൾ തുറക്കുമ്പോൾ ലഭ്യമാകുന്നില്ല:\n\n{lines}\n\n"
            "ദയവായി ഇവ പുനഃസ്ഥാപിച്ചു തരികയോ പുതിയ ലിങ്ക് അറിയിക്കുകയോ ചെയ്യണമെന്ന് അഭ്യർത്ഥിക്കുന്നു.\n\nസ്നേഹത്തോടെ,\nബാബുജി കെ.ആർ.\n")

if "--test" in sys.argv:  # test mail to the sender account itself only
    DRY = False; me = os.environ["GMAIL_USER"]
    send(me, "പരീക്ഷണ മെയിൽ — ലേഖന ലിങ്ക് പരിശോധന", "ഇത് ഒരു പരീക്ഷണ മെയിൽ ആണ്. ഓട്ടോമാറ്റിക് മെയിൽ സംവിധാനം പ്രവർത്തിക്കുന്നു. എഡിറ്റർമാർക്ക് ഒന്നും അയച്ചിട്ടില്ല.")
    print("test mail sent"); sys.exit(0)
by_no = {r["no"]: r for r in rows}
full_due = not ms["last_full"] or (today - dt.date.fromisoformat(ms["last_full"])).days >= FULL_EVERY or "--full" in sys.argv
if full_due:
    for r in rows:
        if not r["link"]: continue
        ok, why = check(r["link"]); st[r["no"]] = {"ok": ok, "why": why, "checked": str(today)}
        if not ok and r["no"] not in ms["broken"]: ms["broken"][r["no"]] = {"why": why, "first_found": str(today), "last_mail": "", "mails": 0}
        if ok: ms["broken"].pop(r["no"], None)
        time.sleep(1)
    ms["last_full"] = str(today)
else:  # daily: recheck only the known-broken ones (they may have been fixed)
    for no in list(ms["broken"]):
        ok, why = check(by_no[no]["link"]); st[no] = {"ok": ok, "why": why, "checked": str(today)}
        if ok: ms["broken"].pop(no); print(no, "fixed")

groups = {}
for no, b in ms["broken"].items():
    last = dt.date.fromisoformat(b["last_mail"]) if b["last_mail"] else None
    if last and ((today - last).days < REMIND_AFTER or b["mails"] > MAX_REM): continue
    g = PUB.get(by_no[no]["publisher"], by_no[no]["publisher"]); groups.setdefault(g, []).append(no)
for g, nos in groups.items():
    e = ed.get(g, {}).get("editor_email", "").strip()
    items = [by_no[n] for n in nos]; rem = any(ms["broken"][n]["mails"] for n in nos)
    me = os.environ.get("GMAIL_USER", "babuji@example.invalid")
    if not e: print(f"! {g}: എഡിറ്റർ മെയിൽ ഇല്ല — {len(nos)} ലിങ്ക് പ്രശ്നം"); continue
    send(e, f"{'ഓർമ്മപ്പെടുത്തൽ: ' if rem else ''}ലേഖന ലിങ്ക് ലഭ്യമല്ല — ബാബുജി കെ.ആർ.", mail_body(items, rem), cc=me)
    for n in nos: ms["broken"][n]["last_mail"] = str(today); ms["broken"][n]["mails"] += 1
if not DRY:
    ST.write_text(json.dumps(st, ensure_ascii=False, indent=1)); MS.write_text(json.dumps(ms, ensure_ascii=False, indent=1))
print("broken now:", {k: v["why"] for k, v in ms["broken"].items()} or "none")
