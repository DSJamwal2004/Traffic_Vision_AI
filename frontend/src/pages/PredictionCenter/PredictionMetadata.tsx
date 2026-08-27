import type { PredictionRead } from '../../api/models';
import { Database, FileJson, Clock, Server } from 'lucide-react';

interface Props {
  prediction: PredictionRead;
}

export function PredictionMetadata({ prediction }: Props) {
  return (
    <div className="border border-slate-800 bg-slate-900 rounded-lg p-6">
      <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2 border-b border-slate-800 pb-2">
        <Server className="w-4 h-4 text-slate-400" /> System Metadata
      </h3>
      
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
        <div>
          <span className="text-xs text-slate-500 block mb-1 flex items-center gap-1">
            <Clock className="w-3 h-3" /> Requested At
          </span>
          <span className="text-slate-300">
            {new Date(prediction.requested_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
          </span>
        </div>
        
        <div>
          <span className="text-xs text-slate-500 block mb-1 flex items-center gap-1">
            <Clock className="w-3 h-3" /> Completed At
          </span>
          <span className="text-slate-300">
            {prediction.completed_at ? new Date(prediction.completed_at).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' }) : 'Pending'}
          </span>
        </div>
        
        <div>
          <span className="text-xs text-slate-500 block mb-1 flex items-center gap-1">
            <Database className="w-3 h-3" /> Prediction Status
          </span>
          <span className={`px-2 py-0.5 rounded text-xs inline-block ${
            prediction.status === 'COMPLETED' ? 'bg-green-900/30 text-green-400' :
            prediction.status === 'FAILED' ? 'bg-red-900/30 text-red-400' :
            'bg-blue-900/30 text-blue-400'
          }`}>
            {prediction.status}
          </span>
        </div>
        
        <div>
          <span className="text-xs text-slate-500 block mb-1 flex items-center gap-1">
            <FileJson className="w-3 h-3" /> Model Version
          </span>
          <span className="text-slate-300 font-mono text-xs">
            {prediction.model_version || 'unknown'}
          </span>
        </div>
      </div>
    </div>
  );
}
