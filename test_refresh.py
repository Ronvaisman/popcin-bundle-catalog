from copy import deepcopy
from datetime import date
import json
import unittest

from refresh import CATALOG, media_key, refresh, validate


class CatalogPublisherTests(unittest.TestCase):
    def test_refresh_inserts_a_new_dated_sequel_and_keeps_story_orders(self):
        catalog = json.loads(CATALOG.read_text())
        before = deepcopy(catalog)
        upstream = {}
        for item in catalog["media"]:
            upstream[f"{item['kind']}/{item['id']}"] = {
                "id": item["id"], "name": item["name"],
                "release_date": item.get("releaseDate"), "status": "Released"
            }
        for collection in [531241, 87096, 10194, 173710]:
            upstream[f"collection/{collection}"] = {"id": collection, "parts": []}
        upcoming = {"id": 900001, "name": "Toy Story Example", "media_type": "movie",
                    "release_date": "2027-06-01", "status": "In Production",
                    "belongs_to_collection": {"id": 10194}}
        upstream.update({"collection/10194": {"id": 10194, "parts": [upcoming]},
                         "movie/900001": upcoming})
        result = refresh(catalog, upstream.__getitem__, date(2026, 12, 6))
        by_id = {bundle["id"]: bundle for bundle in result["bundles"]}
        self.assertEqual(by_id["toy-story"]["orders"][0]["entries"][-1]["title"], "tmdb:mv:900001")
        self.assertEqual(by_id["road-to-doomsday"], next(b for b in before["bundles"] if b["id"] == "road-to-doomsday"))
        self.assertIn("tmdb:mv:900001", [media_key(item) for item in result["media"]])
        validate(result)

    def test_rejects_malformed_or_incomplete_snapshot(self):
        catalog = json.loads(CATALOG.read_text())
        catalog["bundles"][0]["orders"][0]["entries"][0]["title"] = "tmdb:mv:0"
        with self.assertRaises(ValueError):
            validate(catalog)


if __name__ == "__main__":
    unittest.main()
