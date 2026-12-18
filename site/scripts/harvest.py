"""Refresh the FEEL snapshot from HAL for the bilingual Astro build."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

OUTPUT = Path(__file__).resolve().parents[1] / "src/data/publications.json"
QUERY = "collCode_s:FEEL"
FIELDS = ("halId_s,version_i,title_s,en_title_s,fr_title_s,authFullName_s,"
          "producedDate_s,docType_s,doiId_s,journalTitle_s,conferenceTitle_s")


def fetch_page(start):
    params = urlencode(dict(q=QUERY, fl=FIELDS, sort="docid asc", rows=100, start=start, wt="json"))
    request = Request("https://api.archives-ouvertes.fr/search/?" + params,
                      headers={"User-Agent": "FeelppPublications/1.0 (+https://feelpp.org)"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return json.load(response)["response"]
        except (URLError, TimeoutError, json.JSONDecodeError):
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))


def first(value):
    if isinstance(value, list):
        value = next(iter(value), "")
    return " ".join((value or "").split())


def normalize(doc):
    identifier = doc["halId_s"]
    title = first(doc["title_s"])
    date = doc["producedDate_s"]
    authors = doc["authFullName_s"]
    if not (re.fullmatch(r"[a-zA-Z0-9-]+-\d+", identifier) and title
            and re.fullmatch(r"\d{4}(-\d{2}){0,2}", date)
            and isinstance(authors, list) and authors and all(map(first, authors))):
        raise ValueError(f"Invalid record {identifier}")
    doi = first(doc.get("doiId_s"))
    return dict(id=identifier, version=int(doc.get("version_i", 1)), date=date,
                fr=first(doc.get("fr_title_s")) or title, en=first(doc.get("en_title_s")) or title,
                authors=authors, type=doc["docType_s"],
                venue=first(doc.get("journalTitle_s")) or first(doc.get("conferenceTitle_s")),
                doi=doi if doi.startswith("10.") else "")


def harvest(fetch=fetch_page, output=OUTPUT):
    records = {}
    start = 0
    total = None
    while total is None or start < total:
        page = fetch(start)
        if total is None:
            total = page["numFound"]
        docs = page["docs"]
        if (not docs or total != page["numFound"] or page["start"] != start
                or start + len(docs) > total or not page.get("numFoundExact", True)):
            raise ValueError("Empty, partial or changing HAL response")
        for doc in docs:
            item = normalize(doc)
            previous = records.get(item["id"])
            if previous and previous["version"] == item["version"]:
                raise ValueError("Repeated record across HAL pages")
            if not previous or previous["version"] < item["version"]:
                records[item["id"]] = item
        start += len(docs)
    items = sorted(records.values(), key=lambda p: (p["date"], p["id"]), reverse=True)
    snapshot = dict(query=QUERY, harvested=datetime.now(timezone.utc).isoformat(), items=items)
    temp = output.with_suffix(".tmp")
    temp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(output)
    print(f"FEEL: saved {len(items)} publications from {total} records")


if __name__ == "__main__":
    harvest()
