import { describe, expect, it } from 'vitest';
import { placeLabel, segmentEnds } from '../api/places';
import { documentTitle, pageTitle } from '../components/pageTitles';
import { busiestSegmentId } from '../pages/Dashboard/busiestSegment';
import type { HeatmapItemRead, SegmentRead } from '../api/models';

describe('placeLabel', () => {
  it('turns internal keys into words and leaves real names alone', () => {
    expect(placeLabel('baner_dmart')).toBe('Baner Dmart');
    expect(placeLabel('ph3')).toBe('Ph3');
    expect(placeLabel('Wakad Bridge')).toBe('Wakad Bridge');
    expect(placeLabel(null)).toBe('');
    expect(segmentEnds('baner_dmart', 'Pancard Club', ' → ')).toBe('Baner Dmart → Pancard Club');
  });
});

describe('page titles', () => {
  it('names admin pages without a long compound title', () => {
    expect(pageTitle('/admin/segments')).toBe('Manage segments');
    expect(pageTitle('/predictions')).toBe('Prediction Center');
  });

  it('gives each page its own browser tab title', () => {
    expect(documentTitle('/alerts')).toBe('Alerts & Incidents | Traffic Vision AI');
    expect(documentTitle('/unknown')).toBe('Traffic Vision AI');
  });
});

const reading = (segment_id: string, congestion_level: HeatmapItemRead['congestion_level'], speed: number): HeatmapItemRead => ({
  segment_id, congestion_level, average_speed_kmh: speed, vehicle_count: 0, recorded_at: '2026-12-05T00:00:00Z',
  start_latitude: 0, start_longitude: 0, end_latitude: 0, end_longitude: 0,
});
const segment = (id: string, speed_limit_kmh: number, free_flow_speed_kmh: number | null = null) =>
  ({ id, speed_limit_kmh, free_flow_speed_kmh }) as SegmentRead;

describe('busiestSegmentId', () => {
  it('prefers the worst congestion level', () => {
    expect(busiestSegmentId([reading('a', 'LIGHT', 10), reading('b', 'HEAVY', 30)])).toBe('b');
  });

  it('breaks ties by speed relative to the road\'s normal speed', () => {
    const heatmap = [reading('fast-road', 'FREE_FLOW', 40), reading('slow-road', 'FREE_FLOW', 30)];
    // 40 of a usual 53 km/h is slower (0.75) than 30 of a usual 31 km/h (0.97).
    const segments = [segment('fast-road', 80, 53), segment('slow-road', 50, 31)];
    expect(busiestSegmentId(heatmap, segments)).toBe('fast-road');
  });

  it('returns null without data', () => {
    expect(busiestSegmentId([], [])).toBeNull();
  });
});
