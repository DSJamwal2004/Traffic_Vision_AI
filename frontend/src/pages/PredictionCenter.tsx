import { useState, useEffect } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { PredictionControlBar } from './PredictionCenter/PredictionControlBar';
import { ForecastSummary } from './PredictionCenter/ForecastSummary';
import { ForecastChart } from './PredictionCenter/ForecastChart';
import { PredictionMetadata } from './PredictionCenter/PredictionMetadata';
import { ForecastAction } from './PredictionCenter/ForecastAction';
import { CurrentState } from './TrafficExplorer/SegmentDetail/CurrentState';
import { useUpcomingPredictions, useSegment } from '../api/queries';
import { latestPerHorizon } from '../api/predictions';

export function PredictionCenter() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlSegmentId = searchParams.get('segment');
  
  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(urlSegmentId);
  const [selectedHorizon, setSelectedHorizon] = useState<number>(30); // Default 30m

  // Sync URL segment to local state
  useEffect(() => {
    if (urlSegmentId !== selectedSegmentId) {
      setSelectedSegmentId(urlSegmentId);
    }
  }, [urlSegmentId]);

  const handleSegmentChange = (id: string | null) => {
    if (id) {
      setSearchParams({ segment: id });
    } else {
      setSearchParams({});
    }
    setSelectedSegmentId(id);
  };

  const { data: upcoming, isLoading: upcomingLoading, isError: upcomingError } = useUpcomingPredictions(selectedSegmentId);
  const { data: segment } = useSegment(selectedSegmentId);

  // The most recent forecast for the selected horizon (not the oldest upcoming one).
  const matchingPrediction = latestPerHorizon(upcoming).find(p => p.horizon_minutes === selectedHorizon) || null;

  return (
    <div className="flex flex-col lg:h-full lg:overflow-hidden p-4 md:p-6">
      <div className="flex-none pb-4 border-b border-slate-800">
        <h2 className="sr-only">Prediction Center</h2>
        <p className="text-sm text-slate-400">Forecast speed and congestion 15 to 60 minutes ahead on any segment.</p>
      </div>

      <div className="flex-none py-4 border-b border-slate-800">
        <PredictionControlBar 
          selectedSegmentId={selectedSegmentId}
          onSegmentSelect={handleSegmentChange}
          selectedHorizon={selectedHorizon}
          onHorizonSelect={setSelectedHorizon}
        />
      </div>

      <div className="flex-1 flex flex-col lg:flex-row mt-4 gap-6 lg:min-h-0 lg:overflow-hidden">
        {/* Main Panel */}
        <div className="w-full lg:flex-1 lg:h-full lg:overflow-y-auto pr-2 space-y-6">
          {!selectedSegmentId ? (
            <div className="min-h-48 h-full flex items-center justify-center border border-dashed border-slate-700 rounded-lg">
              <div className="text-center text-slate-500">
                <p>Select a segment to view or generate forecasts.</p>
              </div>
            </div>
          ) : (
            <>
              <ForecastAction 
                segmentId={selectedSegmentId} 
                horizon={selectedHorizon} 
                existingPrediction={matchingPrediction} 
              />
              
              <ForecastSummary 
                prediction={matchingPrediction} 
                isLoading={upcomingLoading} 
                isError={upcomingError} 
              />
              
              <ForecastChart 
                segmentId={selectedSegmentId} 
                prediction={matchingPrediction} 
              />
              
              {matchingPrediction && (
                <PredictionMetadata prediction={matchingPrediction} />
              )}
            </>
          )}
        </div>

        {/* Context Sidebar */}
        <div className="w-full lg:w-80 flex-none h-auto lg:overflow-y-auto space-y-4">
          {selectedSegmentId && segment && (
            <>
              <CurrentState segmentId={selectedSegmentId} />
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4">
                <h3 className="text-sm font-semibold text-slate-300 mb-2">Segment Actions</h3>
                <Link 
                  to={`/traffic?segment=${selectedSegmentId}`}
                  className="block w-full text-center bg-slate-800 hover:bg-slate-700 text-slate-200 py-2 rounded text-sm transition-colors"
                >
                  View in Traffic Explorer
                </Link>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
