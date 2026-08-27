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
      <div className="flex-1 max-w-md flex flex-col gap-1">
        <label className="text-xs font-semibold text-slate-400">Target Segment</label>
        <select
          className="bg-slate-900 border border-slate-700 text-slate-200 text-sm rounded-lg focus:ring-blue-500 focus:border-blue-500 block w-full p-2.5"
          value={selectedSegmentId || ''}
          onChange={(e) => onSegmentSelect(e.target.value || null)}
        >
          <option value="">-- Select a segment --</option>
          {segments?.map((seg) => (
            <option key={seg.id} value={seg.id}>{seg.name}</option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs font-semibold text-slate-400 text-right">Forecast Horizon</label>
        <div className="flex bg-slate-900 rounded-lg border border-slate-700 p-1">
          {[15, 30, 60].map((horizon) => (
            <button
              key={horizon}
              onClick={() => onHorizonSelect(horizon)}
              className={`px-4 py-1.5 text-sm font-medium rounded-md transition-colors ${
                selectedHorizon === horizon 
                  ? 'bg-blue-600 text-white shadow' 
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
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
