import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { TrafficExplorer } from '../pages/TrafficExplorer';
import { useAuth } from '../contexts/AuthContext';
import { useSegments, useSegment, useLatestReading, useSegmentHistory, useSegmentTrends, useAlerts, useUpcomingPredictions, useInsights, useCongestionHeatmap, useCameras } from '../api/queries';
import { BrowserRouter } from 'react-router-dom';

vi.mock('../contexts/AuthContext', () => ({
  useAuth: vi.fn()
}));

vi.mock('../api/queries', () => ({
  useSegments: vi.fn(),
  useSegment: vi.fn(),
  useLatestReading: vi.fn(),
  useSegmentHistory: vi.fn(),
  useSegmentTrends: vi.fn(),
  useAlerts: vi.fn(),
  useUpcomingPredictions: vi.fn(),
  useInsights: vi.fn(),
  useCongestionHeatmap: vi.fn(),
  useCameras: vi.fn()
}));

// We must mock MapLibre and BaseMap since we are in JSDOM
vi.mock('../components/ui/Map/BaseMap', () => ({
  BaseMap: ({ selectedSegmentId, onSegmentSelect }: any) => (
    <div data-testid="base-map">
      <div data-testid="selected-segment-map">{selectedSegmentId}</div>
      <button data-testid="map-select-btn" onClick={() => onSegmentSelect('seg-2')}>Select Map Seg 2</button>
    </div>
  )
}));

// Also mock recharts because it uses ResizeObserver and complex SVG which might complain in JSDOM
vi.mock('recharts', () => {
  const Original = vi.importActual('recharts');
  return {
    ...Original,
    ResponsiveContainer: ({ children }: any) => <div>{children}</div>,
    LineChart: () => <div data-testid="line-chart" />,
    Line: () => null,
    XAxis: () => null,
    YAxis: () => null,
    Tooltip: () => null,
    CartesianGrid: () => null,
  };
});

describe('TrafficExplorer', () => {
  const mockSegments = [
    { id: 'seg-1', name: 'Main St', status: 'ACTIVE', camera_id: 'cam-1', length_km: 1.5, speed_limit_kmh: 60 },
    { id: 'seg-2', name: 'Broadway', status: 'UNDER_MAINTENANCE', camera_id: null, length_km: 2.0, speed_limit_kmh: 50 },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    (useAuth as any).mockReturnValue({ role: 'ADMIN' });
    
    // Setup default successful queries for the layout
    (useSegments as any).mockReturnValue({ data: mockSegments, isLoading: false, isError: false });
    (useCongestionHeatmap as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useCameras as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    
    // Setup default detail queries (empty or success)
    (useSegment as any).mockImplementation((id: string) => {
      const seg = mockSegments.find(s => s.id === id) || mockSegments[0];
      return { data: seg, isLoading: false, isError: false };
    });
    (useLatestReading as any).mockReturnValue({ data: null, isLoading: false, isError: false });
    (useSegmentHistory as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useSegmentTrends as any).mockReturnValue({ data: null, isLoading: false, isError: false });
    (useAlerts as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useUpcomingPredictions as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useInsights as any).mockReturnValue({ data: null, isLoading: false, isError: false });
  });

  const renderComponent = () => {
    return render(
      <BrowserRouter>
        <TrafficExplorer />
      </BrowserRouter>
    );
  };

  it('renders the Traffic Explorer shell', () => {
    renderComponent();
    expect(screen.getByText('Traffic Explorer')).toBeInTheDocument();
    expect(screen.getByTestId('base-map')).toBeInTheDocument();
  });

  it('renders the segment list', () => {
    renderComponent();
    expect(screen.getByText('Main St')).toBeInTheDocument();
    expect(screen.getByText('Broadway')).toBeInTheDocument();
  });

  it('filters segments when search is used', () => {
    renderComponent();
    const searchInput = screen.getByPlaceholderText('Search segments...');
    fireEvent.change(searchInput, { target: { value: 'Main' } });
    
    expect(screen.getByText('Main St')).toBeInTheDocument();
    expect(screen.queryByText('Broadway')).not.toBeInTheDocument();
  });

  it('selects a segment from the list and shows details', async () => {
    renderComponent();
    
    // Click Main St
    fireEvent.click(screen.getByText('Main St'));
    
    // Details panel should appear
    await waitFor(() => {
      // The detail panel renders the segment name in the header
      const headers = screen.getAllByText('Main St');
      expect(headers.length).toBeGreaterThan(1); // One in list, one in detail header
    });
    
    // Map should receive the selectedSegmentId
    expect(screen.getByTestId('selected-segment-map')).toHaveTextContent('seg-1');
  });

  it('selects a segment from the map and updates list/detail', async () => {
    renderComponent();
    
    // Select via the mocked map interaction
    fireEvent.click(screen.getByTestId('map-select-btn'));
    
    // Broadway should be selected
    await waitFor(() => {
      const headers = screen.getAllByText('Broadway');
      expect(headers.length).toBeGreaterThan(1);
    });
    
    expect(screen.getByTestId('selected-segment-map')).toHaveTextContent('seg-2');
  });

  describe('Trends Panel RBAC', () => {
    it('shows Trends to ADMIN', async () => {
      (useAuth as any).mockReturnValue({ role: 'ADMIN' });
      (useSegmentTrends as any).mockReturnValue({ 
        data: { volume_trend: 'STABLE', speed_trend: 'STABLE', peak_hours: [] }, 
        isLoading: false, 
        isError: false 
      });
      
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));
      
      expect(screen.getByText('Hourly Trends')).toBeInTheDocument();
    });

    it('shows Trends to TRAFFIC_CONTROLLER', async () => {
      (useAuth as any).mockReturnValue({ role: 'TRAFFIC_CONTROLLER' });
      (useSegmentTrends as any).mockReturnValue({ 
        data: { volume_trend: 'STABLE', speed_trend: 'STABLE', peak_hours: [] }, 
        isLoading: false, 
        isError: false 
      });
      
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));
      
      expect(screen.getByText('Hourly Trends')).toBeInTheDocument();
    });

    it('hides Trends for PUBLIC_USER completely', async () => {
      (useAuth as any).mockReturnValue({ role: 'PUBLIC_USER' });
      
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));
      
      expect(screen.queryByText('Hourly Trends')).not.toBeInTheDocument();
      // Verify hook was called with isAuthorized = false
      expect(useSegmentTrends).toHaveBeenCalledWith('seg-1', false);
    });
  });

  describe('Operations Panel', () => {
    it('renders Alerts, Forecast, Insight, Camera sections when data exists', () => {
      (useAlerts as any).mockReturnValue({ data: [{ id: 'a1', title: 'Accident', status: 'ACTIVE', severity: 'HIGH' }], isLoading: false });
      (useUpcomingPredictions as any).mockReturnValue({ data: [{ id: 'p1', horizon_minutes: 15 }], isLoading: false });
      (useInsights as any).mockReturnValue({ data: { title: 'High Risk', recommendation: 'Reroute', risk_level: 'HIGH' }, isLoading: false });
      
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));
      
      expect(screen.getByText('Accident')).toBeInTheDocument();
      expect(screen.getByText('Open Prediction Center')).toBeInTheDocument();
      expect(screen.getByText('High Risk')).toBeInTheDocument();
      expect(screen.getByText('Linked camera')).toBeInTheDocument();
    });

    it('renders empty states gracefully', () => {
      (useSegment as any).mockReturnValue({ data: mockSegments[1] /* no camera */, isLoading: false, isError: false });
      renderComponent();
      fireEvent.click(screen.getByText('Broadway'));
      
      expect(screen.getByText('No active alerts for this segment.')).toBeInTheDocument();
      expect(screen.getByText('Open Prediction Center')).toBeInTheDocument();
      expect(screen.getByText('No AI insights generated yet.')).toBeInTheDocument();
      expect(screen.queryByText('Linked camera')).not.toBeInTheDocument(); // No camera linked
    });
  });

  describe('Operations Panel RBAC (AUDIT-019)', () => {
    it('does not request insights for PUBLIC_USER and explains why', () => {
      (useAuth as any).mockReturnValue({ role: 'PUBLIC_USER' });
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));

      expect(useInsights).toHaveBeenCalledWith('seg-1', false);
      expect(useInsights).not.toHaveBeenCalledWith('seg-1', true);
      expect(screen.getByText(/AI insights are available to traffic controllers/)).toBeInTheDocument();
    });

    it('requests insights for TRAFFIC_CONTROLLER', () => {
      (useAuth as any).mockReturnValue({ role: 'TRAFFIC_CONTROLLER' });
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));

      expect(useInsights).toHaveBeenCalledWith('seg-1', true);
    });
  });

  describe('History Chart', () => {
    it('renders empty state for history', () => {
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));
      expect(screen.getByText('No historical data available for the last 24 hours.')).toBeInTheDocument();
    });

    it('renders chart when data exists', () => {
      (useSegmentHistory as any).mockReturnValue({ 
        data: [{ bucket_start: '2023-10-27T10:00:00Z', avg_speed_kmh: 40, avg_vehicle_count: 100 }], 
        isLoading: false, 
        isError: false 
      });
      renderComponent();
      fireEvent.click(screen.getByText('Main St'));
      
      // Chart should be mocked
      expect(screen.getByTestId('line-chart')).toBeInTheDocument();
    });
  });
});
