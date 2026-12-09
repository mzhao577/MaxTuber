# MaxTuber

A personal YouTube feed that shows **only** the newest uploads from the channels Max
subscribes to. There are no recommendations, trending videos, or other sources.

- **Data source:** each subscribed channel's public uploads RSS feed
  (`https://www.youtube.com/feeds/videos.xml?channel_id=…`, newest 15 uploads per channel).
  No YouTube login, cookies, or API key are needed, so refreshing never touches Max's Google account.
- **Channel list:** `data/channels.json` (276 channels: `name`, `channel_id`, `url`, `category`), taken from
  Max's YouTube subscriptions.
- **Categories:** each channel has exactly one `category`. The sidebar **Categories** filter lists every
  category with its channel count:

  | Category | Channels |
  | --- | --- |
  | Technology | 38 |
  | Spiritual (Bible, sermons, hymns) | 39 |
  | Entertainment | 25 |
  | Travel Vlog | 12 |
  | News & Politics | 39 |
  | Music | 33 |
  | Lifestyle | 28 |
  | Science & Education | 26 |
  | Finance & Business | 12 |
  | Sports & Games | 11 |
  | Other | 13 |
- **Shorts:** detected from each feed entry's link (`/shorts/<id>` = Short). Shorts are hidden by
  default and can be turned on in the sidebar.

## Features

- Responsive grid of video cards (4 columns on desktop, 1 on phones), newest first, 30 per page.
- **▶ Play** opens the video at the top of the page in a privacy-enhanced
  `youtube-nocookie.com` embed, with an **Open on YouTube** fallback link.
- Sidebar filters: search (title or channel), a **Categories** list, channel multiselect, Show Shorts toggle,
  and an upload-date filter (Any time, Today, last 3 / 7 / 30 days, custom range).
- **Categories list:** each category is its own tappable row, e.g. "Spiritual (39)". Tap a row to select or
  deselect it (a ✓ marks selected rows; several can be selected). **All categories** clears the selection.
  The first 6 categories are always shown; the rest are behind a **"..."** row. Tap "..." to expand the list
  and **Show less** to collapse it again. A hidden category that is selected stays selected when collapsed,
  and the "..." row then shows e.g. "... (1 selected)". Nothing selected means all categories. Choosing
  categories narrows both the video grid and the Channels list.
- **↻ Refresh** button fetches fresh uploads. Otherwise results are cached for 30 minutes.
- Header shows the last update time (US Eastern) plus channel and video counts.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Streamlit UI |
| `feeds.py` | Concurrent RSS fetching (12 threads, timeouts, retries) and parsing |
| `data/channels.json` | Subscribed channels |
| `.streamlit/config.toml` | Theme |
| `requirements.txt` | Pinned dependencies |

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

To test just the feed fetching:

```bash
python feeds.py
```

## Deploy on Streamlit Community Cloud (free)

1. Put this folder in a **private** GitHub repository (branch `main`).
2. Go to <https://share.streamlit.io> and sign in with GitHub.
3. Click **New app** (or **Create app**) and choose to deploy from an existing repository.
   If GitHub asks, authorize Streamlit to access the private `MaxTuber` repo.
4. Repository: your `MaxTuber` repo. Branch: `main`. Main file path: `app.py`.
5. (Optional) Choose a custom `*.streamlit.app` subdomain if the option is offered.
6. Click **Deploy**. The first build takes a couple of minutes.

Notes:
- The free plan allows **one private app**. Viewers of a private app must be invited by email
  (app menu → **Settings** → **Sharing**), so Max can invite his own email only.
- Free apps go to sleep after a period without traffic. Opening the link wakes them, which takes
  about 30 seconds.
- To update the channel list later, edit `data/channels.json` and commit. The app picks it up
  on the next run.
- To change a channel's category, edit its `"category"` value in `data/channels.json`. A channel with no
  category shows as **Other**. The sidebar order of categories is set by `CATEGORY_ORDER` in `app.py`.
