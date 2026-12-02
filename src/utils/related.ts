interface Entry {
  id: string;
  data: { title: string; description: string; tags: readonly string[]; pubDate: Date };
}

const STOP = new Set(
  (
    'about above after again also been before being between both but could does done each even ever from have here into just like made make many more most much must never only other over same some such than that their them then there these they this those through under until very want were what when where which while whose will with would your you the and are for how its not our out one two has had was who why can get got use used using ' +
    'post guide explained step steps compared vs measured measure measures test tested tests claim claims'
  ).split(' '),
);

/** Lowercased words of the title and description that say something about the subject. */
function terms(e: Entry): Set<string> {
  const words = `${e.data.title} ${e.data.description}`.toLowerCase().match(/[a-z][a-z0-9.+-]{3,}/g) ?? [];
  return new Set(words.filter((w) => !STOP.has(w)));
}

/** A word counts as distinctive when at most this many entries in the pool use it. */
const RARE_TERM_MAX_DOCS = 4;
/**
 * Score a candidate from another collection needs before it is worth showing.
 * Within one collection any overlap is enough (the list is the main way to
 * keep a reader on the site), but a guide next to an unrelated post is noise,
 * so cross-collection lists stay short or empty instead.
 */
export const CROSS_COLLECTION_MIN_SCORE = 7;

/**
 * Entries from `pool` ranked by how much of `entry`'s subject they share.
 *
 * Two signals. Tags are the coarse one, weighted by rarity within the pool
 * (inverse document frequency): sharing `quantum-computing` counts for more
 * than sharing `deep-dive`, which sits on nearly every post. Words from the
 * title and description are the fine one, because the tag list is short and
 * "systems" alone puts a WSL benchmark next to a TCP kernel bug. Only words
 * that few entries use count (names like "sha-256" or "mermaid", not "first"
 * or "faster"), at 2 points each. Candidates scoring under `minScore` are
 * dropped. Ties break toward the newer entry, and `entry` itself is left out
 * when it is part of the pool.
 */
export function rankRelated<T extends Entry>(entry: Entry, pool: T[], limit = 3, minScore = 0.01): T[] {
  const tagDf = new Map<string, number>();
  const termDf = new Map<string, number>();
  const poolTerms = new Map<string, Set<string>>();
  for (const e of pool) {
    for (const t of e.data.tags) tagDf.set(t, (tagDf.get(t) ?? 0) + 1);
    const ts = terms(e);
    poolTerms.set(e.id, ts);
    for (const w of ts) termDf.set(w, (termDf.get(w) ?? 0) + 1);
  }

  const tagWeight = (t: string) => Math.log((pool.length + 1) / (tagDf.get(t) ?? 1));
  const myTags = new Set(entry.data.tags);
  const myTerms = terms(entry);

  return pool
    .filter((e) => e.id !== entry.id)
    .map((e) => {
      const tagScore = e.data.tags.filter((t) => myTags.has(t)).reduce((s, t) => s + tagWeight(t), 0);
      const sharedRare = [...(poolTerms.get(e.id) ?? [])].filter(
        (w) => myTerms.has(w) && (termDf.get(w) ?? 0) <= RARE_TERM_MAX_DOCS,
      );
      return { e, score: tagScore + 2 * sharedRare.length };
    })
    .filter((x) => x.score >= minScore)
    .sort((a, b) => b.score - a.score || b.e.data.pubDate.getTime() - a.e.data.pubDate.getTime())
    .slice(0, limit)
    .map((x) => x.e);
}
