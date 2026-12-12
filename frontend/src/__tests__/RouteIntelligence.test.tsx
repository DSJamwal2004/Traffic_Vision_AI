import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { RouteIntelligence } from '../pages/RouteIntelligence/RouteIntelligence';
import { useRoutes, useRoute, useRouteTraffic, useRouteEstimate, useRouteComparison, useSegments } from '../api/queries';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

vi.mock('../api/queries', () => ({
  useRoutes: vi.fn(),
  useRoute: vi.fn(),
  useRouteTraffic: vi.fn(),
  useRouteEstimate: vi.fn(),
  useRouteComparison: vi.fn(),
  useSegments: vi.fn(),
}));

// Mock BaseMap
vi.mock('../components/ui/Map/BaseMap', () => ({
  BaseMap: ({ selectedSegmentId }: any) => <div data-testid="base-map">{selectedSegmentId}</div>
}));

describe('RouteIntelligence', () => {
  const mockRoutes = [
    { id: 'route-1', name: 'Downtown Express', origin_name: 'North', destination_name: 'South', total_distance_km: 10, is_active: true },
    { id: 'route-2', name: 'Airport Link', origin_name: 'City', destination_name: 'Airport', total_distance_km: 15, is_active: true }
  ];

  const mockRouteDetail = {
    ...mockRoutes[0],
    route_segments: [{ id: 'rs-1', segment_id: 'seg-1', sequence_order: 1 }]
  };

  const mockTraffic = {
    route_id: 'route-1',
    worst_congestion_level: 'HEAVY',
    segment_count: 1,
    segments_with_readings: 1,
    segment_traffic: [{ segment_id: 'seg-1', congestion_level: 'HEAVY' }]
  };

  const mockEstimate = {
    estimated_travel_minutes: 25,
    segments_with_readings: 1,
    segment_count: 1
  };

  const mockComparison = {
    recommended_route_id: 'route-1',
    routes: [
      {
        route_id: 'route-1',
        route_name: 'Downtown Express',
        estimated_travel_minutes: 25,
        worst_congestion_level: 'HEAVY',
        total_distance_km: 10,
        rank: 1,
        is_recommended: true,
        recommendation_reason: 'Fastest route'
      },
      {
        route_id: 'route-2',
        route_name: 'Airport Link',
        estimated_travel_minutes: 35,
        worst_congestion_level: 'STANDSTILL',
        total_distance_km: 15,
        rank: 2,
        is_recommended: false,
        recommendation_reason: 'Too slow'
      }
    ]
  };

  beforeEach(() => {
    vi.clearAllMocks();
    (useRoutes as any).mockReturnValue({ data: mockRoutes, isLoading: false, isError: false });
    (useRoute as any).mockReturnValue({ data: mockRouteDetail, isLoading: false, isError: false });
    (useRouteTraffic as any).mockReturnValue({ data: mockTraffic, isLoading: false, isError: false });
    (useRouteEstimate as any).mockReturnValue({ data: mockEstimate, isLoading: false, isError: false });
    (useRouteComparison as any).mockReturnValue({ data: mockComparison, isLoading: false, isError: false });
    (useSegments as any).mockReturnValue({ data: [], isLoading: false, isError: false });
  });

  const renderComponent = (initialEntries = ['/routes']) => {
    return render(
      <MemoryRouter initialEntries={initialEntries}>
        <Routes>
          <Route path="/routes" element={<RouteIntelligence />} />
        </Routes>
      </MemoryRouter>
    );
  };

  it('renders route list and map', () => {
    renderComponent();
    expect(screen.getByText('Route Intelligence')).toBeInTheDocument();
    expect(screen.getByText('Downtown Express')).toBeInTheDocument();
    expect(screen.getByText('Airport Link')).toBeInTheDocument();
    expect(screen.getByTestId('base-map')).toBeInTheDocument();
  });

  it('selects a route and shows details, traffic, and estimate', () => {
    renderComponent();
    fireEvent.click(screen.getByText('Downtown Express'));
    
    // Check if details rendered
    expect(screen.getByText('25 min')).toBeInTheDocument();
    expect(screen.getByText('Worst: Heavy')).toBeInTheDocument();
    expect(screen.getByText(/10.0 km total distance/)).toBeInTheDocument();
  });

  it('handles empty state for routes', () => {
    (useRoutes as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    renderComponent();
    expect(screen.getByText('No routes available.')).toBeInTheDocument();
  });

  it('switches to compare mode', () => {
    renderComponent();
    fireEvent.click(screen.getByText('Compare routes'));
    
    expect(screen.getByText('Select at least 2 routes to compare.')).toBeInTheDocument();
  });

  it('shows comparison table when two routes are selected', () => {
    renderComponent(['/routes?compare=route-1,route-2']);
    
    expect(screen.getByText('Recommended Route')).toBeInTheDocument();
    expect(screen.getByText('Fastest route')).toBeInTheDocument(); // Recommendation reason
    expect(screen.getAllByText('Downtown Express')[0]).toBeInTheDocument();
  });

  it('selects recommended route from comparison view', () => {
    renderComponent(['/routes?compare=route-1,route-2']);
    
    const selectBtn = screen.getByText(/Select Route/);
    fireEvent.click(selectBtn);
    
    // Switch to single view and shows estimate 
    expect(screen.getByText('25 min')).toBeInTheDocument();
  });

  it('deep links to single route', () => {
    renderComponent(['/routes?route=route-1']);
    expect(screen.getByText('25 min')).toBeInTheDocument();
  });
});
