import { getCollection, type CollectionEntry } from 'astro:content';

import { rankRelated } from './related';
import { TRACKS, type TrackId } from '../data/tracks';

export { formatDate, isoDate, readingTime, wordCount } from './content';

export type Guide = CollectionEntry<'guides'>;

/**
 * Published guides, newest first.
 *
 * Drafts are visible while running `astro dev` and dropped from production
 * builds, so a work-in-progress can be previewed without ever shipping.
 */
export async function getPublishedGuides(): Promise<Guide[]> {
  const guides = await getCollection('guides', ({ data }) => import.meta.env.DEV || !data.draft);
  return guides.sort((a, b) => b.data.pubDate.getTime() - a.data.pubDate.getTime());
}

export async function getGuidesByTag(tag: string): Promise<Guide[]> {
  const guides = await getPublishedGuides();
  return guides.filter((g) => g.data.tags.includes(tag as never));
}

/**
 * Guides sharing the most tags with `guide`, for the "keep reading" list.
 * Ties break toward the newer guide.
 */
export function relatedGuides(guide: Guide, all: Guide[], limit = 3): Guide[] {
  return rankRelated(guide, all, limit);
}

/**
 * The page path of a guide. A guide in a series lives under its series hub,
 * with the series prefix dropped from the file name:
 * `algorithms-01-big-o.mdx` is served at `/algorithms/01-big-o/`. Every other
 * guide is at `/guides/<id>/`. Build every guide link through this.
 */
export function guidePath(guide: { id: string; data: { track?: TrackId } }): string {
  const { track } = guide.data;
  if (!track) return `/guides/${guide.id}`;
  return `${TRACKS[track].path}/${seriesSlug(guide.id, track)}`;
}

/** File name without its series prefix: `algorithms-01-x` becomes `01-x`. */
export function seriesSlug(id: string, track: TrackId): string {
  const prefix = `${track}-`;
  return id.startsWith(prefix) ? id.slice(prefix.length) : id;
}

/** Guides that are not part of a series, for the /guides listing. */
export function standaloneGuides(guides: Guide[]): Guide[] {
  return guides.filter((g) => !g.data.track);
}
