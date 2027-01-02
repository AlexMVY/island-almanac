"""Island Morning command line.

    python -m islandmorning daily     [--dry-run] [--sample] [--force]
    python -m islandmorning alerts    [--dry-run] [--sample]
    python -m islandmorning weekend   [--dry-run] [--sample] [--force]
    python -m islandmorning traffic   [--dry-run] [--sample]   # harbor traffic Story (AIS)
    python -m islandmorning almanac   [--dry-run] [--sample]   # Island Almanac "on this day" post
    python -m islandmorning check     # verify station/zone ids + Instagram credentials
    python -m islandmorning avatar    # render the profile picture
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import logging
import os
import sys
from pathlib import Path


def _load_env() -> None:
    """Minimal .env loader (KEY=VALUE lines) so there's no extra dependency."""
    for p in (Path.cwd() / ".env", Path(__file__).resolve().parent.parent / ".env"):
        if p.exists():
            for line in p.read_text().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            break


_load_env()

from zoneinfo import ZoneInfo  # noqa: E402

from . import build, fetch, publish, render, state, tagging  # noqa: E402
from . import config as C  # noqa: E402

log = logging.getLogger("islandmorning")
TZ = ZoneInfo(C.TZ)
ALERT_GRACE = dt.timedelta(hours=3)   # don't re-post if an alert flickers out of the feed briefly


def _now(args) -> dt.datetime:
    if args.sample:
        return dt.datetime(2026, 12, 5, 6, 30, tzinfo=TZ)
    return dt.datetime.now(TZ).replace(microsecond=0)


def _in_window(now: dt.datetime, args) -> bool:
    """For UTC-only schedulers: only act between HH:MM-HH:MM local time."""
    if not args.window:
        return True
    lo, hi = (dt.time.fromisoformat(x) for x in args.window.split("-"))
    ok = lo <= now.time() <= hi
    if not ok:
        log.info("%s is outside window %s; skipping", now.strftime("%H:%M"), args.window)
    return ok


def _ship(path: Path, key: str, caption: str | None, story: bool, args,
          location_id: str | None = None, alt_text: str | None = None) -> str | None:
    if args.dry_run:
        log.info("[dry-run] would publish %s %s (location_id=%s)", "story" if story else "post", path, location_id)
        if caption:
            path.with_suffix(".txt").write_text(caption + (f"\n\n[alt text] {alt_text}" if alt_text else ""))
        return None
    url = publish.host_image(path, key)
    return publish.publish_image(url, caption=caption, story=story, location_id=location_id, alt_text=alt_text)


def cmd_daily(args) -> int:
    now = _now(args)
    st = state.load()
    if not _in_window(now, args):
        return 0
    if st["posted"].get("daily") == now.date().isoformat() and not args.force:
        log.info("daily already posted for %s", now.date())
        return 0
    d = build.daily(now)
    path = render.render_daily(d, C.OUT_DIR / f"daily-{now:%Y%m%d}.jpg")
    cap = build.daily_caption(d)
    town, _ = tagging.town_of_day(now.date())
    mid = _ship(path, f"{now:%Y/%m/%d}/daily-{now:%H%M%S}.jpg", cap, False, args,
                location_id=tagging.location_id(town), alt_text=tagging.daily_alt_text(d))
    if args.also_story:
        _ship(path, f"{now:%Y/%m/%d}/daily-story-{now:%H%M%S}.jpg", None, True, args)
    if not args.dry_run:
        st["posted"]["daily"] = now.date().isoformat()
        st["posted"]["daily_media_id"] = mid
        state.save(st)
    print(path)
    return 0


def cmd_alerts(args) -> int:
    now = _now(args)
    st = state.load()
    seen = {k: dt.datetime.fromisoformat(v) for k, v in st.get("alert_events", {}).items()}
    active = fetch.alerts()
    by_event = {}
    for a in active:  # one story per event type; keep the latest-ending instance
        cur = by_event.get(a["event"])
        if not cur or (a["ends"] and cur["ends"] and a["ends"] > cur["ends"]):
            by_event[a["event"]] = a
    new = [a for e, a in by_event.items() if e not in seen or now - seen[e] > ALERT_GRACE]
    log.info("active alert events: %s; new: %s", list(by_event), [a["event"] for a in new])

    outlook = None
    if new:
        from . import outlook as ol
        marine = build._try(fetch.marine_forecast) or []
        mp = ol.pick_period(marine, ("TODAY", "THIS", "REST", "TONIGHT")) or (marine[0] if marine else None)
        outlook = ol.assess(mp["text"] if mp else "", list(by_event))

    posted = []
    for a in new[: C.MAX_ALERT_STORIES_PER_RUN]:
        slug = "".join(ch for ch in a["event"].lower().replace(" ", "-") if ch.isalnum() or ch == "-")
        path = render.render_alert_story(a, outlook, now, C.OUT_DIR / f"alert-{now:%Y%m%d-%H%M}-{slug}.jpg")
        try:
            _ship(path, f"{now:%Y/%m/%d}/alert-{now:%H%M%S}-{slug}.jpg", None, True, args)
            posted.append(a["event"])
        except publish.PublishError as e:
            log.error("story for %s failed: %s", a["event"], e)
        print(path)

    if not args.dry_run:
        for e in by_event:            # refresh last-seen for everything still active
            if e in seen or e in posted:
                seen[e] = now
        seen = {e: t for e, t in seen.items() if now - t <= ALERT_GRACE or e in by_event}
        st["alert_events"] = {e: t.isoformat() for e, t in seen.items()}
        state.save(st)
    return 0


def cmd_weekend(args) -> int:
    now = _now(args)
    st = state.load()
    if not _in_window(now, args):
        return 0
    if st["posted"].get("weekend") == now.date().isoformat() and not args.force:
        log.info("weekend already posted today")
        return 0
    w = build.weekend(now)
    path = render.render_weekend(w, C.OUT_DIR / f"weekend-{now:%Y%m%d}.jpg")
    _ship(path, f"{now:%Y/%m/%d}/weekend-{now:%H%M%S}.jpg", build.weekend_caption(w), False, args,
          location_id=tagging.location_id(), alt_text=tagging.weekend_alt_text(w))
    if not args.dry_run:
        st["posted"]["weekend"] = now.date().isoformat()
        state.save(st)
    print(path)
    return 0


def cmd_traffic(args) -> int:
    """Harbor traffic Story: live passenger-vessel positions from AIS."""
    from . import ais
    now = _now(args)
    if not _in_window(now, args):
        return 0
    if not ais.SAMPLE and not os.environ.get("AISSTREAM_API_KEY", "").strip():
        log.info("no AISSTREAM_API_KEY; harbor traffic is off")
        return 0
    reg_file = C.ROOT / "ais_registry.json"     # separate from state.json so runs can't clobber each other
    try:
        known = json.loads(reg_file.read_text())
    except (FileNotFoundError, ValueError):
        known = {}
    try:
        vessels, registry = ais.collect(known, seconds=args.listen or ais.LISTEN_SECONDS)
    except ais.AISError as e:
        log.error("AIS: %s", e)
        return 2
    if not args.dry_run:
        reg_file.write_text(json.dumps(registry))   # remembers ship types between runs
    if not vessels and not args.post_empty:
        log.info("no passenger vessels reporting; not posting")
        return 0
    path = render.render_traffic(vessels, now, C.OUT_DIR / f"traffic-{now:%Y%m%d-%H%M}.jpg")
    _ship(path, f"{now:%Y/%m/%d}/traffic-{now:%H%M%S}.jpg", None, True, args)
    print(path)
    return 0


def cmd_almanac(args) -> int:
    """Island Almanac: daily 'on this day' card, posted to its own Instagram account."""
    from . import almanac
    now = _now(args)
    if not _in_window(now, args):
        return 0
    st = state.load()
    if st["posted"].get("almanac") == now.date().isoformat() and not args.force:
        log.info("almanac already posted today")
        return 0
    almanac.BRAND = os.environ.get("ALMANAC_BRAND") or almanac.BRAND      # unset GitHub vars arrive as ""
    almanac.HANDLE = os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE
    if not args.dry_run:
        uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
        if not (uid and tok):
            log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
            return 0
        publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
        resolved = publish.resolve_ig_user(uid, (os.environ.get("ALMANAC_BUSINESS_ID") or almanac.BUSINESS_ID), almanac.HANDLE)
        if resolved != uid:
            log.info("using Instagram user id %s (set ALMANAC_IG_USER_ID to this to skip the lookup)", resolved)
        publish.use_account(resolved, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST", "https://graph.facebook.com"))
    e = almanac.build(now.date())
    path = render.render_almanac(e, C.OUT_DIR / f"almanac-{now:%Y%m%d}.jpg", brand=almanac.BRAND, handle=almanac.HANDLE)
    town = e["town"] if e["town"] in tagging.LOCATION_ENV else None
    cap, loc = almanac.caption(e), tagging.location_id(town)
    fmt = (os.environ.get("ALMANAC_FORMAT") or "reel").lower()
    posted = False
    if fmt == "reel":
        from . import reel
        try:
            mp4 = reel.render(path, now.date(), C.OUT_DIR / f"almanac-{now:%Y%m%d}.mp4",
                              entry={**e, "brand": almanac.BRAND, "handle": almanac.HANDLE})
            if args.dry_run:
                log.info("[dry-run] would publish reel %s", mp4)
                mp4.with_suffix(".txt").write_text(cap)
            else:
                from . import trending
                song = None
                if almanac._somber(e):
                    log.info("somber card: keeping the Reel's own gentle music")
                elif (os.environ.get("ALMANAC_TRENDING_MUSIC") or "on").lower() != "off":
                    try:
                        song = trending.pick(publish.trending_audio(), now.date(), st.get("almanac_audio", {}))
                    except Exception as ex:  # noqa: BLE001 - the composed music is the fallback
                        log.warning("trending music unavailable (%s); using the Reel's own music", ex)
                if song:
                    log.info("music: %s - %s", song.get("display_artist"), song.get("title"))
                publish.publish_reel(mp4, caption=cap, location_id=loc,
                                     audio_id=song["audio_id"] if song else None)
                if song:
                    st["almanac_audio"] = trending.remember(st.get("almanac_audio", {}), song["audio_id"], now.date())
            posted = True
            print(mp4)
        except Exception as ex:  # noqa: BLE001  - never miss a day: fall back to the photo post
            log.error("reel failed (%s); posting the card as a photo instead", ex)
    if not posted:
        _ship(path, f"{now:%Y/%m/%d}/almanac-{now:%H%M%S}.jpg", cap, False, args,
              location_id=loc, alt_text=almanac.alt_text(e))
    if not args.dry_run:
        st["posted"]["almanac"] = now.date().isoformat()
        state.save(st)
    print(path)
    return 0


def cmd_almanac_weekly(args) -> int:
    """Island Almanac: Sunday carousel recapping the week's seven stories (+ an archive photo)."""
    from . import almanac, music, weekly
    now = _now(args)
    if not _in_window(now, args):
        return 0
    st = state.load()
    story_only = args.command == "almanac-weekly-story"    # re-share the recap as a Story; no new Reel
    if st["posted"].get("almanac_weekly") == now.date().isoformat() and not args.force and not story_only:
        log.info("weekly carousel already posted today")
        return 0
    if not args.dry_run:
        uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
        if not (uid and tok):
            log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
            return 0
        publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    handle = os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE
    entries = [almanac.build(d) for d in weekly.week_days(now.date())]
    out = C.OUT_DIR / f"weekly-{now:%Y%m%d}"
    slides = [weekly.render_cover(entries, out / "00-cover.jpg", handle)]
    for i, e in enumerate(entries, 1):
        slides.append(render.render_almanac(e, out / f"{i:02d}-{e['day']:%a}.jpg", brand=almanac.BRAND, handle=handle))
    arch = weekly.pick_archive(entries)
    if arch:
        try:
            a = weekly.render_archive_slide(arch[0], arch[1], out / "08-archive.jpg", handle)
            if a:
                slides.append(a)
        except Exception as ex:  # noqa: BLE001 - the archive slide is a bonus
            log.warning("archive slide skipped: %s", ex)
            arch = None
    cap = weekly.caption(entries, arch)
    if args.dry_run:
        (out / "caption.txt").write_text(cap)
        if (os.environ.get("ALMANAC_WEEKLY_FORMAT") or "reel").lower() == "reel":
            from . import weekly_reel
            weekly_reel.render(slides, now.date(), out / "recap.mp4",
                               entries=[{**e, "brand": almanac.BRAND, "handle": handle} for e in entries],
                               track_for=music.recap_track)
        log.info("[dry-run] %d slides in %s", len(slides), out)
        print(out)
        return 0
    posted, mp4 = False, None
    if story_only:
        from . import weekly_reel
        mp4 = weekly_reel.render(slides, now.date(), out / "recap.mp4",
                                 entries=[{**e, "brand": almanac.BRAND, "handle": handle} for e in entries],
                               track_for=music.recap_track)
        posted = True
    elif (os.environ.get("ALMANAC_WEEKLY_FORMAT") or "reel").lower() == "reel":
        try:   # the recap as a Reel (cards swipe by, theme song); the carousel is the fallback
            from . import trending, weekly_reel
            mp4 = weekly_reel.render(slides, now.date(), out / "recap.mp4",
                               entries=[{**e, "brand": almanac.BRAND, "handle": handle} for e in entries],
                               track_for=music.recap_track)
            song = None
            if (os.environ.get("ALMANAC_TRENDING_MUSIC") or "on").lower() != "off":
                try:
                    song = trending.theme(publish.audio, publish.trending_audio)   # the same song every Sunday
                except Exception as ex:  # noqa: BLE001
                    log.warning("theme song unavailable (%s); using the Reel's own music", ex)
            if not song:
                log.info("music: the Reel's own (%s)", music.RECAP_SONG)
            if song:
                log.info("music: %s - %s", song.get("display_artist"), song.get("title"))
            publish.publish_reel(mp4, caption=cap, audio_id=song["audio_id"] if song else None,
                                  thumb_offset_ms=1500)   # the "This week" cover, before the first card starts drawing
            if song:
                st["almanac_audio"] = trending.remember(st.get("almanac_audio", {}), song["audio_id"], now.date())
            posted = True
        except Exception as ex:  # noqa: BLE001
            log.error("recap reel failed (%s); posting the carousel instead", ex)
    if not posted:
        urls = [publish.host_image(p, f"{now:%Y/%m/%d}/weekly-{p.name}") for p in slides]
        publish.publish_carousel(urls, cap)
    if (os.environ.get("ALMANAC_WEEKLY_STORY") or "on").lower() != "off":
        # The Story is the recap itself (9:16, all seven cards, its own music); if that can't go up,
        # the cover framed full-height for Stories (a 4:5 image would be zoomed and cropped).
        done = False
        if mp4:
            try:
                publish.publish_story_video(mp4)
                done = True
            except Exception as ex:  # noqa: BLE001
                log.warning("weekly Story video failed (%s); sharing the cover instead", ex)
        if not done:
            try:   # never block the post
                from PIL import Image
                from . import reel
                tall = reel.frame(slides[0], out / "00-cover-story.png",
                                  "#%02x%02x%02x" % Image.open(slides[0]).convert("RGB").getpixel((6, 6)))
                jpg = out / "00-cover-story.jpg"
                Image.open(tall).convert("RGB").save(jpg, "JPEG", quality=92)   # Instagram takes JPEG only
                publish.publish_image(publish.host_image(jpg, f"{now:%Y/%m/%d}/weekly-story-{now:%H%M%S}.jpg"),
                                      story=True)
            except Exception as ex:  # noqa: BLE001
                log.warning("weekly Story skipped: %s", ex)
    st["posted"]["almanac_weekly"] = now.date().isoformat()
    state.save(st)
    return 0


def cmd_almanac_special(args) -> int:
    """Island Almanac: on a special day (almanac_data/specials.json), an extra Reel, also shared as a Story.

    Runs on a schedule and does nothing unless today has a confirmed special whose time has come.
    --date YYYY-MM-DD with --dry-run renders any special for a look before it posts."""
    from . import almanac, special, weekly_reel
    now = _now(args)
    st = state.load()
    if args.date:
        s = special.for_day(dt.date.fromisoformat(args.date))
        if not s:
            log.info("no special on %s", args.date)
            return 0
        day = dt.date.fromisoformat(args.date)
        if not args.dry_run and day != now.date():
            log.error("--date only renders (add --dry-run); a special posts on its own day")
            return 2
    else:
        s = special.due(now, st["posted"].get("almanac_special"))
        if args.force and not s:
            s = special.for_day(now.date())
        if not s:
            log.info("no special due now")
            return 0
        day = now.date()
    if not args.dry_run:
        uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
        if not (uid and tok):
            log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
            return 0
        publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    brand = os.environ.get("ALMANAC_BRAND") or almanac.BRAND
    handle = os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE
    out = C.OUT_DIR / f"special-{day:%Y%m%d}"
    out.mkdir(parents=True, exist_ok=True)
    es = special.entries(s, day, brand, handle)
    slides = [special.render_intro(s, out / "00-intro.jpg", handle)]
    for i, e in enumerate(es, 1):
        slides.append(render.render_almanac(e, out / f"{i:02d}-card.jpg", brand=brand, handle=handle,
                                            theme=e["theme"], corner=e["corner"]))
    cap = special.caption(s, es)
    (out / "caption.txt").write_text(cap)
    mp4 = weekly_reel.render(slides, day, out / "special.mp4", entries=es, cover_s=special.INTRO_S,
                             cover=lambda d, p: special.intro_segment(s, handle, d, p))
    if args.dry_run:
        log.info("[dry-run] special %s: %d slides and %s", s["key"], len(slides), mp4)
        print(out)
        return 0
    from . import trending
    song = None
    if (os.environ.get("ALMANAC_TRENDING_MUSIC") or "on").lower() != "off":
        try:
            song = trending.pick(publish.trending_audio(), day + dt.timedelta(days=5), st.get("almanac_audio", {}))
        except Exception as ex:  # noqa: BLE001 - the composed music is the fallback
            log.warning("trending music unavailable (%s); using the Reel's own music", ex)
    if song:
        log.info("music: %s - %s", song.get("display_artist"), song.get("title"))
    publish.publish_reel(mp4, caption=cap, audio_id=song["audio_id"] if song else None,
                         thumb_offset_ms=special.COVER_MS)   # the finished intro, before the first story slides in
    if song:
        st["almanac_audio"] = trending.remember(st.get("almanac_audio", {}), song["audio_id"], day)
    st["posted"]["almanac_special"] = day.isoformat()
    state.save(st)
    try:   # the same video as a Story; never undo the Reel over it
        publish.publish_story_video(mp4)
    except Exception as ex:  # noqa: BLE001
        log.warning("special Story skipped: %s", ex)
    print(mp4)
    return 0


def cmd_almanac_highlights(args) -> int:
    """Post the Highlight slides (Start here, Towns, Topics, Jaws, Lighthouses) as Stories with music."""
    from . import almanac, highlights
    out = C.OUT_DIR / "highlights"
    only = set(filter(None, (os.environ.get("ALMANAC_HIGHLIGHTS") or "").split(","))) or None
    if args.dry_run:
        for g, mp4 in highlights.videos(out, only):
            print(g, mp4)
        return 0
    uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
    publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    log.info("posted %d Highlight Stories", highlights.post(out, only))
    return 0


def cmd_almanac_report(args) -> int:
    """The last seven days of Almanac posts: views, reach, likes, saves, shares, and whether a song took."""
    from . import almanac
    uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
    host = os.environ.get("ALMANAC_IG_GRAPH_HOST", "https://graph.facebook.com")
    publish.use_account(uid, tok, host)
    rid = publish.resolve_ig_user(uid, (os.environ.get("ALMANAC_BUSINESS_ID") or almanac.BUSINESS_ID),
                                  os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE)
    publish.use_account(rid, tok, host)
    me = publish.whoami()
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)
    rows, tot = [], collections.Counter()
    data = publish._api("GET", f"{publish._uid()}/media", fields="id,timestamp,media_product_type,media_audio_type,"
                        "like_count,comments_count,caption", limit=20).get("data", [])
    for m in data:
        ts = dt.datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")
        if ts < since:
            continue
        ins = {}
        try:
            ins = {x["name"]: x["values"][0]["value"] for x in publish._api(
                "GET", f"{m['id']}/insights", metric="views,reach,saved,shares").get("data", [])}
        except Exception:  # noqa: BLE001
            pass
        r = {"date": ts.astimezone(dt.timezone(dt.timedelta(hours=-5))).strftime("%a %b %d"),
             "type": m.get("media_product_type"), "song": "yes" if m.get("media_audio_type") == "MUSIC" else "no",
             "views": ins.get("views", 0), "reach": ins.get("reach", 0), "likes": m.get("like_count", 0),
             "comments": m.get("comments_count", 0), "saves": ins.get("saved", 0), "shares": ins.get("shares", 0),
             "what": (m.get("caption") or "").split("\n")[0][:60]}
        rows.append(r)
        for k in ("views", "reach", "likes", "comments", "saves", "shares"):
            tot[k] += r[k] or 0
    print(f"REPORT @{me.get('username')} followers={me.get('followers_count')} posts_last_7_days={len(rows)}")
    for r in reversed(rows):
        print("ROW " + json.dumps(r))
    print("TOTAL " + json.dumps(dict(tot)))
    return 0


def cmd_almanac_could_have(args) -> int:
    """Island Almanac "What Could Have Been": a monthly Reel on an island plan that never happened, first
    Wednesdays at 5 PM ET (almanac_data/could_have.json), only when the entry is approved.
    --date YYYY-MM-DD with --dry-run renders that day's Reel for a look before it posts."""
    from . import almanac, could_have
    now = _now(args)
    st = state.load()
    if args.date:
        day = dt.date.fromisoformat(args.date)
        p = could_have.for_day(day)
        if p and not args.dry_run:
            log.error("--date only renders (add --dry-run); a Reel posts on its own day")
            return 2
    else:
        day = now.date()
        p = could_have.due(now, st["posted"].get("almanac_could_have"))
    if not p:
        log.info("no What Could Have Been due")
        return 0
    if not args.dry_run:
        uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
        if not (uid and tok):
            log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
            return 0
        publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    out = C.OUT_DIR / f"could-have-{day:%Y%m%d}"
    mp4 = could_have.render(p, day, out, os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE)
    cap = could_have.caption(p)
    (out / "caption.txt").write_text(cap)
    if args.dry_run:
        log.info("[dry-run] What Could Have Been %s: %s", p["key"], mp4)
        print(out)
        return 0
    from . import trending
    song = None
    if (os.environ.get("ALMANAC_TRENDING_MUSIC") or "on").lower() != "off":
        try:
            song = trending.pick(publish.trending_audio(), day + dt.timedelta(days=5), st.get("almanac_audio", {}))
        except Exception as ex:  # noqa: BLE001 - the composed music is the fallback
            log.warning("trending music unavailable (%s); using the Reel's own music", ex)
    publish.publish_reel(mp4, caption=cap, audio_id=song["audio_id"] if song else None,
                         thumb_offset_ms=could_have.COVER_MS)
    if song:
        st["almanac_audio"] = trending.remember(st.get("almanac_audio", {}), song["audio_id"], day)
    st["posted"]["almanac_could_have"] = day.isoformat()
    state.save(st)
    print(mp4)
    return 0


def cmd_almanac_thursday(args) -> int:
    """Island Almanac "Three for Thursday": three undated facts as a Reel, also shared as a Story,
    Thursdays at 5 PM ET (almanac_data/thursday.json), skipped on special days.
    --date YYYY-MM-DD with --dry-run renders that Thursday's set for a look before it posts."""
    from . import almanac, thursday
    now = _now(args)
    st = state.load()
    if args.date:
        day = dt.date.fromisoformat(args.date)
        s = thursday.for_day(day)
        if not s:
            log.info("no Three for Thursday on %s", args.date)
            return 0
        if not args.dry_run and day != now.date():
            log.error("--date only renders (add --dry-run); a set posts on its own day")
            return 2
    else:
        s = thursday.due(now, st["posted"].get("almanac_thursday"))
        if args.force and not s:
            s = thursday.for_day(now.date())
        if not s:
            log.info("no Three for Thursday due now")
            return 0
        day = now.date()
    if not args.dry_run:
        uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
        if not (uid and tok):
            log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
            return 0
        publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    handle = os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE
    out = C.OUT_DIR / f"thursday-{day:%Y%m%d}"
    mp4, es = thursday.render(s, day, out, handle)
    cap = thursday.caption(s, es)
    (out / "caption.txt").write_text(cap)
    if args.dry_run:
        log.info("[dry-run] Three for Thursday %s: %s", s["key"], mp4)
        print(out)
        return 0
    from . import trending
    song = None
    if (os.environ.get("ALMANAC_TRENDING_MUSIC") or "on").lower() != "off":
        try:
            song = trending.pick(publish.trending_audio(), day + dt.timedelta(days=5), st.get("almanac_audio", {}))
        except Exception as ex:  # noqa: BLE001 - the composed music is the fallback
            log.warning("trending music unavailable (%s); using the Reel's own music", ex)
    if song:
        log.info("music: %s - %s", song.get("display_artist"), song.get("title"))
    publish.publish_reel(mp4, caption=cap, audio_id=song["audio_id"] if song else None,
                         thumb_offset_ms=thursday.COVER_MS)
    if song:
        st["almanac_audio"] = trending.remember(st.get("almanac_audio", {}), song["audio_id"], day)
    st["posted"]["almanac_thursday"] = day.isoformat()
    state.save(st)
    if args.no_story:
        print(mp4)
        return 0
    try:   # the same video as a Story; never undo the Reel over it
        publish.publish_story_video(mp4)
    except Exception as ex:  # noqa: BLE001
        log.warning("Three for Thursday Story skipped: %s", ex)
    print(mp4)
    return 0


def cmd_almanac_trivia(args) -> int:
    """Island Almanac "Trivia Tuesday": one question as a Reel with a poll in the caption, Tuesdays at
    5 PM ET (almanac_data/trivia.json). --date YYYY-MM-DD with --dry-run renders that day's question."""
    from . import almanac, trivia
    now = _now(args)
    st = state.load()
    if args.date:
        day = dt.date.fromisoformat(args.date)
        q = trivia.for_day(day)
        if not q:
            log.info("no trivia question on %s", args.date)
            return 0
        if not args.dry_run:
            log.error("--date only renders (add --dry-run); a question posts on its own day")
            return 2
    else:
        q = trivia.due(now, st["posted"].get("almanac_trivia"))
        if not q:
            log.info("no trivia question due now")
            return 0
        day = now.date()
    if not args.dry_run:
        uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
        if not (uid and tok):
            log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
            return 0
        publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    out = C.OUT_DIR / f"trivia-{day:%Y%m%d}"
    mp4 = trivia.render(q, day, out)
    cap = trivia.caption(q)
    (out / "caption.txt").write_text(cap)
    if args.dry_run:
        log.info("[dry-run] Trivia Tuesday %s: %s", q["key"], mp4)
        print(out)
        return 0
    publish.publish_reel(mp4, caption=cap, thumb_offset_ms=trivia.COVER_MS, poll=q["options"])
    st["posted"]["almanac_trivia"] = day.isoformat()
    state.save(st)
    print(mp4)
    return 0


def cmd_almanac_stories(args) -> int:
    """The Story series (almanac_data/stories.json): the Weekend Almanac on Fridays, Where on Island on
    Wednesdays, Then & Now every other Saturday. Stories only. --date YYYY-MM-DD with --dry-run renders that day's; --song tries
    another file from story_music/."""
    from . import almanac, stories
    if args.date:
        day = dt.date.fromisoformat(args.date)
        series = {4: "weekend", 2: "where"}.get(day.weekday()) or ("thennow" if stories.then_now_for_day(day) else None)
        if not args.dry_run:
            log.error("--date only renders (add --dry-run); Stories post on their own day")
            return 2
        if not series:
            log.error("no Story series falls on %s", args.date)
            return 2
        out = C.OUT_DIR / f"stories-{day:%Y%m%d}"
        for n, mp4 in stories.render(series, day, out, song=args.song).items():
            log.info("[dry-run] %s: %s", n, mp4)
        print(out)
        return 0
    now, st = _now(args), state.load()
    todo = stories.due(now, st.get("almanac_stories", {}))
    if not todo:
        log.info("no Story due now")
        return 0
    series, frames = todo
    day = now.date()
    uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
    if not args.dry_run and not (uid and tok):
        log.info("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set; almanac is off")
        return 0
    made = stories.render(series, day, C.OUT_DIR / f"stories-{day:%Y%m%d}", frames)    # all of it, before any goes up
    if args.dry_run:
        log.info("[dry-run] %s: %s", series, list(made))
        return 0
    publish.use_account(uid, tok, os.environ.get("ALMANAC_IG_GRAPH_HOST") or "https://graph.facebook.com")
    rec = st.get("almanac_stories", {})
    if rec.get("day") != day.isoformat():
        rec = {"day": day.isoformat(), "done": []}
    for n, mp4 in made.items():
        publish.publish_story_video(mp4)
        rec["done"].append(n)                   # saved one by one, so a re-run never posts a frame twice
        st["almanac_stories"] = rec
        state.save(st)
    return 0


def cmd_almanac_check(args) -> int:
    """Confirm the Almanac's token works and print the account it will post to (no posting)."""
    from . import almanac
    uid, tok = os.environ.get("ALMANAC_IG_USER_ID") or almanac.IG_USER_ID, os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
    if not (uid and tok):
        print("ALMANAC_IG_USER_ID / ALMANAC_IG_ACCESS_TOKEN not set")
        return 1
    host = os.environ.get("ALMANAC_IG_GRAPH_HOST", "https://graph.facebook.com")
    publish.use_account(uid, tok, host)
    try:   # what the token can do (no secret printed)
        info = publish._api("GET", "debug_token", input_token=tok).get("data", {})
        print("token app:", info.get("application"), "| valid:", info.get("is_valid"),
              "| expires:", info.get("expires_at") or "never", "| scopes:", ", ".join(info.get("scopes", [])))
        for g in info.get("granular_scopes", []):
            print("   ", g.get("scope"), "->", g.get("target_ids", "all"))
    except Exception as e:  # noqa: BLE001
        print("token debug unavailable:", e)
    rid = publish.resolve_ig_user(uid, (os.environ.get("ALMANAC_BUSINESS_ID") or almanac.BUSINESS_ID),
                                  os.environ.get("ALMANAC_HANDLE") or almanac.HANDLE)
    publish.use_account(rid, tok, host)
    print("posting as:", publish.whoami())
    print("publishing quota:", publish.publishing_quota())
    try:   # did recent Reels actually carry the song?
        rec = publish._api("GET", f"{publish._uid()}/media",
                           fields="id,timestamp,media_product_type,media_audio_type,like_count,comments_count", limit=6)
        for m in rec.get("data", []):
            stats = ""
            try:
                ins = publish._api("GET", f"{m['id']}/insights", metric="views,reach,saved,shares,total_interactions")
                stats = " ".join(f"{x['name']}={x['values'][0]['value']}" for x in ins.get("data", []))
            except Exception as e:  # noqa: BLE001
                stats = f"(insights unavailable: {str(e)[:80]})"
            print("recent:", m.get("timestamp"), m.get("media_product_type"), m.get("media_audio_type"),
                  f"likes={m.get('like_count')} comments={m.get('comments_count')}", stats)
    except Exception as e:  # noqa: BLE001
        print("recent media check failed:", e)
    print("caption polls (Trivia Tuesday):", publish.poll_supported(
        "https://raw.githubusercontent.com/AlexMVY/island-almanac/images/posts/2026/12/13/weekly-00-cover.jpg"))
    try:
        from . import trending
        tracks = publish.trending_audio()
        print(f"trending music available: {len(tracks)} tracks")
        for a in tracks[:25]:
            f = trending.fans(a.get("display_artist", "")) if trending._ok(a) else None
            from . import tempo
            tag = "ok  " if trending._ok(a) and not trending._slow(a) else "skip"
            m = tempo.measure(trending._main_artist(a.get("display_artist", "")), a.get("title", "")) if tag == "ok  " else None
            feel = f"{m['bpm']:>5} bpm punch {m['punch']:>5} pulse {m['pulse']:.2f}" if m else "   (not measured)"
            if tag == "ok  ":
                feel += {True: "  clean   ", False: "  EXPLICIT", None: "  unknown "}[trending.clean(a)]
            print("   ", tag, f"{f if f is not None else '?':>9}", feel, a.get("display_artist"), "-", a.get("title"))
        used = state.load().get("almanac_audio", {})
        for a in tracks:
            if a.get("audio_id") in used:
                print("    used", used[a["audio_id"]], a.get("display_artist"), "-", a.get("title"))
        th = trending.theme(publish.audio, publish.trending_audio)
        print("Sunday recap song:", f"{th.get('display_artist')} - {th.get('title')} (id {th['audio_id']}, clean: {trending.clean(th)})"
              if th else "not available (the recap will use its own music)")
        song = trending.pick(tracks, dt.date.today(), {})
        print("today's pick:", f"{song.get('display_artist')} - {song.get('title')}" if song else "none (composed music)")
        if song and os.environ.get("GITHUB_TOKEN"):   # dry run of the song route: build a container, don't publish
            import json as _json
            import subprocess
            from pathlib import Path as _P
            clip = _P("out/audio-test.mp4")
            clip.parent.mkdir(exist_ok=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0xFAEEDA:s=1080x1920:d=6",
                            "-f", "lavfi", "-i", "sine=f=440:d=6", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", str(clip)], check=True)
            for a in [song] + ([th] if th else []):
                cid = publish.reel_container_from_url(clip, {"media_type": "REELS", "audio_configuration": _json.dumps(
                    {"audio_id": a["audio_id"], "audio_volume": 100, "video_volume": 1})})
                print("song route OK:", a.get("title"), "container", cid, "finished (not published)")
    except Exception as e:  # noqa: BLE001
        print("trending music NOT available with this token:", e)
    return 0


def cmd_refresh_token(args) -> int:
    """Refresh the Almanac's Instagram Login token; prints only the new token (for the workflow)."""
    tok = os.environ.get("ALMANAC_IG_ACCESS_TOKEN", "")
    if not tok:
        log.info("ALMANAC_IG_ACCESS_TOKEN not set")
        return 0
    new, secs = publish.refresh_instagram_token(tok)
    log.info("token refreshed; valid for %d days", secs // 86400)
    print(new)
    return 0


def cmd_check(args) -> int:
    ok = True
    print(f"User-Agent: {C.USER_AGENT}")
    for z in [C.OUTLOOK_ZONE] + [z for z in C.ALERT_ZONES if z != C.OUTLOOK_ZONE]:
        print(f"zone {z}: {fetch.describe_zone(z)}")
    for name, sid in C.TIDE_STATIONS.items():
        try:
            n = len(fetch.tides(sid, dt.date.today()))
            print(f"tides {name} {sid}: OK ({n} events today)")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"tides {name} {sid}: FAILED {e}")
    for label, fn in (("observation " + C.OBS_STATION, fetch.observation), ("buoy " + C.BUOY_ID, fetch.buoy),
                      ("marine forecast", fetch.marine_forecast), ("land forecast", fetch.forecast)):
        try:
            r = fn()
            print(f"{label}: OK {r if isinstance(r, dict) else str(r[0])[:120]}")
        except Exception as e:  # noqa: BLE001
            ok = False
            print(f"{label}: FAILED {e}")
    if C.IG_USER_ID and C.IG_ACCESS_TOKEN:
        try:
            print("instagram:", publish.whoami())
            print("publishing quota:", publish.publishing_quota())
        except Exception as e:  # noqa: BLE001
            ok = False
            print("instagram: FAILED", e)
    else:
        print("instagram: IG_USER_ID / IG_ACCESS_TOKEN not set (dry runs only)")
    return 0 if ok else 1


def cmd_avatar(args) -> int:
    print(render.render_avatar(C.OUT_DIR / "avatar.jpg"))
    print(render.render_almanac_avatar(C.OUT_DIR / "almanac-avatar.jpg"))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="islandmorning")
    ap.add_argument("command", choices=["daily", "alerts", "weekend", "traffic", "almanac", "almanac-weekly", "almanac-weekly-story", "almanac-highlights", "almanac-special", "almanac-thursday", "almanac-could-have", "almanac-trivia", "almanac-stories", "almanac-check", "almanac-report", "refresh-token", "check", "avatar"])
    ap.add_argument("--dry-run", action="store_true", help="render only; don't upload or publish")
    ap.add_argument("--sample", action="store_true", help="use bundled fixtures (no network)")
    ap.add_argument("--force", action="store_true", help="post even if already posted today")
    ap.add_argument("--no-story", action="store_true", help="almanac-thursday: post the Reel without the Story")
    ap.add_argument("--also-story", action="store_true", help="daily: also share the card as a Story")
    ap.add_argument("--window", help="only post between HH:MM-HH:MM local time, e.g. 06:25-09:00 (for UTC schedulers)")
    ap.add_argument("--listen", type=int, help="traffic: seconds to listen to AIS (default 300)")
    ap.add_argument("--post-empty", action="store_true", help="traffic: post even if no vessels are reporting")
    ap.add_argument("--date", help="almanac-special / almanac-thursday / almanac-trivia / almanac-stories: render the post for this date (YYYY-MM-DD), with --dry-run")
    ap.add_argument("--song", help="almanac-stories: render with this file from story_music/ instead")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if args.sample:
        from . import ais, almanac
        fetch.SAMPLE = ais.SAMPLE = almanac.SAMPLE = True
        args.dry_run = True
    try:
        return {"daily": cmd_daily, "alerts": cmd_alerts, "weekend": cmd_weekend,
                "traffic": cmd_traffic, "almanac": cmd_almanac, "almanac-weekly": cmd_almanac_weekly, "almanac-weekly-story": cmd_almanac_weekly, "almanac-highlights": cmd_almanac_highlights, "almanac-special": cmd_almanac_special, "almanac-thursday": cmd_almanac_thursday, "almanac-could-have": cmd_almanac_could_have, "almanac-trivia": cmd_almanac_trivia, "almanac-stories": cmd_almanac_stories, "almanac-check": cmd_almanac_check, "almanac-report": cmd_almanac_report, "refresh-token": cmd_refresh_token, "check": cmd_check, "avatar": cmd_avatar}[args.command](args)
    except (fetch.FetchError, publish.PublishError) as e:
        log.error("%s", e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
