import { useState } from 'react';
import { useReportIncident, useSegments } from '../../api/queries';
import type { AlertType, AlertSeverity } from '../../api/models';
import { X, AlertTriangle } from 'lucide-react';
import { Spinner } from '../../components/ui/Spinner';
import { errorMessage } from '../../api/errors';
import { useModalDialog } from '../../hooks/useModalDialog';

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

export function ReportIncidentModal({ isOpen, onClose }: Props) {
  const { data: segments } = useSegments();
  const { mutateAsync: reportIncident, isPending } = useReportIncident();

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [segmentId, setSegmentId] = useState('');
  const [incidentType, setIncidentType] = useState<AlertType>('ACCIDENT');
  const [severity, setSeverity] = useState<AlertSeverity>('MEDIUM');
  const [error, setError] = useState<string | null>(null);
  const dialogRef = useModalDialog<HTMLDivElement>(isOpen, onClose, !isPending);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!title || !segmentId) {
      setError('Title and Segment are required.');
      return;
    }

    try {
      await reportIncident({
        title,
        description: description || undefined,
        segment_id: segmentId,
        incident_type: incidentType,
        severity
      });
      // Reset and close
      setTitle('');
      setDescription('');
      setSegmentId('');
      setIncidentType('ACCIDENT');
      setSeverity('MEDIUM');
      onClose();
    } catch (err: any) {
      setError(errorMessage(err, 'Failed to report incident.'));
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm">
      <div ref={dialogRef} role="dialog" aria-modal="true" aria-labelledby="report-incident-title" className="bg-slate-900 border border-slate-700 rounded-lg shadow-2xl w-full max-w-lg overflow-hidden flex flex-col">
        <div className="flex justify-between items-center p-4 border-b border-slate-800 bg-slate-950">
          <h2 id="report-incident-title" className="text-lg font-bold text-slate-100 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-orange-500" />
            Report Incident
          </h2>
          <button onClick={onClose} aria-label="Close modal" className="text-slate-400 hover:text-slate-200">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          {error && (
            <div role="alert" className="p-3 bg-red-900/30 border border-red-500/50 rounded text-sm text-red-400">
              {error}
            </div>
          )}
          
          <div>
            <label htmlFor="reportincidentmodal-affected-segment" className="field-label">Affected Segment *</label>
            <select id="reportincidentmodal-affected-segment" data-autofocus
              value={segmentId}
              onChange={(e) => setSegmentId(e.target.value)}
              className="field"
              required
            >
              <option value="">Select a segment...</option>
              {segments?.map(s => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="reportincidentmodal-title" className="field-label">Title *</label>
            <input id="reportincidentmodal-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="field"
              placeholder="e.g. Multi-vehicle collision"
              required
              minLength={5}
              maxLength={200}
            />
          </div>

          <div>
            <label htmlFor="reportincidentmodal-description" className="field-label">Description</label>
            <textarea id="reportincidentmodal-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="field"
              placeholder="Additional details..."
              rows={3}
              maxLength={1000}
            />
          </div>

          <div className="flex gap-4">
            <div className="flex-1">
              <label htmlFor="reportincidentmodal-incident-type" className="field-label">Incident Type</label>
              <select id="reportincidentmodal-incident-type"
                value={incidentType}
                onChange={(e) => setIncidentType(e.target.value as AlertType)}
                className="field"
              >
                <option value="ACCIDENT">Accident</option>
                <option value="ROAD_CLOSURE">Road Closure</option>
                <option value="ROADWORKS">Roadworks</option>
                <option value="WEATHER">Weather</option>
                <option value="EMERGENCY">Emergency</option>
                <option value="CONGESTION">Congestion</option>
              </select>
            </div>
            
            <div className="flex-1">
              <label htmlFor="reportincidentmodal-severity" className="field-label">Severity</label>
              <select id="reportincidentmodal-severity"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as AlertSeverity)}
                className="field"
              >
                <option value="LOW">Low</option>
                <option value="MEDIUM">Medium</option>
                <option value="HIGH">High</option>
                <option value="CRITICAL">Critical</option>
              </select>
            </div>
          </div>

          <div className="pt-4 flex justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              disabled={isPending}
              className="btn btn-ghost"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isPending || !title || !segmentId}
              className="btn btn-primary"
            >
              {isPending && <Spinner size={16} />}
              Submit Incident
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
