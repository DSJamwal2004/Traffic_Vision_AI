import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { AnalyticsWorkspace } from '../AnalyticsWorkspace';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import * as queries from '../../../api/queries';

// Mock all the query hooks used in the child panels
vi.mock('../../../api/queries', () => ({
  useAnalyticsSummary: vi.fn(),
  useCongestionHeatmap: vi.fn(),
  usePeakHours: vi.fn(),
  useSegments: vi.fn(),
  useSegmentHistory: vi.fn(),
  useSegmentTrends: vi.fn(),
  usePredictionAnalytics: vi.fn(),
}));

// Mock useAuth
vi.mock('../../../contexts/AuthContext', () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from '../../../contexts/AuthContext';

// Mock the BaseMap since it requires actual MapLibre GL JS context
vi.mock('../../../components/ui/Map/BaseMap', () => ({
  BaseMap: () => <div data-testid="mock-base-map" />
}));

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false } }
});

describe('AnalyticsWorkspace', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    
    // Set default returns for the hooks to prevent rendering errors
    (queries.useAnalyticsSummary as any).mockReturnValue({ data: null, isLoading: true });
    (queries.useCongestionHeatmap as any).mockReturnValue({ data: null, isLoading: true });
    (queries.usePeakHours as any).mockReturnValue({ data: null, isLoading: true });
    (queries.useSegments as any).mockReturnValue({ data: null, isLoading: true });
    (queries.useSegmentHistory as any).mockReturnValue({ data: null, isLoading: true });
    (queries.useSegmentTrends as any).mockReturnValue({ data: null, isLoading: true });
    (queries.usePredictionAnalytics as any).mockReturnValue({ data: null, isLoading: true });
  });

  const renderWithRole = (role: 'ADMIN' | 'TRAFFIC_CONTROLLER' | 'PUBLIC_USER', initialRoute = '/analytics') => {
    (useAuth as any).mockReturnValue({
      role,
      user: { id: 'user-1', full_name: 'Test User' },
      isAuthenticated: true,
      isLoading: false,
    });

    return render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[initialRoute]}>
          <AnalyticsWorkspace />
        </MemoryRouter>
      </QueryClientProvider>
    );
  };

  afterEach(() => {
    localStorage.clear();
  });

  it('renders all public tabs for PUBLIC_USER and hides restricted ones', () => {
    renderWithRole('PUBLIC_USER');
    
    expect(screen.getByText('System Analytics')).toBeInTheDocument();
    expect(screen.getByText('Overview')).toBeInTheDocument();
    expect(screen.getByText('Congestion')).toBeInTheDocument();
    expect(screen.getByText('Peak Hours')).toBeInTheDocument();
    expect(screen.getByText('Segment Analysis')).toBeInTheDocument();
    
    // Predictions tab should be hidden
    expect(screen.queryByText('Predictions')).not.toBeInTheDocument();
  });

  it('renders Predictions tab for ADMIN', () => {
    renderWithRole('ADMIN');
    expect(screen.getByText('Predictions')).toBeInTheDocument();
  });

  it('renders Predictions tab for TRAFFIC_CONTROLLER', () => {
    renderWithRole('TRAFFIC_CONTROLLER');
    expect(screen.getByText('Predictions')).toBeInTheDocument();
  });

  it('defaults to Overview tab', () => {
    renderWithRole('PUBLIC_USER');
    // Overview panel should be mounted, which means useAnalyticsSummary is called
    expect(queries.useAnalyticsSummary).toHaveBeenCalled();
  });

  it('renders Total Congested KPI consistently with MODERATE, HEAVY, and STANDSTILL levels', () => {
    (queries.useAnalyticsSummary as any).mockReturnValue({
      data: {
        total_segments: 10,
        active_alerts: 2,
        critical_alerts: 1,
        congestion_distribution: {
          FREE_FLOW: 3,
          LIGHT: 3,
          MODERATE: 2,
          HEAVY: 1,
          STANDSTILL: 1
        }
      },
      isLoading: false,
      isError: false,
    });

    renderWithRole('PUBLIC_USER');
    
    // Total congested should be 2 (MODERATE) + 1 (HEAVY) + 1 (STANDSTILL) = 4
    expect(screen.getByText('Congested now')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText('40% of the network moderate or worse')).toBeInTheDocument();
  });
});

