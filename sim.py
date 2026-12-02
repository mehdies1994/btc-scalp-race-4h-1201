"""Offline backtester replicating the make.fun bars-replay economics.

Prices: integers at price_scale 5 (p/1e5 USDC per BTC). Qty: integers at
qty_scale 8. Quote: micro-USDC (1e6 per USDC). Fees 4bps, slippage 2bps,
impact 1 + a/D vs the fill bar's open depth. Orders decided on bar k fill
at bar k+1's open. Final flatten at last close vs last bar's c_depth.
"""
import gzip, json, math

KIT = '/home/hatch/workspace/makefun/btc-race-4h-20261201/kit'

def load_bars():
    rows = []
    with gzip.open(f'{KIT}/dataset/bars/CBBTC.ndjson.gz', 'rt') as f:
        for line in f:
            r = json.loads(line)
            rows.append({'t': r['t'], 'o': int(r['o']), 'h': int(r['h']),
                         'l': int(r['l']), 'c': int(r['c']),
                         'o_depth': int(r['o_depth'][0]), 'c_depth': int(r['c_depth'][0])})
    return rows

FEE_BPS = 4
SLIP_BPS = 2
MIN_NOTIONAL = 100_000_000  # $100 in micro-USDC

def simulate(bars, decide):
    """decide(state) -> list of ('buy', notional_u) or ('sell', qty_raw).
    state: dict with cash, qty, equity, closes list, idx (bar just closed)."""
    cash = 1_000_000_000  # micro-USDC
    qty = 0  # raw qty units (1e8 per BTC)
    closes = []
    pending = []  # orders decided on bar k, fill at k+1 open
    trades = 0
    peak = cash
    max_dd = 0.0
    equity_curve = []
    for k, bar in enumerate(bars):
        # fills for orders decided on previous bar, at this bar's open
        fills_now = []
        for side, amt in pending:
            price = bar['o']  # raw price int, scale 5
            depth = bar['o_depth']
            if side == 'buy':
                fee = amt * FEE_BPS // 10000
                a = amt - fee  # micro-USDC into pool
                # impact factor 1 + a/D ; a in raw units == micro-USDC (both 1e6 per USDC)
                # fill price (raw int): o * (1+slip) * (1 + a/D)
                fill = price * (10000 + SLIP_BPS) // 10000
                fill = fill * (depth + a) // depth
                # qty bought = a (micro-USDC) / price(USDC) ; price_usdc = fill/1e5 ; qty_raw = a/1e6 / (fill/1e5) * 1e8 = a*10/fill
                q = a * 10_000_000 // fill
                if q > 0:
                    qty += q
                    cash -= amt
                    trades += 1
                    fills_now.append(('buy', amt))
            else:  # sell qty amt (raw)
                q = min(amt, qty)
                if q <= 0:
                    continue
                a = q * price // 10_000_000  # value in micro-USDC: q/1e8 * price/1e5 * 1e6
                if a < MIN_NOTIONAL and q < qty:
                    continue
                fill = price * (10000 - SLIP_BPS) // 10000
                fill = fill * depth // (depth + a)
                proceeds = q * fill // 10_000_000
                fee = proceeds * FEE_BPS // 10000
                cash += proceeds - fee
                qty -= q
                trades += 1
                fills_now.append(('sell', q))
        pending = []
        closes.append(bar['c'])
        # mark equity at close
        eq = cash + qty * bar['c'] // 10_000_000
        equity_curve.append(eq)
        peak = max(peak, eq)
        if peak > 0:
            max_dd = max(max_dd, (peak - eq) / peak)
        if k == len(bars) - 1:
            break
        # decide orders on this bar (fill next open)
        st = {'cash': cash, 'qty': qty, 'equity': eq, 'closes': closes,
              'idx': k, 'bar': bar, 'trades': trades, 'fills': fills_now}
        orders = decide(st) or []
        for o in orders:
            if o[0] == 'buy':
                n = min(o[1], cash)
                if n >= MIN_NOTIONAL:
                    pending.append(('buy', n))
            else:
                q = min(o[1], qty)
                if q > 0:
                    pending.append(('sell', q))
    # final flatten at last close vs c_depth
    bar = bars[-1]
    if qty > 0:
        price = bar['c']
        depth = bar['c_depth']
        a = qty * price // 10_000_000
        fill = price * (10000 - SLIP_BPS) // 10000
        fill = fill * depth // (depth + a)
        proceeds = qty * fill // 10_000_000
        fee = proceeds * FEE_BPS // 10000
        cash += proceeds - fee
        qty = 0
    pnl = (cash - 1_000_000_000) / 1e6
    return {'pnl_usd': pnl, 'trades': trades, 'max_dd': max_dd,
            'final_cash': cash / 1e6}

def ema(closes, n):
    out = []
    k = 2 / (n + 1)
    e = None
    for c in closes:
        e = c if e is None else c * k + e * (1 - k)
        out.append(e)
    return out

def sma(closes, n):
    return [sum(closes[max(0, i - n + 1):i + 1]) / len(closes[max(0, i - n + 1):i + 1])
            for i in range(len(closes))]

if __name__ == '__main__':
    bars = load_bars()
    print('bars', len(bars))
    # sanity: buy-and-hold, single $1000 buy on bar 0
    def bh(st):
        if st['idx'] == 0 and st['qty'] == 0:
            return [('buy', st['cash'])]
        return []
    print('B&H single buy:', simulate(bars, bh))
    # gradual B&H: 10x$100 buys at start, 10 sells of 1/10 qty near end
    def gbh(st):
        if st['idx'] < 10 and st['cash'] >= MIN_NOTIONAL:
            return [('buy', MIN_NOTIONAL)]
        if st['idx'] >= len(bars) - 11 and st['qty'] > 0:
            return [('sell', st['qty'] // 10 + 1)]
        return []
    print('B&H gradual 10+10:', simulate(bars, gbh))
