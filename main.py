#!/usr/bin/env python3
"""
Matchday Digest Bot
- Morning: today's fixtures
- Evening: today's results
- Optional: standings snapshot

KickoffAPI · multi-league · runs anywhere
"""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone, timedelta
from typing import Any

import requests

KICKOFF_API_KEY = os.getenv("KICKOFF_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHANNELS = [c.strip() for c in os.getenv("TELEGRAM_CHANNELS", "").split(",") if c.strip()]

# Comma-separated league ids (39=PL, 140=La Liga, 78=Bundesliga, 135=Serie A, 61=Ligue1, 2=UCL)
LEAGUE_IDS = [x.strip() for x in os.getenv("LEAGUE_IDS", "39").split(",") if x.strip()]

MORNING_HOUR_UTC = int(os.getenv("MORNING_HOUR_UTC", "7"))
EVENING_HOUR_UTC = int(os.getenv("EVENING_HOUR_UTC", "22"))
SEND_STANDINGS = os.getenv("SEND_STANDINGS", "1").strip() in ("1", "true", "yes")
CHECK_INTERVAL = max(30, int(os.getenv("CHECK_INTERVAL", "60")))

_sent_morning: str | None = None
_sent_evening: str | None = None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def log(msg: str) -> None:
    print(f"[{utc_now().strftime('%H:%M:%S UTC')}] {msg}")


def tg(text: str) -> None:
    for ch in TELEGRAM_CHANNELS:
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
                json={
                    "chat_id": ch,
                    "text": text[:4000],
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout=20,
            )
            ok = r.ok and (r.json() or {}).get("ok")
            log(f"{'✅' if ok else '❌'} → {ch}")
        except requests.RequestException as e:
            log(f"Telegram error: {e}")


def kickoff(path: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
    try:
        r = requests.get(
            f"https://api.kickoffapi.com{path}",
            headers={"x-api-key": KICKOFF_API_KEY},
            params=params or {},
            timeout=25,
        )
        if r.status_code == 429:
            time.sleep(int(r.headers.get("Retry-After", 60)))
            return None
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        log(f"KickoffAPI: {e}")
        return None


def fixtures_for_day(day: str, league: str) -> list[dict[str, Any]]:
    data = kickoff("/api/v2/fixtures", {"league": league, "date": day, "limit": 50})
    return (data or {}).get("data") or []


def standings(league: str) -> list[dict[str, Any]]:
    season = utc_now().year if utc_now().month >= 8 else utc_now().year - 1
    data = kickoff("/api/v2/standings", {"league": league, "season": season})
    rows = (data or {}).get("data") or []
    if isinstance(rows, dict):
        rows = rows.get("standings") or rows.get("table") or []
    return rows if isinstance(rows, list) else []


def fmt_fx(fx: dict[str, Any]) -> str:
    home = (fx.get("home") or {}).get("name") or "?"
    away = (fx.get("away") or {}).get("name") or "?"
    score = fx.get("score") or {}
    st = (fx.get("status") or {}).get("short") or ""
    hs, aws = score.get("home"), score.get("away")
    if st in ("FT", "AET", "PEN") or (hs is not None and aws is not None and st not in ("NS", "TBD")):
        return f"{home} {hs}–{aws} {away}"
    # kickoff time
    date = fx.get("date") or ""
    try:
        dt = datetime.fromisoformat(date.replace("Z", "+00:00"))
        t = dt.strftime("%H:%M")
    except ValueError:
        t = "TBD"
    return f"{t}  {home} vs {away}"


def league_name(fx_list: list[dict[str, Any]], league_id: str) -> str:
    for fx in fx_list:
        lg = fx.get("league") or {}
        if lg.get("name"):
            return str(lg["name"])
    return f"League {league_id}"


def send_morning(day: str) -> None:
    blocks = ["☀️ <b>Today's fixtures</b>", f"📅 {day} UTC", ""]
    any_fx = False
    for lid in LEAGUE_IDS:
        fxs = fixtures_for_day(day, lid)
        if not fxs:
            continue
        any_fx = True
        name = league_name(fxs, lid)
        blocks.append(f"<b>{name}</b>")
        for fx in fxs:
            blocks.append(f"• {fmt_fx(fx)}")
        blocks.append("")
    if not any_fx:
        blocks.append("No fixtures found for configured leagues.")
    tg("\n".join(blocks))


def send_evening(day: str) -> None:
    blocks = ["🌙 <b>Today's results</b>", f"📅 {day} UTC", ""]
    any_fx = False
    for lid in LEAGUE_IDS:
        fxs = fixtures_for_day(day, lid)
        finished = [f for f in fxs if ((f.get("status") or {}).get("short") in ("FT", "AET", "PEN"))]
        if not finished and not fxs:
            continue
        any_fx = True
        name = league_name(fxs or finished, lid)
        blocks.append(f"<b>{name}</b>")
        for fx in finished or fxs:
            blocks.append(f"• {fmt_fx(fx)}")
        blocks.append("")
        if SEND_STANDINGS:
            table = standings(lid)
            if table:
                blocks.append(f"<b>{name} table (top 6)</b>")
                for i, row in enumerate(table[:6], 1):
                    team = (row.get("team") or row.get("name") or {})
                    tname = team.get("name") if isinstance(team, dict) else str(team)
                    pts = row.get("points") or row.get("pts") or "?"
                    blocks.append(f"{i}. {tname} — {pts} pts")
                blocks.append("")
    if not any_fx:
        blocks.append("No results yet.")
    tg("\n".join(blocks))


def main() -> None:
    global _sent_morning, _sent_evening
    print("=" * 50)
    print("📅 Matchday Digest Bot")
    print(f"Leagues: {LEAGUE_IDS}")
    print(f"Morning UTC hour: {MORNING_HOUR_UTC} | Evening: {EVENING_HOUR_UTC}")
    print("=" * 50)
    if not KICKOFF_API_KEY or not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHANNELS:
        print("❌ Need KICKOFF_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNELS")
        sys.exit(1)

    while True:
        try:
            now = utc_now()
            day = now.strftime("%Y-%m-%d")
            if now.hour == MORNING_HOUR_UTC and _sent_morning != day:
                log("Sending morning fixtures")
                send_morning(day)
                _sent_morning = day
            if now.hour == EVENING_HOUR_UTC and _sent_evening != day:
                log("Sending evening results")
                send_evening(day)
                _sent_evening = day
        except Exception as e:
            log(f"Error: {e}")
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    main()
