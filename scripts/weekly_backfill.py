"""One-off: score past weekly calls by the PAIR's move (call time -> Friday 20:00 UTC) from hourly Yahoo data.
Input: signals/rates/backfill_in.json  [{"week","start","pairs":[["NZDUSD","SHORT"],...]}]   (start = ISO UTC)
Output: signals/rates/backfill_out.json"""
import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import yfinance as yf

TIC = {'EURUSD': 'EURUSD=X', 'GBPUSD': 'GBPUSD=X', 'AUDUSD': 'AUDUSD=X', 'NZDUSD': 'NZDUSD=X',
       'USDJPY': 'JPY=X', 'USDCHF': 'CHF=X', 'USDCAD': 'CAD=X'}
USD_PER = {'EUR': ('EURUSD', False), 'GBP': ('GBPUSD', False), 'AUD': ('AUDUSD', False), 'NZD': ('NZDUSD', False),
           'JPY': ('USDJPY', True), 'CHF': ('USDCHF', True), 'CAD': ('USDCAD', True)}

series = {}
for s, t in TIC.items():
    df = yf.download(t, period='60d', interval='1h', progress=False, auto_adjust=False)
    c = df['Close']
    if hasattr(c, 'columns'):
        c = c.iloc[:, 0]
    c.index = pd.to_datetime(c.index, utc=True)
    series[s] = c.dropna()


def usd_per(ccy, when):
    if ccy == 'USD':
        return 1.0
    sym, inv = USD_PER[ccy]
    c = series[sym]
    v = float(c[c.index <= when].iloc[-1])
    return 1.0 / v if inv else v


out = []
for w in json.load(open('signals/rates/backfill_in.json')):
    start = datetime.fromisoformat(w['start'].replace('Z', '+00:00'))
    monday = start - timedelta(days=start.weekday())
    end = (monday + timedelta(days=4)).replace(hour=20, minute=0, second=0, microsecond=0)
    res = []
    for pair, d in w['pairs']:
        b, q = pair[:3], pair[3:]
        p0 = usd_per(b, start) / usd_per(q, start)
        p1 = usd_per(b, end) / usd_per(q, end)
        sign = 1 if d == 'LONG' else -1
        pip = 0.01 if q == 'JPY' else 0.0001
        res.append({'pair': pair, 'dir': d, 'from': round(p0, 5), 'to': round(p1, 5),
                    'pct': round(sign * (p1 / p0 - 1) * 100, 2), 'pips': round(sign * (p1 - p0) / pip, 1),
                    'hit': sign * (p1 - p0) > 0})
    out.append({'week': w['week'], 'start': w['start'], 'end': end.strftime('%Y-%m-%dT%H:%M:%SZ'), 'pairs': res})
json.dump(out, open('signals/rates/backfill_out.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
