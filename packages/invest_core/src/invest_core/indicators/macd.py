def calculate_macd(df, fast_period=12, slow_period=26, signal_period=9):
    ema_fast = df["Close"].ewm(span=fast_period, adjust=False).mean()
    ema_slow = df["Close"].ewm(span=slow_period, adjust=False).mean()

    df["DIF"] = ema_fast - ema_slow
    df["DEA"] = df["DIF"].ewm(span=signal_period, adjust=False).mean()
    df["MACD"] = (df["DIF"] - df["DEA"]) * 2

    return df
