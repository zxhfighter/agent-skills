def calculate_kdj(df, n=9, m1=3, m2=3):
    if df.empty:
        return df

    low_n = df["Low"].rolling(window=n, min_periods=1).min()
    high_n = df["High"].rolling(window=n, min_periods=1).max()
    rsv = (df["Close"] - low_n) / (high_n - low_n + 1e-10) * 100
    rsv = rsv.fillna(50)

    k = rsv.ewm(alpha=1 / m1, adjust=False).mean()
    d = k.ewm(alpha=1 / m2, adjust=False).mean()
    j = 3 * k - 2 * d

    df["K"] = k.round(3)
    df["D"] = d.round(3)
    df["J"] = j.round(3)

    return df
