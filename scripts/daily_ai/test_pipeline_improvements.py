import datetime
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from scripts.daily_ai.config.config_loader import LLMConfig
from scripts.daily_ai.fetchers.google_search import GoogleSearchFetcher
from scripts.daily_ai.generators import ai_client as ai_client_mod
from scripts.daily_ai.main import Orchestrator
from scripts.daily_ai.models import ArticleItem, ModelItem, PaperItem
from scripts.daily_ai.processors.quality_scorer import QualityScorer


def _make_rss_xml(recent_pub: str, old_pub: str) -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Google News</title>
    <item>
      <title>DeepSeek Releases V4 Open Weights - Reuters</title>
      <link>https://news.google.com/rss/articles/CBMiTest1</link>
      <pubDate>{recent_pub}</pubDate>
      <description>&lt;a href="https://news.google.com/rss/articles/CBMiTest1"&gt;DeepSeek Releases V4 Open Weights&lt;/a&gt; Reuters</description>
      <source url="https://www.reuters.com">Reuters</source>
    </item>
    <item>
      <title>Stale AI News Story - TechCrunch</title>
      <link>https://news.google.com/rss/articles/CBMiOld</link>
      <pubDate>{old_pub}</pubDate>
      <description>Old item should be filtered out by time window.</description>
      <source url="https://techcrunch.com">TechCrunch</source>
    </item>
    <item>
      <title>Viral Thread on AI - X</title>
      <link>https://news.google.com/rss/articles/CBMiNoise</link>
      <pubDate>{recent_pub}</pubDate>
      <description>Social media noise should be filtered out.</description>
      <source url="https://x.com">X</source>
    </item>
  </channel>
</rss>""".encode("utf-8")


class TestGoogleSearchFetcher(unittest.TestCase):
    @patch("scripts.daily_ai.fetchers.google_search.requests.get")
    @patch("scripts.daily_ai.fetchers.google_search.requests.post")
    @patch("scripts.daily_ai.fetchers.google_search.env_config")
    def test_serper_primary_success_filters_noise(self, mock_env, mock_post, mock_get):
        mock_env.SERPER_API_KEY = "test-serper-key"
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "organic": [
                {
                    "title": "DeepSeek R2 Technical Report",
                    "link": "https://www.deepseek.com/news/r2",
                    "snippet": "DeepSeek announces open-weights reasoning model.",
                    "date": "1 day ago",
                },
                {
                    "title": "Random Tweet",
                    "link": "https://x.com/someone/status/123",
                    "snippet": "Social media post",
                },
            ]
        }
        mock_post.return_value = mock_resp

        fetcher = GoogleSearchFetcher()
        items = fetcher.fetch()

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "DeepSeek R2 Technical Report")
        self.assertEqual(items[0].source, "Serper (deepseek.com)")
        self.assertEqual(items[0].published_date, "1 day ago")
        mock_get.assert_not_called()

        _, kwargs = mock_post.call_args
        self.assertEqual(kwargs["headers"]["X-API-KEY"], "test-serper-key")
        self.assertEqual(kwargs["json"]["tbs"], "qdr:d2")

    @patch("scripts.daily_ai.fetchers.google_search.requests.get")
    @patch("scripts.daily_ai.fetchers.google_search.requests.post")
    @patch("scripts.daily_ai.fetchers.google_search.env_config")
    def test_fallback_to_google_news_rss_on_serper_error(self, mock_env, mock_post, mock_get):
        mock_env.SERPER_API_KEY = "test-serper-key"
        mock_serper_resp = MagicMock()
        mock_serper_resp.status_code = 429
        mock_serper_resp.text = "Quota exceeded"
        mock_post.return_value = mock_serper_resp

        now = datetime.datetime.now(datetime.timezone.utc)
        recent_pub = (now - datetime.timedelta(hours=3)).strftime("%a, %d %b %Y %H:%M:%S GMT")
        old_pub = (now - datetime.timedelta(days=5)).strftime("%a, %d %b %Y %H:%M:%S GMT")

        mock_rss_resp = MagicMock()
        mock_rss_resp.status_code = 200
        mock_rss_resp.content = _make_rss_xml(recent_pub, old_pub)
        mock_get.return_value = mock_rss_resp

        fetcher = GoogleSearchFetcher(hours_back=48)
        items = fetcher.fetch()

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "DeepSeek Releases V4 Open Weights")
        self.assertEqual(items[0].source, "Google News (reuters.com)")
        mock_get.assert_called_once()

    @patch("scripts.daily_ai.fetchers.google_search.requests.get")
    @patch("scripts.daily_ai.fetchers.google_search.requests.post")
    @patch("scripts.daily_ai.fetchers.google_search.env_config")
    def test_fallback_to_google_news_rss_when_serper_key_missing(self, mock_env, mock_post, mock_get):
        mock_env.SERPER_API_KEY = None
        now = datetime.datetime.now(datetime.timezone.utc)
        recent_pub = (now - datetime.timedelta(hours=1)).strftime("%a, %d %b %Y %H:%M:%S GMT")
        old_pub = (now - datetime.timedelta(days=4)).strftime("%a, %d %b %Y %H:%M:%S GMT")

        mock_rss_resp = MagicMock()
        mock_rss_resp.status_code = 200
        mock_rss_resp.content = _make_rss_xml(recent_pub, old_pub)
        mock_get.return_value = mock_rss_resp

        fetcher = GoogleSearchFetcher()
        items = fetcher.fetch()

        mock_post.assert_not_called()
        mock_get.assert_called_once()
        self.assertEqual(len(items), 1)


class TestOrchestratorLazyFallback(unittest.TestCase):
    def _build_orchestrator_with_mock_fetchers(self, focus_count: int):
        orch = Orchestrator.__new__(Orchestrator)
        rss_fetcher = MagicMock()
        rss_fetcher.name = "MockRSS"
        rss_fetcher.fetch.return_value = [
            ArticleItem(title=f"RSS Item {i}", url=f"https://openai.com/{i}", source="OpenAI News")
            for i in range(focus_count)
        ]

        empty_fetcher = MagicMock()
        empty_fetcher.name = "MockEmpty"
        empty_fetcher.fetch.return_value = []

        orch.fetchers = {
            "official_rss": rss_fetcher,
            "google_search": empty_fetcher,
            "hacker_news": empty_fetcher,
            "hf_models": empty_fetcher,
            "arxiv_papers": empty_fetcher,
            "hf_papers": empty_fetcher,
            "github_projects": empty_fetcher,
            "applications": empty_fetcher,
        }
        orch._fallback_fetcher = None
        fallback_instance = MagicMock()
        fallback_instance.fetch.return_value = [
            ArticleItem(title="Fallback News", url="https://example.com/fb", source="DuckDuckGo")
        ]
        fallback_cls = MagicMock(return_value=fallback_instance)
        orch._fallback_fetcher_cls = fallback_cls
        return orch, fallback_cls, fallback_instance

    def test_lazy_fallback_skipped_when_focus_news_sufficient(self):
        orch, fallback_cls, fallback_instance = self._build_orchestrator_with_mock_fetchers(focus_count=5)
        data = orch._fetch_all()

        self.assertEqual(len(data["focus_news"]), 5)
        self.assertNotIn("perplexity_news", data)
        fallback_cls.assert_not_called()
        fallback_instance.fetch.assert_not_called()

    def test_lazy_fallback_triggered_when_focus_news_insufficient(self):
        orch, fallback_cls, fallback_instance = self._build_orchestrator_with_mock_fetchers(focus_count=2)
        data = orch._fetch_all()

        self.assertEqual(len(data["focus_news"]), 2)
        self.assertIn("perplexity_news", data)
        self.assertEqual(len(data["perplexity_news"]), 1)
        fallback_cls.assert_called_once()
        fallback_instance.fetch.assert_called_once()


class TestQualityScorerDomainAuthority(unittest.TestCase):
    def setUp(self):
        self.scorer = QualityScorer()

    def test_tier1_official_domain_from_serper_gets_bonus(self):
        official_search_item = ArticleItem(
            title="FlashProve: Provable Inference Library",
            url="https://assets.claude.com/paper.pdf",
            source="Serper (assets.claude.com)",
            description="Official technical report on provable inference systems.",
        )
        unknown_blog_item = ArticleItem(
            title="FlashProve: Provable Inference Library",
            url="https://notopenai.com/blog/post",
            source="Serper (notopenai.com)",
            description="Official technical report on provable inference systems.",
        )
        score_official = self.scorer._calculate_score(official_search_item)
        score_unknown = self.scorer._calculate_score(unknown_blog_item)

        self.assertAlmostEqual(score_official - score_unknown, 3.0, places=2)

    def test_tier2_media_domain_extracted_from_google_news_source(self):
        gnews_reuters = ArticleItem(
            title="AI Chip Demand Surges Globally",
            url="https://news.google.com/rss/articles/CBMiExample",
            source="Google News (reuters.com)",
            description="Global semiconductor manufacturers report record demand.",
        )
        unknown_gnews = ArticleItem(
            title="AI Chip Demand Surges Globally",
            url="https://news.google.com/rss/articles/CBMiExample2",
            source="Google News (randomsite.xyz)",
            description="Global semiconductor manufacturers report record demand.",
        )
        score_reuters = self.scorer._calculate_score(gnews_reuters)
        score_unknown = self.scorer._calculate_score(unknown_gnews)

        self.assertAlmostEqual(score_reuters - score_unknown, 2.0, places=2)

    def test_non_article_entities_not_inflated_by_domain_bonus(self):
        hf_model = ModelItem(
            title="some-org/small-model",
            url="https://huggingface.co/some-org/small-model",
            source="Hugging Face",
            description="任务类型: audio-classification | 社区点赞: 12 | 下载量: 300",
            pipeline_tag="audio-classification",
            downloads=300,
        )
        # 不应因为 huggingface.co 域名获得 +3.0
        self.assertLess(self.scorer._calculate_score(hf_model), 7.0)

        hf_paper = PaperItem(
            title="Curated Paper On Neural Networks",
            url="https://huggingface.co/papers/2612.00001",
            source="HF Daily Papers",
            description="社区推荐: 50 Upvotes | Strong novel method for neural scaling.",
            authors=["Alice", "Bob"],
        )
        raw_arxiv = PaperItem(
            title="Curated Paper On Neural Networks",
            url="http://arxiv.org/pdf/2612.00001",
            source="arXiv",
            description="Strong novel method for neural scaling and efficiency.",
            authors=["Alice", "Bob"],
        )
        self.assertGreater(
            self.scorer._calculate_score(hf_paper),
            self.scorer._calculate_score(raw_arxiv),
        )


class TestGeminiClientApiVersionFix(unittest.TestCase):
    def test_llm_config_loads_daily_report_api_version(self):
        cfg = LLMConfig()
        self.assertEqual(cfg.provider_name, "Google")
        self.assertEqual(cfg.model_name, "gemini-3-flash-preview")
        self.assertEqual(cfg.api_version, "v1beta")

    def test_resolve_google_api_version_rules(self):
        with patch.dict("os.environ", {}, clear=False):
            self.assertEqual(ai_client_mod.resolve_google_api_version("gemini-3-flash-preview"), "v1beta")
            self.assertEqual(ai_client_mod.resolve_google_api_version("gemini-exp-1206"), "v1beta")
            self.assertIsNone(ai_client_mod.resolve_google_api_version("gemini-3-flash"))
            self.assertEqual(ai_client_mod.resolve_google_api_version("gemini-3-flash", "v1beta"), "v1beta")

    def test_create_google_client_passes_http_options_v1beta(self):
        fake_genai = types.SimpleNamespace()
        fake_http_options = MagicMock(side_effect=lambda api_version: {"wrapped_api_version": api_version})
        fake_genai.types = types.SimpleNamespace(HttpOptions=fake_http_options)
        fake_genai.Client = MagicMock(return_value="MOCK_CLIENT")

        with patch.object(ai_client_mod, "genai", fake_genai):
            client, version = ai_client_mod.create_google_client(" key-123 ", "gemini-3-flash-preview", None)

        self.assertEqual(client, "MOCK_CLIENT")
        self.assertEqual(version, "v1beta")
        fake_http_options.assert_called_once_with(api_version="v1beta")
        fake_genai.Client.assert_called_once_with(
            api_key="key-123",
            http_options={"wrapped_api_version": "v1beta"},
        )

    def test_generate_auto_switches_from_v1_404_to_v1beta(self):
        v1_client = MagicMock()
        v1_chat = MagicMock()
        v1_chat.send_message.side_effect = RuntimeError(
            "404 NOT_FOUND. models/gemini-custom is not found for API version v1"
        )
        v1_client.chats.create.return_value = v1_chat

        v1beta_client = MagicMock()
        v1beta_chat = MagicMock()
        v1beta_chat.send_message.return_value = types.SimpleNamespace(text="recovered on v1beta")
        v1beta_client.chats.create.return_value = v1beta_chat

        fake_cfg = types.SimpleNamespace(
            api_key="fake-key",
            use_google_sdk=True,
            model_name="gemini-custom",
            temperature=0.0,
            api_version=None,
            bk_api_key=None,
            use_google_sdk_bk=False,
        )

        with patch.object(ai_client_mod, "config", fake_cfg), \
             patch.object(ai_client_mod, "genai", object()), \
             patch.object(
                 ai_client_mod,
                 "create_google_client",
                 side_effect=[(v1_client, None), (v1beta_client, "v1beta")],
             ) as mock_factory:
            client = ai_client_mod.AIClient()
            out = client.generate("hello")

        self.assertEqual(out, "recovered on v1beta")
        self.assertEqual(client.google_api_version, "v1beta")
        self.assertEqual(mock_factory.call_count, 2)


if __name__ == "__main__":
    unittest.main()
