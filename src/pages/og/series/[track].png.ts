import type { APIRoute, GetStaticPaths } from 'astro';
import { TRACK_LIST, plannedParts, type Track } from '../../../data/tracks';
import { renderOgImage } from '../../../utils/og-image';

// One link-preview card per series hub. It names the whole plan rather than
// the published count, so the card stays true between weekly parts.
export const getStaticPaths: GetStaticPaths = () =>
  TRACK_LIST.map((track) => ({ params: { track: track.id }, props: { track } }));

export const GET: APIRoute = async ({ props }) => {
  const { track } = props as { track: Track };
  const total = plannedParts(track).length;
  const schedule = track.cadence.replace(/\.$/, '');
  const png = await renderOgImage({
    title: track.seoTitle,
    meta: track.status === 'planned' ? `Series · ${total} parts planned · ${schedule}` : `Series · ${total} parts · ${schedule}`,
  });
  return new Response(new Uint8Array(png), {
    headers: { 'Content-Type': 'image/png' },
  });
};
