"""Requires Hugo extended and PaperMod. The browser test also uses Playwright and Chromium."""
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("hugo"), "Hugo is not installed")
class TestBlog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.site = Path(tmp.name)
        for directory in ("config", "layouts", "assets", "i18n", "themes/PaperMod"):
            shutil.copytree(ROOT / directory, cls.site / directory)
        (cls.site / "static/images").mkdir(parents=True)
        (cls.site / "static/images/profile.jpg").touch()
        (cls.site / "static/pdf").mkdir()
        (cls.site / "static/pdf/document.pdf").touch()
        for pattern in ("*/search.md", "*/search/_index.md", "zh/ai-workbench/_index.md"):
            for source in (ROOT / "content").glob(pattern):
                target = cls.site / source.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        for lang in ("zh", "en"):
            content = cls.site / "content" / lang
            content.mkdir(parents=True, exist_ok=True)
            for day in range(1, 8):
                cover = "cover:\n  image: /images/unavailable.png\n" if day == 7 else ""
                (content / f"post-{day}.md").write_text(
                    f"---\ntitle: {lang} post {day}\ndate: 2025-01-0{day}\n{cover}---\n", encoding="utf-8"
                )
        (cls.site / "content/en/empty.md").touch()
        (cls.site / "content/en/field_notes.html").write_text(
            '<!DOCTYPE html>\n<html><head><title>Notes</title><script src="/article-only.js"></script></head>'
            '<body>Field report</body></html>', encoding="utf-8"
        )
        for name in ("tn.png", "screenshot.png"):
            shutil.copyfile(cls.site / "themes/PaperMod/images" / name, cls.site / "assets" / name)
        (cls.site / "assets/diagram.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        (cls.site / "content/zh/images").mkdir()
        shutil.copyfile(cls.site / "assets/diagram.svg", cls.site / "content/zh/images/Example.svg")
        with (cls.site / "content/zh/post-1.md").open("a", encoding="utf-8") as post:
            post.write("\n![remote](https://example.org/photo.png?v=1#part)\n\n![vector](diagram.svg?v=2#icon)"
                       "\n\n![small](tn.png)\n\n![large](screenshot.png?v=3)\n\n![local](./images/Example.svg?v=4)"
                       "\n\n![Original description](./images/missing.png)\n")

    def build(self, environment):
        output = self.site / environment
        command = ["hugo", "--environment", environment, "--destination", str(output), "--printPathWarnings"]
        if environment == "development":
            command.append("--disableKinds=RSS,sitemap")
        result = subprocess.run(
            command, cwd=self.site, capture_output=True, encoding="utf-8"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return output, result.stdout + result.stderr

    def test_development_indexes(self):
        output, _ = self.build("development")
        self.assertTrue((output / "images/profile.jpg").is_file())
        self.assertTrue((output / "pdf/document.pdf").is_file())
        workbench = output / "zh/ai-workbench"
        self.assertTrue((workbench / "index.json").is_file())
        self.assertEqual((workbench / "index.xml").is_file(),
                         'href="/zh/ai-workbench/index.xml"' in (workbench / "index.html").read_text(encoding="utf-8"))
        for lang in ("zh", "en"):
            with self.subTest(lang=lang):
                index = json.loads((output / lang / "index.json").read_text(encoding="utf-8"))
                expected = {f"{lang} post {i}" for i in range(1, 8)}
                if lang == "en":
                    expected.add("Field notes")
                self.assertEqual({p["title"] for p in index}, expected)
                self.assertEqual(len(index), len(expected))
                for item in index:
                    self.assertNotIn("!doctype", item["description"].lower())
                self.assertTrue(all(f"/{lang}/" in p["permalink"] for p in index))
                self.assertTrue((output / lang / "post-1/index.html").is_file())

    def test_production_pages(self):
        output, log = self.build("production")
        with self.subTest(page="workbench"):
            data = json.loads((output / "zh/ai-workbench/index.json").read_text(encoding="utf-8"))
            self.assertEqual(data["projects"], [])
            page = (output / "zh/ai-workbench/index.html").read_text(encoding="utf-8")
            self.assertIn('href="/zh/ai-workbench/index.json"', page)
            self.assertIn('href="/zh/ai-workbench/index.xml"', page)
            self.assertTrue((output / "zh/ai-workbench/index.xml").is_file())
        for lang in ("zh", "en"):
            home = (output / lang / "index.html").read_text(encoding="utf-8")
            with self.subTest(lang=lang, page="pagination"):
                self.assertEqual(home.count('class="article-card-title"'), 5)
                self.assertTrue((output / lang / "page/2/index.html").is_file())
                article = (output / lang / "post-7/index.html").read_text(encoding="utf-8")
                self.assertFalse("/images/unavailable.png" in home or "/images/unavailable.png" in article)
            with self.subTest(lang=lang, page="search"):
                self.assertTrue((output / lang / "search/index.html").is_file())
                self.assertTrue(f'action="/{lang}/search/"' in home)
                other = "en" if lang == "zh" else "zh"
                self.assertGreaterEqual(home.count(f'hreflang="{other}"'), 2)
        self.assertNotIn("Duplicate content path", log)
        cards = (output / "en/page/2/index.html").read_text(encoding="utf-8")
        self.assertEqual(cards.lower().count("!doctype"), 1)
        self.assertFalse("/article-only.js" in cards or "0001.01.01" in cards)
        self.assertTrue("Field notes" in cards and "/en/empty/" not in cards)
        items = ET.parse(output / "en/index.xml").findall("channel/item")
        self.assertEqual(len(items), 8)
        self.assertEqual(items[-1].findtext("title"), "Field notes")
        self.assertEqual(items[-1].findtext("description"), "Field report")
        self.assertIsNone(items[-1].find("pubDate"))
        post = (output / "zh/post-1/index.html").read_text(encoding="utf-8")
        self.assertTrue("Original description" in post and "images/missing.png" not in post)
        for url in ("https://example.org/photo.png?v=1#part", "/diagram.svg?v=2#icon", "/tn.png",
                    "/zh/images/Example.svg?v=4"):
            self.assertIn(f' src="{url}"', post)
            self.assertIn(f' data-full-src="{url}"', post)
        self.assertIn(' data-full-src="/screenshot.png?v=3"', post)
        self.assertRegex(post, r' src="/screenshot[^"]+\.png\?v=3"')

    @unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright is not installed")
    def test_search_offline(self):
        from playwright.sync_api import expect, sync_playwright

        output, _ = self.build("production")

        def serve(route):
            url = urlsplit(route.request.url)
            path = (output / url.path.lstrip("/")).resolve()
            if url.hostname != "hobbytp.github.io" or not path.is_relative_to(output):
                return route.abort()
            if path.is_dir():
                path /= "index.html"
            return route.fulfill(path=path) if path.is_file() else route.abort()

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.route("**/*", serve)
            page.add_init_script("""
                localStorage.setItem('searchHistory', '{');
                window.draws = 0;
                window.mermaid = {initialize() {}, run() { window.draws++; }};
            """)
            page.goto("https://hobbytp.github.io/en/search/?q=post")
            results = page.locator(".search-result-item")
            expect(results).to_have_count(7)
            query = page.locator("#searchInput")
            query.fill("p")
            expect(results).to_have_count(0)
            query.fill("C++ <vector>")
            query.press("Enter")
            expect(page.locator("#historyList span")).to_have_text("C++ <vector>")
            page.locator("#clearSearch").click(timeout=3000)
            expect(query).to_have_value("")
            page.locator('#sidebar-theme-toggle [data-theme-value="dark"]').click()
            self.assertEqual(page.evaluate("window.draws"), 2)
            browser.close()


if __name__ == "__main__":
    unittest.main()
