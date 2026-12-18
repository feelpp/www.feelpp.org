"""Build a one-way news index from public announcements and original articles."""
import json
import re
import subprocess
import time
from datetime import date
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree

from bs4 import BeautifulSoup

OUTPUT = Path(__file__).resolve().parents[1] / "src/data/news.json"
PARTNERS = {
    "Cemosis": ("https://www.cemosis.fr", "news"),
    "Ktirio": ("https://ktirio.fr", "stories"),
}
MENTION = re.compile(r"(?<!\w)(?:feel\+\+|feelpp)(?!\w)", re.I)
DISCUSSION = re.compile(r"https://github\.com/(?:orgs/feelpp|feelpp/feelpp)/discussions/(\d+)/?")
STORY = re.compile(r"/(en|fr)/(news|stories)/([a-zA-Z0-9_-]+)/?")
QUERY = """
query($cursor:String) {
  repository(owner:"feelpp",name:"feelpp") {
    isPrivate
    discussions(first:100, after:$cursor, categoryId:"DIC_kwDOAEMGj84B9v9c",
                orderBy:{field:CREATED_AT,direction:DESC}) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { number title url createdAt category { slug } }
    }
  }
}
"""


def github_page(cursor):
    result = subprocess.run(
        ["gh", "api", "graphql", "--input", "-"], text=True, timeout=60, check=True,
        input=json.dumps({"query": QUERY, "variables": {"cursor": cursor}}),
        stdout=subprocess.PIPE,
    )
    response = json.loads(result.stdout)
    if response.get("errors"):
        raise ValueError("GitHub returned an incomplete result")
    repo = response["data"]["repository"]
    if repo["isPrivate"]:
        raise ValueError("Private discussions cannot be published")
    return repo["discussions"]


def announcements(fetch=github_page):
    cursor = None
    items = {}
    while True:
        page = fetch(cursor)
        for node in page["nodes"]:
            match = DISCUSSION.fullmatch(node["url"])
            number = node["number"]
            if (not match or int(match[1]) != number or number in items
                    or node["category"]["slug"] != "announcements" or not node["title"].strip()):
                raise ValueError("Invalid announcement")
            entry = {"title": node["title"].strip(), "url": node["url"]}
            items[number] = dict(source="GitHub", date=node["createdAt"][:10],
                                 en=entry, fr=entry)
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
        if not cursor or not page["nodes"]:
            raise ValueError("Invalid discussion cursor")
    if not items or len(items) != page["totalCount"]:
        raise ValueError("Incomplete announcement list")
    return list(items.values())


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read(url):
    request = Request(url, headers={"User-Agent": "FeelppNews/1.0 (+https://feelpp.org)"})
    for attempt in range(3):
        try:
            with build_opener(NoRedirect).open(request, timeout=20) as response:
                return response.read().decode("utf-8")
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))


def story_urls(origin, section, fetch):
    # Discover detail pages only. Never follow links from news feeds or story bodies.
    def locations(url):
        return [el.text for el in ElementTree.fromstring(fetch(url)).findall("./*/{*}loc")]

    urls = set()
    for sitemap in locations(origin + "/sitemap-index.xml"):
        if not re.fullmatch(re.escape(origin) + r"/sitemap-\d+\.xml", sitemap):
            raise ValueError("Unknown sitemap origin or format")
        for url in locations(sitemap):
            if url.startswith(origin + "/"):
                match = STORY.fullmatch(url[len(origin):])
                if match and match[2] == section:
                    urls.add((match[3], match[1], url))
    if not urls:
        raise ValueError(f"No article pages found at {origin}")
    return sorted(urls)


def article(html, url):
    soup = BeautifulSoup(html, "html.parser")
    canonical = soup.select_one('link[rel="canonical"]')
    if not canonical:
        raise ValueError(f"Missing canonical URL at {url}")
    if urljoin(url, canonical["href"]).rstrip("/") != url.rstrip("/"):
        return None
    # Ignore explicit syndication, including Cemosis mirrors of GitHub posts.
    for source in soup.select(".source-link a[href], a[rel=via], [data-original-url]"):
        target = urlsplit(urljoin(url, source.get("data-original-url") or source.get("href")))
        if (target.hostname in {"feelpp.org", "www.feelpp.org"}
                or DISCUSSION.fullmatch(f"https://{target.netloc}{target.path}")
                or re.match(r"^/(fr|en)/(discussions|news|stories)/", target.path)):
            return None
    body = soup.select_one("article")
    title = soup.select_one("h1")
    if not body or not title or not title.get_text(strip=True):
        raise ValueError(f"Article structure changed at {url}")
    for extra in body.select("nav, footer, script, style, aside, [hidden], .source-link"):
        extra.decompose()
    text = " ".join(el.get_text(" ", strip=True) for el in soup.select("h1, .page-intro .lead, article"))
    published = soup.select_one(".page-intro time[datetime], article time[datetime]")
    metadata = soup.select_one('meta[property="article:published_time"]')
    stamp = published["datetime"] if published else metadata["content"] if metadata else ""
    return ({"title": title.get_text(" ", strip=True), "url": url},
            date.fromisoformat(stamp[:10]).isoformat() if stamp else "",
            bool(MENTION.search(text)))


def partners(source, fetch=read):
    origin, section = PARTNERS[source]
    groups = {}
    for slug, lang, url in story_urls(origin, section, fetch):
        groups.setdefault(slug, {})[lang] = article(fetch(url), url)
    items = []
    for versions in groups.values():
        if None in versions.values() or not any(v[2] for v in versions.values()):
            continue
        fallback = next(iter(versions.values()))
        items.append(dict(source=source, date=fallback[1],
                          en=versions.get("en", fallback)[0], fr=versions.get("fr", fallback)[0]))
    return items


def combine(items):
    # Keep one entry per original URL or matching bilingual headline.
    seen = set()
    output = []
    for item in items:
        keys = set()
        for lang in ("fr", "en"):
            entry = item[lang]
            keys.add(entry["url"].rstrip("/"))
            keys.add(re.sub(r"[^\w+]", "", entry["title"].casefold()))
        if not seen.intersection(keys):
            output.append(item)
        seen.update(keys)
    return sorted(output, key=lambda row: row["date"], reverse=True)


def main():
    items = announcements()
    print(f"GitHub Announcements: {len(items)}")
    for source in PARTNERS:
        matches = partners(source)
        print(f"{source}: {len(matches)} matching stories")
        items.extend(matches)
    result = combine(items)
    temp = OUTPUT.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(OUTPUT)
    print(f"Saved {len(result)} unique news items")


if __name__ == "__main__":
    main()
