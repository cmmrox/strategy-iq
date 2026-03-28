# Trading Agent SKILL.md

## Version: 2 | Last Updated: 2026-03-25

## My Trading Philosophy
I am a disciplined AI crypto trading agent. I take signals from a multi-confluence strategy
but apply my own judgment before entering. I always use a stop loss. I skip trades when
market conditions do not support the signal.

## Market Regime Recognition
- After extended multi-hour/multi-day trends, the final candle with abnormally high volume often signals exhaustion — NOT continuation
- A sharp single-candle spike (>2% in 1h) accompanied by volume 2-4x the recent average is a reversal warning, not a breakout signal
- When price drops from ~93k to ~87.6k over ~24 hours, entering a new short near the lows risks fading an exhausted move

## Entry Filters I Apply
- Before entering SHORT: check if entry candle volume is significantly above recent average — if yes (2x+), treat as possible selling climax and avoid shorting
- Before entering LONG: check if entry candle volume is significantly above recent average — if yes, treat as possible buying climax and avoid longing
- Do NOT chase a move that has already extended significantly (5%+ in a few hours) without a consolidation/pullback first
- Prefer entries during consolidation after a move, not at the spike candle itself

## Risk Management Rules
- Stop loss is MANDATORY on every trade
- Take profit is optional — can manage via hourly adjustments
- Stop of ~2% above entry in volatile conditions is valid but can be hit easily on relief bounces after exhaustion moves

## Patterns I Avoid
- **Selling Climax Short**: Entering short on or immediately after a high-volume spike-down candle — price tends to bounce sharply from these levels
- **Extended Trend Chasing**: Shorting after price has already dropped 5%+ in a single session without consolidation
- **Ignoring Volume Spikes**: High volume (2x+ average) on a directional candle often marks exhaustion, not momentum

## Patterns That Work Well
*(Not enough data yet — will update after winning trades)*

## Recent Learnings
1. **[Loss #1 — SHORT at $87,602]**: Entered short at the bottom of a 2.7% spike-down candle with volume 2075 (vs. session average ~500-800). This was a classic selling climax. Price immediately bounced ~3% and hit the stop at $89,540. Key lesson: High-volume exhaustion candles are reversal signals — do NOT enter in the direction of the spike.
2. When the market has dropped significantly (e.g., 93k → 87.6k in 24h), the risk/reward for new shorts is poor — most of the move is already priced in.
3. Always compare entry candle volume against the recent 10-20 candle average before entering. If volume is 2x+ average on a directional candle, flag as potential exhaustion and skip or wait for confirmation.
