import { render, screen } from '@testing-library/react';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import type { AnalyticsSummaryRead } from '../api/models';
import { KPISummary } from '../pages/Dashboard/KPISummary';

let summary: AnalyticsSummaryRead;

vi.mock('../api/queries', () => ({
  useAnalyticsSummary: () => ({ data: summary, isLoading: false, isError: false, refetch: vi.fn() }),
}));

beforeAll(() => {
  // jsdom has no matchMedia; report reduced motion so figures render final values at once.
  window.matchMedia = ((query: string) => ({
    matches: query.includes('reduce'),
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  })) as unknown as typeof window.matchMedia;
});

const base = (dist: Partial<AnalyticsSummaryRead['congestion_distribution']>, critical = 0): AnalyticsSummaryRead => ({
  total_segments: 20,
  active_alerts: 3,
  critical_alerts: critical,
  congestion_distribution: { FREE_FLOW: 0, LIGHT: 0, MODERATE: 0, HEAVY: 0, STANDSTILL: 0, ...dist },
});

describe('KPISummary status board', () => {
  it('shows the network figures and one LED per segment', () => {
    summary = base({ FREE_FLOW: 14, LIGHT: 4, MODERATE: 2 });
    const { container } = render(<KPISummary />);
    expect(screen.getByLabelText('Segments live: 20')).toHaveTextContent('20');
    expect(screen.getByLabelText('Flowing freely: 18')).toHaveTextContent('18');
    expect(screen.getByLabelText('Active alerts: 3')).toBeInTheDocument();
    expect(container.querySelectorAll('.vms-led')).toHaveLength(20);
    expect(screen.getByRole('img')).toHaveAccessibleName('Congestion by segment: 14 free flow, 4 light, 2 moderate');
  });

  it('leads with the most severe condition', () => {
    summary = base({ FREE_FLOW: 17, HEAVY: 2, STANDSTILL: 1 }, 1);
    render(<KPISummary />);
    expect(screen.getByRole('status')).toHaveTextContent('Standstill on 1 segment');
  });

  it('reports normal flow when nothing is congested', () => {
    summary = base({ FREE_FLOW: 20 });
    render(<KPISummary />);
    expect(screen.getByRole('status')).toHaveTextContent('Traffic flowing normally');
  });
});
