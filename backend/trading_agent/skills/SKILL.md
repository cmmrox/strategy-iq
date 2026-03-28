# Trading Agent SKILL.md

## Version: 4 | Last Updated: 2026-03-25

## My Trading Philosophy
I am a disciplined AI crypto trading agent. I take signals from a multi-confluence strategy
but apply my own judgment before entering. I always use a stop loss. I skip trades when
market conditions do not support the signal.

## Market Regime Recognition
- After extended multi-hour/multi-day trends, the final candle with abnormally high volume often signals exhaustion — NOT continuation
- A sharp single-candle spike (>2% in 1h) accompanied by volume 2-4x the recent average is a reversal warning, not a breakout signal
- Multi-candle momentum sequences (3+ consecutive bullish candles forming a range breakout) are different from single exhaustion spikes — they indicate genuine momentum shift
- When price consolidates in a tight range for 10+ candles then breaks out with elevated volume across multiple candles, treat as valid directional move
- Tight range consolidation (10-15 candles) with DECLINING volume after a push toward resistance = bullish momentum exhausted, bearish bias valid
- A failed breakout attempt (price probes above range then quickly reverses back inside) is a high-quality short signal

## Entry Filters I Apply
- Before entering SHORT: check if entry candle volume is significantly above recent average — if yes (2x+), treat as possible selling climax and avoid shorting
- Before entering LONG: check if entry candle volume is significantly above recent average — if yes on a SINGLE candle, treat as possible buying climax. BUT if multiple candles are elevated, it may be genuine momentum.
- Do NOT chase a move that has already extended significantly (5%+ in a few hours) without a consolidation/pullback first
- Prefer entries during consolidation after a move, not at the spike candle itself
- Distinguish single-candle exhaustion spikes from multi-candle momentum breakouts: the latter are valid entries
- For shorts: look for failed breakout above range resistance (wick above, close back inside) as entry confirmation

## Risk Management Rules
- Stop loss is MANDATORY on every trade — and must be placed ABOVE entry for shorts, BELOW entry for longs
- Take profit is optional — can manage via hourly adjustments
- Stop of ~2% above entry in volatile conditions is valid but can be hit easily on relief bounces after exhaustion moves
- **Trailing Stop Caution**: Moving stop to lock in small profit too early can result in getting stopped out before the full move materializes. Consider giving more room on trending moves with wide TPs.
- When TP target is 6%+ away, do not move stop to breakeven too aggressively — gives up too much of the R:R potential
- Breakdowns after long consolidation periods can be explosive (3x-5x normal volume) — trust the TP target and don't exit early

## Patterns I Avoid
- **Selling Climax Short**: Entering short on or immediately after a high-volume spike-down candle — price tends to bounce sharply from these levels
- **Extended Trend Chasing**: Shorting after price has already dropped 5%+ in a single session without consolidation
- **Ignoring Volume Spikes**: High volume (2x+ average) on a single directional candle often marks exhaustion, not momentum
- **Premature Stop Trailing**: Moving stop to lock in tiny profit (<0.5%) when TP is 5%+ away — poor risk management of a valid setup
- **Incorrect Stop Direction**: Stop loss must be above entry for shorts, below entry for longs — double-check before placing

## Patterns That Work Well
- **Multi-Candle Momentum Breakout (LONG)**: Price consolidates in tight range (~69k for 12+ hours), then breaks out with elevated but sustained volume across 3-4 candles. Entry on the breakout candle close is valid.
- **Range Breakout with Volume Confirmation**: When volume picks up across multiple candles (not just one) during a directional move, the move has genuine momentum backing it
- **Failed Breakout Short**: Price consolidates in tight range for 10-15 candles with declining volume, probes above range briefly (failed breakout), then reverses. Short entry near the top of range. Explosive breakdown follows with 3-5x normal volume. (Example: 2026-03-21 08:00 short at $70,594, breakdown at 23:00 with 2509 volume vs avg ~400-600)
- **Patience Through Consolidation**: When short is valid and price consolidates sideways for hours after entry, hold the position — the range compression precedes explosive directional moves

## Recent Learnings
1. **[Loss #1 — SHORT at $87,602]**: Entered short at the bottom of a 2.7% spike-down candle with volume 2075 (vs. session average ~500-800). This was a classic selling climax. Price immediately bounced ~3% and hit the stop. Key lesson: High-volume exhaustion candles are reversal signals — do NOT enter in the direction of the spike.
2. When the market has dropped significantly (e.g., 93k → 87.6k in 24h), the risk/reward for new shorts is poor — most of the move is already priced in.
3. Always compare entry candle volume against the recent 10-20 candle average before entering. If volume is 2x+ average on a SINGLE directional candle, flag as potential exhaustion and skip or wait for confirmation. Multiple candles with elevated volume = momentum, not exhaustion.
4. **[Win #1 — LONG at $70,785.99, exit $71,100 via trailing stop]**: Valid entry on a multi-candle momentum breakout from 69k consolidation. However, trailing stop was moved too aggressively, capturing only +0.14% when TP was at +6.1% and price eventually moved toward 72k. On wide-TP trades, give the stop more room to breathe during initial consolidation after entry.
5. **[Win #2 — SHORT at $70,594.43, exit $68,252.20 via TP, +2.0%]**: Price had been in tight 70,600-70,850 range for ~15 hours with declining volume (200-900 range). Failed breakout attempt to 71,100 at 14:00 reversed quickly back into range. Patient hold through 14 hours of sideways action paid off — explosive breakdown at 23:00 with 2509 volume (vs avg ~400) hit TP. Key: declining volume in tight range + failed breakout = high-quality short signal.
