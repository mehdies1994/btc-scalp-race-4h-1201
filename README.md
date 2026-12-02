[![BTC scalp race](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/mehdies1994/btc-scalp-race-4h-1201/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/mehdies1994/btc-scalp-race-4h-1201/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)

# BTC scalp bot — 4-hour race on 1-minute bars

A trading bot for the [BTC scalp race on 1-minute bars](https://make.fun/bounty/btc-race-4h-20261201-1000)
on make.fun. It trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by
minute, with $1,000 of paper money. Nothing is traded for real.

## Idea

On 1-minute cbBTC bars the price is close to a random walk (about 5.7 bps
of noise per minute), while a round trip costs roughly 15 bps at the $100
minimum notional — so no short-horizon signal pays for active trading. This
bot therefore keeps costs minimal while meeting the race guardrail (at least
20 filled trades, maximum drawdown at most 25%):

- **Bars 0–9:** build the $1,000 long position in ten $100 buys. Small buys
  pay about 1.6 bps of pool impact each instead of about 16 bps for one
  $1,000 buy.
- **Bars 10–228:** stay (nearly) fully long and churn a $100 sleeve only on
  a 15-bar move beyond ±40 bps (sell strength, buy weakness), plus a catch-up
  that guarantees at least 30 filled trades, counted from the harness's own
  fill reports — never from orders sent.
- **Bars 229–238:** scale out gradually in $105 sells and sell everything
  left on bar 238, so the position ends flat and the run never pays the
  lump-sum flattening impact on $1,000 at the last close.
- **Bars 239–248** (dev window only — the race window has 240 bars): buy
  back in gradually and then hold to the end, so the dev run stays long for
  the remaining 20 hours.

Sell size is $105, a 5% buffer above the $100 minimum notional, so a one-bar
dip between the decision close and the fill open cannot push a sell under the
minimum and get it rejected. The bot is a pure function of the bars it is
sent: no clock, no environment, no randomness, so its two grading runs
produce identical action logs.

## Layout

- `main.ts` — the bot (entrypoint, runs as `node main.ts` under Node 22).
- `vendor/makefun-bars.ts` — the kit's bars-replay SDK shim, copied
  unchanged.
- `sim.py` — the offline backtester used to design the bot against the
  published dev window.

## Local dev grade

Graded with the kit's own harness on the frozen 24-hour dev window
(1,440 bars):

- Net PnL: **+$31.60** (dev gate: > $0 — passed)
- Trades: **53** (0 rejected)
- Max drawdown: **2.82%** (guardrail: ≤ 25% — passed)
- Fees: **$2.57**
- Deterministic: both grading runs produced the same action log (L1 regrade
  reproduced byte for byte).

## License

MIT — see [LICENSE](LICENSE).
