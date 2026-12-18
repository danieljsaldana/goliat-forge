import importlib.util
import os
import tempfile
from unittest.mock import patch
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('site_builder',Path(__file__).resolve().parents[1]/'scripts/build_site.py')
builder=importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

spec=importlib.util.spec_from_file_location('site_checker',builder.ROOT/'scripts/check_site.py')
checker=importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class SiteMetadataTests(unittest.TestCase):
    def test_pages_hostname_is_recognized_for_fork_metadata(self):
        self.assertTrue(builder.is_github_pages_url('https://example.github.io/product/'))

    def test_path_query_and_lookalike_host_cannot_replace_a_custom_domain(self):
        for url in ['https://example.org/.github.io/product/',
                    'https://example.org/?next=https://example.github.io/',
                    'https://example.github.io.example.org/product/',
                    'https://examplegithub.io/product/',
                    'https://example.github.io@example.org/product/',
                    'https://user@example.github.io/product/']:
            with self.subTest(url=url):
                self.assertFalse(builder.is_github_pages_url(url))

    def test_missing_and_non_https_urls_are_not_pages_origins(self):
        for url in [None,'','http://example.github.io/product/','/example.github.io/']:
            with self.subTest(url=url):
                self.assertFalse(builder.is_github_pages_url(url))


class SharePreviewTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output=Path(temp.name).resolve()/'dist'
        for module in (builder,checker):
            change=patch.object(module,'OUT',self.output)
            change.start()
            self.addCleanup(change.stop)
        with patch.dict(os.environ,{'GOLIAT_SITE_URL':'https://example.org/products/forge/'}):
            builder.build()

    def test_localized_previews_and_icons_work_on_a_custom_base_path(self):
        checker.main()
        for name,card in [('site/index.htm','social-card.png'),('en/index.html','social-card-en.png'),
                          ('docs/product.en.html','social-card-en.png'),('site/diagrams/network.html','social-card.png')]:
            with self.subTest(page=name):
                html=(self.output/name).read_text()
                self.assertIn('https://example.org/products/forge/assets/'+card+'?v=',html)

    def test_rejects_spanish_card_on_the_english_page(self):
        path=self.output/'en/index.html'
        path.write_text(path.read_text().replace('social-card-en.png','social-card.png'))
        with self.assertRaisesRegex(SystemExit,'en/index.html: incorrect og:image'):
            checker.main()

    def test_rejects_stale_icon_hash_and_wrong_icon_dimensions(self):
        path=self.output/'site/index.htm'
        path.write_text(path.read_text().replace('favicon.svg?v=','favicon.svg?v=old'))
        self.assertTrue(checker.check_png(self.output/'assets/favicon-32.png',(180,180)))
        with self.assertRaisesRegex(SystemExit,'site/index.htm: incorrect or stale favicon.svg'):
            checker.main()
