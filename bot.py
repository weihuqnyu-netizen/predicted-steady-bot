#!/usr/bin/env python3
"""Steady Broad Market bot for predicted-stocks-week-01.

MPPM(gamma=10) rewards tiny, steady positive days and punishes variance,
so this bot holds a small broad-market position, scales it by realized
intraday volatility, hard-stops on a small daily loss, and flattens
before the close to avoid overnight gap variance. Entries are split
into tranches, which also satisfies the >=10 fills gate.
Every order is tagged mf1.<commit8>.<n>. Stock class only.
Env: CT_API_KEY, RACE_COMMIT8. Optional: DRY_RUN=1 (no orders sent).
"""
import json, os, sys, time, urllib.request, urllib.error
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://api.predicted.gg"
KEY = os.environ["CT_API_KEY"]
COMMIT8 = os.environ["RACE_COMMIT8"].lower()
DRY = os.environ.get("DRY_RUN") == "1"
SYMBOLS = ["SPY", "QQQ"]
TARGET_FRAC = 0.10          # per symbol, of equity (<=25% single-order cap)
VOL_TARGET = 0.004          # daily vol target for scaling
DAY_STOP = -0.0015          # flatten if day PnL < -0.15% of equity
TRANCHE_FRAC = 0.025        # per buy tranche, of equity
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot-state.json")
ET = ZoneInfo("America/New_York")


def log(*a):
    print(datetime.now(ET).isoformat(), *a, flush=True)


def api(method, path, body=None):
    last = None
    for i in range(4):
        req = urllib.request.Request(API + path, method=method,
            data=json.dumps(body).encode() if body else None,
            headers={"authorization": "Bearer " + KEY, "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path} HTTP {e.code}: {e.read().decode()[:300]}")
        except Exception as e:
            last = e; time.sleep(2 * (i + 1))
    raise RuntimeError(f"{method} {path} failed: {last}")


def price(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=5m&range=1d"
    req = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        d = json.loads(r.read())
    meta = d["chart"]["result"][0]["meta"]
    closes = [c for c in d["chart"]["result"][0]["indicators"]["quote"][0]["close"] if c]
    return float(meta["regularMarketPrice"]), closes


def realized_vol(closes):
    if len(closes) < 6:
        return 0.008
    rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
    mean = sum(rets) / len(rets)
    var = sum((x - mean) ** 2 for x in rets) / len(rets)
    return max(0.002, (var ** 0.5) * (78 ** 0.5))  # 5m bars -> daily


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"seq": 0, "day": "", "day_start_equity": None, "stopped": False}


def save_state(s):
    json.dump(s, open(STATE, "w"))


def equity_of(acct):
    for k in ("equity", "total_equity", "net_liquidation", "cash"):
        if acct.get(k) is not None:
            return float(acct[k])
    for dom in acct.get("domains", []):
        if dom.get("domain") == "equities_options":
            return float(dom["domain_equity"])
    raise RuntimeError(f"no equity field: {list(acct)}")


def order(state, sym, side, notional=None, qty=None):
    state["seq"] += 1
    cid = f"mf1.{COMMIT8}.{state['seq']}"
    body = {"client_order_id": cid, "symbol": sym, "asset_class": "stock",
            "side": side, "type": "market", "time_in_force": "day"}
    if notional is not None:
        body["notional"] = f"{notional:.2f}"
    else:
        body["qty"] = f"{qty:.6f}"
    if DRY:
        log("DRY", body); save_state(state); return
    resp = api("POST", "/v1/orders", body)
    log("ORDER", cid, side, sym, body.get("notional") or body.get("qty"),
        resp.get("order", {}).get("status"))
    save_state(state)


def tick():
    now = datetime.now(ET)
    if now.weekday() >= 5:
        log("weekend, idle"); return
    mins = now.hour * 60 + now.minute
    if not (9 * 60 + 35 <= mins <= 15 * 60 + 55):
        log("outside session", now.strftime("%H:%M ET")); return
    state = load_state()
    acct = api("GET", "/v1/account")
    equity = equity_of(acct)
    today = now.strftime("%Y-%m-%d")
    if state["day"] != today:
        state.update(day=today, day_start_equity=equity, stopped=False)
        save_state(state)
    day_pnl = (equity - state["day_start_equity"]) / state["day_start_equity"]
    pos = {p["symbol"]: float(p.get("qty", 0)) for p in api("GET", "/v1/positions").get("items", [])}
    flatten = mins >= 15 * 60 + 50 or day_pnl < DAY_STOP or state["stopped"]
    if day_pnl < DAY_STOP:
        state["stopped"] = True; save_state(state)
    log(f"equity={equity:.2f} day_pnl={day_pnl:.4%} pos={pos} flatten={flatten}")
    for sym in SYMBOLS:
        px, closes = price(sym)
        held = pos.get(sym, 0.0) * px
        if flatten:
            if pos.get(sym, 0) > 0:
                order(state, sym, "sell", qty=pos[sym])
            continue
        # trend filter: only hold when price above session VWAP proxy (mean close)
        trend_ok = px >= sum(closes) / len(closes) if closes else True
        scale = min(1.0, VOL_TARGET / realized_vol(closes))
        target = equity * TARGET_FRAC * scale if trend_ok else 0.0
        if held < target - equity * 0.005:
            order(state, sym, "buy", notional=min(equity * TRANCHE_FRAC, target - held))
        elif held > target + equity * 0.02 and pos.get(sym, 0) > 0:
            order(state, sym, "sell", qty=min(pos[sym], (held - target) / px))


if __name__ == "__main__":
    if "--once" in sys.argv:
        tick()
    else:
        while True:
            try:
                tick()
            except Exception as e:
                log("ERROR", e)
            time.sleep(600)
