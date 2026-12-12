import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { BaseMap } from '../components/ui/Map/BaseMap';

// Mock maplibre-gl
vi.mock('maplibre-gl', () => {
  class MockMap {
    addControl = vi.fn();
    on = vi.fn((event: string, cb: any) => {
      if (event === 'load') cb();
    });
    remove = vi.fn();
    resize = vi.fn();
    isStyleLoaded = vi.fn().mockReturnValue(true);
    getSource = vi.fn().mockReturnValue(null);
    addSource = vi.fn();
    addLayer = vi.fn();
    setFeatureState = vi.fn();
    fitBounds = vi.fn();
    getCanvas = vi.fn().mockReturnValue({ style: {} });
  }

  class MockMarker {
    setLngLat = vi.fn().mockReturnThis();
    addTo = vi.fn().mockReturnThis();
    remove = vi.fn();
  }

  class MockLngLatBounds {
    extend = vi.fn().mockReturnThis();
    isEmpty = vi.fn().mockReturnValue(false);
  }

  return {
    Map: MockMap,
    setWorkerUrl: vi.fn(),
    NavigationControl: vi.fn(),
    AttributionControl: vi.fn(),
    Marker: MockMarker,
    LngLatBounds: MockLngLatBounds
  };
});

describe('BaseMap Component', () => {
  it('renders map container and traffic congestion legend', () => {
    render(
      <BaseMap 
        selectedSegmentId={null}
        onSegmentSelect={vi.fn()}
      />
    );

    expect(screen.getByText('Congestion')).toBeInTheDocument();
    expect(screen.getByText('Free flow')).toBeInTheDocument();
    expect(screen.getByText('Moderate')).toBeInTheDocument();
    expect(screen.getByText('Heavy')).toBeInTheDocument();
    expect(screen.getByText('Standstill')).toBeInTheDocument();
  });

  it('renders with heatmapData and camerasData without throwing', () => {
    const mockHeatmap = [
      {
        segment_id: 'seg-1',
        congestion_level: 'MODERATE',
        vehicle_count: 120,
        average_speed_kmh: 45.5,
        recorded_at: new Date().toISOString(),
        start_latitude: 28.61,
        start_longitude: 77.20,
        end_latitude: 28.62,
        end_longitude: 77.21
      }
    ];

    const mockCameras = [
      {
        id: 'cam-1',
        name: 'Connaught Place Cam',
        location_name: 'Connaught Place',
        latitude: 28.63,
        longitude: 77.22,
        status: 'ACTIVE' as const,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString()
      }
    ];

    const { container } = render(
      <BaseMap 
        heatmapData={mockHeatmap as any}
        camerasData={mockCameras as any}
        selectedSegmentId="seg-1"
        onSegmentSelect={vi.fn()}
      />
    );

    expect(container.querySelector('.min-h-\\[400px\\]')).toBeInTheDocument();
    expect(screen.getByText('Congestion')).toBeInTheDocument();
  });
});
