import { describe, expect, it } from 'vitest';
import { latestPerHorizon } from '../api/predictions';
import type { PredictionRead } from '../api/models';

function prediction(id: string, horizon: number, requestedAt: string, forTime: string): PredictionRead {
  return {
    id,
    segment_id: 'seg',
    predicted_congestion_level: 'FREE_FLOW',
    predicted_vehicle_count: 100,
    predicted_avg_speed_kmh: 50,
    confidence_score: 0.9,
    prediction_for: forTime,
    horizon_minutes: horizon,
    status: 'COMPLETED',
    model_version: 'rf',
    requested_at: requestedAt,
    completed_at: requestedAt,
    created_at: requestedAt,
    updated_at: requestedAt,
  };
}

describe('latestPerHorizon', () => {
  it('keeps the most recently requested forecast per horizon, sorted by horizon', () => {
    // As the upcoming endpoint returns them: oldest target time first.
    const upcoming = [
      prediction('old-15', 15, '2026-12-12T06:49:00Z', '2026-12-12T07:04:00Z'),
      prediction('old-30', 30, '2026-12-12T06:49:00Z', '2026-12-12T07:19:00Z'),
      prediction('new-15', 15, '2026-12-12T07:10:00Z', '2026-12-12T07:25:00Z'),
      prediction('old-60', 60, '2026-12-12T06:49:00Z', '2026-12-12T07:49:00Z'),
      prediction('new-30', 30, '2026-12-12T07:10:00Z', '2026-12-12T07:40:00Z'),
    ];
    expect(latestPerHorizon(upcoming).map((p) => p.id)).toEqual(['new-15', 'new-30', 'old-60']);
  });

  it('handles missing data', () => {
    expect(latestPerHorizon(undefined)).toEqual([]);
    expect(latestPerHorizon([])).toEqual([]);
  });
});
