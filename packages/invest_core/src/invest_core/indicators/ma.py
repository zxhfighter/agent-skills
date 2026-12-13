def calculate_ma_ema(df, periods=(5, 10, 20), calc_type="MA"):
    if df is None or df.empty:
        return df

    for period in periods:
        if calc_type in ["MA", "BOTH"]:
            df[f"MA{period}"] = df["Close"].rolling(window=period).mean().round(3)

        if calc_type in ["EMA", "BOTH"]:
            df[f"EMA{period}"] = df["Close"].ewm(span=period, adjust=False).mean().round(3)

    return df
