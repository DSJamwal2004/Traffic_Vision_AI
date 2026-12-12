import { useState } from 'react';
import { useSegments } from '../../api/queries';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import type { SegmentStatus } from '../../api/models';
import { Search } from 'lucide-react';

interface SegmentListProps {
  selectedSegmentId: string | null;
  onSegmentSelect: (id: string | null) => void;
}

export function SegmentList({ selectedSegmentId, onSegmentSelect }: SegmentListProps) {
  const { data: segments, isLoading, isError, refetch } = useSegments();
  const [filterStatus, setFilterStatus] = useState<SegmentStatus | 'ALL'>('ALL');
  const [search, setSearch] = useState('');

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center p-4">
        <Spinner size={24} />
      </div>
    );
  }

  if (isError || !segments) {
    return (
      <div className="flex-1 p-4">
        <ErrorState message="Failed to load segments" onRetry={refetch} />
      </div>
    );
  }

  // Filter local for search, but ideally should be passed if backend supports search on name. 
  // API currently supports status and camera_id. We'll simulate search locally if small.
  const filteredSegments = segments.filter(seg => {
    if (filterStatus !== 'ALL' && seg.status !== filterStatus) return false;
    if (search && !seg.name.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  return (
    <div className="flex flex-col h-full">
      <div className="p-4 border-b border-slate-800 space-y-3">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" aria-hidden="true" />
          <input 
            type="text" 
            placeholder="Search segments..." 
            aria-label="Search segments"
            className="field pl-9 py-1.5 text-sm"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <div className="flex items-center justify-between text-xs text-slate-400">
          <span>Filter:</span>
          <select 
            className="bg-slate-950 border border-slate-800 rounded px-2 py-1 focus:outline-none"
            aria-label="Filter by status"
            value={filterStatus}
            onChange={e => setFilterStatus(e.target.value as any)}
          >
            <option value="ALL">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
            <option value="UNDER_MAINTENANCE">Maintenance</option>
            <option value="CLOSED">Closed</option>
          </select>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        {filteredSegments.length === 0 ? (
          <div className="p-4 text-sm text-slate-500 text-center">No segments found.</div>
        ) : (
          <ul className="divide-y divide-slate-800">
            {filteredSegments.map(seg => (
              <li key={seg.id}>
                <button
                  onClick={() => onSegmentSelect(seg.id)}
                  className={`w-full text-left p-4 hover:bg-slate-800/50 transition-colors ${selectedSegmentId === seg.id ? 'bg-slate-800 border-l-4 border-blue-500' : 'border-l-4 border-transparent'}`}
                >
                  <div className="font-medium text-sm text-slate-200 mb-1">{seg.name}</div>
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span className={`px-1.5 py-0.5 rounded-sm ${seg.status === 'ACTIVE' ? 'bg-green-500/10 text-green-400' : 'bg-slate-700'}`}>
                      {seg.status}
                    </span>
                    {seg.camera_id && <span>Has Camera</span>}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
