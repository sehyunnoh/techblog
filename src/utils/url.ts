const BASE = import.meta.env.BASE_URL.replace(/\/$/, '');

/**
 * Build an internal URL that respects the deployment `base` path.
 *
 * The site now serves from the apex of lleg.dev, so `base` is empty and this
 * is currently an identity function. It stays in place deliberately: it is
 * what made moving off the `/techblog` project path a config change rather
 * than a rewrite, and it keeps that true for the next move.
 */
export function withBase(path = '/'): string {
  const normalized = path.startsWith('/') ? path : `/${path}`;
  return `${BASE}${withTrailingSlash(normalized)}` || '/';
}

/**
 * Every built page is a directory URL (dist/foo/index.html), so the form
 * without a trailing slash is a redirect. Linking to the redirecting form
 * made Search Console report dozens of "Page with redirect" URLs, so page
 * paths get their slash here. Files (a dot in the last segment) and paths
 * carrying a query string or hash are left alone.
 */
function withTrailingSlash(path: string): string {
  if (/[?#]/.test(path) || path.endsWith('/')) return path;
  const last = path.slice(path.lastIndexOf('/') + 1);
  return last.includes('.') ? path : `${path}/`;
}

/** Absolute URL, for canonical links, Open Graph tags and the RSS feed. */
export function absoluteUrl(path: string, site: URL | undefined): string {
  return new URL(withBase(path), site ?? 'https://lleg.dev').toString();
}

/** True when `path` is the current page, ignoring trailing slashes. */
export function isActive(path: string, current: string): boolean {
  const strip = (s: string) => s.replace(/\/+$/, '') || '/';
  return strip(withBase(path)) === strip(current);
}
