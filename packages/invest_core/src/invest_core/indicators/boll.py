def calculate_boll(df, n=20, k=2.0):
    if df.empty:
        return df

    df["MB"] = df["Close"].rolling(window=n, min_periods=1).mean()
    md_rolling = df["Close"].rolling(window=n, min_periods=1).std(ddof=0)
    df["UP"] = df["MB"] + k * md_rolling
    df["DN"] = df["MB"] - k * md_rolling

    df["MB"] = df["MB"].round(3)
    df["UP"] = df["UP"].round(3)
    df["DN"] = df["DN"].round(3)

    return df
