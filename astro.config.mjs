// @ts-check
import { readFileSync, readdirSync } from 'node:fs';
import { defineConfig, fontProviders } from 'astro/config';
import mdx from '@astrojs/mdx';
import sitemap from '@astrojs/sitemap';
import tailwindcss from '@tailwindcss/vite';
import { satteri } from '@astrojs/markdown-satteri';
import footnotesUnderReferences from './src/plugins/satteri-footnotes-under-references.mjs';

/**
 * Maps each post/guide's route to a `lastmod` date (its `updatedDate` if it
 * has one, else `pubDate`), read straight from frontmatter rather than
 * through `astro:content` — that virtual module isn't reliably resolvable
 * from this file's module graph, while plain `fs` always is. Only posts and
 * guides carry a meaningful date; every other route is left for the sitemap
 * integration to stamp with the build date, its own default.
 */
function loadLastmods() {
  const map = new Map();
  const sources = [
    ['src/content/blog', '/posts/'],
    ['src/content/guides', '/guides/'],
  ];
  // Listing pages change whenever their newest entry does, so they take that
  // entry's date. The integration's default (the build date) would make every
  // build look like an update to the home page and both indexes.
  /** @type {Record<string, string>} */
  const newest = { '/posts/': '', '/guides/': '' };
  for (const [dir, routePrefix] of sources) {
    for (const file of readdirSync(dir)) {
      if (file.startsWith('_') || !/\.mdx?$/.test(file)) continue;
      const raw = readFileSync(`${dir}/${file}`, 'utf-8');
      const frontmatter = raw.match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1];
      if (!frontmatter || /draft:\s*true/.test(frontmatter)) continue;
      const date =
        frontmatter.match(/updatedDate:\s*['"]?([\d-]+)/)?.[1] ??
        frontmatter.match(/pubDate:\s*['"]?([\d-]+)/)?.[1];
      if (!date) continue;
      const slug = file.replace(/\.mdx?$/, '');
      // A series part is served under its hub (src/pages/[track]/[slug].astro),
      // with the series prefix dropped from the file name.
      const track = frontmatter.match(/^track:\s*['"]?([\w-]+)/m)?.[1];
      const route = track ? `/${track}/${slug.replace(`${track}-`, '')}/` : `${routePrefix}${slug}/`;
      map.set(route, date);
      // Series parts are listed on their hub and on /series/, not on /guides/,
      // so they date those pages instead.
      const listings = track ? [`/${track}/`, '/series/'] : [routePrefix];
      for (const listing of listings) {
        if (date > (newest[listing] ?? '')) newest[listing] = date;
      }
    }
  }
  for (const [listing, date] of Object.entries(newest)) {
    if (listing !== '/posts/' && listing !== '/guides/' && date) map.set(listing, date);
  }
  if (newest['/posts/']) {
    map.set('/', newest['/posts/']);
    map.set('/posts/', newest['/posts/']);
  }
  if (newest['/guides/']) map.set('/guides/', newest['/guides/']);
  return map;
}

const lastmods = loadLastmods();

export default defineConfig({
  site: 'https://lleg.dev',
  trailingSlash: 'ignore',
  /*
   * Series parts moved from /guides/<id>/ to /<track>/<slug>/ on 2026-12-09,
   * a day after the first two were published. These keep their old URLs
   * working. Parts published after the move never had a /guides/ URL, so they
   * need no entry here.
   */
  redirects: {
    '/guides/system-design-01-back-of-the-envelope-estimation': '/system-design/01-back-of-the-envelope-estimation/',
    '/guides/algorithms-01-big-o-and-reading-constraints': '/algorithms/01-big-o-and-reading-constraints/',
  },
  integrations: [
    mdx(),
    sitemap({
      // Keep noindex pages out of the sitemap. Listing a page and then telling
      // Google not to index it is not harmful, but it reports as "Excluded by
      // noindex tag" in Search Console — a warning-shaped line for a page that
      // is behaving exactly as intended.
      filter: (page) => !new URL(page).pathname.startsWith('/search'),
      serialize(item) {
        const lastmod = lastmods.get(new URL(item.url).pathname);
        return lastmod ? { ...item, lastmod } : item;
      },
    }),
  ],
  /*
   * Fonts are downloaded at build time and served from this origin. Readers
   * never contact a font CDN, so no visitor IP leaves the site to fetch a
   * typeface. Fontsource rather than the Google provider keeps Google out of
   * the build too.
   *
   * The weights are a variable range, not a list: the design uses 550, 620,
   * 640, 650, 680 and 690, which only render on a variable font. Discrete
   * weights would silently snap them to the nearest 100.
   */
  fonts: [
    {
      name: 'Inter',
      cssVariable: '--font-inter',
      provider: fontProviders.fontsource(),
      weights: ['400 700'],
      styles: ['normal'],
      subsets: ['latin'],
      fallbacks: ['ui-sans-serif', 'system-ui', 'sans-serif'],
    },
    {
      name: 'JetBrains Mono',
      cssVariable: '--font-jetbrains-mono',
      provider: fontProviders.fontsource(),
      weights: [400, 500],
      styles: ['normal'],
      subsets: ['latin'],
      fallbacks: ['ui-monospace', 'monospace'],
    },
  ],
  markdown: {
    processor: satteri({ hastPlugins: [footnotesUnderReferences] }),
    shikiConfig: {
      themes: { light: 'github-light', dark: 'github-dark-dimmed' },
      wrap: false,
    },
  },
  vite: {
    plugins: [tailwindcss()],
  },
});
