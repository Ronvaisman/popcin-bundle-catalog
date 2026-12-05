"""Validate and refresh PopCin's public, metadata-only bundle catalog."""
import argparse
from datetime import date, timedelta
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import urlopen

CATALOG = Path(__file__).with_name("catalog-v1.json")
BASE = {"spider-man-mcu", "star-wars-skywalker", "avengers-infinity-saga", "alien-saga", "planet-of-the-apes-caesar"}
ORDERS = {"release", "chronological", "machete", "essentials", "full-guide"}
ART = re.compile(r"/[A-Za-z0-9_.-]+\.(jpg|jpeg|png|webp)")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def media_key(media):
    prefix = {"movie": "mv", "tv": "tv"}[media["kind"]]
    return f"tmdb:{prefix}:{media['id']}"


def release_day(value):
    if not value:
        return None
    result = date.fromisoformat(value)
    if value != result.isoformat() or result.year < 1880:
        raise ValueError("Dates must be published as YYYY-MM-DD")
    return result


def validate(data):
    if data["schemaVersion"] != 1 or not 1 <= len(data["bundles"]) <= 150 or len(data["media"]) > 1500:
        raise ValueError("Unsupported catalog schema")
    keys = set()
    for item in data["media"]:
        key = media_key(item)
        if key in keys or not isinstance(item["id"], int) or item["id"] <= 0 or not item["name"].strip():
            raise ValueError(f"Invalid media {key}")
        for field in ("poster", "backdrop"):
            if item.get(field) and not ART.fullmatch(item[field]):
                raise ValueError(f"Invalid artwork path for {key}")
        release_day(item.get("releaseDate"))
        release_day(item.get("releaseDateOverride"))
        keys.add(key)

    found = set()
    for bundle in data["bundles"]:
        identity = bundle["id"]
        if not SLUG.fullmatch(identity) or identity in found:
            raise ValueError(f"Invalid bundle ID {identity}")
        found.add(identity)
        if bundle.get("cover") and not ART.fullmatch(bundle["cover"]):
            raise ValueError(f"Invalid bundle cover {identity}")
        if identity not in BASE and (
            bundle.get("category") not in {"movies", "shows", "mixed"}
            or not bundle.get("name") or not bundle.get("synopsis") or not bundle.get("orders")
        ):
            raise ValueError(f"Missing editorial metadata for {identity}")
        observed = set()
        kinds = set()
        for order in bundle.get("orders", []):
            if order["id"] not in ORDERS or order["id"] in observed or not 1 <= len(order["entries"]) <= 100:
                raise ValueError(f"Invalid order in {identity}")
            observed.add(order["id"])
            members = [entry["title"] for entry in order["entries"]]
            if set(members) - keys or len(set(members)) != len(members):
                raise ValueError(f"Unknown or duplicate title for {identity}")
            kinds.update(member.split(":")[1] for member in members)
            if not any("optionalReason" not in entry for entry in order["entries"]):
                raise ValueError(f"No main entries for {identity}")
            if any("optionalReason" in entry and not entry["optionalReason"].strip() for entry in order["entries"]):
                raise ValueError(f"Missing reason for optional entry in {identity}")
        if bundle.get("category") == "mixed" and kinds != {"mv", "tv"}:
            raise ValueError(f"Mixed bundle needs films and series: {identity}")
        if bundle.get("autoCollection") and (
            not isinstance(bundle.get("collectionID"), int) or not bundle["collectionID"] > 0
            or not bundle.get("orders") or bundle["orders"][0]["id"] != "release"
        ):
            raise ValueError(f"Collection refresh requires a primary release order: {identity}")
    if BASE - found:
        raise ValueError("Missing original PopCin bundles")
    if len(render(data).encode()) > 1_048_576:
        raise ValueError("Catalog exceeds the app's download limit")


def render(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def update_title(item, upstream):
    if item["id"] != upstream.get("id") or upstream.get("adult") is True:
        raise ValueError(f"Invalid TMDB title {media_key(item)}")
    name = item.get("nameOverride") or upstream.get("title") or upstream.get("name")
    if name:
        item["name"] = name
    for target, incoming in {
        "releaseDate": item.get("releaseDateOverride") or upstream.get("release_date") or upstream.get("first_air_date"),
        "poster": upstream.get("poster_path"), "backdrop": upstream.get("backdrop_path"),
        "seasonCount": upstream.get("number_of_seasons"),
    }.items():
        if incoming:
            item[target] = incoming


def refresh(data, fetch, today):
    validate(data)
    titles = {media_key(item): item for item in data["media"]}
    for item in data["media"]:
        update_title(item, fetch(f"{item['kind']}/{item['id']}"))

    cutoff = today + timedelta(days=365)
    for bundle in data["bundles"]:
        if not bundle.get("autoCollection"):
            continue
        source = fetch(f"collection/{bundle['collectionID']}")
        if source.get("id") != bundle["collectionID"] or not isinstance(source.get("parts"), list):
            raise ValueError(f"Invalid TMDB collection for {bundle['id']}")
        lineup = bundle["orders"][0]["entries"]
        known = {entry["title"] for entry in lineup}
        released = [
            release_day(titles[entry["title"]].get("releaseDate"))
            for entry in lineup if "optionalReason" not in entry and entry["title"].startswith("tmdb:mv:")
        ]
        latest = max((day for day in released if day and day <= today), default=date.min)
        excluded = set(bundle.get("excludeCollectionTitles", ()))
        new = []
        for movie in source["parts"]:
            if movie.get("media_type", "movie") != "movie" or movie.get("adult") or movie.get("video"):
                continue
            identity = f"tmdb:mv:{movie['id']}"
            day = release_day(movie.get("release_date"))
            if identity not in known and movie["id"] not in excluded and day and latest <= day <= cutoff:
                new.append((day, identity, movie["id"]))
        for _, identity, movie_id in sorted(set(new)):
            details = fetch(f"movie/{movie_id}")
            if (details.get("belongs_to_collection") or {}).get("id") != bundle["collectionID"]:
                continue
            item = titles.get(identity)
            if item is None:
                item = {"id": movie_id, "kind": "movie"}
                update_title(item, details)
                titles[identity] = item
                data["media"].append(item)
            day = release_day(item.get("releaseDate"))
            if not day or not latest <= day <= cutoff:
                continue
            if day > today and details.get("status") not in {"Released", "Post Production", "In Production"}:
                continue
            lineup.append({"title": identity})
            # Insert before a later dated film while keeping any existing
            # optional recommendation attached to the film that follows it.
            for index, entry in enumerate(lineup[:-1]):
                if "optionalReason" in entry:
                    continue
                next_day = release_day(titles[entry["title"]].get("releaseDate"))
                if next_day and day < next_day:
                    first = index
                    while first > 0 and "optionalReason" in lineup[first - 1]:
                        first -= 1
                    lineup.insert(first, lineup.pop())
                    break
    data["media"].sort(key=lambda item: (item["kind"], item["id"]))
    validate(data)
    return data


def tmdb(path):
    key = os.environ.get("TMDB_API_KEY")
    if not key:
        raise SystemExit("TMDB_API_KEY is required for a refresh")
    url = "https://api.themoviedb.org/3/" + path + "?" + urlencode({"api_key": key, "language": "en-US"})
    try:
        with urlopen(url, timeout=15) as response:
            data = json.load(response)
    except (OSError, ValueError) as error:
        code = getattr(error, "code", None)
        raise RuntimeError(f"TMDB request failed for {path}: {code or type(error).__name__}") from None
    return data


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--check", action="store_true", help="Validate without making network requests.")
    options = args.parse_args()
    data = json.loads(CATALOG.read_text())
    if options.check:
        validate(data)
        print(f"Validated {len(data['bundles'])} bundles and {len(data['media'])} titles")
    else:
        data = refresh(data, tmdb, date.today())
        temporary = CATALOG.with_suffix(".tmp")
        temporary.write_text(render(data))
        temporary.replace(CATALOG)


if __name__ == "__main__":
    main()
