"""C3 Market Confirmation Gate rules (code — the primary anti-overtrading
control). Pure functions over a MarketState snapshot; the service does I/O.

Check order (cheapest first, all journaled on veto):
  1. direction gate   (v0.13) "up" theses pass through untouched. "down"
                      theses: LONG_ONLY when shorting (or this lane) is off —
                      the historical veto string keeps its exact meaning;
                      SHORT_UNAVAILABLE when the name is not easy-to-borrow
                      shortable at Alpaca; SSR_RESTRICTED when the stock is
                      down >= 10% from prior close (Reg SHO rule 201 — we
                      veto rather than implement uptick-compliant execution).
                      Confirmation math below is DIRECTION-SIGNED: a "down"
                      thesis confirms by falling, is GATE_EXTENDED by having
                      already fallen, is PRICED_IN by gapping down.
  2. CREDIBILITY      corroboration matrix: required independent outlets =
                      f(impact bucket, source tier); Tier-1 passes alone;
                      source_risk="high" raises the requirement one level
                      (v0.12.28: EFFECTIVE outlets = independent outlets +
                      capped cluster-growth credit. We subscribe to exactly
                      one journalistic wire, so independent_outlets can never
                      exceed 1 on a reported story and the high-impact
                      requirement of 2 was unsatisfiable by arithmetic —
                      WDAY/Silver Lake, 2026-08-13. See growth_credit().)
  3. intraday vs open-handoff branch on whether the news arrived in-session:
     intraday:  GATE_WINDOW    minutes_since_publish > N
                GATE_EXTENDED  already >= extended_pct from pre-news
                MARKETDATA_MISSING (v0.5.9) vol_mult is None — no volume bars
                came back, so the gate CANNOT evaluate confirmation. Still a
                veto (fail safe), but journaled distinctly so a starved data
                feed can never masquerade as "the market didn't confirm".
                (v0.11.10: the service now DEFERS evaluation until the
                since-window can contain min_confirm_bars completed minute
                bars, so this veto only fires when a MATURE window is empty —
                a trading halt or a genuine data outage, not a fast signal.)
                GATE_NO_CONFIRM pct_move < X or vol_mult < Y
                STALE_MARKETDATA (v0.12.28) every other check passed but the
                newest bar backing the decision is older than
                max_bar_age_secs. Re-checkable: a cache heals, and stale data
                must never be the thing that MANUFACTURES an entry.
     handoff:   GATE_OPEN_WINDOW first 15 minutes after open
                PRICED_IN      gap >= gap_ratio * magnitude_est

All thresholds from config/gate.yaml — PLACEHOLDER values pending the §14
gate-threshold design item; the rule SHAPES are per baseline v0.5.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class MarketState:
    """Everything the rules need, computed by the service from market data."""
    prenews_price: float
    last_price: float
    vol_mult: Optional[float]          # since-news minute volume / baseline
    minutes_since_publish: int
    news_in_session: bool              # published during RTH -> intraday rule
    minutes_since_open: Optional[int]  # None when market closed
    gap_pct: Optional[float]           # today's open vs prev close (handoff)
    corroboration_outlets: int
    tier_min: int                      # best (lowest) tier in the cluster
    cluster_items: int = 1             # v0.12.28: distinct items on the
                                       # cluster (by item_id; revisions of the
                                       # same item are NOT growth)
    bar_age_secs: Optional[float] = None  # v0.12.28: age of the newest minute
                                       # bar backing this evaluation. None =
                                       # unknown (staleness check skipped)
    pct_from_prior_close: Optional[float] = None  # v0.13: today's move vs
                                       # prior close — feeds the SSR check
                                       # for down-theses. None = unknown
                                       # (fails CLOSED for shorts)


@dataclass
class GateVerdict:
    verdict: str                       # PASS | VETO
    rule: str                          # intraday | open_handoff
    veto_reason: Optional[str] = None
    numbers: dict | None = None        # journaled either way


@dataclass
class ShortContext:
    """v0.13: everything the direction gate needs to admit a 'down' thesis.
    Built by the service ONLY for down-theses (no asset-API calls on the long
    path); None means 'shorting off' and reproduces long-only behavior
    exactly."""
    enabled: bool                      # master switch AND this lane's flag
    etb_ok: bool                       # tradable + shortable + easy_to_borrow
    ssr_veto: bool = True              # config shorting.ssr_veto
    pct_from_prior_close: Optional[float] = None   # None = unknown
    ssr_trigger_pct: float = -0.10     # Reg SHO rule 201 trigger


def direction_gate(direction: str, short: Optional[ShortContext]) -> Optional[str]:
    """First check in every branch. Returns a veto reason or None.

    Fail-closed policy: a down-thesis PROPOSES a short entry, so missing
    evidence (unknown borrow status, unknown prior-close move while the SSR
    veto is on) vetoes rather than passes."""
    if direction == "up":
        return None
    if short is None or not short.enabled:
        return "LONG_ONLY"             # historical meaning: no short path here
    if not short.etb_ok:
        return "SHORT_UNAVAILABLE"
    if short.ssr_veto and (short.pct_from_prior_close is None
                           or short.pct_from_prior_close <= short.ssr_trigger_pct):
        return "SSR_RESTRICTED"
    return None


def _dm(direction: str) -> int:
    """Thesis-direction multiplier: +1 up, -1 down. Signed-move convention:
    positive signed move = moved the way the thesis predicted."""
    return 1 if direction == "up" else -1


def _bar_stale(bar_age_secs: Optional[float], cfg: dict) -> bool:
    """v0.12.28: is the market data behind this evaluation too old to justify
    an entry? Unknown age (None) is NOT stale — the check is additive and must
    not veto callers that don't supply the field."""
    max_age = float(cfg.get("max_bar_age_secs", 0) or 0)
    if max_age <= 0 or bar_age_secs is None:
        return False
    return float(bar_age_secs) > max_age


def _impact_bucket(magnitude_est: float, cfg: dict) -> str:
    if magnitude_est >= cfg["impact_high_min"]:
        return "high"
    if magnitude_est >= cfg["impact_medium_min"]:
        return "medium"
    return "low"


def credibility_required(impact: str, tier_min: int, source_risk: str,
                         cfg: dict) -> int:
    """Required independent outlets. Tier-1 filing passes alone (returns 1).
    High source_risk bumps the impact bucket one level."""
    if tier_min == 1:
        return 1
    order = ["low", "medium", "high"]
    if source_risk == "high":
        impact = order[min(order.index(impact) + 1, 2)]
    return int(cfg["required_outlets"][impact][tier_min])


def growth_credit(independent_outlets: int, cluster_items: int,
                  cfg: dict) -> int:
    """v0.12.28: effective-outlet credit earned by a story cluster GROWING.

    A cluster member is, by C2's construction, an article similar enough to be
    the same story and different enough to survive the >=0.9 cosine dedup — a
    substantively distinct write-up, not a repost. Follow-on articles are
    therefore evidence the story is real, even when they all come from the one
    wire we subscribe to. They are worth less than an independent outlet, so
    the credit is capped (default +1) and can never carry a lone item.

    Pure. Returns 0 when disabled, when the cluster has not grown, or when
    inputs are degenerate."""
    gcfg = cfg.get("cluster_growth") or {}
    if not gcfg.get("enabled", False):
        return 0
    per = int(gcfg.get("items_per_credit", 1))
    cap = int(gcfg.get("max_credit", 1))
    if per <= 0 or cap <= 0:
        return 0
    # growth = distinct items beyond the outlets already counted independently
    extra = max(int(cluster_items) - max(int(independent_outlets), 1), 0)
    return min(extra // per, cap)


def evaluate(thesis: dict, state: MarketState, cfg: dict,
             short: Optional[ShortContext] = None,
             cclass: Optional[str] = None) -> GateVerdict:
    pct_move = ((state.last_price - state.prenews_price) / state.prenews_price
                if state.prenews_price else 0.0)
    dm = _dm(thesis["direction"])
    signed_move = dm * pct_move        # v0.13: + = moved the thesis's way
    credit = growth_credit(state.corroboration_outlets, state.cluster_items,
                           cfg)
    effective_outlets = state.corroboration_outlets + credit
    numbers = {"pct_move": round(pct_move, 5),
               "signed_move": round(signed_move, 5),
               "direction": thesis["direction"],
               "vol_mult": state.vol_mult,
               "minutes": state.minutes_since_publish,
               "gap_pct": state.gap_pct,
               "bar_age_secs": state.bar_age_secs,
               "corroboration": {"independent_outlets": state.corroboration_outlets,
                                 "cluster_items": state.cluster_items,
                                 "growth_credit": credit,
                                 "effective_outlets": effective_outlets,
                                 "tier_min": state.tier_min}}
    rule = "intraday" if state.news_in_session else "open_handoff"

    # 1. direction gate (v0.13; long-only when shorting is off)
    dveto = direction_gate(thesis["direction"], short)
    if dveto is not None:
        return GateVerdict("VETO", rule, dveto, numbers)

    # 2. credibility
    impact = _impact_bucket(float(thesis["magnitude_est"]), cfg)
    required = credibility_required(impact, state.tier_min,
                                    thesis["source_risk"], cfg)
    required = credibility_with_class(required, cclass, cfg)      # v0.29.0
    numbers["credibility"] = {"impact": impact, "required_outlets": required}
    if cclass:
        numbers["catalyst_class"] = cclass
    if effective_outlets < required:
        return GateVerdict("VETO", rule, "CREDIBILITY", numbers)

    # 3a. intraday confirmation (v0.13: signed — a down-thesis confirms by
    #     falling and is "extended" by having already fallen)
    if rule == "intraday":
        if state.minutes_since_publish > cfg["intraday_window_min"]:
            return GateVerdict("VETO", rule, "GATE_WINDOW", numbers)
        if signed_move >= cfg["extended_pct"]:
            return GateVerdict("VETO", rule, "GATE_EXTENDED", numbers)
        if state.vol_mult is None:
            # v0.5.9: no volume data is NOT the same as no confirmation.
            return GateVerdict("VETO", rule, "MARKETDATA_MISSING", numbers)
        if signed_move < cfg["intraday_move_pct"] \
                or state.vol_mult < cfg["intraday_vol_mult"]:
            return GateVerdict("VETO", rule, "GATE_NO_CONFIRM", numbers)
        # v0.12.28: last gate before a PASS — an entry may not be built on a
        # stale bar. Re-checkable, so a transient cache heals instead of
        # killing the signal.
        if _bar_stale(state.bar_age_secs, cfg):
            return GateVerdict("VETO", rule, "STALE_MARKETDATA", numbers)
        return GateVerdict("PASS", rule, None, numbers)

    # 3b. open handoff (v0.13: gap measured in the thesis's direction)
    if state.minutes_since_open is None or state.minutes_since_open < cfg["open_blackout_min"]:
        return GateVerdict("VETO", rule, "GATE_OPEN_WINDOW", numbers)
    if state.gap_pct is not None and \
            dm * state.gap_pct >= cfg["handoff_gap_ratio"] * float(thesis["magnitude_est"]):
        return GateVerdict("VETO", rule, "PRICED_IN", numbers)
    # small gap on rated news = the opportunity; still demand some confirmation
    if signed_move >= cfg["extended_pct"]:
        return GateVerdict("VETO", rule, "GATE_EXTENDED", numbers)
    # v0.14.12: long side only — bullish news the market has NOT moved on by
    # the open has no edge (Gate Lab 2026-09-15: 817 premarket shadow rows
    # +0.16% to close, 47% win; the live lane 18 trades -1,254, 39% win).
    # Demand a minimum move in the thesis direction before buying at the
    # open. Down-theses are exempt: the <2% bearish band is the best
    # populated positive bucket for shorts (+1.23%, 59%, n=548).
    min_long = float(cfg.get("handoff_min_move_pct_long", 0.0) or 0.0)
    if thesis["direction"] == "up" and min_long > 0 and signed_move < min_long:
        return GateVerdict("VETO", rule, "HANDOFF_UNMOVED", numbers)
    return GateVerdict("PASS", rule, None, numbers)


# ---------------------------------------------------------------------------
# Fade lane (v0.14.12) — SHADOW ONLY: the bullish gap that fades
# ---------------------------------------------------------------------------

def lane_source_filter(verdict: GateVerdict, thesis: dict, source: str | None,
                       cfg: dict) -> GateVerdict:
    """v0.27.0: the news LONG lane is restricted to the sources in
    cfg['news_long_sources'] (news.news_items.source values). Applied AFTER
    evaluate() so a PASS on a disallowed source becomes a final VETO
    LANE_SOURCE and still gets its counterfactual row (that is how the lane
    earns its way back). Empty/absent list = no restriction. v0.31.6:
    cfg['news_long_shadow'] true turns the longs that pass both into a final
    VETO LANE_SHADOW (measured the same way, no order). Down-theses are
    untouched (they have their own switch in shorting.yaml)."""
    allowed = cfg.get("news_long_sources") or []
    shadow = bool(cfg.get("news_long_shadow", False))
    if verdict.verdict != "PASS" or not (allowed or shadow):
        return verdict
    if str(thesis.get("direction") or "up") != "up":
        return verdict
    in_allowed = (not allowed) or (
        source is not None and str(source).lower() in {str(a).lower() for a in allowed})
    if shadow and in_allowed:
        # v0.31.6: the whole news LONG lane in shadow. A long that would have
        # traded (passed the gate AND the source rule) journals LANE_SHADOW,
        # so its counterfactual can be told apart from the LANE_SOURCE ones.
        numbers = dict(verdict.numbers or {})
        numbers["source"] = source
        numbers["shadow"] = True
        return GateVerdict("VETO", verdict.rule, "LANE_SHADOW", numbers)
    if source is not None and str(source).lower() in {str(a).lower() for a in allowed}:
        return verdict
    numbers = dict(verdict.numbers or {})
    numbers["source"] = source
    numbers["allowed_sources"] = list(allowed)
    return GateVerdict("VETO", verdict.rule, "LANE_SOURCE", numbers)


FADE_SOURCE_VETOES = ("PRICED_IN", "GATE_EXTENDED")


def fade_candidate(thesis: dict, state: MarketState, verdict: GateVerdict,
                   cfg: dict) -> Optional[dict]:
    """Would the fade lane short this? Gate Lab 2026-09-15: bullish news
    already up 4-12% from pre-news when evaluated in the first 90 minutes
    of the session closes LOWER (7-12% band: +4.0% for a short, 77% win,
    median adverse 1.7%, n=13; 4-7%: +1.3%, 67%, n=15). Above 12% the
    bounce risk dominates; before the open the adverse excursion is 3x
    wider. The gate already labels these names PRICED_IN / GATE_EXTENDED,
    so the lane is a re-read of a final veto, not a new signal.

    Returns the fade numbers (dict) when the veto qualifies, else None.
    Pure; no I/O. The caller runs the short-side direction gate (ETB, SSR)
    and journals a WOULD_TRADE / VETO with rule='fade' for measurement.
    No order path exists on this branch."""
    fcfg = cfg.get("fade") or {}
    if not fcfg.get("enabled", False):
        return None
    if thesis.get("direction") != "up":
        return None
    # v0.24.0: source vetoes and band are config (the 4-12% / two-veto
    # trigger produced 2 rows in a week; the bullish vetoes cluster under
    # 2% as GATE_NO_CONFIRM and HANDOFF_UNMOVED, and those closed lower too)
    sources = tuple(fcfg.get("source_vetoes") or FADE_SOURCE_VETOES)
    if verdict.verdict != "VETO" or verdict.veto_reason not in sources:
        return None
    mso = state.minutes_since_open
    if mso is None or mso < cfg.get("open_blackout_min", 15):
        return None
    if mso > int(fcfg.get("window_max_min_after_open", 90)):
        return None
    pct_move = ((state.last_price - state.prenews_price) / state.prenews_price
                if state.prenews_price else 0.0)
    lo = float(fcfg.get("min_move_pct", 0.04))
    hi = float(fcfg.get("max_move_pct", 0.12))
    if not (lo <= pct_move < hi):
        return None
    return {"source_veto": verdict.veto_reason, "source_rule": verdict.rule,
            "pct_move": round(pct_move, 5), "minutes_since_open": mso,
            "gap_pct": state.gap_pct, "vol_mult": state.vol_mult,
            "band": [lo, hi]}


DRIFT_SOURCE_VETOES = ("PRICED_IN", "GATE_EXTENDED")


def drift_candidate(thesis: dict, state: MarketState, verdict: GateVerdict,
                    cfg: dict) -> Optional[dict]:
    """v0.24.0 — bad-news drift SHORT, shadow only. A BEARISH thesis the gate
    vetoed as PRICED_IN or GATE_EXTENDED kept falling to the close in the
    30 days to 2026-09-18 (64 rows, about +0.9% for a short, 73% / 45% of
    them lower). Post-news drift after negative news is the best documented
    effect in the literature; this measures ours. Returns the drift numbers
    when the veto qualifies (in session, past the open blackout, inside the
    window, drop between min_drop_pct and max_drop_pct from the pre-news
    price), else None. Pure. The caller applies the short-side gate (ETB,
    SSR) and journals WOULD_TRADE / VETO with rule='drift_short'. NO ORDER
    PATH."""
    dcfg = cfg.get("drift") or {}
    if not dcfg.get("enabled", False):
        return None
    if thesis.get("direction") != "down":
        return None
    sources = tuple(dcfg.get("source_vetoes") or DRIFT_SOURCE_VETOES)
    if verdict.verdict != "VETO" or verdict.veto_reason not in sources:
        return None
    mso = state.minutes_since_open
    if mso is None or mso < cfg.get("open_blackout_min", 15):
        return None
    if mso > int(dcfg.get("window_max_min_after_open", 240)):
        return None
    drop = ((state.prenews_price - state.last_price) / state.prenews_price
            if state.prenews_price else 0.0)
    lo = float(dcfg.get("min_drop_pct", 0.01))
    hi = float(dcfg.get("max_drop_pct", 0.15))
    if not (lo <= drop < hi):
        return None
    return {"source_veto": verdict.veto_reason, "source_rule": verdict.rule,
            "drop_pct": round(drop, 5), "pct_move": round(-drop, 5),
            "minutes_since_open": mso, "gap_pct": state.gap_pct,
            "vol_mult": state.vol_mult, "band": [lo, hi]}


# ---------------------------------------------------------------------------
# Extended-hours SHADOW branch (v0.12.11) — observe-only
# ---------------------------------------------------------------------------

@dataclass
class EHState:
    """Quote-based state for the extended-hours shadow evaluation. There is
    no vol_mult / VWAP here on purpose: pre/post books are thin and the RTH
    volume machinery is meaningless — liquidity is judged from the live
    quote (two-sided market + spread), which is also exactly what a real EH
    limit order would face."""
    prenews_price: float
    last_price: float
    bid: Optional[float]
    ask: Optional[float]
    spread_bps: Optional[float]
    minutes_since_publish: int
    session: str                       # 'pre' | 'post'
    corroboration_outlets: int
    tier_min: int
    cluster_items: int = 1             # v0.12.28 (same growth credit as RTH)


def evaluate_eh(thesis: dict, s: EHState, cfg: dict,
                short: Optional[ShortContext] = None) -> GateVerdict:
    """Would we have traded this in extended hours? Verdict WOULD_TRADE is
    journaled and measured (counterfactuals) but NEVER executed — no
    signal.risk message exists on this branch, by construction.

    Check order mirrors the intraday rule where semantics carry over
    (LONG_ONLY, CREDIBILITY, freshness window, already-extended) and
    replaces volume confirmation with quote-based liquidity: a real
    two-sided market tighter than eh_shadow.max_spread_bps. One-shot by
    design — the strategy being measured is 'trade the news AT ARRIVAL in
    the extended session'; there is no re-check window here."""
    ecfg = cfg.get("eh_shadow") or {}
    pct_move = ((s.last_price - s.prenews_price) / s.prenews_price
                if s.prenews_price else 0.0)
    dm = _dm(thesis["direction"])
    signed_move = dm * pct_move
    credit = growth_credit(s.corroboration_outlets, s.cluster_items, cfg)
    effective_outlets = s.corroboration_outlets + credit
    numbers = {"pct_move": round(pct_move, 5),
               "signed_move": round(signed_move, 5),
               "direction": thesis["direction"],
               "bid": s.bid, "ask": s.ask,
               "spread_bps": s.spread_bps,
               "minutes": s.minutes_since_publish, "session": s.session,
               "corroboration": {"independent_outlets": s.corroboration_outlets,
                                 "cluster_items": s.cluster_items,
                                 "growth_credit": credit,
                                 "effective_outlets": effective_outlets,
                                 "tier_min": s.tier_min}}
    rule = "eh_shadow"

    dveto = direction_gate(thesis["direction"], short)
    if dveto is not None:
        return GateVerdict("VETO", rule, dveto, numbers)

    impact = _impact_bucket(float(thesis["magnitude_est"]), cfg)
    required = credibility_required(impact, s.tier_min,
                                    thesis["source_risk"], cfg)
    numbers["credibility"] = {"impact": impact, "required_outlets": required}
    if effective_outlets < required:
        return GateVerdict("VETO", rule, "CREDIBILITY", numbers)

    if s.minutes_since_publish > float(ecfg.get("window_min", 30)):
        return GateVerdict("VETO", rule, "GATE_WINDOW", numbers)
    if signed_move >= cfg["extended_pct"]:
        return GateVerdict("VETO", rule, "GATE_EXTENDED", numbers)

    # liquidity: a real, two-sided, tradeable quote — the EH equivalent of
    # confirmation. Missing/one-sided/inverted quotes and wide spreads all
    # fail here (fail closed: this branch PROPOSES a hypothetical entry).
    if (s.bid is None or s.ask is None or s.bid <= 0 or s.ask <= s.bid
            or s.last_price <= 0 or s.spread_bps is None):
        return GateVerdict("VETO", rule, "EH_LIQUIDITY", numbers)
    if s.spread_bps > float(ecfg.get("max_spread_bps", 100)):
        return GateVerdict("VETO", rule, "EH_LIQUIDITY", numbers)

    # v0.13: a marketable EH limit buys the ASK for a long, sells the BID for
    # a short — the shadow measures the entry we would actually have gotten.
    numbers["hypothetical_entry"] = s.ask if dm > 0 else s.bid
    return GateVerdict("WOULD_TRADE", rule, None, numbers)


# ---------------------------------------------------------------------------
# Scanner-origin branch (v0.12.1)
# ---------------------------------------------------------------------------

@dataclass
class ScannerState:
    """Everything the scanner rules need — computed by the service NOW, at
    gate time; detection-time numbers are re-checked, never trusted."""
    last_price: float
    detect_price: float                # C10's snapshot price
    minutes_since_detect: float
    vwap: Optional[float]              # today's session VWAP
    range30_pos: Optional[float]       # position in last-30-min range (0..1)
    bar5_range_ratio: Optional[float]  # last completed 5-min bar range / avg
    spread_bps: Optional[float]
    halted: bool = False


def evaluate_scanner(thesis: dict, s: ScannerState, cfg: dict,
                     short: Optional[ShortContext] = None) -> GateVerdict:
    """The scanner branch asks "is this still tradeable", not "did the move
    happen" — a scanner signal is BORN confirmed (the move IS the signal), so
    confirmation, credibility and the extended-skip do not apply. The
    direction gate (v0.13; LONG_ONLY when shorting is off) survives
    unchanged in position. Every check re-measures the tape at gate time.

    v0.13 mirroring: a "down" scanner thesis (a loser continuing lower, or
    an exhausted spike A2 wants to fade) inverts the structure checks —
    continuation is BELOW VWAP and in the LOWER part of the recent range;
    staleness measures the run in the thesis's direction.

    Null policy: this branch PROPOSES an entry, so missing evidence fails
    CLOSED (contrast v0.11.10's defer, which protects news signals from
    missing TIME — here the bars exist or the setup is wrong)."""
    run_since_detect = ((s.last_price - s.detect_price) / s.detect_price
                        if s.detect_price else 0.0)
    dm = _dm(thesis["direction"])
    signed_run = dm * run_since_detect
    numbers = {"last": s.last_price, "detect_price": s.detect_price,
               "run_since_detect_pct": round(run_since_detect, 5),
               "signed_run_pct": round(signed_run, 5),
               "direction": thesis["direction"],
               "minutes_since_detect": round(s.minutes_since_detect, 1),
               "vwap": s.vwap, "range30_pos": s.range30_pos,
               "bar5_range_ratio": s.bar5_range_ratio,
               "spread_bps": s.spread_bps, "halted": s.halted}
    rule = "scanner"

    dveto = direction_gate(thesis["direction"], short)
    if dveto is not None:
        return GateVerdict("VETO", rule, dveto, numbers)

    # 1. staleness — chasing is how mean reversion collects its fee
    if s.minutes_since_detect > float(cfg["stale_max_min"]) \
            or signed_run > float(cfg["stale_run_pct"]):
        return GateVerdict("VETO", rule, "SCANNER_STALE", numbers)

    # 2. structure — the wrong side of VWAP, or the wrong end of the recent
    #    range, is mean reversion, not continuation (mirrored for shorts)
    if cfg.get("require_above_vwap", True):
        if s.vwap is None \
                or (dm > 0 and s.last_price < s.vwap) \
                or (dm < 0 and s.last_price > s.vwap):
            return GateVerdict("VETO", rule, "SCANNER_STRUCTURE", numbers)
    range_pos = s.range30_pos
    if range_pos is not None and dm < 0:
        range_pos = 1.0 - range_pos    # shorts: strength = LOWER in range
    if range_pos is None or range_pos < float(cfg["range30_min_pos"]):
        return GateVerdict("VETO", rule, "SCANNER_STRUCTURE", numbers)

    # 3. parabolic — a vertical bar is the exhaustion print, not the entry
    if s.bar5_range_ratio is None \
            or s.bar5_range_ratio > float(cfg["parabolic_bar_ratio"]):
        return GateVerdict("VETO", rule, "SCANNER_PARABOLIC", numbers)

    # 4. liquidity — re-checked NOW (halts + spreads change in minutes)
    if s.halted:
        return GateVerdict("VETO", rule, "SCANNER_LIQUIDITY", numbers)
    if s.spread_bps is None or s.spread_bps > float(cfg["max_spread_bps"]):
        return GateVerdict("VETO", rule, "SCANNER_LIQUIDITY", numbers)

    return GateVerdict("PASS", rule, None, numbers)


def scanner_fade_filter(verdict: GateVerdict, thesis: dict,
                        move_pct: Optional[float], cfg: dict) -> GateVerdict:
    """v0.31.7: a scanner thesis AGAINST the move the scanner detected (short
    an up mover, long a down mover) is a fade. With cfg['fade_shadow'] true a
    fade that passed every scanner check becomes VETO SCANNER_FADE_SHADOW:
    journaled with a counterfactual, no order. Trades with the move, existing
    vetoes and an unknown move are untouched. Record on 2026-12-03: fades 9
    trades, 3 winners, -1,750; with the move 55 trades, +1,551."""
    if verdict.verdict != "PASS" or not cfg.get("fade_shadow", False):
        return verdict
    if move_pct is None or move_pct == 0:
        return verdict
    if (move_pct > 0) == (_dm(thesis.get("direction") or "up") > 0):
        return verdict
    numbers = dict(verdict.numbers or {})
    numbers["shadow"] = True
    numbers["scanner_move_pct"] = round(float(move_pct), 5)
    return GateVerdict("VETO", verdict.rule, "SCANNER_FADE_SHADOW", numbers)


def scanner_lane_shadow(verdict: GateVerdict, cfg: dict) -> GateVerdict:
    """v0.32.0: with cfg['lane_shadow'] true every scanner thesis that passes
    the gate becomes VETO SCANNER_LANE_SHADOW: journaled with a counterfactual,
    no order. Applied after scanner_fade_filter, so fades keep their own
    label. Why: two year test found no edge in the scanner entry, and the live
    record on 2026-12-03 was 64 trades, -198."""
    if verdict.verdict != "PASS" or not cfg.get("lane_shadow", False):
        return verdict
    numbers = dict(verdict.numbers or {})
    numbers["shadow"] = True
    return GateVerdict("VETO", verdict.rule, "SCANNER_LANE_SHADOW", numbers)


# ---------------------------------------------------------------------------
# v0.29.0 — catalyst classes and the dilution short lane
# ---------------------------------------------------------------------------

_OFFERING_RE = re.compile(
    r"\b(?:public offering|offering of|offering price|prices? (?:an? |its )?(?:upsized |underwritten )?"
    r"(?:public )?offering|registered direct|private placement|at[- ]the[- ]market|"
    r"\bATM\b|convertible (?:senior )?notes?|securities purchase agreement|"
    r"reverse (?:stock )?split|share consolidation|equity line|warrant inducement)",
    re.IGNORECASE)


def catalyst_class(headline: Optional[str]) -> Optional[str]:
    """v0.29.0: deterministic headline class. Only 'offering' (dilution and
    its cousins) is recognised for now; everything else is None. Pure.
    Evidence: 193 analyst down-calls on these headlines since 2026-09-01,
    59 percent lower by the close, mean -2.74 percent (loss review 5.4)."""
    if not headline:
        return None
    return "offering" if _OFFERING_RE.search(headline) else None


def lane_for(thesis: dict, origin: str, cclass: Optional[str] = None) -> str:
    """Which shorting.yaml lane switch governs this thesis. v0.29.0: a down
    thesis on an offering headline is the news_short_dilution lane, which
    stays on while plain news shorts are off."""
    if origin == "scanner":
        return "scanner"
    if str(thesis.get("horizon")).upper() == "LONG":
        return "news_long"
    if str(thesis.get("direction") or "up") == "down" and cclass == "offering":
        return "news_short_dilution"
    return "news_short"


def trend_day_long_filter(verdict: GateVerdict, thesis: dict, trend: Optional[str],
                          cfg: dict) -> GateVerdict:
    """v0.31.0: on a DOWN trend day a PASS for an up thesis becomes a final
    VETO TREND_DAY_LONG (journaled with its counterfactual like any veto).
    Shorts and non trend days are untouched."""
    if trend != "down" or not (cfg or {}).get("block_new_longs", True):
        return verdict
    if verdict.verdict != "PASS" or str(thesis.get("direction") or "up") != "up":
        return verdict
    numbers = dict(verdict.numbers or {})
    numbers["trend_day"] = trend
    return GateVerdict("VETO", verdict.rule, "TREND_DAY_LONG", numbers)


def credibility_with_class(required: int, cclass: Optional[str], cfg: dict) -> int:
    """v0.29.0: an issuer's own press release is the primary source of an
    offering; one outlet is enough for the classes listed in
    cfg['credibility_exempt_classes']."""
    exempt = [str(x).lower() for x in (cfg.get("credibility_exempt_classes") or [])]
    if cclass and cclass.lower() in exempt:
        return min(int(required), 1)
    return int(required)
