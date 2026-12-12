import { useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';

import { SystemReportPanel } from './SystemReportPanel';
import { AIReportPanel } from './AIReportPanel';
import { Button, EmptyState } from '../../components/ui/primitives';
import { FileText, Bot, CalendarRange, AlertCircle, Lock } from 'lucide-react';

const pad = (n: number) => n.toString().padStart(2, '0');
/** The value format a datetime-local input expects (YYYY-MM-DDTHH:mm, local time). */
const toLocalInput = (d: Date) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

const PRESETS: { label: string; range: () => [Date, Date] }[] = [
  { label: 'Last 24 hours', range: () => { const to = new Date(); return [new Date(to.getTime() - 86_400_000), to]; } },
  { label: 'Today', range: () => { const to = new Date(); const from = new Date(to); from.setHours(0, 0, 0, 0); return [from, to]; } },
  { label: 'Last 7 days', range: () => { const to = new Date(); return [new Date(to.getTime() - 7 * 86_400_000), to]; } },
];

const toIso = (dt: string) => {
  if (!dt) return '';
  const d = new Date(dt);
  return Number.isNaN(d.getTime()) ? '' : d.toISOString();
};

export function ReportsWorkspace() {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  // Default period: the last 24 hours.
  const [[fromDt, toDt], setRange] = useState<[string, string]>(() => {
    const [from, to] = PRESETS[0].range();
    return [toLocalInput(from), toLocalInput(to)];
  });
  const [activeReport, setActiveReport] = useState<'SYSTEM' | 'AI' | null>(null);

  if (!isAuthorized) {
    return (
      <div className="p-6 md:p-8">
        <div className="rounded-md border border-dashed border-slate-800">
          <EmptyState icon={Lock} title="Reports are for controllers" hint="Ask an administrator for the traffic controller role to generate them." />
        </div>
      </div>
    );
  }

  const isoFrom = toIso(fromDt);
  const isoTo = toIso(toDt);
  const isValidRange = Boolean(isoFrom && isoTo && new Date(isoFrom) < new Date(isoTo));
  const fmt = (iso: string) => new Date(iso).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <div className="flex-none px-4 md:px-6 py-4 border-b border-slate-800">
        <h2 className="sr-only">Reporting Center</h2>

        <div className="flex flex-col xl:flex-row xl:items-end gap-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="sm:w-56">
              <label htmlFor="reportsworkspace-from" className="field-label">From</label>
              <input id="reportsworkspace-from" type="datetime-local" value={fromDt} onChange={(e) => setRange([e.target.value, toDt])} className="field" />
            </div>
            <div className="sm:w-56">
              <label htmlFor="reportsworkspace-to" className="field-label">To</label>
              <input id="reportsworkspace-to" type="datetime-local" value={toDt} onChange={(e) => setRange([fromDt, e.target.value])} className="field" />
            </div>
          </div>

          <div className="flex flex-wrap gap-1" role="group" aria-label="Quick periods">
            {PRESETS.map((preset) => (
              <Button
                key={preset.label}
                size="sm"
                variant="ghost"
                onClick={() => { const [from, to] = preset.range(); setRange([toLocalInput(from), toLocalInput(to)]); }}
              >
                {preset.label}
              </Button>
            ))}
          </div>

          <div className="flex flex-wrap gap-2 xl:ml-auto">
            <Button variant="secondary" icon={FileText} disabled={!isValidRange} onClick={() => setActiveReport('SYSTEM')}>
              Generate system report
            </Button>
            <Button variant="ai" icon={Bot} disabled={!isValidRange} onClick={() => setActiveReport('AI')}>
              Generate AI report
            </Button>
          </div>
        </div>

        {!isValidRange && fromDt && toDt && (
          <p role="alert" className="mt-3 flex items-center gap-2 text-sm text-red-400">
            <AlertCircle className="w-4 h-4" aria-hidden="true" />
            The start of the period must be before its end.
          </p>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 md:p-6">
        <div className="max-w-5xl mx-auto">
          {!activeReport ? (
            <div className="rounded-md border border-dashed border-slate-800">
              <EmptyState
                icon={CalendarRange}
                title="Choose a period, then a report"
                hint="The system report summarises congestion, alerts and forecasts. The AI report reads the same data and writes recommendations."
              />
            </div>
          ) : (
            <div className="space-y-6">
              <p className="text-sm text-slate-400">
                Report period <span className="text-slate-200 font-medium tabular-nums">{fmt(isoFrom)}</span> to{' '}
                <span className="text-slate-200 font-medium tabular-nums">{fmt(isoTo)}</span>
              </p>
              {activeReport === 'SYSTEM' && <SystemReportPanel fromDt={isoFrom} toDt={isoTo} />}
              {activeReport === 'AI' && <AIReportPanel fromDt={isoFrom} toDt={isoTo} />}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
