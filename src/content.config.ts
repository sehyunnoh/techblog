import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
import { TAG_IDS } from './tags';

const blog = defineCollection({
  loader: glob({ base: './src/content/blog', pattern: '**/[^_]*.{md,mdx}' }),
  schema: z.object({
    title: z.string().max(90),
    /** Shorter title for <title> and link previews: headline within 45 characters, so it fits 60 with the site suffix. The page heading keeps `title`. */
    seoTitle: z.string().max(45).optional(),
    description: z.string().min(40).max(200),
    pubDate: z.coerce.date(),
    updatedDate: z.coerce.date().optional(),
    // Restricted to the controlled vocabulary in src/tags.ts.
    tags: z.array(z.enum(TAG_IDS)).min(1).max(6),
    heroAlt: z.string().optional(),
    // One or two sentences with the result, shown in a box under the description.
    takeaway: z.string().max(320).optional(),
    draft: z.boolean().default(false),
  }),
});

/**
 * Reference material: explainers and how-tos, not tied to a news hook or the
 * blog's one-per-day cadence. `updatedDate` matters more here than on a post —
 * a guide is expected to get revised in place as the thing it explains changes.
 */
const guides = defineCollection({
  loader: glob({ base: './src/content/guides', pattern: '**/[^_]*.{md,mdx}' }),
  schema: z.object({
    title: z.string().max(90),
    /** Shorter title for <title> and link previews: headline within 45 characters, so it fits 60 with the site suffix. The page heading keeps `title`. */
    seoTitle: z.string().max(45).optional(),
    description: z.string().min(40).max(200),
    pubDate: z.coerce.date(),
    updatedDate: z.coerce.date().optional(),
    tags: z.array(z.enum(TAG_IDS)).min(1).max(6),
    takeaway: z.string().max(320).optional(),
    // A guide that belongs to a numbered series with its own hub page.
    // `track` names the series (see src/data/tracks.ts), `part` its place in it.
    track: z
      .enum([
        'system-design',
        'algorithms',
        'databases',
        'networking',
        'concurrency',
        'security',
        'performance',
        'testing',
        'containers',
      ])
      .optional(),
    part: z.number().int().positive().optional(),
    draft: z.boolean().default(false),
  }),
});

export const collections = { blog, guides };
