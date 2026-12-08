#!/usr/bin/env python3
"""Daily NHL player report. Free, no API key. Skaters only (no goalies)."""
import argparse, html, json, os, smtplib, ssl, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
API = "https://api.nhle.com/stats/rest/en/skater/"


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).lower().strip()


def read_players():
    names = []
    with open(os.path.join(ROOT, "players.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.split("#")[0].strip()
            if line:
                names.append(line)
    return names


def fetch(report, date):
    q = urllib.parse.urlencode({
        "isAggregate": "false", "isGame": "true", "limit": "-1",
        "cayenneExp": f'gameDate>="{date}" and gameDate<="{date}"',
    })
    req = urllib.request.Request(API + report + "?" + q, headers={"User-Agent": "nhl-daily-report"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["data"]


def load_rows(date):
    summary = fetch("summary", date)
    toi = {(r["playerId"], r["gameId"]): r for r in fetch("timeonice", date)}
    rows = []
    for s in summary:
        t = toi.get((s["playerId"], s["gameId"]), {})
        rows.append({
            "name": s["skaterFullName"], "team": s.get("teamAbbrev", ""),
            "opp": s.get("opponentTeamAbbrev", ""), "home": s.get("homeRoad") == "H",
            "g": s.get("goals", 0), "a": s.get("assists", 0), "pim": s.get("penaltyMinutes", 0),
            "toi": t.get("timeOnIce", 0), "pp": t.get("ppTimeOnIce", 0), "pk": t.get("shTimeOnIce", 0),
        })
    return rows


def demo_rows():
    return [
        {"name": "Connor McDavid", "team": "EDM", "opp": "CGY", "home": True, "g": 1, "a": 2, "pim": 0, "toi": 1292, "pp": 245, "pk": 12},
        {"name": "Auston Matthews", "team": "TOR", "opp": "BOS", "home": False, "g": 0, "a": 1, "pim": 2, "toi": 1210, "pp": 198, "pk": 61},
    ]


def mmss(sec):
    sec = int(round(sec or 0))
    return f"{sec // 60}:{sec % 60:02d}"


def build(date, wanted, rows):
    by_name = {norm(r["name"]): r for r in rows}
    played = [by_name[norm(n)] for n in wanted if norm(n) in by_name]
    missing = [n for n in wanted if norm(n) not in by_name]
    played.sort(key=lambda r: (-(r["g"] + r["a"]), -r["g"], r["name"]))

    head = ["Player", "Game", "G", "A", "G+A", "TOI", "PIM", "PP TOI", "PK TOI"]
    body = ""
    for r in played:
        game = f'{r["team"]} {"vs" if r["home"] else "@"} {r["opp"]}'
        cells = [r["name"], game, r["g"], r["a"], r["g"] + r["a"], mmss(r["toi"]), r["pim"], mmss(r["pp"]), mmss(r["pk"])]
        body += "<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in cells) + "</tr>"
    table = ("<table><thead><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>" + body + "</tbody></table>"
             if played else "<p>None of your players played.</p>")
    note = (f'<p class="muted">Did not play / not found: {html.escape(", ".join(missing))}</p>' if missing else "")
    stamp = datetime.now(ZoneInfo("Europe/Oslo")).strftime("%Y-%m-%d %H:%M")

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>NHL player report {date}</title>
<style>
:root{{--bg:#fff;--fg:#1a1a1a;--line:#ddd;--mut:#777}}
@media(prefers-color-scheme:dark){{:root{{--bg:#16181c;--fg:#e8e8e8;--line:#333;--mut:#999}}}}
body{{font:16px system-ui,sans-serif;background:var(--bg);color:var(--fg);max-width:900px;margin:2rem auto;padding:0 1rem}}
.wrap{{overflow-x:auto}} table{{border-collapse:collapse;width:100%}}
th,td{{padding:.5rem .6rem;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){{text-align:left}}
.muted{{color:var(--mut);font-size:.9rem}}
</style></head><body>
<h1>NHL player report</h1><p class="muted">Games played {date} (North American date) · generated {stamp} Oslo time</p>
<div class="wrap">{table}</div>{note}
<p class="muted">TOI = time on ice, PIM = penalty minutes, PP/PK TOI = power play / penalty kill time on ice. Skaters only.</p>
</body></html>"""


def send_mail(date, page):
    host, user, pw, to = (os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "MAIL_TO"))
    if not (user and pw and to):
        print("Email not configured, skipping.")
        return
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = f"NHL player report {date}", user, to
    msg.attach(MIMEText(page, "html", "utf-8"))
    with smtplib.SMTP(host or "smtp.gmail.com", int(os.environ.get("SMTP_PORT", "587"))) as s:
        s.starttls(context=ssl.create_default_context())
        s.login(user, pw)
        s.sendmail(user, [a.strip() for a in to.split(",")], msg.as_string())
    print("Email sent.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="YYYY-MM-DD (default: yesterday, North American time)")
    ap.add_argument("--demo", action="store_true", help="use fake data, no network")
    args = ap.parse_args()
    date = args.date or (datetime.now(ZoneInfo("America/New_York")) - timedelta(days=1)).strftime("%Y-%m-%d")
    rows = demo_rows() if args.demo else load_rows(date)
    page = build(date, read_players(), rows)
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Report for {date} written to docs/index.html")
    if os.environ.get("SEND_EMAIL", "true") == "true" and not args.demo:
        send_mail(date, page)


if __name__ == "__main__":
    main()
