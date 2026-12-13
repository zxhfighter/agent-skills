"""大盘指数行情获取与终端彩色渲染（供 stock-market-sentiment 与 stock-daily-review 共享）。"""

from __future__ import annotations

import pandas as pd

from invest_core.data_fetcher.tencent_quote import TencentQuoteClient


class Colors:
    RED = "\033[91m"
    GREEN = "\033[92m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    GREY = "\033[90m"
    BOLD = "\033[1m"
    YELLOW = "\033[93m"
    ENDC = "\033[0m"


def colorful_print(df: pd.DataFrame | None) -> None:
    """安全打印大盘指数"""
    if df is None or df.empty:
        print(f"\n{Colors.YELLOW}⚠️ 大盘指数: 无数据{Colors.ENDC}")
        return

    print(f"\n{Colors.BOLD}{'='*30} 🌍 大盘实时监控 {'='*30}{Colors.ENDC}")

    grouped = df.groupby("市场", sort=False)
    for market, group in grouped:
        print(f"\n{Colors.CYAN}{Colors.BOLD}【{market}】{Colors.ENDC}")

        for _, row in group.iterrows():
            name = row["指数名称"]
            price = f"{row['最新价']:.2f}"
            pct = row["涨跌幅(%)"]
            amt = row["涨跌额"]

            if pct > 0:
                color = Colors.RED
                pct_str = f"+{pct:.2f}%"
                amt_str = f"+{amt:.2f}"
            elif pct < 0:
                color = Colors.GREEN
                pct_str = f"{pct:.2f}%"
                amt_str = f"{amt:.2f}"
            else:
                color = Colors.WHITE
                pct_str = "0.00%"
                amt_str = "0.00"

            name_padded = f"{name:　<6}"
            price_padded = f"{price:>9}"
            pct_padded = f"{pct_str:>8}"
            amt_padded = f"{amt_str:>8}"

            line_main = f"{name_padded}  {color}{Colors.BOLD}{price_padded}    {pct_padded}    {amt_padded}{Colors.ENDC}"
            time_str = f"{Colors.GREY}({row['更新时间']}){Colors.ENDC}"

            print(f"  {line_main}   {time_str}")

    print(f"\n{Colors.BOLD}{'='*76}{Colors.ENDC}\n")


def fetch_market_indices() -> pd.DataFrame:
    """获取 A股/港股/美股主要大盘指数数据 DataFrame。"""
    client = TencentQuoteClient()
    data = client.get_indices()
    return pd.DataFrame(data)
