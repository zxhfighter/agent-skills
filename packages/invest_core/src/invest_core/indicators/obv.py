import numpy as np


def calculate_obv(df, m=30):
    if df.empty:
        return df

    direction = np.sign(df["Close"].diff(1)).fillna(1)
    obv_daily = direction * df["Volume"]

    df["OBV(万)"] = (obv_daily.cumsum() / 10000.0).round(2)
    df["OBVM(万)"] = df["OBV(万)"].rolling(window=m, min_periods=1).mean().round(2)

    return df
