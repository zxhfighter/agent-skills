import pandas as pd


def calculate_sar(df, step=0.02, max_step=0.20):
    if len(df) < 2:
        df["SAR"] = df["Close"] if not df.empty else float("nan")
        df["Trend"] = 1
        return df

    length = len(df)
    sar = [0.0] * length
    trend = [0] * length

    highs = df["High"].values
    lows = df["Low"].values
    closes = df["Close"].values

    if closes[1] > closes[0]:
        trend[0] = 1
        trend[1] = 1
        sar[0] = lows[0]
        sar[1] = lows[0]
        ep = max(highs[0], highs[1])
    else:
        trend[0] = -1
        trend[1] = -1
        sar[0] = highs[0]
        sar[1] = highs[0]
        ep = min(lows[0], lows[1])

    af = step

    for i in range(2, length):
        prev_sar = sar[i - 1]
        current_sar = prev_sar + af * (ep - prev_sar)

        if trend[i - 1] == 1:
            current_sar = min(current_sar, lows[i - 1], lows[i - 2])

            if lows[i] < current_sar:
                trend[i] = -1
                sar[i] = ep
                ep = lows[i]
                af = step
            else:
                trend[i] = 1
                sar[i] = current_sar
                if highs[i] > ep:
                    ep = highs[i]
                    af = min(af + step, max_step)
        else:
            current_sar = max(current_sar, highs[i - 1], highs[i - 2])

            if highs[i] > current_sar:
                trend[i] = 1
                sar[i] = ep
                ep = highs[i]
                af = step
            else:
                trend[i] = -1
                sar[i] = current_sar
                if lows[i] < ep:
                    ep = lows[i]
                    af = min(af + step, max_step)

    df["SAR"] = pd.Series(sar, index=df.index).round(3)
    df["Trend"] = pd.Series(trend, index=df.index).map({1: "向上(持股)", -1: "向下(持币)"})

    return df
