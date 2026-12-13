def calculate_rsi(df, periods=(6, 12, 24)):
    if df is None or df.empty:
        return df

    delta = df["Close"].diff(1)
    up = delta.clip(lower=0)
    down = -1 * delta.clip(upper=0)

    for period in periods:
        roll_up = up.ewm(alpha=1 / period, adjust=False).mean()
        roll_down = down.ewm(alpha=1 / period, adjust=False).mean()
        rs = roll_up / roll_down
        rsi_series = 100.0 - (100.0 / (1.0 + rs))
        df[f"RSI{period}"] = rsi_series.fillna(100.0).round(2)

    return df
