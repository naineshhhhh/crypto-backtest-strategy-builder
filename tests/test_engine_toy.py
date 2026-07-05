import pandas as pd

from src.engine.backtest import BacktestEngine
from src.engine.strategy import Signal, Strategy

SESSIONS_CONFIG = {
    "Sydney": {"start_utc": "22:00", "end_utc": "06:00"},
    "Tokyo": {"start_utc": "00:00", "end_utc": "09:00"},
    "London": {"start_utc": "08:00", "end_utc": "16:00"},
    "NewYork": {"start_utc": "13:00", "end_utc": "22:00"},
}


class FixedBarSignalStrategy(Strategy):
    name = "toy"
    variant = "base"

    def __init__(self, trigger_index, direction, stop, target=None):
        self.trigger_index = trigger_index
        self.direction = direction
        self.stop = stop
        self.target = target

    def on_bar(self, context):
        if context.i == self.trigger_index:
            return Signal(direction=self.direction, stop=self.stop, target=self.target)
        return None


def make_bars():
    # Bars 0-15 (16 bars): flat O=101 H=102 L=100 C=101 so TR=2 every bar
    # (H-L=2, and once prevClose=101 too, |H-prevClose|=|L-prevClose|=1).
    # ATR(14) Wilder seeds at index 13 = mean(14 x 2) = 2.0, and stays 2.0
    # through index 15 since the flat pattern continues (TR=2 every bar).
    idx = pd.date_range("2024-01-01T07:00:00Z", periods=19, freq="1h")
    flat = {"open": 101.0, "high": 102.0, "low": 100.0, "close": 101.0}
    rows = [dict(flat) for _ in range(16)]
    # bar16 (index16, ts 2024-01-01 23:00Z): entry fills at this bar's OPEN (105)
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    # bar17 (index17, ts 2024-01-02 00:00Z): a real Delta funding timestamp,
    # position already open since bar16 -> funding charged while processing this bar
    rows.append({"open": 105.0, "high": 106.0, "low": 104.0, "close": 105.0})
    # bar18 (index18, ts 2024-01-02 01:00Z): low=100 dips through the stop (101.0)
    rows.append({"open": 103.0, "high": 104.0, "low": 100.0, "close": 101.0})
    return pd.DataFrame(rows, index=idx)


def test_toy_strategy_full_trade_lifecycle_hand_verified():
    # --- Signal ---
    # Strategy fires at bar index 15 (close=101, the last flat bar): direction=long,
    # native stop=90 (a deliberately WIDE stop, distance = |101-90| = 11.0).
    # Fallback distance = 2 * ATR(14)[15] = 2 * 2.0 = 4.0.
    # tighter-of(11.0, 4.0) = 4.0 -> FALLBACK wins (this is the CLAUDE.md backstop
    # property: the fallback overrides an overly-wide native stop).
    #
    # --- Entry (fills at bar16's OPEN, no slippage in this test: slippage_bps=0) ---
    # entry_px = 105.0
    # effective_stop_price = entry_px - fallback_distance = 105.0 - 4.0 = 101.0
    # qty = risk_usd / distance = 50 / 4.0 = 12.5
    # notional = qty * entry_px = 12.5 * 105.0 = 1312.5  (well under the $6250 cap, no clamp)
    # entry_fee = notional * 0.0005 = 1312.5 * 0.0005 = 0.65625
    #
    # --- Funding (processed at bar17, ts=2024-01-02T00:00Z, rate=0.0001) ---
    # funding_notional = qty * bar17.close = 12.5 * 105.0 = 1312.5
    # funding_charge (long pays when rate>0) = 1312.5 * 0.0001 = 0.13125
    #
    # --- Exit (bar18: low=100 <= stop=101.0 -> fallback_stop, exit_px = stop = 101.0) ---
    # exit_notional = 12.5 * 101.0 = 1262.5
    # exit_fee = 1262.5 * 0.0005 = 0.63125
    # pnl_gross = (101.0 - 105.0) * 12.5 = -50.0   <- exactly -risk_usd: a full stop-out
    #             on an unclamped position always loses exactly the configured $50 risk
    #             in gross terms. This is a structural sanity check on the sizing math.
    # pnl_net_fees = -50.0 - (0.65625 + 0.63125) = -50.0 - 1.2875 = -51.2875
    # pnl_net_all  = -51.2875 - 0.13125 = -51.41875
    #
    # --- MAE / MFE (unrealized PnL extremes while the position was open) ---
    # bars 16 & 17: H=106 -> fav=(106-105)*12.5=+12.5 ; L=104 -> adv=(104-105)*12.5=-12.5
    # bar 18 (exit bar): H=104 -> fav=(104-105)*12.5=-12.5 (not a new high) ;
    #                    L=100 -> adv=(100-105)*12.5=-62.5 (new worst -> MAE)
    # MFE = +12.5 ; MAE = -62.5
    #
    # --- Labels ---
    # entry_ts = 2024-01-01 23:00 UTC -> Monday, session=Sydney (22:00-06:00 wraps
    #   midnight, 23:00 falls inside it; Tokyo/London/NewYork windows don't include 23:00)
    # month=2024-01, day=1 -> month_start_flag=True, month_end_flag=False (31-3=28 < 1? no)
    # event_day_flag=False (events list is empty)
    # is_oos_flag: n=19 bars, split_idx=int(19*0.7)=13, entry bar index=16 >= 13 -> True

    strategy = FixedBarSignalStrategy(trigger_index=15, direction="long", stop=90.0)
    bars = make_bars()
    funding = pd.DataFrame({"rate": [0.0001]}, index=pd.DatetimeIndex(["2024-01-02T00:00:00Z"]))

    engine = BacktestEngine(
        strategy=strategy, bars=bars, symbol="TESTUSD", timeframe="1h",
        funding=funding, sessions_config=SESSIONS_CONFIG, events=[],
        risk_usd=50.0, notional_cap=6250.0, atr_period=14, atr_mult=2.0,
        taker_fee_pct=0.0005, slippage_bps=0.0, is_oos_split=0.7, initial_capital=1000.0,
    )
    trades = engine.run()

    assert len(trades) == 1
    t = trades[0]

    assert t["strategy"] == "toy"
    assert t["variant"] == "base"
    assert t["timeframe"] == "1h"
    assert t["symbol"] == "TESTUSD"
    assert t["direction"] == "long"
    assert t["entry_ts"] == pd.Timestamp("2024-01-01T23:00:00Z")
    assert t["entry_px"] == 105.0
    assert t["exit_ts"] == pd.Timestamp("2024-01-02T01:00:00Z")
    assert t["exit_px"] == 101.0
    assert t["stop"] == 101.0
    assert t["qty"] == 12.5
    assert t["notional"] == 1312.5
    assert t["pnl_gross"] == -50.0
    assert abs(t["pnl_net_fees"] - (-51.2875)) < 1e-9
    assert abs(t["pnl_net_all"] - (-51.41875)) < 1e-9
    assert t["mae"] == -62.5
    assert t["mfe"] == 12.5
    assert t["session"] == "Sydney"
    assert t["weekday"] == "Monday"
    assert t["month"] == "2024-01"
    assert t["month_start_flag"] is True
    assert t["month_end_flag"] is False
    assert t["event_day_flag"] is False
    assert t["is_oos_flag"] is True
    assert t["exit_type"] == "fallback_stop"
