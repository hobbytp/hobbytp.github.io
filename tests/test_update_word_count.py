import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from update_word_count import process_markdown_file


class TestWordCount(unittest.TestCase):
    def test_cover_writer(self):
        from ai_cover_generator import CoverImageGenerator, HugoArticleUpdater

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "post.md"
            header = 'title: A --- B\ndescription: Test'
            body = "\n\n正文\n\n---\n下一段\n"
            original = f"---\n{header}\n---{body}"
            path.write_text(original, encoding="utf-8")
            updater = HugoArticleUpdater(tmp)
            self.assertTrue(updater.update_article_with_cover(path, r"static\images\photo.webp"))
            text = path.read_text(encoding="utf-8")
            self.assertIn('  image: "/images/photo.webp"', text)
            self.assertTrue(text.endswith("---" + body))
            generator = SimpleNamespace(cache={}, config=SimpleNamespace(output_dir=tmp))
            self.assertTrue(CoverImageGenerator.delete_cover(generator, path))
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_update_preserves_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "post.md"
            body = "\n\n中文\n\n---\n正文\n"
            header = 'title: "A --- B"\ndescription: |\n  ---\n  example'
            path.write_text(f"---\n{header}\n---{body}", encoding="utf-8")
            self.assertEqual(process_markdown_file(path, update=True), (4, 1, True))
            self.assertEqual(path.read_text(encoding="utf-8"),
                             f"---\n{header}\nwordCount: 4\nreadingTime: 1\n---{body}")
            self.assertEqual(process_markdown_file(path, update=True), (4, 1, False))

    def test_malformed_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "post.md"
            for header in ("------\ntitle: Original", "---\ntitle: [", "---\n- item"):
                with self.subTest(header=header):
                    text = f"{header}\n---\n正文\n"
                    path.write_text(text, encoding="utf-8")
                    self.assertFalse(process_markdown_file(path, update=True)[2])
                    self.assertEqual(path.read_text(encoding="utf-8"), text)

    @unittest.skipIf(os.name == "nt", "Run this Git hook test in Bash on Linux or WSL")
    def test_hook_only_stages_complete_content_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "scripts").mkdir()
            for name in ("setup_git_hooks.sh", "update_word_count.py"):
                shutil.copyfile(ROOT / "scripts" / name, repo / "scripts" / name)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["bash", "scripts/setup_git_hooks.sh"], cwd=repo, check=True, capture_output=True)
            (repo / "content").mkdir()
            post = "---\ntitle: Test\n---\n中文\n"
            complete, partial, other = "content/一 篇.md", "content/partial.md", "README.md"
            for name in (complete, partial, other):
                (repo / name).write_text(post, encoding="utf-8")
            subprocess.run(["git", "add", "--", complete, partial, other], cwd=repo, check=True)
            for name in (partial, other):
                (repo / name).write_text(post + "未暂存\n", encoding="utf-8")
            subprocess.run(["bash", ".git/hooks/pre-commit"], cwd=repo, check=True, capture_output=True)
            for name in (partial, other):
                with self.subTest(name=name):
                    self.assertEqual(subprocess.check_output(["git", "show", ":" + name], cwd=repo), post.encode())
                    self.assertEqual((repo / name).read_text(encoding="utf-8"), post + "未暂存\n")
            self.assertIn(b"wordCount: 2", subprocess.check_output(["git", "show", ":" + complete], cwd=repo))


if __name__ == "__main__":
    unittest.main()
