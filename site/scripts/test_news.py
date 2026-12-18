import unittest

from news import announcements, article, combine, partners


URL = "https://www.cemosis.fr/en/news/example/"
GITHUB = "https://github.com/orgs/feelpp/discussions/42"


def page(url=URL, body="Feel++", source=""):
    return f"""<link rel="canonical" href="{url}">
    <nav>Feel++</nav><div class="page-intro"><h1>Example</h1>
    <time datetime="2026-03-01T10:00:00Z">March</time></div>
    <article>{body}</article><footer>Feel++</footer>{source}"""


class NewsTest(unittest.TestCase):
    def test_require_visible_mention(self):
        for body in ("Feel++", "a Feelpp simulation", "FEEL++"):
            self.assertTrue(article(page(body=body), URL)[2])
        for body in ("Feeling", "A city", '<a href="https://feelpp.org">backend</a>'):
            self.assertFalse(article(page(body=body), URL)[2])

    def test_reject_syndication(self):
        self.assertIsNone(article(page(url="https://feelpp.org/en/#news"), URL))
        for link in (GITHUB, "/en/discussions/42/", "https://feelpp.org/fr/#news",
                     "https://ktirio.fr/en/stories/paris/"):
            source = f'<p class="source-link"><a href="{link}">Original</a></p>'
            self.assertIsNone(article(page(source=source), URL))

    def test_discovery_and_translation(self):
        origin = "https://www.cemosis.fr"
        fr = URL.replace("/en/", "/fr/")
        sites = {
            origin + "/sitemap-index.xml": "<sitemapindex><sitemap><loc>" + origin +
            "/sitemap-0.xml</loc></sitemap></sitemapindex>",
            origin + "/sitemap-0.xml": "<urlset>" + "".join(
                f"<url><loc>{url}</loc></url>" for url in [
                    URL, fr, origin + "/en/discussions/42/", origin + "/en/news/",
                    "https://feelpp.org/en/news/example/"]) + "</urlset>",
            URL: page(), fr: page(fr, "Calcul").replace("Example", "Exemple"),
        }
        items = partners("Cemosis", sites.__getitem__)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["fr"]["title"], "Exemple")
        self.assertEqual(items[0]["date"], "2026-03-01")

    def test_announcement_priority_and_pagination(self):
        def fetch(cursor):
            n = 43 if cursor else 42
            return dict(totalCount=2, pageInfo=dict(hasNextPage=not cursor, endCursor="next"),
                        nodes=[dict(number=n, createdAt="2026-03-01T10:00:00Z",
                                    category={"slug":"announcements"}, title=f"Release {n}",
                                    url=GITHUB.replace("42", str(n)))])
        rows = announcements(fetch)
        mirror = dict(title="RELEASE 42!", url=URL)
        result = combine(rows + [dict(source="Cemosis", date="", en=mirror, fr=mirror)])
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["en"]["url"], GITHUB)
        with self.assertRaises(ValueError):
            announcements(lambda cursor: dict(fetch(cursor),totalCount=3))


if __name__ == "__main__":
    unittest.main()
