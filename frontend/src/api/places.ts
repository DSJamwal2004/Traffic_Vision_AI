/**
 * Human-readable place names. Older data stores segment endpoints as internal
 * keys ("baner_dmart"); show those as words ("Baner Dmart") and leave real
 * names ("Wakad Bridge") untouched.
 */
export function placeLabel(raw: string | null | undefined): string {
  if (!raw) return '';
  if (!/^[a-z0-9_]+$/.test(raw)) return raw;
  return raw
    .split('_')
    .filter(Boolean)
    .map((word) => (/^\d/.test(word) ? word : word.charAt(0).toUpperCase() + word.slice(1)))
    .join(' ');
}

/** "From A to B" for a segment's endpoints. */
export function segmentEnds(start: string | null | undefined, end: string | null | undefined, joiner = ' to '): string {
  return `${placeLabel(start)}${joiner}${placeLabel(end)}`;
}
