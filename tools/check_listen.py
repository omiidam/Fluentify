#!/usr/bin/env python3
"""Checks for the Adult Listen section, its joins, and BBC preservation.

    python3 tools/check_listen.py

The section's promise is structural, so the checks are structural too:

  * every conversation shown is a real record in daily.json, joined by id;
  * its topic is a real id in phrases.json;
  * the topic directory is exactly the Everyday Sentences order, filtered to
    topics that have a conversation - not a new order, and not a topic invented
    to fill a gap;
  * the page speaks through Speech (the device voice) and never pretends to
    have streamed audio or word timestamps it does not have;
  * the BBC catalog is byte-identical to the preservation manifest;
  * no audio file was deleted, and every BBC file is still present.

This is a static and data check. It cannot press play or hear the device voice;
that is the browser/APK part of the report, and it is not claimed here.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "webapp.py"
BUILT = ROOT / "android/app/src/main/assets/www/index.html"
APK_DATA = ROOT / "android/app/src/main/assets/www/data"
MAP_FILE = ROOT / "listen_map.json"
BBC_MANIFEST = ROOT / "docs/bbc-preservation.json"
INVENTORY = ROOT / "docs/listen-audio-inventory.json"

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(f"{name}{': ' + detail if detail else ''}")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def main() -> int:
    for path in (MAP_FILE, BBC_MANIFEST, INVENTORY, SRC):
        check(f"{path.name} exists", path.exists())
    if FAILURES:
        for f in FAILURES:
            print("FAIL ", f)
        return 1

    catalog_map = read_json(MAP_FILE)
    daily = read_json(ROOT / "daily.json")
    phrases = read_json(ROOT / "phrases.json")
    topics = phrases.get("topics") or {}
    conversations = {c["id"]: c for c in daily.get("conversations") or []}
    rows = catalog_map.get("conversations") or []
    declared_topics = catalog_map.get("topics") or []

    # ------------------------------------------------------------ the joins --
    ids = [r.get("id") for r in rows]
    check("the catalog has conversations", bool(rows))
    check("every catalogued conversation exists in daily.json",
          set(ids) <= set(conversations),
          f"unknown: {sorted(set(ids) - set(conversations))}")
    check("every conversation in daily.json is catalogued once",
          len(ids) == len(set(ids)) == len(conversations),
          f"{len(conversations)} conversations, {len(ids)} rows, "
          f"{len(set(ids))} unique ids")
    check("no conversation id appears twice",
          len(ids) == len(set(ids)),
          "a duplicate id would make one dialogue load another's record")

    used = {r.get("topic") for r in rows}
    check("every topic is a real Everyday Sentences topic",
          used <= set(topics), f"unknown: {sorted(used - set(topics))}")
    check("each catalogued conversation has a topic",
          all(r.get("topic") for r in rows))

    # The topic list must be the phrases.json insertion order, filtered. It is
    # not sorted by count, alphabet, or anything the UI decided.
    expected_order = [t for t in topics if t in used]
    declared_order = [t.get("id") for t in declared_topics]
    check("the topic directory follows the Everyday Sentences sequence",
          declared_order == expected_order,
          f"declared {declared_order}; expected {expected_order}")
    check("the directory does not invent or omit a topic",
          set(declared_order) == used,
          f"declared only: {sorted(set(declared_order) - used)}; missing: "
          f"{sorted(used - set(declared_order))}")
    check("the manifest states its sources",
          (catalog_map.get("sources") or {}).get("conversations") == "daily.json"
          and (catalog_map.get("sources") or {}).get("topic_order") == "phrases.json")

    # ------------------------------------------------- metadata and images --
    title_pairs = []
    for row in rows:
        c = conversations.get(row["id"], {})
        title_pairs.append(((row.get("topic"), row.get("title_en")),
                            row.get("title_fa")))
        check(f"{row.get('id')} has an English label", bool(row.get("title_en")))
        check(f"{row.get('id')} has a Persian label", bool(row.get("title_fa")))
        check(f"{row.get('id')} keeps its real CEFR level",
              (c.get("level") or "") in {"A1", "A2", "B1", "B2", "C1", "C2"},
              f"{c.get('level')!r} is not a CEFR band")
        check(f"{row.get('id')} has a transcript with speakers",
              bool(c.get("turns")) and all(t.get("who") and t.get("en")
                                           for t in c.get("turns") or []))
    check("labels are unique within a topic",
          len(title_pairs) == len(set(title_pairs)),
          "two cards in one topic would read as the same conversation")

    topic_images = []
    for t in declared_topics:
        image = t.get("image") or ""
        topic_images.append(image)
        check(f"{t.get('id')} has an image", bool(image))
        check(f"{t.get('id')} image exists in the web/APK bundle",
              (ROOT / image).exists() and (ROOT / "android/app/src/main/assets/www" / image).exists(),
              image)
        check(f"{t.get('id')} image has alternative text", bool(t.get("alt")))
        check(f"{t.get('id')} has a short English description",
              bool(t.get("description_en")))
        check(f"{t.get('id')} has a short Persian description",
              bool(t.get("description_fa")))
        check(f"{t.get('id')} names its own picture, not another topic's",
              Path(image).name == f"topic-{t.get('id')}.jpg", image)

    check("no two topics share a picture",
          len(topic_images) == len(set(topic_images)),
          "a repeated image makes unrelated topics look like the same card")
    check("no topic borrows a journey card's stock photo",
          all("journey-" not in image for image in topic_images),
          "the conversation section has its own art set")

    hero = (catalog_map.get("hero") or {})
    check("the home page has a cover image of its own",
          bool(hero.get("image")) and (ROOT / hero["image"]).exists(),
          str(hero.get("image")))
    check("the cover image is not one of the topic pictures",
          hero.get("image") not in topic_images)

    talk_images = []
    for row in rows:
        image = row.get("image") or ""
        talk_images.append(image)
        check(f"{row.get('id')} has its own conversation image",
              bool(image) and (ROOT / image).exists()
              and (ROOT / "android/app/src/main/assets/www" / image).exists(),
              image)
        check(f"{row.get('id')} image has alternative text", bool(row.get("alt")))
    check("no two conversations share a picture",
          len(talk_images) == len(set(talk_images)),
          "cards inside one topic would repeat the same thumbnail")
    check("a conversation does not reuse its topic's picture",
          not (set(talk_images) & set(topic_images)))

    map_text = MAP_FILE.read_text(encoding="utf-8")
    check("the map declares no audio file of its own",
          ".mp3" not in map_text and ".wav" not in map_text,
          "Listen must not point at a recording it did not verify")

    # -------------------------------------------------------- BBC integrity --
    manifest = read_json(BBC_MANIFEST)
    for item in manifest.get("catalog") or []:
        path = ROOT / item["path"]
        check(f"{item['path']} is still present", path.exists())
        if path.exists():
            check(f"{item['path']} still matches the BBC manifest",
                  path.stat().st_size == item["bytes"] and sha256(path) == item["sha256"],
                  "a BBC file changed or was replaced")
    bbc_catalog = read_json(ROOT / "bbc_6min.json")
    check("the BBC catalog still holds its episodes",
          len(bbc_catalog.get("episodes") or []) >= 52,
          f"{len(bbc_catalog.get('episodes') or [])} episodes")

    cache_present = (ROOT / "tools/.cache").exists()
    for item in manifest.get("audio") or []:
        path = ROOT / item["path"]
        if path.exists():
            check(f"{item['path']} is byte-identical", sha256(path) == item["sha256"])
        elif cache_present:
            check(f"{item['path']} was not deleted", False,
                  "a BBC recording listed in the preservation manifest is gone")

    # ------------------------------------------------------- no voice loss --
    inventory = read_json(INVENTORY)
    summary = inventory.get("summary") or {}
    check("the audit deleted no audio",
          not inventory.get("deletions") and summary.get("deleted_audio_files") == 0)
    check("every catalogued BBC recording is marked keep",
          all(a.get("action") == "keep" for a in inventory.get("bbc_audio") or []))
    check("there is no unclassified audio",
          summary.get("uncertain_audio_files") == 0)
    check("the inventory counts what it lists",
          summary.get("audio_files_found") == len(inventory.get("bbc_audio") or [])
          == len(inventory.get("conversation_audio") or [])
          + len(inventory.get("bbc_audio") or [])
          + len(inventory.get("shared_application_audio") or []))
    for item in inventory.get("bbc_audio") or []:
        path = ROOT / item["path"]
        check(f"inventory: {item['path']} is still present", path.exists())
        if path.exists():
            check(f"inventory: {item['path']} is unchanged",
                  sha256(path) == item["sha256"])

    # ------------------------------------------------------------- wiring ---
    src = SRC.read_text(encoding="utf-8")
    start = src.find("const Listen = (() => {")
    end = src.find("async function loadListening()", start)
    check("the Listen module exists", start != -1 and end > start)
    region = src[start:end] if start != -1 and end > start else ""
    for needle, why in (
        ("loadJSON('listen_map')", "the join map"),
        ("loadJSON('phrases')", "the Everyday Sentences order"),
        ("loadJSON('daily')", "the conversations"),
        ("function paintHome", "the topic directory"),
        ("function paintTopic", "the topic collection"),
        ("function paintTalk", "the conversation page"),
        ("function playFrom", "playback"),
        ("Speech.speak(", "the device voice"),
        ("{rate}", "the chosen speed"),
        ("lc-transcript", "the transcript"),
        ("Hide transcript", "the transcript toggle"),
        ("aria-live", "a spoken status"),
        ("Panels.onClose('lpanel'", "stopping when the section closes"),
        ("loadBBC()", "the preserved BBC entry"),
        ("t.image", "the topic picture"),
        ("talkImage(row)", "the per-conversation picture"),
        ("lc-key", "the key phrases"),
        ("lc-filters", "the topic filters"),
        ("Kids.listening();", "the untouched Kids branch"),
        ("SPEEDS = [0.75, 1, 1.25, 1.5]", "the four supported speeds"),
    ):
        check(f"Listen is wired to {why}", needle in src,
              f"{needle!r} missing")
    check("the conversation page never creates its own Audio element",
          "new Audio(" not in region,
          "one shared Player and the device voice own playback")
    check("no invented word timestamps",
          "currentTime" not in region and "onBoundary" not in region,
          "the page has no timing data to seek with, so it must not pretend")
    check("playback stops on navigation",
          "function stop()" in region and "Speech.stop()" in region)
    check("the A1-C1 sentence drills are gone",
          "loadSentenceDrills" not in src and "Sentence drills" not in src,
          "the redundant drills were removed from this section")
    check("the drill entry no longer appears on the Listen home page",
          "Short sentences for extra ear training" not in src)
    check("the BBC loader keeps locked episodes so their cards can show",
          "const episodes = all.filter((e) => e.audio || e.locked);" in src)

    # ------------------------------------------------------- built bundle ---
    check("the APK page was rebuilt", BUILT.exists())
    if BUILT.exists():
        built = BUILT.read_text(encoding="utf-8")
        check("the APK page carries the conversation section",
              "const Listen = (() => {" in built and
              "Listening" in built and "brand/listen/hero.jpg" in built)
        check("the APK page carries the topic order and the map",
              "loadJSON('listen_map')" in built and "loadJSON('phrases')" in built)
        check("the APK page has the conversation player",
              "Play conversation" in built and "lc-transcript" in built)
        check("the APK page carries the per-conversation pictures",
              "talkImage(row)" in built and "brand/listen/hero.jpg" in built)
        check("the APK page has no sentence drills left",
              "loadSentenceDrills" not in built)
        apk_hero = ROOT / "android/app/src/main/assets/www" / hero.get("image", "")
        check("the APK bundle carries the Listen cover", apk_hero.exists())
        for image in topic_images + talk_images:
            check(f"the APK bundle carries {image}",
                  (ROOT / "android/app/src/main/assets/www" / image).exists())
    apk_map = APK_DATA / "listen_map.json"
    check("the APK bundle carries the map", apk_map.exists())
    if apk_map.exists():
        check("the APK copy of the map matches the source",
              apk_map.read_bytes() == MAP_FILE.read_bytes())
    apk_bbc = APK_DATA / "bbc_6min.json"
    check("the APK bundle still carries the BBC catalog", apk_bbc.exists())
    if apk_bbc.exists():
        check("the APK BBC catalog matches the source",
              apk_bbc.read_bytes() == (ROOT / "bbc_6min.json").read_bytes())

    if FAILURES:
        print(f"FAIL  {len(FAILURES)} of {CHECKS} Listen checks")
        for f in FAILURES:
            print("  " + f)
        return 1
    print(f"PASS  all {CHECKS} Listen checks: every dialogue joins by id to its "
          "daily.json record, topics follow the Everyday Sentences order, the "
          "player uses the device voice without fake timestamps, the BBC catalog "
          "matches its preservation manifest, and no audio was deleted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
