#!/usr/bin/env python3
"""Turns a folder of .storypack files into the book shelf that the app's "Get books" screen reads.

    python3 publish.py books/ site/

A book's category is the folder it is in, such as books/classic-books/. A book that is not in a category
folder uses "category" in its pack.json.

Writes site/books.json, site/files/ and site/covers/. Put the site folder on any web host.
Needs only Python 3.9 or newer. If any file has a problem, nothing is written.
"""
import csv
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

ID = re.compile(r"[a-z0-9-]+")
PAGE = re.compile(r"pages/\d+\.svg")
MAX_BYTES = 50_000_000
# The home page shelves. The app has the same list in BookCategory.kt: change both together.
CATEGORIES = ["classic-books", "world-around-you", "inkling-special", "general-knowledge", "stories-from-past"]


def read_pack(path, src):
    """The facts the shelf needs from one .storypack. Raises ValueError in plain words."""
    place = path.relative_to(src)
    folder = place.parts[0] if len(place.parts) > 1 else None
    if folder and folder not in CATEGORIES:
        raise ValueError(f'is in the folder "{folder}", which is not a category. The categories are: {", ".join(CATEGORIES)}')
    data = path.read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError("is bigger than 50 MB")
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "pack.json" not in names:
                raise ValueError("has no pack.json at the top level")
            m = json.loads(z.read("pack.json").decode("utf-8-sig"))
            pages = sorted(n for n in names if PAGE.fullmatch(n))
            if not pages:
                raise ValueError("has no pages. Pages are named pages/01.svg, pages/02.svg and so on")
            cover = next((n for n in (m.get("cover"), "cover.svg", "pages/cover.svg", pages[0]) if n in names))
            cover_bytes = z.read(cover)
    except zipfile.BadZipFile:
        raise ValueError("is not a storypack (zip) file") from None
    except json.JSONDecodeError as e:
        raise ValueError(f"has a pack.json that could not be read: {e}") from None
    for key in ("id", "title"):
        if not str(m.get(key) or "").strip():
            raise ValueError(f'needs "{key}" in pack.json')
    for key in ("id", "story"):
        if m.get(key) and not ID.fullmatch(m[key]):
            raise ValueError(f'pack.json "{key}" may only have lowercase letters, numbers and dashes, not "{m[key]}"')
    category = folder or m.get("category")
    if category and category not in CATEGORIES:
        raise ValueError(f'pack.json "category" is "{category}", but the categories are: {", ".join(CATEGORIES)}')
    return {"manifest": m, "category": category, "data": data, "cover": cover_bytes, "sha": hashlib.sha256(data).hexdigest(), "from": place.as_posix()}


def read_prices(path, book_ids):
    if not path.is_file():
        return {}
    prices = {}
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            book = (row.get("book") or "").strip()
            if not book:
                continue
            if book not in book_ids:
                raise ValueError(f'prices.csv names the book "{book}", but there is no such book. The books are: {", ".join(sorted(book_ids))}')
            prices[book] = {k: v for k, v in (("rentPrice", (row.get("rent") or "").strip()), ("buyPrice", (row.get("buy") or "").strip())) if v}
    return prices


def publish(src, out):
    problems, packs = [], {}
    for path in sorted(p for p in src.rglob("*") if p.is_file() and p.suffix.lower() == ".storypack"):
        try:
            pack = read_pack(path, src)
            pid = pack["manifest"]["id"]
            if pid in packs:
                raise ValueError(f'has the same id "{pid}" as {packs[pid]["from"]}. Delete the old file or change the id')
            packs[pid] = pack
        except ValueError as e:
            problems.append(f"{path.relative_to(src).as_posix()} {e}")

    # A story and its activities are one book. An activity with no story here is a book of its own.
    def is_story(p):
        return p["manifest"].get("kind", "story") == "story"

    groups = {pid: [p] for pid, p in packs.items() if is_story(p)}
    for pid, p in packs.items():
        if is_story(p):
            continue
        story = p["manifest"].get("story")
        if story in groups:
            groups[story].append(p)
        else:
            groups[pid] = [p]
            if story:
                print(f'Note: {p["from"]} belongs to the story "{story}", which is not here, so it is listed on its own.')
    prices = {}
    try:
        prices = read_prices(src / "prices.csv", groups.keys())
    except ValueError as e:
        problems.append(str(e))
    if problems:
        return problems

    if out.exists():
        shutil.rmtree(out)
    (out / "files").mkdir(parents=True)
    (out / "covers").mkdir()
    books = []
    for book_id, members in groups.items():
        m = members[0]["manifest"]
        # The names carry part of the checksum, so a changed file is never mixed up with an old copy.
        cover = f'covers/{book_id}-{hashlib.sha256(members[0]["cover"]).hexdigest()[:8]}.svg'
        (out / cover).write_bytes(members[0]["cover"])
        listed = []
        for p in members:
            file = f'files/{p["manifest"]["id"]}-{p["sha"][:8]}.storypack'
            (out / file).write_bytes(p["data"])
            listed.append({"id": p["manifest"]["id"], "file": file, "bytes": len(p["data"]), "sha256": p["sha"]})
        books.append({"id": book_id, "title": m["title"], "authors": m.get("authors", []), "ages": m.get("ages", [4, 8]),
                      "cover": cover, **({"category": members[0]["category"]} if members[0]["category"] else {}), **prices.get(book_id, {}), "packs": listed})
    books.sort(key=lambda b: b["title"].lower())
    (out / "books.json").write_text(json.dumps({"format": 1, "books": books}, indent=1, ensure_ascii=False), encoding="utf-8")
    for b in books:
        print(f'{b["title"]}: {b.get("category", "no category, so it shows under More books")}, {len(b["packs"])} file(s), rent {b.get("rentPrice", "no price")}, buy {b.get("buyPrice", "no price")}')
    print(f"{len(books)} book(s) on the shelf.")
    return []


if __name__ == "__main__":
    if len(sys.argv) != 3 or not Path(sys.argv[1]).is_dir():
        sys.exit(__doc__)
    source, target = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if target == source or target in source.parents or source in target.parents:
        sys.exit("The site folder must be separate from the books folder.")
    found = publish(source, target)
    for line in found:
        print("Problem: " + line)
    if found:
        sys.exit("Nothing was published. Fix the problems above and try again.")
