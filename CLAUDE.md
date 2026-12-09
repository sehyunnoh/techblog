# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Astro-based blog ("Lleg's study", deployed at `https://lleg.dev`) whose posts are researched and written by Claude, one at a time, in Korean-language sessions with the site owner. The posts themselves are always in English. See "Editorial rules" below — the file those rules live in (`requirements.md`) is gitignored and will not exist in a fresh clone, so this summary is the only copy that travels with the repo.

## Commands

```
npm run dev       # astro dev, local server
npm run build     # astro build, then `pagefind --site dist` to build the search index
npm run preview   # serve the built dist/ locally
npm run check     # astro check (type-checks .astro/.mdx against src/content.config.ts)
```

There is no lint script and no test runner in this repo. Before publishing a post, run `npm run check` and `npm run build`, then actually load the page in a browser (the Claude in Chrome extension, `mcp__claude-in-chrome__*`) in both light and dark theme, not just once either has passed — several past defects (a chart plugin bleeding across chart types, a clipped chart label, Mermaid anchors shifting after client-side render, doubled smart quotes) only showed up visually and passed both `check` and `build` cleanly.

## Content architecture

- Two content collections, both defined in `src/content.config.ts`: `blog` (Posts) and `guides` (Guides, added 2026-10-03). Both load from their own directory (`src/content/blog/**/*.{md,mdx}` and `src/content/guides/**/*.{md,mdx}`, glob loader, files starting with `_` excluded) and share a near-identical schema: `title` (≤90 chars), `description` (40–200 chars), `pubDate`, optional `updatedDate`, `tags` (1–6 entries), `draft` (default `false`). `blog` additionally has an optional `heroAlt`; `guides` does not.
- **Posts vs Guides**: Posts are the news-reactive deep dives this file's "Editorial rules" section describes — one per day, tied to something that just happened, built around a measured reversal. Guides (`/guides`, nav link in `src/components/Header.astro`) are reference material: explainers and how-tos with no daily cap and no news hook, meant to be revised in place over time (bump `updatedDate` when you do). See `src/content/guides/_about.md` for the exact rule set that does and doesn't carry over from Posts. Both collections share the same controlled tag vocabulary (`src/tags.ts`) and the `/tags` index/`/tags/[tag]` pages merge counts and listings across both, each under its own "Posts"/"Guides" heading when a tag has both. Guides have their own feed at `/guides/rss.xml` (not mixed into `rss.xml`, items dated by `updatedDate`), get a per-entry OG image (`src/pages/og/guides/[...slug].png.ts`), and are not listed on the homepage. The homepage omission was a deliberate v1 scope cut, not an oversight, and can be revisited.
- Optional `takeaway` frontmatter (both collections, max 320 chars): one or two sentences with the result, rendered by `Takeaway.astro` in a box under the description. Only the 10 pages retitled on 2026-12-02 have one; write it for new pages only when the number is checkable from the body. The homepage lists 5 recent posts, a hand-picked "Popular guides" list (`FEATURED_GUIDE_IDS` in `src/pages/index.astro`, ordered by Search Console impressions), then a "Series" card per track (progress, schedule, newest part, built from `TRACK_LIST`).
- **Series** (tracks): weekly numbered guide series. Each track's plan (phases, working titles, companion guides) lives in `src/data/tracks.ts`; a guide joins one with `track: '<id>'` and `part: N` frontmatter (the `track` enum in `src/content.config.ts` must list the id). Each track has a hub page rendered by `src/components/TrackHub.astro` that marks a part published once a guide with that number exists, and the nav item "Series" is a drop-down (button + menu in `src/components/Header.astro`, built from `TRACK_LIST`) linking each hub directly plus "All series" (`/series/`, which lists all tracks with progress); it stays highlighted on each hub and series part. Series parts stay in the `guides` collection (file `src/content/guides/<track>-NN-<topic>.mdx`) but are served under their hub, at `/<track>/NN-<topic>/` (`src/pages/[track]/[slug].astro`), not under `/guides/`; build every guide link with `guidePath()` from `src/utils/guides.ts`, never by hand. They are left out of the `/guides` listing (which links the hubs instead) but still appear in tags, search, related lists and the guides feed. The first two parts, published at `/guides/...` before the move on 2026-12-09, have redirect entries in `astro.config.mjs`. Guide pages in a track get a "<Track> · Part N" kicker and previous/next links. Each track has a `status`: `active` tracks publish on a schedule and appear on the homepage; `planned` tracks only show their full plan (every part "Coming") on `/series/`, their hub and under "Coming later" in the nav drop-down. Hubs for every track come from one route, `src/pages/[track]/index.astro`, and a track's `path` must be `/` + its id. Active tracks:
  - **System Design** (added 2026-12-08, every Sunday): hub `/system-design/`, 26 parts, files `system-design-NN-<topic>.mdx` served at `/system-design/NN-<topic>/`, scripts `public/files/sdNN-*`. Each part carries a measurement the reader can rerun, a real failure case, and a "Try it yourself" question list.
  - **Algorithms** (added 2026-12-08, every Wednesday): hub `/algorithms/`, 80 parts grouped by technique family (from foundations and array techniques through DP, range queries, trees, strings, math, advanced graphs and geometry), files `algorithms-NN-<topic>.mdx` served at `/algorithms/NN-<topic>/`, scripts `public/files/algoNN-*`. Code is Python. Each part explains the technique, works one representative problem with tested code and measured timings, lists common mistakes, links practice problems on LeetCode and CSES (verify each link and its constraints), and ends with "Try it yourself" questions. Part 1 is the format reference.
  - **Planned** (added 2026-12-09, no schedule yet; the user wants them started one at a time after System Design's 26 parts finish): Databases in Practice (`/databases/`, 25 parts), Networking for Engineers (`/networking/`, 22), Concurrency and Operating Systems (`/concurrency/`, 22), Security for Developers (`/security/`, 21, built on OWASP Top 10:2025), Performance and Computer Architecture (`/performance/`, 20), Testing and Software Design (`/testing/`, 22), Containers and Deployment (`/containers/`, 23). To start one: set `status: 'active'` and a real `cadence` in `src/data/tracks.ts`, then add an Orca automation modelled on the System Design one.
- Related lists come from `rankRelated()` in `src/utils/related.ts` (rare-tag and rare-word scoring). Posts also show "Guides on this topic" and guides "Posts on this topic", but only above `CROSS_COLLECTION_MIN_SCORE`, so many pages show none.
- Shared date/reading-time/word-count helpers live in `src/utils/content.ts`; `src/utils/posts.ts` and `src/utils/guides.ts` each re-export them and add their own collection-specific queries (`getPublishedPosts`/`getPublishedGuides`, `relatedPosts`/`relatedGuides`, etc.). `PostCard.astro` renders either kind of entry — pass `kind="guide"` when rendering a guide, it defaults to `"post"`.
- `tags` is a controlled vocabulary, not free text: valid ids are the keys of `TAGS` in `src/tags.ts` (grouped as Domain / Technology / Format), and anything outside that list fails the build. Add a tag there before using it in a post.
- Draft posts (`draft: true`) render in `astro dev` but are excluded from production builds and RSS — see `getPublishedPosts()` in `src/utils/posts.ts`, which every listing page, the tag pages, `rss.xml.ts` and the OG-image route all go through rather than querying the collection directly.
- Internal links and asset paths should go through `withBase()` / `absoluteUrl()` in `src/utils/url.ts` instead of being hardcoded. `base` is currently empty (the site serves from the apex), so this is presently an identity function, but it is what made a past `/techblog` → apex migration a one-line config change instead of a rewrite.

## Visual components

Every post is expected to carry real visuals (see "Editorial rules"), built from three components in `src/components/`:

- `Figure.astro` — the shared frame every visual sits in. `caption` is required; a visual that can't be captioned in one sentence usually shouldn't exist.
- `Chart.astro` — a Chart.js wrapper (`type: bar | line | area`, `labels`, `series`, `format: plain | compact | usd | percent | bytes`, optional `logY` for data spanning orders of magnitude). Only build a chart when there's real measured data behind it.
- `Mermaid.astro` — renders client-side (dynamically imported, so the diagram library is only fetched on pages that use it) rather than at build time, specifically so it can redraw when the reader flips the theme toggle; a build-time-rendered diagram would bake in one palette.

Theme switching is a `.dark` class Astro/`ThemeToggle.astro` toggles on `<html>` (see `src/styles/global.css`), not a `prefers-color-scheme` media query alone. Any inline SVG written directly into a post must use the CSS custom properties already defined there (`--fg`, `--fg-muted`, `--bg-subtle`, `--line`, `--series-1` through `--series-8`, `--accent`, …) rather than hardcoded hex colors, or it will only look right in one theme.

## Other build-time generation

- **OG images** are generated per post automatically at build time (`src/pages/og/[...slug].png.ts` + `src/utils/og-image.ts`, Satori → resvg) from the post's title/date/reading time/tags. There is no per-post image asset to create or maintain.
- **Search** is Pagefind, built as a second step after `astro build` (see the `build` script above); its index lives in `dist/pagefind` and is not something `astro dev` serves.
- **Fonts** (Inter, JetBrains Mono) are self-hosted via Astro's Fonts API (`fontProviders.fontsource()` in `astro.config.mjs`) rather than pulled from a font CDN at request time.

## Editorial rules for writing posts

(Condensed from `requirements.md`, which is gitignored — the full version only exists on the machine that already has it.)

- Posts are written in **English**; conversation with the site owner is in Korean.
- **One post per day, maximum.** If a second one is ready the same day, queue it for the next day rather than publishing both — the stated reason is that a burst of same-day deep-dives reads as automated, and the blog's asset is trust that claims were actually checked.
- Every claim needs a real, checkable source: official docs, release notes, source code, a paper, or a measurement taken directly (and stated as such, with methodology). No hallucinated links.
- Standard structure: hook/problem → minimal background → 3–5 core sections, each with at least one visual → trade-offs/pitfalls → 3–5 takeaway bullets → numbered references.
- Target length 1,500–2,500 words. Tone is practical and specific; no marketing language, and trade-offs must be stated, not glossed over.
- Visuals: Mermaid for flows/sequences/architecture, inline SVG for comparisons Mermaid can't express, Chart.js only when there's real data behind it — never a chart built to hit a visual-count quota.
- **No em dashes anywhere in post content** (title, description, body, captions, alt text) — restructure with a comma, period, or parenthetical instead. This is a standing style rule the repo owner has asked for explicitly; it does not apply retroactively to posts already published.
- **Search snippets (new posts only, not retroactive):** the page `<title>` is `title` plus " · Lleg's study" (15 chars), and Google cuts around 60 characters, so put the headline number or claim in the first ~45 characters of `title` and keep any longer tail after it. Write `description` so its first sentence (about 155 characters) stands alone, since longer text is truncated in results. The schema limits (title 90, description 200) are ceilings, not targets. Check with the build output: 59 of 66 posts and all 38 guides had a title over 60 characters with the suffix, and 60 of 66 posts and all 38 guides had a description over 160 characters, when this rule was added on 2026-11-14.
- Write post prose so it reads as human-written, not AI-generated: vary sentence rhythm, avoid formulaic transitions and repeated rule-of-three list patterns, and reread a draft specifically checking for these before publishing. Also not retroactive.
- Before publishing: `npm run check`, `npm run build`, and a real browser check in both themes (see Commands above), then commit and push directly — publishing is understood to be included in "write this post" unless the user says otherwise.

## Local-only files

`distribution.md` (verified newsletter and community submission routes, 2026-12-02) is also gitignored and local only. `requirements.md` (the full editorial/workflow spec this section summarizes) and `topics.md` (a running backlog of researched-but-unwritten post topics, complete with sources and sometimes original measurements already taken) are both gitignored. They exist on the machine this project is normally worked from but will be absent from a fresh clone or a different machine — check for them before assuming they don't apply.
