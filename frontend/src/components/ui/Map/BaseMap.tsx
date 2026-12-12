import { useEffect, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
// MapLibre v6 derives its worker URL from import.meta.url at runtime, which the
// bundler cannot see, so a production build ships without the worker (the
// request then falls through to index.html and the map stays blank). Let Vite
// bundle the worker together with the shared chunk it imports.
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import type { HeatmapItemRead, CameraRead } from '../../../api/models';
import { AlertCircle } from 'lucide-react';
import { CONGESTION_COLOR, CONGESTION_LABEL, CONGESTION_LEVELS, congestionColor } from '../congestion';

maplibregl.setWorkerUrl(maplibreWorkerUrl);

export interface BaseMapProps {
  heatmapData?: HeatmapItemRead[];
  camerasData?: CameraRead[];
  selectedSegmentId: string | null;
  onSegmentSelect: (segmentId: string | null) => void;
}

export function BaseMap({
  heatmapData,
  camerasData,
  selectedSegmentId,
  onSegmentSelect
}: BaseMapProps) {
  const mapContainer = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const [mapLoaded, setMapLoaded] = useState(false);
  const [mapError, setMapError] = useState(false);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const hasFittedBounds = useRef(false);

  // Initialize Map
  useEffect(() => {
    if (map.current || !mapContainer.current) return;

    const styleUrl = import.meta.env.VITE_MAP_STYLE_URL || 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';

    try {
      const mapInstance = new maplibregl.Map({
        container: mapContainer.current,
        style: styleUrl,
        // Pune west corridor (Hinjewadi to University). Shown until the data's
        // bounds are fitted; it used to be Delhi, which flashed on every load.
        center: [73.775, 18.575],
        zoom: 12,
        attributionControl: false
      });

      mapInstance.addControl(new maplibregl.NavigationControl(), 'top-right');
      mapInstance.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right');

      mapInstance.on('error', (e) => {

        // Only trigger UI error for critical map style failures
        if (e && (e.error?.message?.includes('style') || (e.error as any)?.status === 404)) {
          setMapError(true);
        }
      });

      mapInstance.on('load', () => {
        setMapLoaded(true);
        setMapError(false);
        mapInstance.resize();
        

      });

      map.current = mapInstance;
      

    } catch (err: any) {

      if (import.meta.env.DEV) {
        console.warn('MapLibre WebGL initialization failed:', err);
      }
      setMapError(true);
    }

    return () => {
      markersRef.current.forEach(m => m.remove());
      markersRef.current = [];
      map.current?.remove();
      map.current = null;
      setMapLoaded(false);
    };
  }, []);

  // Container resize observer to ensure canvas expands when layout resolves
  useEffect(() => {
    if (!mapContainer.current) return;

    const resizeObserver = new ResizeObserver(() => {
      if (map.current) {
        map.current.resize();
      }
    });

    resizeObserver.observe(mapContainer.current);

    return () => {
      resizeObserver.disconnect();
    };
  }, []);

  // Render Layers
  useEffect(() => {
    if (!mapLoaded || !map.current || !heatmapData) return;

    const currentMap = map.current;
    if (!currentMap.isStyleLoaded()) return;

    // Helper to get color
    const getCongestionColor = congestionColor;

    const features: any[] = heatmapData
      .filter(item => item.start_latitude != null && item.start_longitude != null && item.end_latitude != null && item.end_longitude != null)
      .map(item => ({
        type: 'Feature',
        id: item.segment_id,
        properties: {
          id: item.segment_id,
          congestion: item.congestion_level,
          color: getCongestionColor(item.congestion_level),
          speed: item.average_speed_kmh,
          vehicles: item.vehicle_count
        },
        geometry: {
          type: 'LineString',
          coordinates: [
            [item.start_longitude, item.start_latitude],
            [item.end_longitude, item.end_latitude]
          ]
        }
      }));

    const sourceData: any = {
      type: 'FeatureCollection',
      features
    };

    if (currentMap.getSource('segments')) {
      (currentMap.getSource('segments') as maplibregl.GeoJSONSource).setData(sourceData);
    } else {
      currentMap.addSource('segments', {
        type: 'geojson',
        data: sourceData
      });

      // Background line for border/shadow
      currentMap.addLayer({
        id: 'segments-bg',
        type: 'line',
        source: 'segments',
        layout: {
          'line-cap': 'round',
          'line-join': 'round'
        },
        paint: {
          'line-color': '#000000',
          'line-width': 8,
          'line-opacity': 0.6
        }
      });

      // Foreground line
      currentMap.addLayer({
        id: 'segments-line',
        type: 'line',
        source: 'segments',
        layout: {
          'line-cap': 'round',
          'line-join': 'round'
        },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': [
            'case',
            ['boolean', ['feature-state', 'selected'], false],
            8, // Thicker when selected
            4
          ]
        }
      });

      currentMap.on('click', 'segments-line', (e: any) => {
        if (e.features && e.features.length > 0) {
          const feature = e.features[0];
          const segmentId = feature.properties?.id;
          if (segmentId) {
            onSegmentSelect(segmentId);
          }
        }
      });

      currentMap.on('mouseenter', 'segments-line', () => {
        currentMap.getCanvas().style.cursor = 'pointer';
      });
      currentMap.on('mouseleave', 'segments-line', () => {
        currentMap.getCanvas().style.cursor = '';
      });
    }

    // Auto-fit bounds to segments if valid coordinates exist
    if (heatmapData && heatmapData.length > 0 && !hasFittedBounds.current) {
      try {
        const bounds = new maplibregl.LngLatBounds();
        let hasValidCoords = false;
        heatmapData.forEach(item => {
          if (item.start_longitude != null && item.start_latitude != null) {
            bounds.extend([item.start_longitude, item.start_latitude]);
            hasValidCoords = true;
          }
          if (item.end_longitude != null && item.end_latitude != null) {
            bounds.extend([item.end_longitude, item.end_latitude]);
            hasValidCoords = true;
          }
        });
        if (hasValidCoords && !bounds.isEmpty()) {
          currentMap.fitBounds(bounds, { padding: 40, maxZoom: 15, duration: 800 });
          hasFittedBounds.current = true;
        }
      } catch {
        // Graceful fallback
      }
    }
  }, [mapLoaded, heatmapData, onSegmentSelect]);

  // Handle Selection State
  useEffect(() => {
    if (!mapLoaded || !map.current || !heatmapData) return;
    const currentMap = map.current;
    if (!currentMap.isStyleLoaded() || !currentMap.getSource('segments')) return;

    // Reset and apply feature-state
    heatmapData.forEach(item => {
      try {
        currentMap.setFeatureState(
          { source: 'segments', id: item.segment_id },
          { selected: item.segment_id === selectedSegmentId }
        );
      } catch {
        // Ignore if feature state is not ready
      }
    });
  }, [mapLoaded, selectedSegmentId, heatmapData]);

  // Handle Cameras
  useEffect(() => {
    if (!mapLoaded || !map.current || !camerasData) return;
    const currentMap = map.current;
    
    // Clear old markers
    markersRef.current.forEach(m => m.remove());
    markersRef.current = [];

    camerasData.forEach(camera => {
      if (camera.longitude == null || camera.latitude == null) return;

      const el = document.createElement('div');
      el.className = 'w-3.5 h-3.5 bg-blue-500 rounded-full border-2 border-white cursor-pointer hover:scale-125 transition-transform';
      el.title = camera.name;

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([camera.longitude, camera.latitude])
        .addTo(currentMap);
        
      markersRef.current.push(marker);
    });
  }, [mapLoaded, camerasData]);

  return (
    <div className="relative w-full h-full min-h-[400px] flex-1">
      <div ref={mapContainer} className="absolute inset-0 w-full h-full" />
      
      {/* Map Error / Fallback State */}
      {mapError && (
        <div className="absolute inset-0 z-20 flex flex-col items-center justify-center bg-slate-950 p-6 text-center text-slate-400">
          <AlertCircle className="w-10 h-10 text-slate-500 mb-2" />
          <p className="text-sm font-semibold text-slate-300">Map visualization temporarily unavailable</p>
          <p className="text-xs text-slate-500 mt-1 max-w-sm">Traffic data, speeds, and segment controls remain fully functional.</p>
        </div>
      )}

      {/* Legend overlay */}
      <div className="absolute bottom-4 left-4 bg-slate-900/90 backdrop-blur p-3 rounded-lg border border-slate-800 shadow-lg text-xs z-10 pointer-events-none">
        <h4 className="font-semibold text-slate-200 mb-2">Congestion</h4>
        <div className="space-y-1">
          {CONGESTION_LEVELS.map((level) => (
            <div key={level} className="flex items-center gap-2 text-slate-300">
              <span className="w-4 h-1 rounded-full" style={{ backgroundColor: CONGESTION_COLOR[level] }} />
              {CONGESTION_LABEL[level]}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
