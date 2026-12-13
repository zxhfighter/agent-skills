from __future__ import annotations

import logging

import pandas as pd

from invest_core.data_fetcher import TencentClient
from invest_core.data_utils.symbol import infer_market

logger = logging.getLogger(__name__)

# 数据量不足阈值：当返回数据不足预期的 20% 时视为数据源异常，触发 fallback
_DATA_INSUFFICIENT_RATIO = 0.2


def _try_yfinance(symbol, market, period, limit, fq, use_cache, cache_ttl):
    """尝试通过 yfinance 获取 K 线数据，失败时返回 None"""
    try:
        from invest_core.data_fetcher import YFinanceClient
        client = YFinanceClient()
        result = client.get_kline(
            symbol, market, period, limit, fq,
            use_cache=use_cache, cache_ttl=cache_ttl,
        )
        if result.status == "success" and result.data and len(result.data) > 0:
            logger.info("[kline_service] yfinance 获取成功: %s, %d 条", symbol, len(result.data))
            return result
        logger.warning("[kline_service] yfinance 数据不足: %s, %s", symbol, result.error or "空数据")
    except ImportError:
        logger.warning("[kline_service] yfinance 未安装，跳过备用数据源")
    except Exception as e:
        logger.warning("[kline_service] yfinance 获取失败: %s, %s", symbol, e)
    return None


def fetch_kline_dataframe(
    symbol,
    market="AUTO",
    period="day",
    limit=30,
    fq="qfq",
    use_cache=True,
    cache_ttl=None,
):
    """
    拉取特定股票、特定周期的历史 K 线数据，统一返回 DataFrame 或错误字典。

    美股优先使用 yfinance，失败或数据不足时回退到腾讯财经。
    """
    if market.upper() == "AUTO":
        market = infer_market(symbol)
    else:
        market = market.upper()

    # 美股优先使用 yfinance
    if market == "US":
        yf_result = _try_yfinance(symbol, market, period, limit, fq, use_cache, cache_ttl)
        if yf_result is not None:
            df = pd.DataFrame(yf_result.data)
            insufficient = len(df) < limit * _DATA_INSUFFICIENT_RATIO
            if not insufficient:
                if len(df) > limit:
                    df = df.tail(limit).reset_index(drop=True)
                return df
            else:
                logger.warning("[kline_service] 美股yfinance数据不足(%d/%d)，回退到腾讯财经", len(df), limit)
    # 默认走腾讯财经

    # 默认走腾讯财经
    client = TencentClient()
    result = client.get_kline(
        symbol, market, period, limit, fq,
        use_cache=use_cache, cache_ttl=cache_ttl,
    )

    # 腾讯数据量不足时，尝试 yfinance 兜底（适用于所有市场）
    if result.status == "success" and result.data:
        insufficient = len(result.data) < limit * _DATA_INSUFFICIENT_RATIO
        if insufficient and market != "US":
            logger.info("[kline_service] 腾讯数据不足(%d/%d)，尝试 yfinance 兜底", len(result.data), limit)
            yf_result = _try_yfinance(symbol, market, period, limit, fq, use_cache, cache_ttl)
            if yf_result is not None:
                df = pd.DataFrame(yf_result.data)
                if len(df) > limit:
                    df = df.tail(limit).reset_index(drop=True)
                return df

    if result.status == "error":
        return {"error": result.error}

    if not result.data:
        return {"error": "未获取到数据"}

    df = pd.DataFrame(result.data)
    if len(df) > limit:
        df = df.tail(limit).reset_index(drop=True)

    return df
