import type { HeatmapItemRead, SegmentRead } from '../../api/models';

const SEVERITY: Record<string, number> = { STANDSTILL: 4, HEAVY: 3, MODERATE: 2, LIGHT: 1, FREE_FLOW: 0 };

/** The segment an operator most likely wants first: worst level, then slowest relative to its normal speed. */
export function busiestSegmentId(heatmap?: HeatmapItemRead[], segments?: SegmentRead[]): string | null {
  if (!heatmap?.length) return null;
  const reference = new Map((segments ?? []).map((s) => [s.id, s.free_flow_speed_kmh || s.speed_limit_kmh]));
  const ratio = (h: HeatmapItemRead) => h.average_speed_kmh / (reference.get(h.segment_id) || 1);
  return [...heatmap].sort(
    (a, b) => (SEVERITY[b.congestion_level] ?? 0) - (SEVERITY[a.congestion_level] ?? 0) || ratio(a) - ratio(b),
  )[0].segment_id;
}
