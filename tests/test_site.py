"""Check the published tree, including URLs inside media players."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = []
        self.urls = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name == "id":
                self.ids.append(value)
            elif name in {"href", "src", "poster"} and value:
                self.urls.append(value)


class PublishedSite(unittest.TestCase):
    def test_internal_links_assets_and_fragments_resolve(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work)
            subprocess.run([sys.executable, ROOT / "scripts/build_site.py", output], check=True,
                           stdout=subprocess.DEVNULL)
            pages = {path: Page(path) for path in output.glob("*.html")}
            self.assertIn(output / "index.html", pages)
            for path, page in pages.items():
                with self.subTest(page=path.name):
                    self.assertCountEqual(page.ids, set(page.ids))
                for url in page.urls:
                    parts = urlsplit(url)
                    if parts.scheme or parts.netloc:
                        continue
                    with self.subTest(page=path.name, url=url):
                        target = (path.parent / unquote(parts.path)).resolve() if parts.path else path
                        if target.is_dir():
                            target = target / "index.html"
                        self.assertTrue(target.is_relative_to(output))
                        self.assertTrue(target.is_file())
                        if parts.fragment and target in pages:
                            self.assertIn(unquote(parts.fragment), pages[target].ids)
