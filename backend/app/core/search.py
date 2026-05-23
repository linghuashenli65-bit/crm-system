"""联网搜索功能 - 使用 DuckDuckGo"""

from typing import Optional, List, Dict
from duckduckgo_search import DDGS

from app.core.logging_config import logger


def search_industry_news(
    keywords: List[str],
    max_results: int = 10,
    region: str = "cn-zh",
) -> str:
    """
    搜索行业新闻和资讯。

    参数:
        keywords: 搜索关键词列表
        max_results: 最大返回结果数
        region: 搜索区域，"cn-zh" 表示中国中文

    返回:
        格式化的搜索结果文本
    """
    try:
        with DDGS() as ddgs:
            search_queries = [
                f"{kw} 行业动态" for kw in keywords
            ] + [
                f"{kw} 政策" for kw in keywords
            ] + [
                f"{kw} 融资" for kw in keywords
            ]

            all_results = []
            seen_titles = set()

            for query in search_queries[:6]:  # 限制查询数量
                try:
                    results = list(ddgs.news(
                        keywords=query,
                        region=region,
                        max_results=max_results,
                    ))
                    for r in results:
                        if r.get("title") and r["title"] not in seen_titles:
                            seen_titles.add(r["title"])
                            all_results.append({
                                "title": r.get("title", ""),
                                "body": r.get("body", ""),
                                "url": r.get("url", ""),
                                "date": r.get("date", ""),
                            })
                except Exception as e:
                    logger.warning(f"[Search] 搜索失败 '{query}': {e}")
                    continue

        # 格式化结果
        if not all_results:
            logger.warning("[Search] 未找到相关新闻")
            return "暂无相关新闻"

        formatted = []
        for i, r in enumerate(all_results[:max_results], 1):
            date_str = f"[{r['date']}] " if r.get('date') else ""
            formatted.append(
                f"{i}. {date_str}{r['title']}\n"
                f"   {r['body'][:200]}{'...' if len(r['body']) > 200 else ''}\n"
                f"   来源: {r['url']}"
            )

        return "\n\n".join(formatted)

    except Exception as e:
        logger.error(f"[Search] 搜索异常: {e}")
        return f"搜索失败: {e}"


def search_industry_full(
    week_start: str,
    week_end: str,
    industry_keywords: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    搜索本周行业全面资讯。

    参数:
        week_start: 周开始日期
        week_end: 周结束日期
        industry_keywords: 行业关键词，默认使用通用搜索

    返回:
        包含各类搜索结果的字典:
        {
            "policy": 政策动态,
            "events": 重大事件,
            "capital": 资金动向,
            "risks": 风险挑战,
            "trends": 机遇趋势
        }
    """
    if industry_keywords is None:
        industry_keywords = ["新能源", "科技", "人工智能"]

    keywords_str = " ".join(industry_keywords)

    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            # 政策动态 - 减少结果数量
            policy_results = []
            try:
                for r in ddgs.news(keywords=f"{keywords_str} 政策监管", region="cn-zh", max_results=3):
                    policy_results.append(f"- {r.get('title', '')}: {r.get('body', '')[:100]}")
            except Exception:
                pass

            # 重大事件
            event_results = []
            try:
                for r in ddgs.news(keywords=f"{keywords_str} 重大事件", region="cn-zh", max_results=3):
                    event_results.append(f"- {r.get('title', '')}: {r.get('body', '')[:100]}")
            except Exception:
                pass

            # 资金动向
            capital_results = []
            try:
                for r in ddgs.news(keywords=f"{keywords_str} 融资 投资", region="cn-zh", max_results=3):
                    capital_results.append(f"- {r.get('title', '')}: {r.get('body', '')[:100]}")
            except Exception:
                pass

            # 风险挑战
            risk_results = []
            try:
                for r in ddgs.news(keywords=f"{keywords_str} 风险 挑战", region="cn-zh", max_results=3):
                    risk_results.append(f"- {r.get('title', '')}: {r.get('body', '')[:100]}")
            except Exception:
                pass

            # 机遇趋势
            trend_results = []
            try:
                for r in ddgs.news(keywords=f"{keywords_str} 机遇 趋势", region="cn-zh", max_results=3):
                    trend_results.append(f"- {r.get('title', '')}: {r.get('body', '')[:100]}")
            except Exception:
                pass

        return {
            "policy": "\n".join(policy_results) if policy_results else "暂无政策动态",
            "events": "\n".join(event_results) if event_results else "暂无重大事件",
            "capital": "\n".join(capital_results) if capital_results else "暂无资金动向",
            "risks": "\n".join(risk_results) if risk_results else "暂无风险挑战",
            "trends": "\n".join(trend_results) if trend_results else "暂无机遇趋势",
        }

    except Exception as e:
        logger.error(f"[Search] 全面搜索异常: {e}")
        return {
            "policy": f"搜索失败: {e}",
            "events": f"搜索失败: {e}",
            "capital": f"搜索失败: {e}",
            "risks": f"搜索失败: {e}",
            "trends": f"搜索失败: {e}",
        }
