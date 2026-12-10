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

export type TrackId =
  | 'system-design'
  | 'algorithms'
  | 'databases'
  | 'networking'
  | 'concurrency'
  | 'security'
  | 'performance'
  | 'testing'
  | 'containers';

export interface Track {
  id: TrackId;
  title: string;
  /**
   * The hub's <title> and og:title, written for search (headline within about
   * 45 characters). Menus and headings keep `title`.
   */
  seoTitle: string;
  /** Shorter label for tight spaces, such as the series list on narrow screens. */
  short?: string;
  /**
   * `active` series publish on a schedule; `planned` ones only show their plan
   * (on /series/ and their own hub) and stay out of the homepage.
   */
  status: 'active' | 'planned';
  /** Must be `/` + id: routes, the sitemap and the OG lookup all assume it. */
  path: string;
  description: string;
  /** Meta description for the hub, within 155 characters so search results show it whole. The page keeps `description`. */
  seoDescription: string;
  cadence: string;
  /** One sentence on whether to read the parts in order. */
  howToRead: string;
  phases: TrackPhase[];
}

export const SYSTEM_DESIGN: Track = {
  id: 'system-design',
  title: 'System Design',
  seoTitle: 'System Design in 26 Parts, With Real Numbers',
  status: 'active',
  path: '/system-design',
  description:
    'A twice-weekly series on how large systems are put together, one building block at a time, each part with a measurement you can rerun and a real failure to learn from.',
  seoDescription: 'A twice-weekly series on how large systems are built, one block at a time, each part with a measurement you can rerun and a real failure to learn from.',
  cadence: 'New parts every Sunday and Thursday.',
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
  seoTitle: 'Algorithms in Python: 80 Techniques, Measured',
  status: 'active',
  path: '/algorithms',
  description:
    'A series on the problem-solving techniques that come up again and again, three parts a week, each part with one worked problem in Python, the mistakes people make with it, and more problems to practise on.',
  seoDescription: 'Algorithms in Python, three parts a week: each explains one problem-solving technique, works a real problem with timed code and links practice problems.',
  cadence: 'New parts every Monday, Wednesday and Friday.',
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

/*
 * Planned series: the whole plan is public, every part shows as "Coming",
 * and none has a schedule yet. They start one at a time once System Design
 * finishes. To start one, set `status: 'active'`, give it a real `cadence`,
 * and add an Orca automation like the System Design and Algorithms ones.
 */
const PLANNED_CADENCE = 'Starts after System Design ends.';
const PLANNED_HOW_TO_READ =
  'Every part below is planned and not yet written. The list shows the order the series will follow.';

export const DATABASES: Track = {
  id: 'databases',
  title: 'Databases in Practice',
  seoTitle: 'Databases in Practice: Indexes, Transactions',
  short: 'Databases',
  status: 'planned',
  path: '/databases',
  description:
    'How to use a relational database well from the application side: indexes and query plans, transactions and locks, and running it without surprises. System Design covers how databases are built and spread across machines; this series covers using one.',
  seoDescription: 'Using a relational database well from the application side: indexes and query plans, transactions and locks, and running it without surprises.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'Relational foundations',
      summary: 'The model and the SQL that everything else builds on.',
      parts: [
        { part: 1, title: 'The relational model and normalization, and when to denormalize' },
        { part: 2, title: 'SQL beyond SELECT: joins, GROUP BY and window functions' },
        { part: 3, title: 'NULL and three-valued logic' },
        { part: 4, title: 'Primary keys: natural vs surrogate, UUID vs bigint' },
      ],
    },
    {
      name: 'Indexes and query plans',
      summary: 'Why one query takes a millisecond and a similar one takes a minute.',
      parts: [
        { part: 5, title: 'How a B-tree index finds a row' },
        { part: 6, title: 'Reading an EXPLAIN plan' },
        { part: 7, title: 'Composite indexes and column order' },
        { part: 8, title: 'Covering indexes and index-only scans' },
        { part: 9, title: 'Why the planner ignored your index' },
        { part: 10, title: 'Join algorithms: nested loop vs hash vs merge' },
        { part: 11, title: 'Pagination: OFFSET vs keyset' },
        { part: 12, title: 'The N+1 query problem and ORMs' },
      ],
    },
    {
      name: 'Transactions and concurrency',
      summary: 'What the database promises when many requests touch the same rows.',
      parts: [
        { part: 13, title: 'ACID: what each letter actually promises' },
        { part: 14, title: 'Isolation levels and the anomalies each one allows' },
        { part: 15, title: 'MVCC: how readers avoid blocking writers' },
        { part: 16, title: 'Row locks, SELECT FOR UPDATE and deadlocks' },
        { part: 17, title: 'Optimistic vs pessimistic concurrency control' },
        { part: 18, title: 'Write-ahead logging, durability and crash recovery' },
      ],
    },
    {
      name: 'Running it',
      summary: 'Keeping a database fast, recoverable and changeable in production.',
      parts: [
        { part: 19, title: 'Connection pools, and why more connections can be slower' },
        { part: 20, title: 'Schema migrations without downtime' },
        { part: 21, title: 'Backups, point-in-time recovery and restore drills' },
        { part: 22, title: 'VACUUM, bloat and table maintenance in PostgreSQL' },
        { part: 23, title: 'Relational vs document vs key-value: choosing a database', companions: ['rdf-vs-property-graph-step-by-step'] },
        { part: 24, title: 'OLTP vs OLAP: row stores vs column stores' },
        { part: 25, title: 'Full-text search: in the database vs a search engine' },
      ],
    },
  ],
};

export const NETWORKING: Track = {
  id: 'networking',
  title: 'Networking for Engineers',
  seoTitle: 'Networking for Engineers: DNS, TCP, TLS, HTTP',
  short: 'Networking',
  status: 'planned',
  path: '/networking',
  description:
    'What happens between a request leaving your code and the response coming back: DNS, TCP, TLS and HTTP, measured on real connections, so you can explain why something is slow or why it dropped.',
  seoDescription: 'What happens between your code and the response: DNS, TCP, TLS and HTTP, measured on real connections, so you can explain slow or dropped requests.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'Foundations',
      summary: 'Addresses, names and the cost of a round trip.',
      parts: [
        { part: 1, title: 'Latency vs bandwidth, and why round trips dominate' },
        { part: 2, title: 'The layer model: what each layer actually does' },
        { part: 3, title: 'IP addresses, subnets and routing' },
        { part: 4, title: 'DNS: resolution, caching and TTLs' },
        { part: 5, title: 'Ports, sockets and NAT' },
      ],
    },
    {
      name: 'Transport',
      summary: 'How bytes get delivered reliably, or deliberately not.',
      parts: [
        { part: 6, title: 'The TCP handshake and connection lifecycle', companions: ['linux-tcp-uaf-explained-01-handshake-and-request-sockets'] },
        { part: 7, title: 'TCP flow control and congestion control' },
        { part: 8, title: 'UDP, and when to choose it over TCP' },
        { part: 9, title: 'Keep-alive, connection reuse and TIME_WAIT' },
        { part: 10, title: 'Timeouts: connect vs read vs total' },
      ],
    },
    {
      name: 'Security on the wire',
      summary: 'Encryption and identity between two machines.',
      parts: [
        { part: 11, title: 'The TLS 1.3 handshake, step by step' },
        { part: 12, title: 'Certificates and chains, and what breaks them' },
        { part: 13, title: 'Mutual TLS between services' },
      ],
    },
    {
      name: 'HTTP and APIs',
      summary: 'The protocol most application traffic rides on.',
      parts: [
        { part: 14, title: 'HTTP/1.1 vs HTTP/2 vs HTTP/3' },
        { part: 15, title: 'QUIC: what changed underneath HTTP/3' },
        { part: 16, title: 'HTTP caching headers' },
        { part: 17, title: 'Cookies, CORS and the same-origin policy' },
        { part: 18, title: 'WebSocket vs server-sent events vs long polling' },
        { part: 19, title: 'gRPC on the wire', companions: ['grpc-load-balancing-step-by-step', 'rest-graphql-grpc-odata-compared'] },
      ],
    },
    {
      name: 'Operating networks',
      summary: 'Finding out what the network is actually doing.',
      parts: [
        { part: 20, title: 'Forward vs reverse proxies' },
        { part: 21, title: 'IPv6 for application developers' },
        { part: 22, title: 'Debugging the network: curl, dig, tcpdump and Wireshark' },
      ],
    },
  ],
};

export const CONCURRENCY: Track = {
  id: 'concurrency',
  title: 'Concurrency and Operating Systems',
  seoTitle: 'Concurrency and OS Internals for Developers',
  short: 'Concurrency & OS',
  status: 'planned',
  path: '/concurrency',
  description:
    'What the operating system does under your program, and how to write code that does several things at once without races or deadlocks, from threads and locks to event loops and async/await.',
  seoDescription: 'What the OS does under your program, and how to write concurrent code without races or deadlocks, from threads and locks to async/await.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'The operating system',
      summary: 'Processes, memory and files, from the program’s point of view.',
      parts: [
        { part: 1, title: 'Processes vs threads' },
        { part: 2, title: 'System calls and the user/kernel boundary' },
        { part: 3, title: 'CPU scheduling and context switches' },
        { part: 4, title: 'Virtual memory and page tables' },
        { part: 5, title: 'Stack vs heap, and what malloc does' },
        { part: 6, title: 'The page cache and file I/O' },
        { part: 7, title: 'fsync and durable writes' },
        { part: 8, title: 'File descriptors, pipes and signals' },
      ],
    },
    {
      name: 'Threads and locks',
      summary: 'Sharing memory safely between threads.',
      parts: [
        { part: 9, title: 'Race conditions and atomicity' },
        { part: 10, title: 'Mutexes vs spinlocks, and lock contention' },
        { part: 11, title: 'Condition variables and semaphores' },
        { part: 12, title: 'Deadlock: four conditions and how to break one' },
        { part: 13, title: 'Atomics and compare-and-swap' },
        { part: 14, title: 'Memory models: why the CPU reorders your code' },
        { part: 15, title: 'Thread pools and work queues' },
      ],
    },
    {
      name: 'Asynchronous I/O',
      summary: 'Doing many things at once without a thread for each.',
      parts: [
        { part: 16, title: 'Blocking vs non-blocking I/O: select, epoll and io_uring' },
        { part: 17, title: 'Event loops: how Node.js and asyncio work' },
        { part: 18, title: 'async/await vs threads: choosing' },
        { part: 19, title: 'The Python GIL and free-threaded Python' },
        { part: 20, title: 'Goroutines and green threads vs OS threads' },
        { part: 21, title: 'Backpressure and bounded queues' },
        { part: 22, title: 'Concurrency bugs in the wild: three postmortems' },
      ],
    },
  ],
};

export const SECURITY: Track = {
  id: 'security',
  title: 'Security for Developers',
  seoTitle: 'Security for Developers: OWASP Top 10:2025',
  short: 'Security',
  status: 'planned',
  path: '/security',
  description:
    'The security every developer is responsible for: the crypto basics, the vulnerabilities in the OWASP Top 10:2025, identity and sessions, and the software supply chain, each shown with a working exploit and its fix.',
  seoDescription: 'The security every developer owns: crypto basics, the OWASP Top 10:2025, identity and sessions, and the supply chain, each with an exploit and its fix.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'Foundations',
      summary: 'Thinking like an attacker, and the crypto vocabulary.',
      parts: [
        { part: 1, title: 'Threat modeling one feature' },
        { part: 2, title: 'Hashing vs encryption vs encoding' },
        { part: 3, title: 'Symmetric vs asymmetric cryptography' },
        { part: 4, title: 'Password storage: bcrypt vs scrypt vs Argon2' },
        { part: 5, title: 'Randomness, tokens and IDs that cannot be guessed' },
      ],
    },
    {
      name: 'Web application flaws',
      summary: 'The vulnerabilities that keep topping the OWASP list.',
      parts: [
        { part: 6, title: 'Broken access control and IDOR' },
        { part: 7, title: 'Injection: SQL, command and template' },
        { part: 8, title: 'XSS and Content Security Policy' },
        { part: 9, title: 'CSRF and SameSite cookies' },
        { part: 10, title: 'Server-side request forgery (SSRF)' },
        { part: 11, title: 'Security misconfiguration and secure defaults' },
        { part: 12, title: 'Failing open vs failing closed' },
      ],
    },
    {
      name: 'Identity',
      summary: 'Who the user is, and how the server keeps knowing it.',
      parts: [
        { part: 13, title: 'Sessions vs JWTs' },
        { part: 14, title: 'OAuth 2.0 vs OpenID Connect', companions: ['oauth2-authorization-code-pkce'] },
        { part: 15, title: 'Multi-factor authentication and passkeys' },
        { part: 16, title: 'API keys, secrets and rotation' },
      ],
    },
    {
      name: 'Supply chain and operations',
      summary: 'The code you did not write, and noticing when something goes wrong.',
      parts: [
        { part: 17, title: 'Dependency and supply-chain attacks' },
        { part: 18, title: 'Signing and verifying artifacts: Sigstore and SLSA' },
        { part: 19, title: 'Secrets committed to git, and how to clean up' },
        { part: 20, title: 'Security logging and alerting' },
        { part: 21, title: 'Responding to a leaked key' },
      ],
    },
  ],
};

export const PERFORMANCE: Track = {
  id: 'performance',
  title: 'Performance and Computer Architecture',
  seoTitle: 'Performance: Profiling, Caches and the CPU',
  short: 'Performance',
  status: 'planned',
  path: '/performance',
  description:
    'How to measure where time goes and why the hardware makes some code fast and other code slow: profiling, CPU caches, branch prediction, memory layout and garbage collection, each with a benchmark you can rerun.',
  seoDescription: 'Measure where time goes and why hardware makes code fast or slow: profiling, CPU caches, branch prediction, memory layout and GC, all benchmarked.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'Measuring',
      summary: 'Finding the slow part before changing anything.',
      parts: [
        { part: 1, title: 'Latency vs throughput, and why percentiles matter' },
        { part: 2, title: 'Benchmarking without fooling yourself' },
        { part: 3, title: 'CPU profiling and flame graphs' },
        { part: 4, title: 'The USE and RED methods', companions: ['observability-from-first-principles'] },
        { part: 5, title: "Amdahl's law and Little's law" },
      ],
    },
    {
      name: 'The hardware',
      summary: 'What the CPU and memory reward and punish.',
      parts: [
        { part: 6, title: 'How a CPU executes: pipelines and instruction-level parallelism' },
        { part: 7, title: 'CPU caches and cache lines' },
        { part: 8, title: 'Memory layout: arrays vs linked lists' },
        { part: 9, title: 'Branch prediction' },
        { part: 10, title: 'False sharing' },
        { part: 11, title: 'SIMD and vectorization' },
        { part: 12, title: 'NUMA and multi-socket memory' },
        { part: 13, title: 'Storage: SSD vs HDD vs memory, IOPS and latency' },
      ],
    },
    {
      name: 'The software',
      summary: 'Where languages, runtimes and compilers add or remove cost.',
      parts: [
        { part: 14, title: 'Integers and floating point, and their traps' },
        { part: 15, title: 'What compiler optimization levels change' },
        { part: 16, title: 'Garbage collection: pauses and tuning' },
        { part: 17, title: 'The cost of memory allocation, and object pools' },
        { part: 18, title: 'Interpreter vs JIT vs ahead-of-time compilation', companions: ['why-projects-rewrite-in-rust-explained'] },
        { part: 19, title: 'System call costs and batching I/O' },
        { part: 20, title: 'Catching performance regressions in CI' },
      ],
    },
  ],
};

export const TESTING: Track = {
  id: 'testing',
  title: 'Testing and Software Design',
  seoTitle: 'Testing and Software Design for Developers',
  short: 'Testing & Design',
  status: 'planned',
  path: '/testing',
  description:
    'How to write tests that catch real bugs without slowing a team down, and how to shape code so it stays easy to change: test types and doubles, flaky tests, coupling, design patterns and safe refactoring.',
  seoDescription: 'Tests that catch real bugs without slowing a team down, and code shaped to stay easy to change: test doubles, flaky tests, coupling and refactoring.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'Testing',
      summary: 'What to test, at which level, and how to keep tests trustworthy.',
      parts: [
        { part: 1, title: 'What a test buys you' },
        { part: 2, title: 'Unit vs integration vs end-to-end tests' },
        { part: 3, title: 'Writing a good unit test' },
        { part: 4, title: 'Test doubles: mocks vs stubs vs fakes' },
        { part: 5, title: 'Testing against a real database' },
        { part: 6, title: 'Property-based testing' },
        { part: 7, title: 'Flaky tests: causes and fixes' },
        { part: 8, title: 'Code coverage vs mutation testing' },
        { part: 9, title: 'Test-driven development in practice' },
        { part: 10, title: 'Contract testing between services' },
        { part: 11, title: 'Testing in production: canaries and feature flags' },
      ],
    },
    {
      name: 'Design',
      summary: 'Keeping code easy to read, change and extend.',
      parts: [
        { part: 12, title: 'Coupling and cohesion' },
        { part: 13, title: 'SOLID, with real examples' },
        { part: 14, title: 'Composition vs inheritance' },
        { part: 15, title: 'The design patterns worth knowing' },
        { part: 16, title: 'Dependency injection' },
        { part: 17, title: 'Error handling: exceptions vs result types' },
        { part: 18, title: 'API design: naming, versioning and compatibility' },
        { part: 19, title: 'Refactoring safely' },
        { part: 20, title: 'Domain-driven design basics', companions: ['conways-law-vs-inverse-conway-maneuver-explained'] },
        { part: 21, title: 'Technical debt: measuring it and paying it down' },
        { part: 22, title: 'Code review that improves design' },
      ],
    },
  ],
};

export const CONTAINERS: Track = {
  id: 'containers',
  title: 'Containers and Deployment',
  seoTitle: 'Containers, CI/CD and Kubernetes Explained',
  short: 'Containers',
  status: 'planned',
  path: '/containers',
  description:
    'How code gets from a laptop to production: what a container really is, building small and safe images, CI/CD and release strategies, and the parts of Kubernetes an application developer has to understand.',
  seoDescription: 'How code gets from laptop to production: what a container is, small safe images, CI/CD and release strategies, and the Kubernetes parts developers need.',
  cadence: PLANNED_CADENCE,
  howToRead: PLANNED_HOW_TO_READ,
  phases: [
    {
      name: 'Containers',
      summary: 'Packaging an application with everything it needs.',
      parts: [
        { part: 1, title: 'What a container is: namespaces and cgroups' },
        { part: 2, title: 'Images and layers' },
        { part: 3, title: 'Writing a good Dockerfile' },
        { part: 4, title: 'Multi-stage builds and small images' },
        { part: 5, title: 'Container networking' },
        { part: 6, title: 'Volumes and persistent data' },
        { part: 7, title: 'Container security: users, capabilities and scanning' },
        { part: 8, title: 'Docker Compose for local development' },
      ],
    },
    {
      name: 'Delivery',
      summary: 'From a merged change to running code, repeatably.',
      parts: [
        { part: 9, title: 'CI pipelines: build, test, publish' },
        { part: 10, title: 'Image tags vs digests, and artifact registries' },
        { part: 11, title: 'Deployment strategies: rolling vs blue-green vs canary' },
        { part: 12, title: 'Configuration and secrets, the twelve-factor way' },
        { part: 13, title: 'Infrastructure as code' },
      ],
    },
    {
      name: 'Kubernetes',
      summary: 'The orchestration layer most containers end up on.',
      parts: [
        { part: 14, title: 'Kubernetes architecture', companions: ['control-plane-vs-data-plane-explained'] },
        { part: 15, title: 'Pods, Deployments and Services' },
        { part: 16, title: 'Liveness vs readiness vs startup probes' },
        { part: 17, title: 'Resource requests, limits and OOM kills' },
        { part: 18, title: 'Autoscaling: pods vs nodes' },
        { part: 19, title: 'Ingress vs service mesh' },
        { part: 20, title: 'Helm vs Kustomize' },
        { part: 21, title: 'GitOps' },
        { part: 22, title: 'Rollbacks and release safety' },
        { part: 23, title: 'Serverless vs containers' },
      ],
    },
  ],
};

export const TRACKS: Record<TrackId, Track> = {
  'system-design': SYSTEM_DESIGN,
  algorithms: ALGORITHMS,
  databases: DATABASES,
  networking: NETWORKING,
  concurrency: CONCURRENCY,
  security: SECURITY,
  performance: PERFORMANCE,
  testing: TESTING,
  containers: CONTAINERS,
};

/** Display order everywhere series are listed. */
export const TRACK_LIST: Track[] = [
  SYSTEM_DESIGN,
  ALGORITHMS,
  DATABASES,
  NETWORKING,
  CONCURRENCY,
  SECURITY,
  PERFORMANCE,
  TESTING,
  CONTAINERS,
];

export const ACTIVE_TRACKS = TRACK_LIST.filter((t) => t.status === 'active');
export const PLANNED_TRACKS = TRACK_LIST.filter((t) => t.status === 'planned');

export function plannedParts(track: Track): TrackPart[] {
  return track.phases.flatMap((p) => p.parts);
}
