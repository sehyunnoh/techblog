/**
 * Puts the footnote list directly under the post's own "References" heading.
 *
 * GFM footnotes render as a <section class="footnotes"> at the end of the
 * document, opened by a visually hidden <h2 id="footnote-label">. Posts end
 * with "## References" followed only by footnote definitions, so the HTML had
 * a "References" heading with nothing under it, then a second hidden
 * "Footnotes" heading above the list. Anything that reads the page without
 * CSS (reader modes, review crawlers, screen readers) saw an empty section.
 * When the section directly follows a "References" or "Sources" heading, this
 * drops the hidden label and points the section at the visible heading.
 *
 * Written for Sätteri, Astro's default Markdown processor, which takes its own
 * visitor-style plugins rather than unified/rehype ones.
 */
const LABELS = new Set(['references', 'sources']);

function classes(node) {
  const c = node.properties?.className;
  return Array.isArray(c) ? c : typeof c === 'string' ? c.split(/\s+/) : [];
}

export default {
  name: 'footnotes-under-references',
  element: {
    filter: ['section'],
    visit(node, ctx) {
      if (!classes(node).includes('footnotes')) return;

      const parent = ctx.parent(node);
      const index = ctx.indexOf(node);
      if (!parent || index === undefined) return;

      let j = index - 1;
      let prev = parent.children[j];
      while (prev && prev.type === 'text' && !prev.value.trim()) prev = parent.children[--j];
      if (
        !prev ||
        prev.type !== 'element' ||
        prev.tagName !== 'h2' ||
        !LABELS.has(ctx.textContent(prev).trim().toLowerCase())
      ) {
        return;
      }

      const labelIndex = node.children.findIndex(
        (c) => c.type === 'element' && c.properties?.id === 'footnote-label',
      );
      if (labelIndex >= 0) ctx.removeChildAt(node, labelIndex);
      if (prev.properties?.id) ctx.setProperty(node, 'ariaLabelledBy', prev.properties.id);
    },
  },
};
