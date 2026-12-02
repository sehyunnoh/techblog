import { getCollection, type CollectionEntry } from 'astro:content';

import { rankRelated } from './related';

export { formatDate, isoDate, readingTime, wordCount } from './content';

export type Post = CollectionEntry<'blog'>;

/**
 * Published posts, newest first.
 *
 * Drafts are visible while running `astro dev` and dropped from production
 * builds, so a work-in-progress can be previewed without ever shipping.
 */
export async function getPublishedPosts(): Promise<Post[]> {
  const posts = await getCollection('blog', ({ data }) => import.meta.env.DEV || !data.draft);
  return posts.sort((a, b) => b.data.pubDate.getTime() - a.data.pubDate.getTime());
}

/** Tag ids used by at least one published post, ordered by frequency then name. */
export async function getTagCounts(): Promise<{ tag: string; count: number }[]> {
  const posts = await getPublishedPosts();
  const counts = new Map<string, number>();
  for (const post of posts) {
    for (const tag of post.data.tags) {
      counts.set(tag, (counts.get(tag) ?? 0) + 1);
    }
  }
  return [...counts.entries()]
    .map(([tag, count]) => ({ tag, count }))
    .sort((a, b) => b.count - a.count || a.tag.localeCompare(b.tag));
}

export async function getPostsByTag(tag: string): Promise<Post[]> {
  const posts = await getPublishedPosts();
  return posts.filter((p) => p.data.tags.includes(tag as never));
}

/**
 * Posts sharing the most tags with `post`, for the "keep reading" list.
 * Ties break toward the newer post.
 */
export function relatedPosts(post: Post, all: Post[], limit = 3): Post[] {
  return rankRelated(post, all, limit);
}
