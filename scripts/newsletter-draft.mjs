#!/usr/bin/env node
/**
 * Builds the weekly digest from this week's published posts and guides and
 * saves it in Buttondown as a DRAFT. It never sends: a person reviews the
 * draft in the Buttondown dashboard and sends it by hand.
 *
 *   npm run newsletter:draft -- --dry-run          print the email, call nothing
 *   npm run newsletter:draft                       create the draft
 *   npm run newsletter:draft -- --if-configured    exit quietly when no API key
 *   npm run newsletter:draft -- --until 2026-12-15 week ending on that date
 *
 * The week is the 7 days ending on --until (default: today in Toronto, the
 * time zone the publishing automations run in), so a Tuesday run covers
 * Wednesday through Tuesday. Entries are read straight from frontmatter, the
 * same way astro.config.mjs builds sitemap dates, so no build is needed.
 *
 * The API key comes from BUTTONDOWN_API_KEY, in the environment or in the
 * gitignored .env file. Never commit it.
 */
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SITE_URL = 'https://lleg.dev';
const SITE_TITLE = "Lleg's study";
const API = 'https://api.buttondown.com/v1/emails';
const TIME_ZONE = 'America/Toronto';

// ---------------------------------------------------------------- arguments

const args = process.argv.slice(2);
const flag = (name) => args.includes(name);
const option = (name) => {
  const i = args.indexOf(name);
  return i >= 0 ? args[i + 1] : undefined;
};

const dryRun = flag('--dry-run');
const ifConfigured = flag('--if-configured');
const force = flag('--force');
const until = option('--until') ?? todayIn(TIME_ZONE);
if (!/^\d{4}-\d{2}-\d{2}$/.test(until)) fail(`--until must be YYYY-MM-DD, got "${until}"`);
const since = addDays(until, -6); // inclusive: 7 days

// ------------------------------------------------------------------ content

const { TRACKS } = await import(new URL('../src/data/tracks.ts', import.meta.url).href);

/** Minimal frontmatter reader for the fields this script needs. */
function readFrontmatter(file) {
  const raw = readFileSync(file, 'utf-8');
  const block = raw.match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1];
  if (!block) return null;
  const field = (name) => {
    const m = block.match(new RegExp(`^${name}:\\s*(.*)$`, 'm'));
    if (!m) return undefined;
    let v = m[1].trim();
    if ((v.startsWith("'") && v.endsWith("'")) || (v.startsWith('"') && v.endsWith('"'))) {
      const quote = v[0];
      v = v.slice(1, -1);
      // YAML escapes a quote inside a same-quoted string by doubling it.
      if (quote === "'") v = v.replaceAll("''", "'");
      else v = v.replaceAll('\\"', '"');
    }
    return v;
  };
  return {
    title: field('title'),
    description: field('description'),
    takeaway: field('takeaway'),
    pubDate: field('pubDate')?.slice(0, 10),
    draft: field('draft') === 'true',
    track: field('track'),
    part: field('part') ? Number(field('part')) : undefined,
  };
}

function entries(dir, kind) {
  const abs = path.join(ROOT, dir);
  return readdirSync(abs)
    .filter((f) => !f.startsWith('_') && /\.mdx?$/.test(f))
    .map((f) => {
      const data = readFrontmatter(path.join(abs, f));
      if (!data) return null;
      const slug = f.replace(/\.mdx?$/, '');
      // Same routing rule as guidePath() in src/utils/guides.ts.
      const route =
        kind === 'post'
          ? `/posts/${slug}/`
          : data.track
            ? `/${data.track}/${slug.replace(`${data.track}-`, '')}/`
            : `/guides/${slug}/`;
      return { ...data, kind, route };
    })
    .filter((e) => e && !e.draft && e.pubDate && e.pubDate >= since && e.pubDate <= until);
}

const byDate = (a, b) => a.pubDate.localeCompare(b.pubDate) || (a.part ?? 0) - (b.part ?? 0);
const posts = entries('src/content/blog', 'post').sort(byDate);
const guides = entries('src/content/guides', 'guide').sort(byDate);
const seriesParts = guides.filter((g) => g.track);
const standalone = guides.filter((g) => !g.track);

if (posts.length + guides.length === 0) {
  console.log(`Nothing published between ${since} and ${until}; no draft created.`);
  process.exit(0);
}

// -------------------------------------------------------------------- email

const campaign = `weekly-${until}`;
const link = (route) =>
  `${SITE_URL}${route}?utm_source=newsletter&utm_medium=email&utm_campaign=${campaign}`;

const range = `${formatDay(since)} to ${formatDay(until)}`;
const subject = posts.length
  ? `${SITE_TITLE} weekly: ${posts.at(-1).title}`
  : `${SITE_TITLE} weekly, ${range}`;

const lines = [];
lines.push(`What went up on lleg.dev from ${range}.`, '');

if (posts.length) {
  lines.push(posts.length === 1 ? "## This week's post" : '## Posts', '');
  for (const p of posts) {
    lines.push(`### [${p.title}](${link(p.route)})`, '', p.description, '');
    if (p.takeaway) lines.push(`**The result:** ${p.takeaway}`, '');
  }
}

const trackIds = [...new Set(seriesParts.map((g) => g.track))];
for (const id of trackIds) {
  const track = TRACKS[id];
  lines.push(`## ${track?.title ?? id}`, '');
  for (const g of seriesParts.filter((x) => x.track === id)) {
    lines.push(`- **Part ${g.part}: [${g.title}](${link(g.route)})**  `, `  ${g.description}`);
  }
  lines.push('');
}

if (standalone.length) {
  lines.push(standalone.length === 1 ? '## New guide' : '## New guides', '');
  for (const g of standalone) {
    lines.push(`- **[${g.title}](${link(g.route)})**  `, `  ${g.description}`);
  }
  lines.push('');
}

lines.push(
  '---',
  '',
  'Found a number that looks wrong? Reply to this email. Corrections go into the post itself, with a note.',
);

const body = lines.join('\n');

if (dryRun) {
  console.log(`Subject: ${subject}\n`);
  console.log(body);
  process.exit(0);
}

// ---------------------------------------------------------------------- API

try {
  process.loadEnvFile(path.join(ROOT, '.env'));
} catch {
  // No .env file: rely on the environment.
}
const key = process.env.BUTTONDOWN_API_KEY;
if (!key) {
  if (ifConfigured) {
    console.log('BUTTONDOWN_API_KEY is not set; skipping the newsletter draft.');
    process.exit(0);
  }
  fail('BUTTONDOWN_API_KEY is not set (environment or .env). Use --dry-run to preview.');
}

const headers = { Authorization: `Token ${key}`, 'Content-Type': 'application/json' };

// A rerun in the same week must not pile up duplicate drafts.
if (!force) {
  const res = await fetch(`${API}?status=draft`, { headers });
  if (!res.ok) fail(`Listing drafts failed: HTTP ${res.status} ${await res.text()}`);
  const { results = [] } = await res.json();
  const existing = results.find((e) => e.subject === subject);
  if (existing) {
    console.log(`A draft with this subject already exists (${existing.id}); nothing created.`);
    process.exit(0);
  }
}

// `status` must be explicit: the API's default is `about_to_send`, which
// would mail every subscriber immediately.
const res = await fetch(API, {
  method: 'POST',
  headers,
  body: JSON.stringify({ subject, body, status: 'draft' }),
});
if (!res.ok) fail(`Creating the draft failed: HTTP ${res.status} ${await res.text()}`);
const email = await res.json();
if (email.status !== 'draft') {
  fail(`Buttondown returned status "${email.status}" instead of "draft". Check the dashboard now.`);
}
console.log(`Draft created: "${subject}" (${email.id}).`);
console.log(`Covers ${posts.length} post(s) and ${guides.length} guide(s), ${since} to ${until}.`);
console.log('Review and send it from https://buttondown.com/emails');

// ------------------------------------------------------------------ helpers

function todayIn(timeZone) {
  // en-CA formats as YYYY-MM-DD.
  return new Intl.DateTimeFormat('en-CA', { timeZone }).format(new Date());
}

function addDays(iso, n) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

function formatDay(iso) {
  return new Intl.DateTimeFormat('en-US', {
    month: 'long',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${iso}T00:00:00Z`));
}

function fail(message) {
  console.error(`newsletter-draft: ${message}`);
  process.exit(1);
}
