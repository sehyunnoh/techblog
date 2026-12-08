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

export interface Track {
  id: 'system-design';
  title: string;
  path: string;
  description: string;
  cadence: string;
  phases: TrackPhase[];
}

export const SYSTEM_DESIGN: Track = {
  id: 'system-design',
  title: 'System Design',
  path: '/system-design',
  description:
    'A weekly series on how large systems are put together, one building block at a time, each part with a measurement you can rerun and a real failure to learn from.',
  cadence: 'A new part every Sunday.',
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

export const TRACKS = { 'system-design': SYSTEM_DESIGN } as const;

export function plannedParts(track: Track): TrackPart[] {
  return track.phases.flatMap((p) => p.parts);
}
