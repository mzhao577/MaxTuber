"""MaxTuber: a personal YouTube feed with only Max's subscribed channels.

Data comes from each subscribed channel's public uploads RSS feed
(newest 15 uploads per channel). No recommendations, no trending, no other sources.
"""
from __future__ import annotations

import html
import math
import re
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import streamlit as st

from feeds import fetch_all, load_channels

APP_NAME = "MaxTuber"
TZ = ZoneInfo("America/New_York")
PAGE_SIZE = 30
GRID_COLS = 4
CACHE_TTL = 1800  # seconds

DATE_OPTIONS = ["Any time", "Today", "Last 3 days", "Last 7 days", "Last 30 days", "Custom range"]
DATE_DAYS = {"Today": 1, "Last 3 days": 3, "Last 7 days": 7, "Last 30 days": 30}

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

# Sidebar category order. Categories come from the "category" field in data/channels.json.
# Max's four categories come first; the rest follow by size. The first CATEGORIES_VISIBLE
# are always shown in the sidebar, the rest sit behind the "..." row.
CATEGORY_ORDER = [
    "Technology",
    "Spiritual",
    "Entertainment",
    "Travel Vlog",
    "News & Politics",
    "Music",
    "Lifestyle",
    "Science & Education",
    "Finance & Business",
    "Sports & Games",
    "Other",
]
DEFAULT_CATEGORY = "Other"
# How many categories are listed in the sidebar before the "..." (show more) row.
CATEGORIES_VISIBLE = 6

st.set_page_config(
    page_title=APP_NAME,
    page_icon="▶️",
    layout="wide",
    initial_sidebar_state="auto",
)


# ---------------------------------------------------------------- data
@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_feed() -> dict:
    return fetch_all(load_channels())


@st.cache_data(show_spinner=False)
def channel_names() -> dict[str, str]:
    return {c["channel_id"]: c["name"] for c in load_channels()}


@st.cache_data(show_spinner=False)
def channel_categories() -> dict[str, str]:
    return {c["channel_id"]: c.get("category") or DEFAULT_CATEGORY for c in load_channels()}


def ordered_categories(cats: set[str]) -> list[str]:
    """Known categories in CATEGORY_ORDER, then any new ones found in the data."""
    known = [c for c in CATEGORY_ORDER if c in cats]
    extra = sorted(cats - set(CATEGORY_ORDER), key=str.casefold)
    return known + extra


# ---------------------------------------------------------------- helpers
def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def fmt_local(dt: datetime) -> str:
    local = dt.astimezone(TZ)
    hour = local.strftime("%I").lstrip("0") or "12"
    return f"{local:%b} {local.day}, {local:%Y}, {hour}:{local:%M %p} ET"


def relative_date(dt: datetime, now: datetime) -> str:
    secs = (now - dt).total_seconds()
    if secs < 60:
        return "just now"
    mins = secs / 60
    if mins < 60:
        return f"{int(mins)} min ago"
    hours = mins / 60
    if hours < 24:
        h = int(hours)
        return f"{h} hour{'s' if h != 1 else ''} ago"
    days = hours / 24
    if days < 7:
        d = int(days)
        return f"{d} day{'s' if d != 1 else ''} ago"
    if days < 30:
        w = int(days // 7)
        return f"{w} week{'s' if w != 1 else ''} ago"
    local = dt.astimezone(TZ)
    if local.year == now.astimezone(TZ).year:
        return f"{local:%b} {local.day}"
    return f"{local:%b} {local.day}, {local.year}"


def embed_url(vid: str) -> str:
    q = urlencode({"autoplay": 1, "rel": 0, "modestbranding": 1, "playsinline": 1})
    return f"https://www.youtube-nocookie.com/embed/{vid}?{q}"


def watch_url(v: dict) -> str:
    if v["is_short"]:
        return f"https://www.youtube.com/shorts/{v['video_id']}"
    return f"https://www.youtube.com/watch?v={v['video_id']}"


def local_midnight(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TZ)


# ---------------------------------------------------------------- callbacks
def play(vid: str) -> None:
    st.session_state.playing = vid
    st.session_state.scroll_to_player = True
    st.query_params["v"] = vid


def close_player() -> None:
    st.session_state.playing = None
    if "v" in st.query_params:
        del st.query_params["v"]


def refresh() -> None:
    load_feed.clear()


def set_page(p: int) -> None:
    st.session_state.page = p


def toggle_category(cat: str) -> None:
    sel = list(st.session_state.get("categories_sel") or [])
    if cat in sel:
        sel.remove(cat)
    else:
        sel.append(cat)
    st.session_state.categories_sel = sel


def clear_categories() -> None:
    st.session_state.categories_sel = []


def set_cats_expanded(expanded: bool) -> None:
    st.session_state.cats_expanded = expanded


def reset_filters() -> None:
    for k in ("search", "categories_sel", "cats_expanded", "channels_sel", "show_shorts", "date_choice", "custom_range"):
        st.session_state.pop(k, None)
    st.session_state.page = 1


# ---------------------------------------------------------------- styles
CSS = """
<style>
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; }
.mt-header { display:flex; align-items:baseline; gap:.6rem; flex-wrap:wrap; }
.mt-logo { font-size: 2rem; font-weight: 800; letter-spacing: -0.02em; line-height: 1.1; }
.mt-logo .mt-play { display:inline-block; background:#ff0033; color:#fff; border-radius:8px;
  padding: 0 .45rem; margin-right:.35rem; font-size:1.3rem; vertical-align: 2px; }
.mt-tag { color:#606060; font-size:.95rem; }
.mt-status { color:#606060; font-size:.88rem; margin-top:.15rem; }
.mt-count { color:#444; font-size:.92rem; margin: .2rem 0 .4rem 0; }

.mt-card { margin-bottom: .1rem; }
.mt-thumb { position: relative; display:block; border-radius: 12px; overflow: hidden;
  aspect-ratio: 16 / 9; background: #eee; }
.mt-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.mt-badge { position: absolute; left: 8px; bottom: 8px; background: rgba(0,0,0,.75); color: #fff;
  font-size: .72rem; font-weight: 600; padding: 2px 7px; border-radius: 6px; }
.mt-title { font-weight: 600; font-size: .98rem; line-height: 1.3; margin-top: .5rem;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  min-height: 2.6em; }
.mt-meta { color: #606060; font-size: .85rem; margin-top: .15rem;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mt-cat { display: inline-block; font-size: .72rem; font-weight: 600; color: #555;
  background: #f1f1f1; border-radius: 6px; padding: 1px 7px; margin-top: .35rem; }
#mt-player-anchor { scroll-margin-top: 4rem; }
.mt-player-title { font-size: 1.25rem; font-weight: 700; line-height: 1.3; margin-bottom: .2rem; }
.mt-player-meta { color: #606060; font-size: .92rem; margin-bottom: .5rem; }

div[class*="st-key-card_"] { gap: .35rem !important; }
div[class*="st-key-card_"] button { padding-top: .2rem; padding-bottom: .2rem; min-height: 2rem; }
div[class*="st-key-card_playing_"] .mt-thumb { outline: 3px solid #ff0033; outline-offset: 2px; }

/* Sidebar category list: compact rows, label on the left, check mark on the right */
div[class*="st-key-catlist"] { gap: 0 !important; }
div[class*="st-key-catlist"] button {
  justify-content: flex-start !important;
  text-align: left !important;
  min-height: 2.15rem;
  padding: .2rem .6rem !important;
  border-radius: 8px !important;
}
/* Label on the left, check icon on the right */
div[class*="st-key-catlist"] button [data-has-shortcut] {
  display: flex !important; width: 100% !important; justify-content: space-between !important;
  align-items: center;
}
div[class*="st-key-catlist"] button [data-has-shortcut] > span:first-child { flex: 1 1 auto; }
div[class*="st-key-catlist"] button [data-has-shortcut] > span:first-child p { text-align: left !important; }
div[class*="st-key-catrow_on_"] button { background: #fff0f2 !important; font-weight: 600; }
div[class*="st-key-catmore_"] button, div[class*="st-key-catless_"] button { color: #333 !important; font-weight: 600; }
.mt-catlabel { font-size: .875rem; margin: .4rem 0 .1rem 0; }
.mt-catlabel span { color: #767676; font-weight: 400; }

/* Pagination: one compact row, even on phones */
div[class*="st-key-pager_"] button { white-space: nowrap; min-width: 5.5rem; }

@media (max-width: 640px) {
  .block-container { padding-top: 3.2rem; padding-left: .8rem; padding-right: .8rem; }
  .mt-logo { font-size: 1.6rem; }
  .mt-title { font-size: .95rem; }
}
</style>
"""


# ---------------------------------------------------------------- sidebar
def sidebar_filters(names: dict[str, str], cats: dict[str, str]) -> dict:
    with st.sidebar:
        st.markdown(f"### {APP_NAME} filters")
        search = st.text_input(
            "Search", key="search", placeholder="Title or channel", persist_state="session"
        )

        # Categories (from data/channels.json), listed one per row. Nothing selected = all.
        counts: dict[str, int] = {}
        for cid in names:
            cat = cats.get(cid, DEFAULT_CATEGORY)
            counts[cat] = counts.get(cat, 0) + 1
        cat_options = ordered_categories(set(counts))
        sel_cats = [c for c in (st.session_state.get("categories_sel") or []) if c in cat_options]
        st.session_state.categories_sel = sel_cats
        sel_set = set(sel_cats)
        expanded = bool(st.session_state.get("cats_expanded", False))

        st.html(
            '<div class="mt-catlabel">Categories'
            + (f' <span>· {len(sel_cats)} selected</span>' if sel_cats else ' <span>· all</span>')
            + "</div>"
        )
        with st.container(key="catlist"):
            st.button(
                "All categories",
                key="catrow_on_all" if not sel_cats else "catrow_all",
                icon=":material/check:" if not sel_cats else None,
                icon_position="right",
                type="tertiary",
                width="stretch",
                on_click=clear_categories,
                help="Show uploads from every category",
            )
            visible = cat_options if expanded else cat_options[:CATEGORIES_VISIBLE]
            for i, cat in enumerate(visible):
                on = cat in sel_set
                st.button(
                    f"{cat} ({counts.get(cat, 0)})",
                    key=f"catrow_on_{i}" if on else f"catrow_{i}",
                    icon=":material/check:" if on else None,
                    icon_position="right",
                    type="tertiary",
                    width="stretch",
                    on_click=toggle_category,
                    args=(cat,),
                )
            hidden = cat_options[CATEGORIES_VISIBLE:]
            if hidden and not expanded:
                hidden_sel = sum(c in sel_set for c in hidden)
                label = "..." + (f"  ({hidden_sel} selected)" if hidden_sel else "")
                st.button(
                    label,
                    key="catmore_btn",
                    type="tertiary",
                    width="stretch",
                    on_click=set_cats_expanded,
                    args=(True,),
                    help=f"Show {len(hidden)} more categories",
                )
            elif hidden and expanded:
                st.button(
                    "Show less",
                    key="catless_btn",
                    type="tertiary",
                    width="stretch",
                    on_click=set_cats_expanded,
                    args=(False,),
                )

        options = sorted(names.keys(), key=lambda cid: names[cid].casefold())
        if sel_cats:
            wanted_cats = set(sel_cats)
            options = [cid for cid in options if cats.get(cid, DEFAULT_CATEGORY) in wanted_cats]
            # Drop previously picked channels that are outside the chosen categories.
            if "channels_sel" in st.session_state:
                allowed = set(options)
                st.session_state.channels_sel = [
                    cid for cid in st.session_state.channels_sel if cid in allowed
                ]
        selected = st.multiselect(
            "Channels",
            options=options,
            format_func=lambda cid: names.get(cid, cid),
            key="channels_sel",
            placeholder="All channels",
            persist_state="session",
        )
        show_shorts = st.toggle(
            "Show Shorts", value=False, key="show_shorts", persist_state="session"
        )
        date_choice = st.selectbox(
            "Uploaded", DATE_OPTIONS, index=0, key="date_choice", persist_state="session"
        )
        custom_range = None
        if date_choice == "Custom range":
            today = datetime.now(TZ).date()
            custom_range = st.date_input(
                "Date range",
                value=(today - timedelta(days=6), today),
                max_value=today,
                key="custom_range",
                persist_state="session",
                format="MM/DD/YYYY",
            )
        st.button("Reset filters", on_click=reset_filters, width="stretch")
        st.caption(
            f"Only uploads from your {len(names)} subscribed channels. "
            "Each channel's feed lists its newest 15 uploads."
        )
    return {
        "search": (search or "").strip(),
        "categories": list(sel_cats or []),
        "channels": list(selected or []),
        "show_shorts": bool(show_shorts),
        "date_choice": date_choice,
        "custom_range": custom_range,
    }


def apply_filters(videos: list[dict], f: dict) -> list[dict]:
    out = videos
    if not f["show_shorts"]:
        out = [v for v in out if not v["is_short"]]
    if f.get("categories"):
        wanted_cats = set(f["categories"])
        out = [v for v in out if v.get("category", DEFAULT_CATEGORY) in wanted_cats]
    if f["channels"]:
        wanted = set(f["channels"])
        out = [v for v in out if v["channel_id"] in wanted]
    if f["search"]:
        q = f["search"].casefold()
        out = [v for v in out if q in v["title"].casefold() or q in v["channel_name"].casefold()]

    start = end = None
    now_local = datetime.now(TZ)
    choice = f["date_choice"]
    if choice in DATE_DAYS:
        start = local_midnight(now_local.date() - timedelta(days=DATE_DAYS[choice] - 1))
    elif choice == "Custom range" and f["custom_range"]:
        rng = f["custom_range"]
        if isinstance(rng, (tuple, list)):
            if len(rng) >= 1 and rng[0]:
                start = local_midnight(rng[0])
            if len(rng) >= 2 and rng[1]:
                end = local_midnight(rng[1]) + timedelta(days=1)
        elif isinstance(rng, date):
            start = local_midnight(rng)
    if start is not None:
        out = [v for v in out if v["published"] >= start]
    if end is not None:
        out = [v for v in out if v["published"] < end]
    return out


def scroll_player_into_view() -> None:
    """Scroll to the player once, right after the user presses Play (not on every rerun)."""
    if not st.session_state.pop("scroll_to_player", False):
        return
    st.html(
        """
        <script>
        (function () {
          var tries = 0;
          function go() {
            var el = document.getElementById('mt-player-anchor');
            if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
            if (++tries < 20) setTimeout(go, 100);
          }
          go();
        })();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


# ---------------------------------------------------------------- rendering
def render_header(feed: dict) -> None:
    left, right = st.columns([6, 1], vertical_alignment="center")
    with left:
        st.html(
            f"""
            <div class="mt-header">
              <div class="mt-logo"><span class="mt-play">▶</span>{APP_NAME}</div>
              <div class="mt-tag">Only channels you subscribe to</div>
            </div>
            <div class="mt-status">Last updated {esc(fmt_local(feed['fetched_at']))}
              · {feed['channels_total']} channels · {len(feed['videos']):,} videos</div>
            """
        )
    with right:
        st.button("↻ Refresh", on_click=refresh, width="stretch", help="Fetch the newest uploads now")
    if feed["failed"]:
        names = ", ".join(x["name"] for x in feed["failed"][:8])
        more = "" if len(feed["failed"]) <= 8 else f" and {len(feed['failed']) - 8} more"
        st.warning(
            f"{len(feed['failed'])} channel feed(s) couldn't be loaded this time: {names}{more}. "
            "Try Refresh in a minute."
        )


def render_player(v: dict, now: datetime) -> None:
    vid = v["video_id"]
    with st.container(key="player"):
        top_l, top_r = st.columns([6, 1], vertical_alignment="center")
        with top_l:
            st.html('<div id="mt-player-anchor"></div>', unsafe_allow_javascript=False)
            scroll_player_into_view()
            st.html(
                f"""
                <div class="mt-player-title">{esc(v['title'])}</div>
                <div class="mt-player-meta">{esc(v['channel_name'])} ·
                  {esc(relative_date(v['published'], now))}{' · Short' if v['is_short'] else ''}</div>
                """
            )
        with top_r:
            st.button("✕ Close", on_click=close_player, width="stretch", key="close_player")
        if VIDEO_ID_RE.match(vid):
            # A fixed 16:9 wrapper keeps the player responsive on phones.
            st.iframe(
                f"""
                <!doctype html><html><head><style>
                  html, body {{ margin:0; padding:0; background:#000; height:100%; }}
                  .wrap {{ position:relative; width:100%; aspect-ratio:16/9; }}
                  iframe {{ position:absolute; inset:0; width:100%; height:100%; border:0; }}
                </style></head><body>
                  <div class="wrap"><iframe src="{embed_url(vid)}"
                    title="{esc(v['title'])}"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                    referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>
                </body></html>
                """,
                height="content",
            )
        st.link_button("Open on YouTube ↗", watch_url(v))
        st.divider()


def render_card(v: dict, now: datetime, playing: bool) -> None:
    vid = v["video_id"]
    key = f"card_playing_{vid}" if playing else f"card_{vid}"
    with st.container(key=key):
        badge = '<span class="mt-badge">Short</span>' if v["is_short"] else ""
        rel = relative_date(v["published"], now)
        exact = fmt_local(v["published"])
        st.html(
            f"""
            <div class="mt-card">
              <div class="mt-thumb">
                <img src="https://i.ytimg.com/vi/{esc(vid)}/mqdefault.jpg" loading="lazy"
                     alt="" />{badge}
              </div>
              <div class="mt-title" title="{esc(v['title'])}">{esc(v['title'])}</div>
              <div class="mt-meta" title="{esc(exact)}">{esc(v['channel_name'])} · {esc(rel)}</div>
              <div><span class="mt-cat">{esc(v.get('category', DEFAULT_CATEGORY))}</span></div>
            </div>
            """
        )
        st.button(
            "▶ Playing" if playing else "▶ Play",
            key=f"play_{vid}",
            on_click=play,
            args=(vid,),
            width="stretch",
            type="primary" if playing else "secondary",
        )


def render_pagination(page: int, pages: int, key_suffix: str) -> None:
    # A horizontal container (not st.columns) so the three items stay in one row and
    # shrink to fit on phones instead of overflowing.
    with st.container(key="pager_" + key_suffix, horizontal=True, wrap=False,
                      horizontal_alignment="distribute", vertical_alignment="center", gap="small"):
        st.button(
            "‹ Newer",
            key=f"prev_{key_suffix}",
            disabled=page <= 1,
            on_click=set_page,
            args=(page - 1,),
        )
        st.html(f'<div class="mt-page" style="text-align:center;color:#444;white-space:nowrap;">Page {page} of {pages}</div>')
        st.button(
            "Older ›",
            key=f"next_{key_suffix}",
            disabled=page >= pages,
            on_click=set_page,
            args=(page + 1,),
        )


# ---------------------------------------------------------------- main
def main() -> None:
    st.html(CSS)

    if "playing" not in st.session_state:
        qp = st.query_params.get("v")
        st.session_state.playing = qp if qp and VIDEO_ID_RE.match(qp) else None
    if "page" not in st.session_state:
        st.session_state.page = 1

    with st.spinner("Loading the newest uploads from your channels…"):
        feed = load_feed()
    names = channel_names()
    cats = channel_categories()
    videos = feed["videos"]
    for v in videos:
        v["category"] = cats.get(v["channel_id"], DEFAULT_CATEGORY)
    by_id = {v["video_id"]: v for v in videos}
    now = datetime.now(timezone.utc)

    render_header(feed)
    filters = sidebar_filters(names, cats)

    playing = st.session_state.playing
    if playing and playing in by_id:
        render_player(by_id[playing], now)
    elif playing:
        # Unknown or stale id (e.g. a Short that is hidden, or an old link).
        close_player()
        st.session_state.playing = None

    filtered = apply_filters(videos, filters)

    # Reset to page 1 whenever the filters change.
    sig = (
        filters["search"],
        tuple(filters["categories"]),
        tuple(filters["channels"]),
        filters["show_shorts"],
        filters["date_choice"],
        str(filters["custom_range"]),
    )
    if st.session_state.get("filter_sig") != sig:
        st.session_state.filter_sig = sig
        st.session_state.page = 1

    total = len(filtered)
    pages = max(1, math.ceil(total / PAGE_SIZE))
    page = min(max(1, st.session_state.page), pages)
    st.session_state.page = page
    start = (page - 1) * PAGE_SIZE
    chunk = filtered[start : start + PAGE_SIZE]

    shorts_note = "" if filters["show_shorts"] else " · Shorts hidden"
    if total:
        st.html(
            f'<div class="mt-count">Showing {start + 1}–{start + len(chunk)} of {total:,} videos'
            f"{shorts_note}</div>"
        )
    else:
        st.info("No videos match these filters.")
        return

    if pages > 1:
        render_pagination(page, pages, "top")

    for i in range(0, len(chunk), GRID_COLS):
        cols = st.columns(GRID_COLS, gap="medium")
        for col, v in zip(cols, chunk[i : i + GRID_COLS]):
            with col:
                render_card(v, now, playing == v["video_id"])

    if pages > 1:
        st.write("")
        render_pagination(page, pages, "bottom")


main()
