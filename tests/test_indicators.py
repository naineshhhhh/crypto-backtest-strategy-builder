import numpy as np
import pandas as pd

from src.engine.indicators import atr_wilder, ema, rsi_wilder


def test_ema_matches_hand_computation_with_pine_seeding():
    # Pine/TradingView ta.ema seeds with the FIRST value (not an SMA), then
    # recurses: ema[i] = alpha*price[i] + (1-alpha)*ema[i-1], alpha = 2/(length+1).
    # closes = [10, 11, 12, 13], length=3 -> alpha = 2/4 = 0.5
    # ema0 = 10                                  (seed)
    # ema1 = 0.5*11 + 0.5*10   = 5.5 + 5    = 10.5
    # ema2 = 0.5*12 + 0.5*10.5 = 6.0 + 5.25 = 11.25
    # ema3 = 0.5*13 + 0.5*11.25= 6.5 + 5.625= 12.125
    closes = pd.Series([10.0, 11.0, 12.0, 13.0])
    result = ema(closes, 3)
    expected = [10.0, 10.5, 11.25, 12.125]
    assert np.allclose(result.to_numpy(), expected)


def test_atr_wilder_matches_hand_computation():
    # 16 bars. Bars 0-13 are flat: H=102, L=100, C=101 (TR=2 every bar since
    # H-L=2 and |H-prevClose|=|L-prevClose|=1 once prevClose=101 too).
    # Wilder seeds ATR at index 13 (14th bar) = mean(TR[0..13]) = mean(14 x 2) = 2.0
    # Bar 14 gaps up: H=110, L=108, C=109, prevClose=101
    #   TR14 = max(H-L=2, |110-101|=9, |108-101|=7) = 9
    #   ATR14 = (ATR13*13 + TR14)/14 = (2*13 + 9)/14 = 35/14 = 2.5
    # Bar 15: H=112, L=110, C=111, prevClose=109
    #   TR15 = max(H-L=2, |112-109|=3, |110-109|=1) = 3
    #   ATR15 = (ATR14*13 + TR15)/14 = (2.5*13 + 3)/14 = 35.5/14 = 2.5357142857142856
    highs = [102.0] * 14 + [110.0, 112.0]
    lows = [100.0] * 14 + [108.0, 110.0]
    closes = [101.0] * 14 + [109.0, 111.0]

    result = atr_wilder(pd.Series(highs), pd.Series(lows), pd.Series(closes), period=14)

    assert np.isnan(result.iloc[:13]).all()
    assert np.isclose(result.iloc[13], 2.0)
    assert np.isclose(result.iloc[14], 2.5)
    assert np.isclose(result.iloc[15], 35.5 / 14)


def test_rsi_wilder_matches_hand_computation():
    # closes[0..14] (15 values -> 14 deltas from index1..14):
    # deltas: +1,+1,-1,+1,+1,-1,+1,+1,-1,+1,+1,-1,+1,+1
    # gains (10 of them = 1): idx 1,2,4,5,7,8,10,11,13,14 -> sum gain = 10
    # losses (4 of them = 1): idx 3,6,9,12               -> sum loss = 4
    # avg_gain[14] = 10/14 = 0.7142857142857143
    # avg_loss[14] = 4/14  = 0.2857142857142857
    # RS = 2.5 ; RSI[14] = 100 - 100/3.5 = 71.42857142857143
    closes = [100, 101, 102, 101, 102, 103, 102, 103, 104, 103, 104, 105, 104, 105, 106]

    # bar 15 extends with one more +1 move to exercise the recursive step:
    # gain[15]=1, loss[15]=0
    # avg_gain[15] = (avg_gain[14]*13 + 1)/14 = (65/7 + 1)/14 = 36/49 = 0.7346938775510204
    # avg_loss[15] = (avg_loss[14]*13 + 0)/14 = (26/7)/14     = 13/49 = 0.2653061224489796
    # RS[15] = 36/13 = 2.769230769230769
    # RSI[15] = 100 - 100/(1+36/13) = 100 - 1300/49 = 73.46938775510204
    closes_ext = closes + [107]

    result = rsi_wilder(pd.Series(closes_ext), period=14)

    assert np.isnan(result.iloc[:14]).all()
    assert np.isclose(result.iloc[14], 500 / 7)
    assert np.isclose(result.iloc[15], 3600 / 49)


def test_rsi_wilder_flat_series_is_fifty():
    closes = pd.Series([100.0] * 20)
    result = rsi_wilder(closes, period=14)
    assert np.isclose(result.iloc[14], 50.0)
