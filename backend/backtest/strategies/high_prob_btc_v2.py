"""
Faithful Python translation of:
  "High Probability BTC Strategy - Multi-Confluence System v2.0"
  //@version=5 indicator(...)

Key differences from a naive ta-library translation:
  - ATR / DI± / ADX use Wilder's RMA (ewm alpha=1/N) — NOT SMA or standard EMA
  - Stochastic RSI uses ta.stoch(rsi, rsi, rsi, N) — NOT the standard StochRSI formula
  - Supertrend is implemented bar-by-bar (cannot be vectorised)
  - Signal deduplication replicates Pine Script's var bool lastSignalWas*
  - 4H HTF bias resampled from primary timeframe data
"""

# ──────────────────────────────────────────────────────────────────────────────
# Indicator helpers (matching Pine Script internals)
# ──────────────────────────────────────────────────────────────────────────────

_STRATEGY_CODE = '''
import pandas as pd
import numpy as np


# ── Wilder's RMA — matches Pine Script ta.rma() ───────────────────────────────
def _rma(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(alpha=1.0 / length, adjust=False).mean()


# ── Standard EMA — matches Pine Script ta.ema() ───────────────────────────────
def _ema(series: pd.Series, length: int) -> pd.Series:
    return series.ewm(span=length, adjust=False).mean()


# ── True Range / ATR — matches Pine Script ta.atr() ──────────────────────────
def _atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int) -> pd.Series:
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return _rma(tr, length)


# ── RSI — matches Pine Script ta.rsi() ───────────────────────────────────────
def _rsi(close: pd.Series, length: int) -> pd.Series:
    delta = close.diff()
    gain = _rma(delta.clip(lower=0), length)
    loss = _rma((-delta).clip(lower=0), length)
    rs = gain / (loss + 1e-12)
    return 100.0 - (100.0 / (1.0 + rs))


# ── ADX + DI± — matches Pine Script ta.dmi(length, length) ──────────────────
def _adx(high: pd.Series, low: pd.Series, close: pd.Series, length: int):
    prev_high  = high.shift(1)
    prev_low   = low.shift(1)
    up_move    = high  - prev_high
    down_move  = prev_low - low

    dm_p = pd.Series(
        np.where((up_move > down_move) & (up_move > 0), up_move, 0.0),
        index=close.index,
    )
    dm_m = pd.Series(
        np.where((down_move > up_move) & (down_move > 0), down_move, 0.0),
        index=close.index,
    )

    atr   = _atr(high, low, close, length)
    di_p  = 100.0 * _rma(dm_p, length) / (atr + 1e-12)
    di_m  = 100.0 * _rma(dm_m, length) / (atr + 1e-12)
    dx    = 100.0 * (di_p - di_m).abs() / (di_p + di_m + 1e-12)
    adx   = _rma(dx, length)
    return di_p, di_m, adx


# ── Supertrend — matches Pine Script ta.supertrend(factor, atrLen) ────────────
# direction: -1 = bullish (close > ST), +1 = bearish (close < ST)
def _supertrend(high: pd.Series, low: pd.Series, close: pd.Series,
                factor: float, atr_length: int):
    atr_s = _atr(high, low, close, atr_length)
    hl2   = (high + low) / 2.0

    raw_upper = (hl2 + factor * atr_s).values
    raw_lower = (hl2 - factor * atr_s).values
    c = close.values
    n = len(c)

    final_upper = np.copy(raw_upper)
    final_lower = np.copy(raw_lower)
    st_arr  = np.zeros(n)
    dir_arr = np.ones(n, dtype=np.int8)   # default bearish

    # Initialise
    st_arr[0]  = raw_upper[0]
    dir_arr[0] = 1

    for i in range(1, n):
        # Lower band: can only rise (ratchet up)
        final_lower[i] = (
            raw_lower[i]
            if raw_lower[i] > final_lower[i - 1] or c[i - 1] < final_lower[i - 1]
            else final_lower[i - 1]
        )
        # Upper band: can only fall (ratchet down)
        final_upper[i] = (
            raw_upper[i]
            if raw_upper[i] < final_upper[i - 1] or c[i - 1] > final_upper[i - 1]
            else final_upper[i - 1]
        )

        if st_arr[i - 1] == final_upper[i - 1]:   # was bearish
            if c[i] > final_upper[i]:
                dir_arr[i] = -1
                st_arr[i]  = final_lower[i]
            else:
                dir_arr[i] = 1
                st_arr[i]  = final_upper[i]
        else:                                       # was bullish
            if c[i] < final_lower[i]:
                dir_arr[i] = 1
                st_arr[i]  = final_upper[i]
            else:
                dir_arr[i] = -1
                st_arr[i]  = final_lower[i]

    return (
        pd.Series(st_arr,  index=close.index),
        pd.Series(dir_arr, index=close.index),
    )


# ── Crossover / crossunder helpers ────────────────────────────────────────────
def _xover(a: pd.Series, b) -> pd.Series:
    b_s = b.shift(1) if isinstance(b, pd.Series) else b
    return (a > b) & (a.shift(1) <= b_s)


def _xunder(a: pd.Series, b) -> pd.Series:
    b_s = b.shift(1) if isinstance(b, pd.Series) else b
    return (a < b) & (a.shift(1) >= b_s)


# ══════════════════════════════════════════════════════════════════════════════
# Main signal generator
# ══════════════════════════════════════════════════════════════════════════════
def generate_signals(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    """
    Faithful translation of High Probability BTC Strategy v2.0.
    All defaults match the Pine Script input() defaults.
    """
    df = df.copy()

    # ── Parameters (match Pine Script defaults exactly) ───────────────────────
    min_conf       = int(  params.get("confluence_required",   3   ))
    ema_fast_p     = int(  params.get("ema_fast",              21  ))
    ema_mid_p      = int(  params.get("ema_medium",            50  ))
    ema_slow_p     = int(  params.get("ema_slow",             200  ))
    atr_len        = int(  params.get("atr_length",            14  ))
    rsi_len        = int(  params.get("rsi_length",            14  ))
    rsi_ob         = float(params.get("rsi_overbought",        65  ))
    rsi_os         = float(params.get("rsi_oversold",          35  ))
    rsi_mid        = float(params.get("rsi_midline",           50  ))
    macd_f         = int(  params.get("macd_fast",             11  ))
    macd_s         = int(  params.get("macd_slow",             25  ))
    macd_sig_p     = int(  params.get("macd_signal",            8  ))
    adx_len        = int(  params.get("adx_length",            14  ))
    adx_thr        = float(params.get("adx_threshold",         25  ))
    st_factor      = float(params.get("st_factor",             3.0 ))
    st_atr         = int(  params.get("st_atr_len",            10  ))
    sk_len         = int(  params.get("stoch_length",          14  ))
    sk_smooth      = int(  params.get("stoch_smooth_k",         3  ))
    sd_smooth      = int(  params.get("stoch_smooth_d",         3  ))
    sk_os          = float(params.get("stoch_oversold",        20  ))
    sk_ob          = float(params.get("stoch_overbought",      80  ))
    vol_ma_len     = int(  params.get("vol_ma_length",         20  ))
    vol_mult       = float(params.get("vol_multiplier",         1.2))
    bb_len         = int(  params.get("bb_length",             20  ))
    bb_mult        = float(params.get("bb_mult",               2.0 ))
    sl_lookback    = int(  params.get("structure_lookback",    20  ))
    fib_lb         = int(  params.get("fib_lookback",          50  ))
    stop_mult      = float(params.get("stop_atr_multiplier",   2.5 ))
    rr_base        = float(params.get("take_profit_rr",        2.5 ))
    fib_tol        = float(params.get("fib_tolerance",         1.5 )) / 100.0
    htf_ema_len    = int(  params.get("htf_ema_length",       200  ))
    use_mtf        = bool( params.get("use_mtf_filter",       True ))
    use_adx        = bool( params.get("use_adx_filter",       True ))
    use_adap_sl    = bool( params.get("use_adaptive_stop",    True ))
    use_dyn_rr     = bool( params.get("use_dynamic_rr",       True ))
    use_vol_filter = bool( params.get("use_volume_filter",    True ))
    use_bb_sq      = bool( params.get("use_bb_squeeze",       True ))

    # ── OHLCV ─────────────────────────────────────────────────────────────────
    close  = df["close"]
    high   = df["high"]
    low    = df["low"]
    open_  = df["open"]
    volume = df["volume"]

    # ── ATR ───────────────────────────────────────────────────────────────────
    atr = _atr(high, low, close, atr_len)

    # ── EMAs ──────────────────────────────────────────────────────────────────
    ema21  = _ema(close, ema_fast_p)
    ema50  = _ema(close, ema_mid_p)
    ema200 = _ema(close, ema_slow_p)

    bull_ema = (ema21 > ema50) & (ema50 > ema200)
    bear_ema = (ema21 < ema50) & (ema50 < ema200)
    above200 = close > ema200
    below200 = close < ema200

    # ── HTF EMA200 (4H resampled from primary timeframe) ──────────────────────
    # Replicates: request.security(syminfo.tickerid, "240", ta.ema(close, 200))
    if use_mtf and isinstance(df.index, pd.DatetimeIndex):
        try:
            df_4h       = close.resample("4h").last().dropna()
            htf_ema200  = _ema(df_4h, htf_ema_len).reindex(df.index, method="ffill")
            htf_bull    = close > htf_ema200
            htf_bear    = close < htf_ema200
        except Exception:
            htf_bull = pd.Series(True, index=df.index)
            htf_bear = pd.Series(True, index=df.index)
    else:
        htf_bull = pd.Series(True, index=df.index)
        htf_bear = pd.Series(True, index=df.index)

    # ── RSI ───────────────────────────────────────────────────────────────────
    rsi = _rsi(close, rsi_len)

    rsi_os_bounce = _xover(rsi,  rsi_os)   # ta.crossover(rsi, rsiOversold)
    rsi_ob_drop   = _xunder(rsi, rsi_ob)   # ta.crossunder(rsi, rsiOverbought)
    rsi_bull_mom  = _xover(rsi,  rsi_mid)  # ta.crossover(rsi, rsiMidline)
    rsi_bear_mom  = _xunder(rsi, rsi_mid)  # ta.crossunder(rsi, rsiMidline)

    # ── Stochastic RSI ────────────────────────────────────────────────────────
    # Pine Script: ta.stoch(rsi, rsi, rsi, length) — stoch of RSI values
    # NOT the standard StochRSI formula
    rsi_min  = rsi.rolling(sk_len).min()
    rsi_max  = rsi.rolling(sk_len).max()
    stoch_raw = 100.0 * (rsi - rsi_min) / (rsi_max - rsi_min + 1e-12)
    stoch_k   = _ema(stoch_raw, sk_smooth)   # Pine: ta.ema(stochRaw, smoothK)
    stoch_d   = _ema(stoch_k,   sd_smooth)   # Pine: ta.ema(stochK, smoothD)

    sk_os_bounce = _xover(stoch_k,  sk_os)
    sk_ob_drop   = _xunder(stoch_k, sk_ob)

    # ── MACD ──────────────────────────────────────────────────────────────────
    macd_line   = _ema(close, macd_f) - _ema(close, macd_s)
    signal_line = _ema(macd_line, macd_sig_p)

    macd_bull_x = _xover(macd_line,  signal_line)
    macd_bear_x = _xunder(macd_line, signal_line)
    macd_below0 = macd_line < 0
    macd_above0 = macd_line > 0

    # ── ADX ───────────────────────────────────────────────────────────────────
    _, _, adx = _adx(high, low, close, adx_len)
    strong_trend = adx > adx_thr

    # ── Supertrend ────────────────────────────────────────────────────────────
    # Pine: [supertrend, stDirection] = ta.supertrend(stFactor, stATRLen)
    # direction: -1 = bullish, +1 = bearish
    st_val, st_dir = _supertrend(high, low, close, st_factor, st_atr)

    st_bull      = st_dir < 0
    st_bear      = st_dir > 0
    prev_dir     = st_dir.shift(1).fillna(1)
    st_flip_bull = (st_dir < 0) & (prev_dir >= 0)   # supertrendFlipBull
    st_flip_bear = (st_dir > 0) & (prev_dir <= 0)   # supertrendFlipBear

    # ── Volume ────────────────────────────────────────────────────────────────
    vol_ma    = volume.rolling(vol_ma_len).mean()
    high_vol  = volume > vol_ma * vol_mult
    vol_trend = volume.rolling(5).mean() > volume.rolling(20).mean()

    # ── Bollinger Bands + Squeeze ─────────────────────────────────────────────
    bb_basis    = close.rolling(bb_len).mean()
    bb_dev      = close.rolling(bb_len).std(ddof=0)
    bb_upper    = bb_basis + bb_mult * bb_dev
    bb_lower    = bb_basis - bb_mult * bb_dev
    bb_width    = (bb_upper - bb_lower) / (bb_basis + 1e-12)
    bb_w_ma     = bb_width.rolling(50).mean()
    bb_squeeze  = bb_width < bb_w_ma * 0.85
    bb_expanding= (bb_width > bb_width.shift(1)) & (bb_width.shift(1) > bb_width.shift(2))
    bb_sq_exit  = (~bb_squeeze) & bb_squeeze.shift(1).fillna(False)

    # ── Fibonacci (rolling swing high/low over fibLookback bars) ──────────────
    sw_high = high.rolling(fib_lb).max()
    sw_low  = low.rolling(fib_lb).min()
    fib_rng = sw_high - sw_low

    fib618  = sw_high - fib_rng * 0.618
    fib500  = sw_high - fib_rng * 0.500
    fib786  = sw_high - fib_rng * 0.786

    near618 = (close - fib618).abs() < close * fib_tol
    near500 = (close - fib500).abs() < close * fib_tol
    in_gold = (close >= fib786) & (close <= fib618)

    fb618   = sw_low + fib_rng * 0.618
    fb786   = sw_low + fib_rng * 0.786
    near_fb = (close - fb618).abs() < close * fib_tol
    in_bgold= (close >= fb618) & (close <= fb786)

    # ── Candle type ───────────────────────────────────────────────────────────
    bull_c = close > open_    # bullishCandle
    bear_c = close < open_    # bearishCandle

    # ── Smart Money Concepts ──────────────────────────────────────────────────
    hh_roll  = high.rolling(sl_lookback).max()
    ll_roll  = low.rolling(sl_lookback).min()

    # ta.crossover(high, highestHigh[1]) — high breaks prior period max
    bull_bos = _xover(high, hh_roll.shift(1))
    bear_bos = _xunder(low, ll_roll.shift(1))

    strong_bull = ((close - open_) > atr * 1.5) & bull_c
    strong_bear = ((open_ - close) > atr * 1.5) & bear_c

    # bullishOB_raw = bearishCandle[1] and strongBullMove (current)
    bull_ob  = bear_c.shift(1).fillna(False) & strong_bull
    bear_ob  = bull_c.shift(1).fillna(False) & strong_bear

    hh = (high > high.shift(1)) & (high > high.shift(2))
    hl = (low  > low.shift(1))  & (low  > low.shift(2))
    lh = (high < high.shift(1)) & (high < high.shift(2))
    ll = (low  < low.shift(1))  & (low  < low.shift(2))

    up_struct = hh & hl
    dn_struct = lh & ll

    # Support / Resistance — Pine Script pivot confirmation semantics
    # ta.pivothigh(high, 5, 5) returns a value at bar N when bar N-5 is the
    # actual pivot high (confirmed once 5 bars to the right exist).
    # So not na(pivotHigh) is True at bar N when bar N-5 was a pivot high.
    # We detect the pivot bar first (11-bar centered window), then shift +5
    # so the confirmation fires 5 bars after the pivot — matching Pine Script.
    ph_raw = high == high.rolling(11, center=True, min_periods=1).max()
    pl_raw = low  == low.rolling(11,  center=True, min_periods=1).min()
    ph = ph_raw.shift(5).fillna(False)   # confirmed 5 bars after pivot ← Pine Script
    pl = pl_raw.shift(5).fillna(False)

    near_res = ph | (high >= high.rolling(20).max() * 0.99)
    near_sup = pl | (low  <= low.rolling(20).min()  * 1.01)

    # ══════════════════════════════════════════════════════════════════════════
    # 6 PILLARS
    # ══════════════════════════════════════════════════════════════════════════

    # Pillar 1 — Volume + S&R + BB Squeeze
    # bbVolumeFilter = not useBBSqueeze or bbExpanding or bbSqueezeExit
    if use_bb_sq:
        bb_vol_filter = bb_expanding | bb_sq_exit
    else:
        bb_vol_filter = pd.Series(True, index=df.index)

    p1_bull = near_sup & (high_vol | vol_trend) & bull_c & bb_vol_filter
    p1_bear = near_res & (high_vol | vol_trend) & bear_c & bb_vol_filter

    # Pillar 2 — EMA Ribbon + ADX
    adx_ok = strong_trend if use_adx else pd.Series(True, index=df.index)

    p2_bull = above200 & bull_ema & _xover(close, ema21)  & adx_ok
    p2_bear = below200 & bear_ema & _xunder(close, ema21) & adx_ok

    # Pillar 3 — Fibonacci + Stochastic RSI (no MACD — fixed double-count)
    fib_bull_zone = near618 | near500 | in_gold
    fib_bear_zone = near_fb  | in_bgold

    p3_bull = fib_bull_zone & sk_os_bounce & bull_c
    p3_bear = fib_bear_zone & sk_ob_drop   & bear_c

    # Pillar 4 — MACD + RSI
    # rsiOversoldBounce[1] → crossover happened on the PREVIOUS bar
    p4_bull = (above200
               & rsi_os_bounce.shift(1).fillna(False)
               & rsi_bull_mom
               & macd_bull_x
               & macd_below0)

    p4_bear = (below200
               & rsi_ob_drop.shift(1).fillna(False)
               & rsi_bear_mom
               & macd_bear_x
               & macd_above0)

    # Pillar 5 — Smart Money Concepts
    smc_bull = bull_bos | bull_ob
    smc_bear = bear_bos | bear_ob

    p5_bull = smc_bull & up_struct & bull_c
    p5_bear = smc_bear & dn_struct & bear_c

    # Pillar 6 — Supertrend
    # stFlipOrContinueBull = supertrendFlipBull or (bullishCandle and close > supertrend)
    st_cont_bull = st_flip_bull | (bull_c & (close > st_val))
    st_cont_bear = st_flip_bear | (bear_c & (close < st_val))

    p6_bull = st_bull & st_cont_bull
    p6_bear = st_bear & st_cont_bear

    # ── Confluence score ──────────────────────────────────────────────────────
    bull_score = (p1_bull.astype(int) + p2_bull.astype(int) + p3_bull.astype(int)
                  + p4_bull.astype(int) + p5_bull.astype(int) + p6_bull.astype(int))

    bear_score = (p1_bear.astype(int) + p2_bear.astype(int) + p3_bear.astype(int)
                  + p4_bear.astype(int) + p5_bear.astype(int) + p6_bear.astype(int))

    # ── Volume gate ───────────────────────────────────────────────────────────
    if use_vol_filter:
        vol_gate = high_vol | vol_trend
    else:
        vol_gate = pd.Series(True, index=df.index)

    # ── Raw signals ───────────────────────────────────────────────────────────
    # buySignal  = bullishCount >= confluenceRequired and volumeConfirmed
    #              and not bearishCandle and mtfBuyAllowed
    raw_buy  = (bull_score >= min_conf) & vol_gate & (~bear_c) & htf_bull
    raw_sell = (bear_score >= min_conf) & vol_gate & (~bull_c) & htf_bear

    # ── Deduplication — replicates Pine Script var bool lastSignalWas* ────────
    # cleanBuySignal  = buySignal  and not lastSignalWasBuy[1]
    # cleanSellSignal = sellSignal and not lastSignalWasSell[1]
    # State is updated from raw signals (not clean), like Pine Script.
    buy_arr  = raw_buy.values
    sell_arr = raw_sell.values
    sig      = np.zeros(len(df), dtype=np.int8)
    last_buy  = False
    last_sell = False

    for i in range(len(df)):
        clean_b = bool(buy_arr[i])  and (not last_buy)
        clean_s = bool(sell_arr[i]) and (not last_sell)

        if clean_b:
            sig[i] = 1
        elif clean_s:
            sig[i] = -1

        # State updated from RAW signal (Pine Script behaviour)
        if buy_arr[i]:
            last_buy  = True
            last_sell = False
        if sell_arr[i]:
            last_buy  = False
            last_sell = True

    signal = pd.Series(sig, index=df.index)

    # ── Risk: adaptive SL multiplier (ADX-based) ─────────────────────────────
    # strongTrend ? stopATRMultiplier : stopATRMultiplier + 0.5
    if use_adap_sl:
        adaptive_mult = np.where(strong_trend.values, stop_mult, stop_mult + 0.5)
    else:
        adaptive_mult = np.full(len(df), stop_mult)

    stop_dist = atr * pd.Series(adaptive_mult, index=df.index)

    # ── Dynamic R:R (ADX-based) ───────────────────────────────────────────────
    if use_dyn_rr:
        final_rr = pd.Series(
            np.select(
                [adx.values > 40, adx.values < 20],
                [rr_base + 0.5,   np.maximum(rr_base - 0.5, 1.5)],
                default=rr_base,
            ),
            index=df.index,
        )
    else:
        final_rr = pd.Series(rr_base, index=df.index)

    # ── SL / TP price levels ──────────────────────────────────────────────────
    sl = pd.Series(np.nan, index=df.index)
    tp = pd.Series(np.nan, index=df.index)

    buy_mask  = signal == 1
    sell_mask = signal == -1

    sl[buy_mask]  = close[buy_mask]  - stop_dist[buy_mask]
    tp[buy_mask]  = close[buy_mask]  + stop_dist[buy_mask] * final_rr[buy_mask]
    sl[sell_mask] = close[sell_mask] + stop_dist[sell_mask]
    tp[sell_mask] = close[sell_mask] - stop_dist[sell_mask] * final_rr[sell_mask]

    df["signal"]      = signal
    df["stop_loss"]   = sl
    df["take_profit"] = tp
    return df
'''

# Unique fingerprint present in the Pine Script title line
DETECTION_TITLE = "High Probability BTC Strategy - Multi-Confluence System v2.0"

STRATEGY_METADATA = {
    "summary": (
        "6-pillar multi-confluence BTC strategy v2.0. "
        "Combines Volume/S&R/BB-Squeeze, EMA Ribbon+ADX, Fibonacci+Stoch-RSI, "
        "MACD+RSI, Smart Money Concepts and Supertrend. "
        "Requires ≥3 pillars to agree, confirmed by volume and a 4H EMA-200 bias filter. "
        "ATR-based adaptive SL and dynamic R:R driven by ADX strength."
    ),
    "pillars": [
        "Volume + S&R + Bollinger Band Squeeze (Pillar 1)",
        "EMA Ribbon 21/50/200 + ADX (Pillar 2)",
        "Fibonacci Golden Zone + Stochastic RSI (Pillar 3)",
        "MACD + RSI dual momentum (Pillar 4)",
        "Smart Money Concepts – BoS + Order Blocks (Pillar 5)",
        "Supertrend ATR 10/3 (Pillar 6)",
    ],
    "parameters": {
        "confluence_required":  "3",
        "ema_fast":             "21",
        "ema_medium":           "50",
        "ema_slow":             "200",
        "atr_length":           "14",
        "rsi_length":           "14",
        "rsi_overbought":       "65",
        "rsi_oversold":         "35",
        "rsi_midline":          "50",
        "macd_fast":            "11",
        "macd_slow":            "25",
        "macd_signal":          "8",
        "adx_length":           "14",
        "adx_threshold":        "25",
        "st_factor":            "3.0",
        "st_atr_len":           "10",
        "stoch_length":         "14",
        "stoch_smooth_k":       "3",
        "stoch_smooth_d":       "3",
        "stoch_oversold":       "20",
        "stoch_overbought":     "80",
        "vol_ma_length":        "20",
        "vol_multiplier":       "1.2",
        "bb_length":            "20",
        "bb_mult":              "2.0",
        "structure_lookback":   "20",
        "fib_lookback":         "50",
        "stop_atr_multiplier":  "2.5",
        "take_profit_rr":       "2.5",
        "fib_tolerance":        "1.5",
        "htf_ema_length":       "200",
        "use_mtf_filter":       "true",
        "use_adx_filter":       "true",
        "use_adaptive_stop":    "true",
        "use_dynamic_rr":       "true",
        "use_volume_filter":    "true",
        "use_bb_squeeze":       "true",
    },
    "python_code": _STRATEGY_CODE,
}


def is_this_script(pine_script: str) -> bool:
    """Return True when the pasted Pine Script matches this strategy."""
    return DETECTION_TITLE in pine_script
