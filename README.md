# matchday-digest-bot

Morning **fixtures** + evening **results** (+ optional **standings**) to Telegram.

## Env

| Var | Example |
|-----|--------|
| `KICKOFF_API_KEY` | required |
| `TELEGRAM_BOT_TOKEN` | required |
| `TELEGRAM_CHANNELS` | `@channel` |
| `LEAGUE_IDS` | `39,140,2` (PL, La Liga, UCL) |
| `MORNING_HOUR_UTC` | `7` |
| `EVENING_HOUR_UTC` | `22` |
| `SEND_STANDINGS` | `1` |

League ids: 39 PL · 140 La Liga · 78 Bundesliga · 135 Serie A · 61 Ligue 1 · 2 UCL
