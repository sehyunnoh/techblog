/**
 * Controlled tag vocabulary.
 *
 * Posts may only use tags declared here — the content schema rejects anything
 * else at build time. This keeps the tag index from degenerating into a long
 * tail of near-duplicates ("k8s" vs "kubernetes" vs "Kubernetes").
 *
 * To introduce a tag, add it below with a label and a one-line description.
 */
export const TAGS = {
  // ---- Domain -------------------------------------------------------------
  ai: { label: 'AI', group: 'Domain', description: 'Machine learning systems and the engineering around them.' },
  llm: { label: 'LLM', group: 'Domain', description: 'Large language models, prompting, agents and evaluation.' },
  web: { label: 'Web', group: 'Domain', description: 'The browser platform, standards and web performance.' },
  frontend: { label: 'Frontend', group: 'Domain', description: 'UI architecture, rendering strategies and tooling.' },
  backend: { label: 'Backend', group: 'Domain', description: 'APIs, services and the data layer behind them: protocols, caching and how requests get served.' },
  devops: { label: 'DevOps', group: 'Domain', description: 'Delivery pipelines, CI/CD, infrastructure and the day-to-day operations of running services.' },
  observability: { label: 'Observability', group: 'Domain', description: 'Metrics, traces and logs: how to instrument a system, read its signals and control what they cost.' },
  data: { label: 'Data', group: 'Domain', description: 'Storage engines, databases, data pipelines and query performance, measured rather than assumed.' },
  security: { label: 'Security', group: 'Domain', description: 'Threat models, vulnerabilities, cryptography and hardening, checked against real code and real sites.' },
  systems: { label: 'Systems', group: 'Domain', description: 'CPUs, memory hierarchies and the low-level performance behind them.' },
  analytics: { label: 'Analytics', group: 'Domain', description: 'Measuring traffic, and what the measurements actually mean.' },
  algorithms: { label: 'Algorithms', group: 'Domain', description: 'Problem-solving techniques, data structures and their complexity.' },

  // ---- Technology ---------------------------------------------------------
  python: { label: 'Python', group: 'Technology', description: 'Python code, the CPython runtime and its tooling, with timings measured on real hardware.' },
  typescript: { label: 'TypeScript', group: 'Technology', description: 'TypeScript and the JavaScript runtime it compiles to.' },
  rust: { label: 'Rust', group: 'Technology', description: 'The Rust language, its compiler and crates, and the safety guarantees it does and does not give.' },
  go: { label: 'Go', group: 'Technology', description: 'The Go language and standard library, with release changes measured against the previous version.' },
  react: { label: 'React', group: 'Technology', description: 'React, its rendering model and what re-renders cost in real applications.' },
  docker: { label: 'Docker', group: 'Technology', description: 'Container images, layers and runtimes: what a container actually is and where its bytes come from.' },
  kubernetes: { label: 'Kubernetes', group: 'Technology', description: 'Kubernetes clusters, controllers and operators, and how workloads get scheduled and run.' },
  postgres: { label: 'Postgres', group: 'Technology', description: 'PostgreSQL internals and operations: the query planner, indexes, statistics and release changes.' },
  prometheus: { label: 'Prometheus', group: 'Technology', description: 'Prometheus metrics, PromQL queries, alerting rules and the storage engine underneath.' },
  opentelemetry: { label: 'OpenTelemetry', group: 'Technology', description: 'The OpenTelemetry standard, its SDKs and the Collector, from a single span to exported traces.' },

  // ---- Format -------------------------------------------------------------
  tutorial: { label: 'Tutorial', group: 'Format', description: 'Step-by-step, follow-along walkthroughs with commands and code you can run yourself.' },
  'deep-dive': { label: 'Deep dive', group: 'Format', description: 'Long-form analysis of how something actually works.' },
  benchmark: { label: 'Benchmark', group: 'Format', description: 'Measured comparisons with reproducible numbers, the scripts used and the hardware they ran on.' },
  architecture: { label: 'Architecture', group: 'Format', description: 'System design: how components fit together, the trade-offs between them and how they fail.' },
  'cost-engineering': { label: 'Cost engineering', group: 'Format', description: 'Making systems cheaper without making them worse: tokens, compute, storage and observability bills.' },
  opinion: { label: 'Opinion', group: 'Format', description: 'Arguments, not neutral surveys: a position on a tool or practice, with the evidence behind it.' },
} as const;

export type Tag = keyof typeof TAGS;

export const TAG_IDS = Object.keys(TAGS) as [Tag, ...Tag[]];

export const TAG_GROUPS = ['Domain', 'Technology', 'Format'] as const;

export function tagLabel(id: string): string {
  return TAGS[id as Tag]?.label ?? id;
}

export function tagDescription(id: string): string {
  return TAGS[id as Tag]?.description ?? '';
}

export function tagGroup(id: string): string {
  return TAGS[id as Tag]?.group ?? 'Other';
}
