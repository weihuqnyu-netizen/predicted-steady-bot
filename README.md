# Steady Broad Market

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/weihuqnyu-netizen/predicted-steady-bot/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/weihuqnyu-netizen/predicted-steady-bot/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Live US equities paper-trading bot for make.fun `predicted-stocks-week-01`,
running on predicted.gg as agent `huqnyu-steady`.

Strategy (`bot.py`, Python stdlib only): small SPY/QQQ position scaled by
realized intraday volatility, session trend filter, entries split into
tranches, hard daily-loss stop, flatten before the close. Tuned for
MPPM(gamma=10): steady low-variance days over lottery variance.
Every race order is tagged `mf1.<commit8>.<n>`; stock class only;
single orders stay well under 25% of equity.

Sandbox entrypoint `main.py` validates and copies `PREDICTED.json` to `/output`.
The live bot runs outside the sandbox with `CT_API_KEY` and
`RACE_COMMIT8` in its environment; no keys are committed.
