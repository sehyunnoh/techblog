/**
 * Numbered guide series that get their own hub page and a "Part N" marker on
 * each guide. A guide joins a track through its `track` and `part`
 * frontmatter; the plan below only lists what is coming, so a part shows as
 * published as soon as a guide with that number exists.
 *
 * Titles here are working titles for parts not yet written. Once a part is
 * published, the hub shows the guide's real title instead.
 */

export interface TrackPart {
  part: number;
  title: string;
  /** Existing guides that already cover part of this topic. Guide ids. */
  companions?: string[];
}

export interface TrackPhase {
  name: string;
  summary: string;
  parts: TrackPart[];
}

export type TrackId = 'system-design' | 'algorithms';

export interface Track {
  id: TrackId;
  title: string;
  /** Shorter label for tight spaces, such as the series list on narrow screens. */
  short?: string;
  path: string;
  description: string;
  cadence: string;
  /** One sentence on whether to read the parts in order. */
  howToRead: string;
  phases: TrackPhase[];
}

export const SYSTEM_DESIGN: Track = {
  id: 'system-design',
  title: 'System Design',
  path: '/system-design',
  description:
    'A weekly series on how large systems are put together, one building block at a time, each part with a measurement you can rerun and a real failure to learn from.',
  cadence: 'A new part every Sunday.',
  howToRead: 'Read it in order the first time: later parts use the vocabulary and the numbers from earlier ones.',
  phases: [
    {
      name: 'Foundations',
      summary: 'How to size a problem before drawing any boxes.',
      parts: [
        { part: 1, title: 'Back-of-the-envelope estimation' },
        {
          part: 2,
          title: 'From requirements to a first design',
          companions: ['sli-slo-sla-explained', 'rest-graphql-grpc-odata-compared', 'backend-for-frontend-bff-explained'],
        },
      ],
    },
    {
      name: 'Building blocks',
      summary: 'The parts nearly every large system is assembled from.',
      parts: [
        {
          part: 3,
          title: 'Load balancing at L4 and L7',
          companions: ['grpc-load-balancing-step-by-step', 'control-plane-vs-data-plane-explained'],
        },
        { part: 4, title: 'Caching: cache-aside vs write-through, and stampedes' },
        { part: 5, title: 'CDNs and the edge' },
        { part: 6, title: 'B-tree vs LSM-tree storage engines' },
        { part: 7, title: 'Replication and replication lag' },
        { part: 8, title: 'Sharding and consistent hashing' },
        { part: 9, title: 'Message queues vs logs' },
        { part: 10, title: 'Rate limiting algorithms compared' },
        { part: 11, title: 'Idempotency, retries, backoff and jitter' },
      ],
    },
    {
      name: 'Distributed systems theory',
      summary: 'What can and cannot be promised once data lives on more than one machine.',
      parts: [
        { part: 12, title: 'CAP and PACELC' },
        { part: 13, title: 'Consistency models, from linearizable to eventual' },
        { part: 14, title: 'Consensus with Raft' },
        { part: 15, title: '2PC vs saga vs outbox' },
        { part: 16, title: 'Time and clocks' },
      ],
    },
    {
      name: 'Case studies',
      summary: 'Whole systems designed end to end with the blocks above.',
      parts: [
        { part: 17, title: 'A URL shortener' },
        { part: 18, title: 'A distributed ID generator' },
        { part: 19, title: 'A news feed: fan-out on write vs on read' },
        { part: 20, title: 'A chat service' },
        { part: 21, title: 'Search autocomplete' },
        { part: 22, title: 'A payment system' },
        { part: 23, title: 'Video streaming' },
      ],
    },
    {
      name: 'Operating it',
      summary: 'Keeping a design alive under load, failure and change.',
      parts: [
        { part: 24, title: 'Circuit breakers and load shedding', companions: ['observability-from-first-principles'] },
        { part: 25, title: 'Multi-region and disaster recovery' },
        {
          part: 26,
          title: 'Three real postmortems, taken apart',
          companions: ['conways-law-vs-inverse-conway-maneuver-explained'],
        },
      ],
    },
  ],
};

/**
 * Problem-solving techniques, grouped by the kind of problem they unlock.
 * Ordered so each part only leans on earlier ones: range-query structures
 * come before the tree techniques that sit on top of them, and the advanced
 * graph parts come after both.
 */
export const ALGORITHMS: Track = {
  id: 'algorithms',
  title: 'Algorithms',
  path: '/algorithms',
  description:
    'A weekly series on the problem-solving techniques that come up again and again, each part with one worked problem in Python, the mistakes people make with it, and more problems to practise on.',
  cadence: 'A new part every Wednesday.',
  howToRead:
    'Parts are grouped by the kind of problem a technique solves. Each one names the earlier parts it builds on, so you can also jump straight to the technique you need.',
  phases: [
    {
      name: 'Foundations',
      summary: 'Reading a problem before solving it, and the brute force every faster idea starts from.',
      parts: [
        { part: 1, title: 'Big-O and reading constraints: what fits in one second' },
        { part: 2, title: 'Complete search: brute force as a baseline' },
        { part: 3, title: 'Recursion and backtracking' },
        { part: 4, title: 'Bit manipulation and subset enumeration' },
      ],
    },
    {
      name: 'Arrays and ranges',
      summary: 'Turning nested loops over subarrays into a single pass.',
      parts: [
        { part: 5, title: 'Prefix sums, in 1D and 2D' },
        { part: 6, title: 'Difference arrays for range updates' },
        { part: 7, title: 'Prefix sums plus a hash map: counting subarrays' },
        { part: 8, title: 'Two pointers' },
        { part: 9, title: 'Sliding window, fixed vs variable size' },
        { part: 10, title: 'Fast and slow pointers: cycle detection' },
        { part: 11, title: "Kadane's algorithm: maximum subarray" },
        { part: 12, title: 'Monotonic stack: next greater element' },
        { part: 13, title: 'Monotonic deque: sliding window minimum and maximum' },
        { part: 14, title: 'Intervals: merging and the sweep line' },
        { part: 15, title: 'Coordinate compression' },
      ],
    },
    {
      name: 'Sorting and searching',
      summary: 'Putting data in order so the answer can be found instead of scanned for.',
      parts: [
        { part: 16, title: 'Sorting as a tool: custom keys and comparators' },
        { part: 17, title: 'Binary search: lower bound vs upper bound' },
        { part: 18, title: 'Binary search on the answer' },
        { part: 19, title: 'Ternary search on unimodal functions' },
        { part: 20, title: 'Heaps: top-k, k-way merge and the running median' },
        { part: 21, title: 'Quickselect: the k-th element in linear time' },
      ],
    },
    {
      name: 'Greedy and divide and conquer',
      summary: 'Committing to a choice early, or splitting the problem and combining the halves.',
      parts: [
        { part: 22, title: 'Greedy algorithms and the exchange argument' },
        { part: 23, title: 'Greedy scheduling with a heap' },
        { part: 24, title: 'Divide and conquer: merge sort and counting inversions' },
        { part: 25, title: 'Meet in the middle' },
      ],
    },
    {
      name: 'Graph traversal',
      summary: 'Modelling a problem as nodes and edges, then walking it.',
      parts: [
        { part: 26, title: 'Graph representations, DFS vs BFS' },
        { part: 27, title: 'Grid BFS, flood fill and multi-source BFS' },
        { part: 28, title: "Topological sort: Kahn's algorithm vs DFS" },
        { part: 29, title: 'Union-Find (disjoint set union)' },
        { part: 30, title: 'Cycle detection and bipartite checks' },
        { part: 31, title: '0-1 BFS' },
      ],
    },
    {
      name: 'Shortest paths and spanning trees',
      summary: 'The weighted-graph classics, and how to pick between them.',
      parts: [
        { part: 32, title: "Dijkstra's algorithm" },
        { part: 33, title: 'Bellman-Ford and negative cycles' },
        { part: 34, title: 'Floyd-Warshall, and when it beats running Dijkstra n times' },
        { part: 35, title: "Minimum spanning trees: Kruskal vs Prim" },
      ],
    },
    {
      name: 'Dynamic programming',
      summary: 'Solving each subproblem once and reusing the answer.',
      parts: [
        { part: 36, title: 'Dynamic programming: memoization vs tabulation' },
        { part: 37, title: 'Linear DP: house robber and coin change' },
        { part: 38, title: 'Grid DP: counting and optimizing paths' },
        { part: 39, title: 'Knapsack: 0/1 vs unbounded' },
        { part: 40, title: 'Longest increasing subsequence in O(n log n)' },
        { part: 41, title: 'Two-sequence DP: LCS and edit distance' },
        { part: 42, title: 'Interval DP' },
        { part: 43, title: 'Bitmask DP: the travelling salesman' },
        { part: 44, title: 'Digit DP' },
        { part: 45, title: 'DP optimization with a monotonic deque and the convex hull trick' },
        { part: 46, title: 'Divide-and-conquer DP and Knuth optimization' },
      ],
    },
    {
      name: 'Range queries',
      summary: 'Data structures that answer "what is in this range?" faster than a loop.',
      parts: [
        { part: 47, title: 'Sparse tables for range minimum queries' },
        { part: 48, title: 'Fenwick trees (binary indexed trees)' },
        { part: 49, title: 'Segment trees' },
        { part: 50, title: 'Segment trees with lazy propagation' },
        { part: 51, title: "Square root decomposition and Mo's algorithm" },
      ],
    },
    {
      name: 'Trees',
      summary: 'Techniques that exploit a graph having no cycles.',
      parts: [
        { part: 52, title: 'Tree traversal, subtree sizes and the diameter' },
        { part: 53, title: 'DP on trees' },
        { part: 54, title: 'Rerooting: DP on trees for every root' },
        { part: 55, title: 'Lowest common ancestor with binary lifting' },
        { part: 56, title: 'Euler tour: flattening a tree into an array' },
        { part: 57, title: 'Small-to-large merging' },
        { part: 58, title: 'Heavy-light decomposition' },
        { part: 59, title: 'Centroid decomposition' },
      ],
    },
    {
      name: 'Strings',
      summary: 'Matching and comparing text without restarting from scratch at every position.',
      parts: [
        { part: 60, title: 'String hashing and Rabin-Karp' },
        { part: 61, title: 'KMP and the prefix function' },
        { part: 62, title: 'The Z-function' },
        { part: 63, title: 'Tries' },
        { part: 64, title: 'Aho-Corasick: many patterns at once' },
        { part: 65, title: "Manacher's algorithm: every palindrome in O(n)" },
        { part: 66, title: 'Suffix arrays and the LCP array' },
      ],
    },
    {
      name: 'Math',
      summary: 'The number theory and counting that sits inside a surprising share of problems.',
      parts: [
        { part: 67, title: 'GCD and the extended Euclidean algorithm' },
        { part: 68, title: 'Primes: the sieve of Eratosthenes and factorization' },
        { part: 69, title: 'Modular arithmetic, fast exponentiation and inverses' },
        { part: 70, title: 'Combinatorics: binomials mod p and inclusion-exclusion' },
        { part: 71, title: 'Matrix exponentiation' },
        { part: 72, title: 'Game theory: Nim and Sprague-Grundy' },
      ],
    },
    {
      name: 'Advanced graphs',
      summary: 'Connectivity, flows and matchings, for when traversal and shortest paths are not enough.',
      parts: [
        { part: 73, title: "Strongly connected components: Tarjan vs Kosaraju" },
        { part: 74, title: '2-SAT' },
        { part: 75, title: 'Bridges and articulation points' },
        { part: 76, title: 'Eulerian paths and circuits' },
        { part: 77, title: 'Maximum flow and minimum cut' },
        { part: 78, title: 'Bipartite matching' },
      ],
    },
    {
      name: 'Geometry',
      summary: 'Points, segments and polygons with integer arithmetic only.',
      parts: [
        { part: 79, title: 'Geometry primitives: the cross product and segment intersection' },
        { part: 80, title: 'Convex hull: the monotone chain algorithm' },
      ],
    },
  ],
};

export const TRACKS: Record<TrackId, Track> = {
  'system-design': SYSTEM_DESIGN,
  algorithms: ALGORITHMS,
};

/** Display order on the /series hub. */
export const TRACK_LIST: Track[] = [SYSTEM_DESIGN, ALGORITHMS];

export function plannedParts(track: Track): TrackPart[] {
  return track.phases.flatMap((p) => p.parts);
}
