import datetime as dt
import glob
import json
import os
import re
import urllib.request

LOGIN = "iremasyaa"
SVGS = ["assets/profile.svg"] + sorted(glob.glob("assets/s/*.svg"))
TOKEN = os.environ["GITHUB_TOKEN"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def gql(variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        body = json.load(r)
    if "errors" in body:
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def profile_views():
    # komarev only serves the count inside its badge; this request itself adds one view
    url = f"https://komarev.com/ghpvc/?username={LOGIN}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "profile-stats-action"})
        with urllib.request.urlopen(req, timeout=20) as r:
            svg = r.read().decode("utf-8", "replace")
        nums = re.findall(r">\s*([\d,.]+[KkMm]?)\s*</text>", svg)
        return nums[-1] if nums else None
    except Exception as e:  # keep the last value if the service is down
        print("views:", e)
        return None


def days_between(start, end):
    days = {}
    cur = start
    while cur < end:
        nxt = min(cur + dt.timedelta(days=365), end)
        user = gql({"login": LOGIN, "from": cur.isoformat(), "to": nxt.isoformat()})
        for w in user["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
        cur = nxt
    return days


def fmt(d, year=False):
    s = f"{MONTHS[d.month - 1]} {d.day}"
    return f"{s}, {d.year}" if year else s


def main():
    now = dt.datetime.now(dt.timezone.utc)
    created = gql({"login": LOGIN, "from": now.isoformat(), "to": now.isoformat()})["createdAt"]
    start = dt.datetime.fromisoformat(created.replace("Z", "+00:00"))
    days = days_between(start, now)
    dates = sorted(dt.date.fromisoformat(k) for k in days)
    active = [d for d in dates if days[d.isoformat()] > 0]
    total = sum(days.values())

    longest, run, run_start, best = 0, 0, None, (None, None)
    for d in dates:
        if days[d.isoformat()] > 0:
            if run == 0:
                run_start = d
            run += 1
            if run > longest:
                longest, best = run, (run_start, d)
        else:
            run = 0

    today = now.date()
    i = len(dates) - 1
    while i >= 0 and dates[i] > today:
        i -= 1
    if i >= 0 and days[dates[i].isoformat()] == 0 and dates[i] == today:
        i -= 1
    cur, cur_end = 0, dates[i] if i >= 0 else today
    while i >= 0 and days[dates[i].isoformat()] > 0:
        cur += 1
        i -= 1
    cur_start = dates[i + 1] if cur else None

    values = {
        "st-total": str(total),
        "st-total-range": f"{fmt(active[0], True)} – Present" if active else "",
        "st-cur": str(cur),
        "st-cur-range": f"{fmt(cur_start)} – {fmt(cur_end)}" if cur else fmt(today),
        "st-long": str(longest),
        "st-long-range": f"{fmt(best[0])} – {fmt(best[1])}" if longest else "",
    }
    views = profile_views()
    if views:
        values["st-views"] = views
    for path in SVGS:
        svg = open(path, encoding="utf-8").read()
        for key, val in values.items():
            svg = re.sub(rf'(<text id="{key}"[^>]*>)[^<]*(</text>)', rf"\g<1>{val}\g<2>", svg)
        open(path, "w", encoding="utf-8").write(svg)
    print(values)


if __name__ == "__main__":
    main()
