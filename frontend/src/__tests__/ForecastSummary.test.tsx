import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ForecastSummary } from '../pages/Dashboard/ForecastSummary';
import { useUpcomingPredictions } from '../api/queries';

vi.mock('../api/queries', () => ({
  useUpcomingPredictions: vi.fn()
}));

describe('ForecastSummary component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('shows empty state when no segment is selected', () => {
    (useUpcomingPredictions as any).mockReturnValue({ data: null, isLoading: false, isError: false });
    render(<ForecastSummary segmentId={null} />);
    expect(screen.getByText(/Select a segment to view predictions/i)).toBeInTheDocument();
  });

  it('shows loading state when fetching data', () => {
    (useUpcomingPredictions as any).mockReturnValue({ data: null, isLoading: true, isError: false });
    render(<ForecastSummary segmentId="123" />);
    // The component renders 3 skeletons, we just check the title
    expect(screen.getByText('Forecast')).toBeInTheDocument();
  });

  it('shows error state when API fails', () => {
    (useUpcomingPredictions as any).mockReturnValue({ data: null, isLoading: false, isError: true });
    render(<ForecastSummary segmentId="123" />);
    expect(screen.getByText(/Failed to load predictions/i)).toBeInTheDocument();
  });

  it('renders forecast data gracefully with missing optional fields', () => {
    const mockData = [
      {
        id: '1',
        horizon_minutes: 15,
        predicted_congestion_level: null, // missing
        predicted_avg_speed_kmh: 40.5,
        predicted_vehicle_count: null, // missing
        confidence_score: 0.85,
        model_version: 'v1.0'
      }
    ];
    (useUpcomingPredictions as any).mockReturnValue({ data: mockData, isLoading: false, isError: false });
    
    render(<ForecastSummary segmentId="123" />);
    
    // Check missing fields say 'Unavailable' or 'N/A'
    expect(screen.getByText('Unavailable')).toBeInTheDocument(); // Congestion
    expect(screen.getByText('41 km/h')).toBeInTheDocument(); // Speed rounded
    expect(screen.getByText('N/A')).toBeInTheDocument(); // Volume
  });
});
