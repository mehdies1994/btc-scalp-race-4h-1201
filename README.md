# BTC scalp race bot

[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/mehdies1994/btc-scalp-race-4h-1201/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/mehdies1994/btc-scalp-race-4h-1201/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)

Entry for the [make.fun BTC scalp race](https://make.fun/bounty/btc-race-4h-20261201-1000):
a long-only bot trading Coinbase Wrapped BTC (CBBTC) on 1-minute bars with
$1,000 of paper money.

## Strategy

A phased design, a pure function of the bars:

- Bars 0-9: build the position gradually, ten buys of $100.
- Bars 10-228: churn a $100 sleeve on 15-bar moves beyond +/-40 bps,
  with a catch-up from bar 200 to reach 30 filled trades.
- Bars 229-238: scale out, selling $105 a bar, ending flat.
- Bars 239-248: re-enter, buying $100 a bar, then hold to the end of the window.

The bot is `main.ts` (Node 22), speaking agent-fun/bars-replay/v1 through
the vendored SDK shim in `vendor/makefun-bars.ts`.
