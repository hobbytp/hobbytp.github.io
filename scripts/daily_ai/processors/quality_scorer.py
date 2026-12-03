import re
from typing import List, Set
from urllib.parse import urlparse
from scripts.daily_ai.models import BaseItem, GitHubProjectItem, ModelItem, PaperItem

# 官方与顶级权威信源（按来源名匹配）
TIER1_OFFICIAL_SOURCES = {
    'openai news', 'anthropic news', 'google deepmind blog', 'google ai blog',
    'hugging face blog', 'microsoft ai blog', 'meta ai blog'
}

TIER2_MEDIA_SOURCES = {
    'hacker news', 'hf daily papers', 'techcrunch', 'the verge', 'venturebeat',
    '机器之心', '量子位', 'reuters', 'bloomberg', 'financial times',
    'mit technology review', 'ars technica', 'wired', 'the information', 'cnbc'
}

# 一线 AI 实验室与大厂官方域名（按 URL / 来源域名后缀匹配，加 +3.0）
TIER1_OFFICIAL_DOMAINS = {
    'openai.com', 'anthropic.com', 'claude.com', 'deepmind.google', 'blog.google',
    'ai.google.dev', 'research.google', 'cloud.google.com', 'huggingface.co',
    'microsoft.com', 'ai.meta.com', 'about.fb.com', 'deepseek.com', 'mistral.ai',
    'x.ai', 'qwenlm.github.io', 'qwen.ai', 'nvidia.com', 'cohere.com',
    'stability.ai', 'allenai.org', 'baai.ac.cn', 'zhipuai.cn', 'moonshot.cn',
    'minimax.io', '01.ai', 'machinelearning.apple.com', 'aws.amazon.com'
}

# 权威科技/财经媒体与科研出版物域名（按 URL / 来源域名后缀匹配，加 +2.0）
TIER2_MEDIA_DOMAINS = {
    'techcrunch.com', 'theverge.com', 'venturebeat.com', 'jiqizhixin.com', 'qbitai.com',
    'reuters.com', 'bloomberg.com', 'ft.com', 'wsj.com', 'cnbc.com', 'theinformation.com',
    'wired.com', 'arstechnica.com', 'technologyreview.com', 'mit.edu', 'stanford.edu',
    'nature.com', 'science.org', 'arxiv.org', 'semafor.com', 'zdnet.com',
    'infoq.com', 'infoq.cn', '36kr.com', 'leiphone.com', 'syncedreview.com',
    'marktechpost.com', 'simonwillison.net', 'latent.space'
}

_SOURCE_DOMAIN_PATTERN = re.compile(r'\(([a-z0-9.-]+\.[a-z]{2,})\)')

# 深度技术关键词
TECHNICAL_KEYWORDS = [
    'deepseek', 'gpt-5', 'claude 3.7', 'claude 4', 'gemini 2', 'gemini 3',
    'qwen', 'llama', 'reasoning', 'chain-of-thought', 'rlhf', 'agentic', 'mcp',
    'multimodal', 'inference', 'quantization', 'sota', 'open-weights',
    'sparse attention', 'mixture-of-experts', 'moe', 'transformer'
]

# 低信息量/噪声关键词（扣分项）
NOISE_KEYWORDS = [
    'hiring', 'salary', 'career', 'layoff', 'complaint', 'lawsuit', 'rumor',
    'deal', 'discount', 'free trial', 'newsletter', 'opinion'
]


class QualityScorer:
    """四维质量评分雷达：信源/域名权威度 + 社区热度/增速 + 技术深度关键词 + 噪声惩罚"""

    @staticmethod
    def _extract_candidate_domains(url: str, source: str) -> List[str]:
        """从条目 URL 与来源标识（如 Serper (deepseek.com) / Google News (reuters.com)）中提取候选域名"""
        domains: List[str] = []
        if url:
            host = urlparse(url).netloc.lower().split(":")[0]
            if host.startswith("www."):
                host = host[4:]
            if host and host != "news.google.com":
                domains.append(host)

        if source:
            match = _SOURCE_DOMAIN_PATTERN.search(source.lower())
            if match:
                src_host = match.group(1)
                if src_host.startswith("www."):
                    src_host = src_host[4:]
                if src_host and src_host not in domains:
                    domains.append(src_host)

        return domains

    @staticmethod
    def _matches_domain(domains: List[str], domain_set: Set[str]) -> bool:
        for host in domains:
            if any(host == d or host.endswith(f".{d}") for d in domain_set):
                return True
        return False

    def process(self, items: List[BaseItem]) -> List[BaseItem]:
        for item in items:
            item.quality_score = self._calculate_score(item)
        # 按评分降序排列
        return sorted(items, key=lambda x: x.quality_score, reverse=True)
          
    def _calculate_score(self, item: BaseItem) -> float:
        score = 5.0
        src_lower = (item.source or "").lower()
        content_lower = f"{item.title} {item.description or ''}".lower()
        candidate_domains = self._extract_candidate_domains(item.url, item.source)
        
        # 1. 信源与域名权威度加权（RSS 来源名覆盖所有条目；域名权威度仅作用于新闻/文章类条目，避免影响模型/论文/GitHub 自身排序区分度）
        is_article_like = not isinstance(item, (ModelItem, PaperItem, GitHubProjectItem))
        if (
            any(t1 in src_lower for t1 in TIER1_OFFICIAL_SOURCES)
            or (is_article_like and self._matches_domain(candidate_domains, TIER1_OFFICIAL_DOMAINS))
        ):
            score += 3.0
        elif (
            any(t2 in src_lower for t2 in TIER2_MEDIA_SOURCES)
            or (is_article_like and self._matches_domain(candidate_domains, TIER2_MEDIA_DOMAINS))
        ):
            score += 2.0
            
        # 2. 根据不同实体类型的热度指标加权
        if isinstance(item, GitHubProjectItem):
            # Star 总量与每日爆发增速
            score += min(2.5, item.stars / 300)
            score += min(2.5, item.stars_per_day / 25)
        elif isinstance(item, ModelItem):
            # 下载量与任务类型
            score += min(3.0, item.downloads / 2000)
            if hasattr(item, 'pipeline_tag') and any(tag in str(item.pipeline_tag) for tag in ['text-generation', 'image-to-video', 'vision']):
                score += 1.0
        elif isinstance(item, PaperItem):
            # 作者团队与学术突破
            authors_count = len(item.authors)
            score += min(1.5, authors_count * 0.3)
            if 'upvotes' in (item.description or '').lower():
                score += 1.5
                
        # 3. 技术深度与重大突破关键词匹配
        matched_kw_count = sum(1 for kw in TECHNICAL_KEYWORDS if kw in content_lower)
        score += min(2.0, matched_kw_count * 0.7)
        
        # 4. 噪声抑制与扣分项
        matched_noise_count = sum(1 for nkw in NOISE_KEYWORDS if nkw in content_lower)
        score -= min(3.0, matched_noise_count * 1.0)
        
        # 标题过短或描述为空惩罚
        if len(item.title) < 10:
            score -= 1.5
        if not item.description or len(item.description) < 15:
            score -= 1.0
            
        # 强制限制在 [1.0, 10.0] 区间
        return round(min(10.0, max(1.0, score)), 2)

