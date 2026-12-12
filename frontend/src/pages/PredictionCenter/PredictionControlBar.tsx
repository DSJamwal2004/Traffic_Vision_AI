import { useSegments } from '../../api/queries';

interface Props {
  selectedSegmentId: string | null;
  onSegmentSelect: (id: string | null) => void;
  selectedHorizon: number;
  onHorizonSelect: (horizon: number) => void;
}

export function PredictionControlBar({ selectedSegmentId, onSegmentSelect, selectedHorizon, onHorizonSelect }: Props) {
  const { data: segments } = useSegments();

  return (
    <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div className="flex-1 max-w-md">
        <label htmlFor="predictioncontrolbar-target-segment" className="field-label">Segment</label>
        <select id="predictioncontrolbar-target-segment"
          className="field"
          value={selectedSegmentId || ''}
          onChange={(e) => onSegmentSelect(e.target.value || null)}
        >
          <option value="">Choose a segment</option>
          {segments?.map((seg) => (
            <option key={seg.id} value={seg.id}>{seg.name}</option>
          ))}
        </select>
      </div>

      <div>
        <span id="predictioncontrolbar-horizon" className="field-label">Look ahead</span>
        <div role="group" aria-labelledby="predictioncontrolbar-horizon" className="flex gap-1 rounded-md border border-slate-700 bg-slate-950 p-1">
          {[15, 30, 60].map((horizon) => (
            <button
              key={horizon}
              type="button"
              aria-pressed={selectedHorizon === horizon}
              onClick={() => onHorizonSelect(horizon)}
              className={`h-8 px-4 text-sm font-medium rounded transition-colors duration-150 ${
                selectedHorizon === horizon
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800'
              }`}
            >
              {horizon} min
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
