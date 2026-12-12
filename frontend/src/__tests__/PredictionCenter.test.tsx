import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { PredictionCenter } from '../pages/PredictionCenter';
import { useAuth } from '../contexts/AuthContext';
import { useSegments, useUpcomingPredictions, useForecastMutation, useSegmentHistory, useSegment, useLatestReading } from '../api/queries';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

vi.mock('../contexts/AuthContext', () => ({
  useAuth: vi.fn()
}));

vi.mock('../api/queries', () => ({
  useSegments: vi.fn(),
  useUpcomingPredictions: vi.fn(),
  useForecastMutation: vi.fn(),
  useSegmentHistory: vi.fn(),
  useSegment: vi.fn(),
  useLatestReading: vi.fn()
}));

// Mock Recharts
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
    ReferenceLine: () => null,
  };
});

describe('PredictionCenter', () => {
  const mockSegments = [
    { id: 'seg-1', name: 'Main St' },
    { id: 'seg-2', name: 'Broadway' },
  ];

  const mockPrediction30m = {
    id: 'pred-1',
    segment_id: 'seg-1',
    predicted_congestion_level: 'HEAVY',
    predicted_vehicle_count: 500,
    predicted_avg_speed_kmh: 20,
    confidence_score: 0.85,
    prediction_for: '2023-10-27T10:30:00Z',
    horizon_minutes: 30,
    status: 'COMPLETED',
    requested_at: '2023-10-27T10:00:00Z',
    completed_at: '2023-10-27T10:01:00Z',
    model_version: 'v1.2'
  };

  const mockPrediction15m = {
    ...mockPrediction30m,
    id: 'pred-2',
    horizon_minutes: 15,
    predicted_congestion_level: null, // Test missing optional field
    predicted_avg_speed_kmh: 25
  };

  const mockMutation = {
    mutate: vi.fn(),
    isPending: false,
    isError: false
  };

  beforeEach(() => {
    vi.clearAllMocks();
    (useAuth as any).mockReturnValue({ role: 'ADMIN' });
    (useSegments as any).mockReturnValue({ data: mockSegments, isLoading: false, isError: false });
    (useForecastMutation as any).mockReturnValue(mockMutation);
    (useSegmentHistory as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useSegment as any).mockImplementation((id: string) => ({ data: mockSegments.find(s => s.id === id), isLoading: false }));
    (useLatestReading as any).mockReturnValue({ data: null, isLoading: false });
    (useUpcomingPredictions as any).mockReturnValue({ data: [], isLoading: false, isError: false });
  });

  const renderComponent = (initialEntries = ['/predictions']) => {
    return render(
      <MemoryRouter initialEntries={initialEntries}>
        <Routes>
          <Route path="/predictions" element={<PredictionCenter />} />
        </Routes>
      </MemoryRouter>
    );
  };

  it('renders initial state with no segment selected', () => {
    renderComponent();
    expect(screen.getByText('Prediction Center')).toBeInTheDocument();
    expect(screen.getByText('Select a segment to view or generate forecasts.')).toBeInTheDocument();
  });

  it('selects a segment and displays empty state when no predictions exist', () => {
    renderComponent();
    const select = screen.getByRole('combobox');
    fireEvent.change(select, { target: { value: 'seg-1' } });
    
    expect(screen.getByText('No prediction available for the selected horizon.')).toBeInTheDocument();
  });

  it('reads segment from URL query parameter', () => {
    renderComponent(['/predictions?segment=seg-1']);
    // Since seg-1 is pre-selected, it should show the empty state instead of "Select a segment"
    expect(screen.getByText('No prediction available for the selected horizon.')).toBeInTheDocument();
  });

  it('displays the correct prediction for the selected horizon', () => {
    (useUpcomingPredictions as any).mockReturnValue({ 
      data: [mockPrediction30m, mockPrediction15m], 
      isLoading: false, 
      isError: false 
    });
    
    renderComponent(['/predictions?segment=seg-1']);
    
    // Default horizon is 30m
    expect(screen.getByText('Heavy')).toBeInTheDocument();
    expect(screen.getByText('20.0 km/h')).toBeInTheDocument();
    expect(screen.getByText('Model agreement: 85.0%')).toBeInTheDocument();

    // Switch to 15m
    fireEvent.click(screen.getByText('15 min'));
    
    // 15m prediction has missing congestion (null)
    expect(screen.getAllByText('Not available').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('25.0 km/h')).toBeInTheDocument();
  });

  it('shows PENDING state', () => {
    (useUpcomingPredictions as any).mockReturnValue({ 
      data: [{ ...mockPrediction30m, status: 'PENDING' }], 
      isLoading: false, 
      isError: false 
    });
    
    renderComponent(['/predictions?segment=seg-1']);
    expect(screen.getByText('Prediction is currently pending...')).toBeInTheDocument();
  });

  it('shows FAILED state', () => {
    (useUpcomingPredictions as any).mockReturnValue({ 
      data: [{ ...mockPrediction30m, status: 'FAILED' }], 
      isLoading: false, 
      isError: false 
    });
    
    renderComponent(['/predictions?segment=seg-1']);
    expect(screen.getByText('Prediction failed to generate.')).toBeInTheDocument();
  });

  describe('RBAC for Forecast Action', () => {
    it('shows Generate Forecast for ADMIN', () => {
      (useAuth as any).mockReturnValue({ role: 'ADMIN' });
      renderComponent(['/predictions?segment=seg-1']);
      expect(screen.getByText('Generate forecast')).toBeInTheDocument();
    });

    it('shows Generate Forecast for TRAFFIC_CONTROLLER', () => {
      (useAuth as any).mockReturnValue({ role: 'TRAFFIC_CONTROLLER' });
      renderComponent(['/predictions?segment=seg-1']);
      expect(screen.getByText('Generate forecast')).toBeInTheDocument();
    });

    it('hides Generate Forecast for PUBLIC_USER', () => {
      (useAuth as any).mockReturnValue({ role: 'PUBLIC_USER' });
      renderComponent(['/predictions?segment=seg-1']);
      expect(screen.queryByText('Generate forecast')).not.toBeInTheDocument();
    });
  });

  it('triggers forecast mutation synchronously', () => {
    renderComponent(['/predictions?segment=seg-1']);
    
    const generateBtn = screen.getByText('Generate forecast');
    fireEvent.click(generateBtn);
    
    // Mutation is called with horizon 30
    expect(mockMutation.mutate).toHaveBeenCalledWith(30);
  });

  it('shows chart with history when data is present', () => {
    (useSegmentHistory as any).mockReturnValue({ 
      data: [{ bucket_start: '2023-10-27T10:00:00Z', avg_speed_kmh: 40, total_vehicles: 100 }], 
      isLoading: false, 
      isError: false 
    });
    
    renderComponent(['/predictions?segment=seg-1']);
    expect(screen.getByTestId('line-chart')).toBeInTheDocument();
  });

  it('shows insufficient data when history is empty', () => {
    renderComponent(['/predictions?segment=seg-1']);
    expect(screen.getByText('Insufficient historical data to plot forecast context.')).toBeInTheDocument();
  });
});
