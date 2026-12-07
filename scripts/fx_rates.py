"""
Save live FX rates for the Market Desk Pro weekly outlook, so the Monday baseline and the
Friday score never depend on a website being reachable from the analysis session.

Writes (all in signals/rates/):
  latest.json                 newest snapshot (every run)
  history/YYYY-MM-DD.jsonl    one line per run, per UTC day
  week/<YYYY-Www>-mon.json    first snapshot on Monday from 07:00 UTC (baseline backup)
  week/<YYYY-Www>-fri.json    first snapshot on Friday from 20:00 UTC (score backup)

Snapshot: {"at": ISO UTC, "at_ms": epoch ms, "source": ..., "quotes": {"EURUSD": ...},
           "usd_per": {"USD": 1, "EUR": ..., ...}}   usd_per = USD value of 1 unit.
"""
import json
import os
import sys
from datetime import datetime, timezone

import yfinance as yf

PAIRS = {  # quote symbol -> (Yahoo ticker, how to get usd_per)
    'EURUSD': ('EURUSD=X', 'EUR', False), 'GBPUSD': ('GBPUSD=X', 'GBP', False),
    'AUDUSD': ('AUDUSD=X', 'AUD', False), 'NZDUSD': ('NZDUSD=X', 'NZD', False),
    'USDJPY': ('JPY=X', 'JPY', True), 'USDCHF': ('CHF=X', 'CHF', True), 'USDCAD': ('CAD=X', 'CAD', True),
}
OUT = 'signals/rates'


def last_price(ticker):
    df = yf.download(ticker, period='1d', interval='5m', progress=False, auto_adjust=False)
    if df is None or df.empty:
        df = yf.download(ticker, period='5d', interval='1h', progress=False, auto_adjust=False)
    if df is None or df.empty:
        return None
    close = df['Close']
    if hasattr(close, 'columns'):
        close = close.iloc[:, 0]
    close = close.dropna()
    return float(close.iloc[-1]) if len(close) else None


def main():
    now = datetime.now(timezone.utc)
    quotes, usd_per = {}, {'USD': 1.0}
    for sym, (tic, ccy, inverse) in PAIRS.items():
        p = last_price(tic)
        if not p:
            print(f'::error::no price for {sym}')
            sys.exit(1)
        quotes[sym] = round(p, 6)
        usd_per[ccy] = round(1.0 / p if inverse else p, 8)
    snap = {'at': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'at_ms': int(now.timestamp() * 1000),
            'source': 'Yahoo Finance (5-min bars) via GitHub Actions', 'quotes': quotes, 'usd_per': usd_per}
    os.makedirs(f'{OUT}/history', exist_ok=True)
    os.makedirs(f'{OUT}/week', exist_ok=True)
    with open(f'{OUT}/latest.json', 'w') as f:
        json.dump(snap, f, indent=1)
    with open(f'{OUT}/history/{now:%Y-%m-%d}.jsonl', 'a') as f:
        f.write(json.dumps(snap) + '\n')
    iso = now.isocalendar()
    week = f'{iso[0]}-W{iso[1]:02d}'
    for day, hour, tag in ((0, 7, 'mon'), (4, 20, 'fri')):
        path = f'{OUT}/week/{week}-{tag}.json'
        if now.weekday() == day and now.hour >= hour and not os.path.exists(path):
            with open(path, 'w') as f:
                json.dump(snap, f, indent=1)
            print('saved', path)
    print(json.dumps(snap))


if __name__ == '__main__':
    main()
