import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from harvest import harvest


def record(number, date, version=1):
    return dict(halId_s=f"hal-{number}", producedDate_s=date, version_i=version,
                title_s=["Original"], fr_title_s=["Titre"], authFullName_s=["An Author"],
                docType_s="ART")


class HarvestTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "snapshot.json"
        self.output.write_text("unchanged")

    def test_multiple_pages_and_versions(self):
        rows = [record(1, "2024"), record(2, "2025-03"), record(1, "2026-02-01", 2)]
        harvest(lambda i: dict(numFound=len(rows), start=i, docs=rows[i:i+2]), self.output)
        items = json.loads(self.output.read_text())["items"]
        self.assertEqual([p["version"] for p in items], [2, 1])
        self.assertEqual((items[0]["fr"], items[0]["en"]), ("Titre", "Original"))

    def test_preserve_snapshot(self):
        for docs in ([], [record(1, "2024")], [record(2, "2025"), {}]):
            with self.assertRaises((KeyError, ValueError)):
                harvest(lambda i: dict(numFound=2, start=i, docs=docs[i:]), self.output)
            self.assertEqual(self.output.read_text(), "unchanged")


if __name__ == "__main__":
    unittest.main()
