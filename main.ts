// BTC scalp bot for btc-race-4h-20261201-1000.
//
// Phased long-only design on 1-minute CBBTC bars, $1,000 paper capital:
//   bars 0-9:     build the position gradually, ten buys of $100
//   bars 10-228:  churn a $100 sleeve on 15-bar moves beyond +/-40 bps,
//                 with a catch-up from bar 200 to reach 30 filled trades
//   bars 229-238: scale out, selling $105 a bar, ending flat
//   bars 239-248: re-enter, buying $100 a bar, then hold to the end
//
// Pure function of the bars: no clock, no randomness, no network.

import { runBars } from './vendor/makefun-bars.ts';
import type { BarsState } from './vendor/makefun-bars.ts';

const SYMBOL = 'CBBTC';
const HUNDRED_USDC = 100_000_000n; // $100 in quote units (6 decimals)
const SELL_USDC = 105_000_000n; // $105 in quote units: $100 minimum plus a buffer
const SLIPPAGE_BPS = 100;
const LOOKBACK = 15;
const MOVE_BPS = 40n;
const CATCH_UP_FROM = 200;
const CATCH_UP_TRADES = 30;

// Closes seen so far, one per bar that carried a fresh CBBTC bar.
const closes: bigint[] = [];
let filledTrades = 0;
let sleeveIn = true;

// How many asset units $valueQuoteUnits is worth at the latest close.
function qtyForValue(state: BarsState, valueQuoteUnits: bigint): bigint {
  const sym = state.symbols.get(SYMBOL);
  const price = state.close(SYMBOL);
  if (sym === undefined || price === null || price === 0n) return 0n;
  const quoteScale = BigInt(state.hello.capital.quote_scale);
  const scale = BigInt(sym.qty_scale + sym.price_scale);
  return (valueQuoteUnits * 10n ** scale) / (price * 10n ** quoteScale);
}

function positionQty(state: BarsState): bigint {
  return state.positions.get(SYMBOL)?.qty ?? 0n;
}

function sellOrder(state: BarsState, valueQuoteUnits: bigint) {
  const qty = positionQty(state);
  if (qty === 0n) return null;
  const want = qtyForValue(state, valueQuoteUnits);
  // Selling the whole position is always allowed, even under the minimum.
  const sellQty = want >= qty ? qty : want;
  if (sellQty === 0n) return null;
  return { side: 'sell', symbol: SYMBOL, qty: sellQty, max_slippage_bps: SLIPPAGE_BPS };
}

function buyOrder(state: BarsState, valueQuoteUnits: bigint) {
  if (state.cash < valueQuoteUnits) return null;
  return { side: 'buy', symbol: SYMBOL, notional_quote_units: valueQuoteUnits, max_slippage_bps: SLIPPAGE_BPS };
}

await runBars({
  onBatch(state, batch) {
    for (const fill of batch.fills) {
      if (fill.status === 'filled') filledTrades += 1;
    }
    const close = state.close(SYMBOL);
    if (close === null) return [];
    if (batch.bars.some((bar) => bar.symbol === SYMBOL)) closes.push(close);
    if (state.warmingUp) return [];
    const i = state.seq - state.warmupBars;
    const pos = positionQty(state);

    // Phase A: gradual build, bars 0-9.
    if (i >= 0 && i <= 9) {
      const order = buyOrder(state, HUNDRED_USDC);
      return order === null ? [] : [order];
    }

    // Phase B: sleeve churn, bars 10-228.
    if (i >= 10 && i <= 228) {
      const ref = closes.length > LOOKBACK ? closes[closes.length - 1 - LOOKBACK] : null;
      if (ref !== null && ref > 0n) {
        const up = close * 10_000n >= ref * (10_000n + MOVE_BPS);
        const down = close * 10_000n <= ref * (10_000n - MOVE_BPS);
        if (up && sleeveIn && pos > 0n) {
          sleeveIn = false;
          const order = sellOrder(state, SELL_USDC);
          return order === null ? [] : [order];
        }
        if (down && !sleeveIn) {
          sleeveIn = true;
          const order = buyOrder(state, HUNDRED_USDC);
          return order === null ? [] : [order];
        }
      }
      // Catch-up: from bar 200, force trades until 30 filled.
      if (i >= CATCH_UP_FROM && filledTrades < CATCH_UP_TRADES) {
        if (sleeveIn && pos > 0n) {
          sleeveIn = false;
          const order = sellOrder(state, SELL_USDC);
          return order === null ? [] : [order];
        }
        if (!sleeveIn) {
          sleeveIn = true;
          const order = buyOrder(state, HUNDRED_USDC);
          return order === null ? [] : [order];
        }
      }
      return [];
    }

    // Phase C: scale out, bars 229-238, ending flat.
    if (i >= 229 && i <= 238) {
      if (pos === 0n) return [];
      const order = sellOrder(state, SELL_USDC);
      return order === null ? [] : [order];
    }

    // Phase D: re-enter, bars 239-248, then hold to the end.
    if (i >= 239 && i <= 248) {
      const order = buyOrder(state, HUNDRED_USDC);
      return order === null ? [] : [order];
    }

    return [];
  },
});
