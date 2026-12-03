import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional
from urllib.parse import urlparse

import requests

from scripts.daily_ai.config.env_config import env_config
from scripts.daily_ai.fetchers.base import BaseFetcher
from scripts.daily_ai.models import ArticleItem


NOISE_DOMAINS = {
    "twitter.com",
    "x.com",
    "linkedin.com",
    "facebook.com",
    "reddit.com",
    "quora.com",
}


def _extract_domain(url: str) -> str:
    """提取规范化的主域名（去端口和 www. 前缀）"""
    if not url:
        return ""
    host = urlparse(url).netloc.lower().split(":")[0]
    if host.startswith("www."):
        host = host[4:]
    return host


def _is_noise_domain(domain: str) -> bool:
    if not domain:
        return False
    return any(domain == d or domain.endswith(f".{d}") for d in NOISE_DOMAINS)


def _clean_html(text: str) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


class GoogleSearchFetcher(BaseFetcher):
    """
    获取大厂 AI 焦点新闻：
    - 主用: Serper.dev Google Search API (https://google.serper.dev/search)
    - 兜底: Google News RSS (https://news.google.com/rss/search，免 API Key、无停服风险)
    已彻底移除将于 2027-01-01 停服的 Google Custom Search JSON API (customsearch/v1)。
    """

    SERPER_URL = "https://google.serper.dev/search"
    GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"

    DEFAULT_QUERY = (
        '(OpenAI OR Anthropic OR "Google DeepMind" OR DeepSeek OR "Meta AI" OR Mistral OR Qwen OR Grok) '
        '(announces OR releases OR launches OR introduces OR breakthrough OR "open source" OR benchmark) '
        '-site:twitter.com -site:x.com -site:linkedin.com -site:facebook.com -site:reddit.com -site:quora.com'
    )

    GOOGLE_NEWS_QUERY = (
        '(OpenAI OR Anthropic OR "Google DeepMind" OR DeepSeek OR "Meta AI" OR Mistral OR Qwen OR xAI) '
        '(releases OR launches OR announces OR model OR breakthrough OR "open source") when:2d'
    )

    def __init__(self, hours_back: int = 48):
        super().__init__()
        self.hours_back = hours_back
        self.rss_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 AI-News-Collector/3.5"
            )
        }

    def _fetch_via_serper(self, query: str, limit: int = 10) -> List[ArticleItem]:
        api_key = (env_config.SERPER_API_KEY or "").strip()
        if not api_key:
            print("[WARNING] 未配置 SERPER_API_KEY，跳过 Serper 主检索，准备降级至 Google News RSS。")
            return []

        headers = {
            "X-API-KEY": api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "q": query,
            "num": limit,
            "tbs": "qdr:d2",  # 最近 2 天
            "gl": "us",
            "hl": "en",
        }

        news: List[ArticleItem] = []
        try:
            response = requests.post(self.SERPER_URL, headers=headers, json=payload, timeout=15)
            if response.status_code != 200:
                print(
                    f"[WARNING] Serper API 返回错误 (HTTP {response.status_code}): "
                    f"{response.text[:200]}"
                )
                return []

            data = response.json()
            for item in data.get("organic", [])[:limit]:
                link = (item.get("link") or "").strip()
                title = (item.get("title") or "").strip()
                snippet = (item.get("snippet") or "").strip()
                pub_date = (item.get("date") or "recent").strip() if isinstance(item.get("date"), str) else "recent"

                if not link or not title:
                    continue

                domain = _extract_domain(link)
                if _is_noise_domain(domain):
                    continue

                news.append(
                    ArticleItem(
                        title=title,
                        url=link,
                        source=f"Serper ({domain})" if domain else "Serper Search",
                        description=snippet,
                        published_date=pub_date,
                    )
                )

            print(f"[INFO] Serper (Google SERP) 抓取成功，获取 {len(news)} 条精选新闻")
        except Exception as e:
            print(f"[WARNING] Serper 抓取失败: {e}")

        return news

    def _fetch_via_google_news_rss(self, query: Optional[str] = None, limit: int = 10) -> List[ArticleItem]:
        if query:
            rss_query = query if "when:" in query else f"{query} when:2d"
        else:
            rss_query = self.GOOGLE_NEWS_QUERY

        params = {
            "q": rss_query,
            "hl": "en-US",
            "gl": "US",
            "ceid": "US:en",
        }

        news: List[ArticleItem] = []
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=self.hours_back)

        try:
            response = requests.get(
                self.GOOGLE_NEWS_RSS_URL,
                params=params,
                headers=self.rss_headers,
                timeout=15,
            )
            if response.status_code != 200:
                print(
                    f"[ERROR] Google News RSS 返回错误 (HTTP {response.status_code}): "
                    f"{response.text[:200]}"
                )
                return []

            root = ET.fromstring(response.content)
            for item in root.findall(".//item"):
                if len(news) >= limit:
                    break

                raw_title = _clean_html(item.findtext("title") or "")
                link = (item.findtext("link") or "").strip()
                raw_desc = _clean_html(item.findtext("description") or "")
                pub_str = (item.findtext("pubDate") or "").strip()

                if not raw_title or not link:
                    continue

                source_elem = item.find("source")
                publisher = _clean_html(source_elem.text) if (source_elem is not None and source_elem.text) else ""
                source_url = source_elem.attrib.get("url", "") if source_elem is not None else ""
                source_domain = _extract_domain(source_url) or _extract_domain(link)

                if _is_noise_domain(source_domain):
                    continue

                # 过滤超过时间窗的旧闻
                pub_iso = "recent"
                if pub_str:
                    try:
                        pub_dt = parsedate_to_datetime(pub_str)
                        if pub_dt.tzinfo is None:
                            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                        if pub_dt < cutoff_time:
                            continue
                        pub_iso = pub_dt.isoformat()
                    except Exception:
                        pub_iso = pub_str

                # 清理 Google News 标题末尾拼接的 " - Publisher"
                title = raw_title
                if publisher and title.endswith(f" - {publisher}"):
                    title = title[: -(len(publisher) + 3)].strip()

                # Google News RSS description 常仅重复标题，保证摘要清晰非空
                description = raw_desc[:300]
                if not description or len(description) < 15:
                    description = f"{title} ({publisher})" if publisher else title

                if source_domain and source_domain != "news.google.com":
                    source_label = f"Google News ({source_domain})"
                elif publisher:
                    source_label = f"Google News ({publisher})"
                else:
                    source_label = "Google News RSS"

                news.append(
                    ArticleItem(
                        title=title,
                        url=link,
                        source=source_label,
                        description=description,
                        published_date=pub_iso,
                    )
                )

            print(f"[INFO] Google News RSS 兜底抓取成功，获取 {len(news)} 条精选新闻")
        except Exception as e:
            print(f"[ERROR] Google News RSS 抓取失败: {e}")

        return news

    def fetch(self, q: str = None, limit: int = 10) -> List[ArticleItem]:
        search_query = q or self.DEFAULT_QUERY

        # 1. 主用 Serper.dev (Google SERP)
        news = self._fetch_via_serper(search_query, limit=limit)
        if news:
            return news

        # 2. Serper 不可用/无凭证/无结果时，自动降级到免 Key 的 Google News RSS
        print("[INFO] 启用 Google News RSS 兜底检索...")
        return self._fetch_via_google_news_rss(query=q, limit=limit)


# 语义别名，保持与 GoogleSearchFetcher 兼容
WebSearchFetcher = GoogleSearchFetcher


