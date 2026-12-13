import numpy as np
import pandas as pd


def calculate_atr(df: pd.DataFrame, period=14) -> pd.DataFrame:
    if df.empty or len(df) < 2:
        df["TR"] = np.nan
        df["ATR"] = np.nan
        return df

    hl = df["High"] - df["Low"]
    hc = (df["High"] - df["Close"].shift(1)).abs()
    lc = (df["Low"] - df["Close"].shift(1)).abs()

    df["TR"] = pd.concat([hl, hc, lc], axis=1).max(axis=1)
    df.loc[0, "TR"] = hl.iloc[0]
    df["ATR"] = df["TR"].ewm(alpha=1 / period, adjust=False).mean()

    df["TR"] = df["TR"].round(3)
    df["ATR"] = df["ATR"].round(3)

    return df
