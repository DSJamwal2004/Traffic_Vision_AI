import type { CongestionLevel } from '../../api/models';

/** One congestion palette for maps, charts and the status board. */
export const CONGESTION_LEVELS: CongestionLevel[] = ['FREE_FLOW', 'LIGHT', 'MODERATE', 'HEAVY', 'STANDSTILL'];

export const CONGESTION_COLOR: Record<CongestionLevel, string> = {
  FREE_FLOW: '#22c55e',
  LIGHT: '#84cc16',
  MODERATE: '#eab308',
  HEAVY: '#f97316',
  STANDSTILL: '#ef4444',
};

export const CONGESTION_LABEL: Record<CongestionLevel, string> = {
  FREE_FLOW: 'Free flow',
  LIGHT: 'Light',
  MODERATE: 'Moderate',
  HEAVY: 'Heavy',
  STANDSTILL: 'Standstill',
};

export const UNKNOWN_CONGESTION_COLOR = '#80888f';

export function congestionColor(level: string | null | undefined): string {
  return (level && CONGESTION_COLOR[level as CongestionLevel]) || UNKNOWN_CONGESTION_COLOR;
}
