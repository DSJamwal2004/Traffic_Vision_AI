import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { InsightsPanel } from '../pages/Dashboard/InsightsPanel';
import { useInsights } from '../api/queries';
import { useAuth } from '../contexts/AuthContext';

vi.mock('../api/queries', () => ({
  useInsights: vi.fn(),
}));

vi.mock('../contexts/AuthContext', () => ({
  useAuth: vi.fn(),
}));

describe('InsightsPanel RBAC (AUDIT-019)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (useInsights as any).mockReturnValue({ data: undefined, isLoading: false, isError: false, refetch: vi.fn() });
  });

  it('does not request the operator-only insight endpoint for PUBLIC_USER', () => {
    (useAuth as any).mockReturnValue({ role: 'PUBLIC_USER' });
    render(<InsightsPanel segmentId="seg-1" />);

    expect(useInsights).toHaveBeenCalledWith('seg-1', false);
    expect(screen.getByText(/available to traffic controllers and administrators/)).toBeInTheDocument();
    expect(screen.queryByText('Insight unavailable')).not.toBeInTheDocument();
  });

  it('requests insights for ADMIN', () => {
    (useAuth as any).mockReturnValue({ role: 'ADMIN' });
    (useInsights as any).mockReturnValue({
      data: { title: 'Worsening Congestion', recommendation: 'Monitor', risk_level: 'HIGH', insight_type: 'PREDICTIVE_WARNING', evidence: [] },
      isLoading: false, isError: false, refetch: vi.fn(),
    });
    render(<InsightsPanel segmentId="seg-1" />);

    expect(useInsights).toHaveBeenCalledWith('seg-1', true);
    expect(screen.getByText('Worsening Congestion')).toBeInTheDocument();
  });
});
