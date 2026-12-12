import { useFullReport } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { CONGESTION_COLOR, CONGESTION_LABEL, CONGESTION_LEVELS } from '../../components/ui/congestion';
import { Button, SEVERITY_COLOR, SectionHeading, Stat, humanize } from '../../components/ui/primitives';
import { Printer } from 'lucide-react';
import type { CongestionLevel } from '../../api/models';

interface Props {
  fromDt: string;
  toDt: string;
}

const SEVERITIES = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];

/** One labelled bar per category, scaled to the largest count. */
function Breakdown({ rows }: { rows: { key: string; label: string; count: number; color: string }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  const total = rows.reduce((sum, r) => sum + r.count, 0);
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.key} className="grid grid-cols-[7rem_1fr_2.5rem] items-center gap-3 text-sm">
          <span className="text-slate-300">{row.label}</span>
          <span className="h-2 rounded-full bg-slate-800 overflow-hidden" aria-hidden="true">
            <span className="block h-full rounded-full" style={{ width: `${(row.count / max) * 100}%`, backgroundColor: row.color }} />
          </span>
          <span className="text-right font-display text-base font-semibold tabular-nums text-slate-100">{row.count}</span>
        </li>
      ))}
      {total === 0 && <li className="text-sm text-slate-500">Nothing recorded in this period.</li>}
    </ul>
  );
}

export function SystemReportPanel({ fromDt, toDt }: Props) {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  const { data, isLoading, isError, refetch } = useFullReport(isAuthorized, fromDt, toDt);

  if (isLoading) {
    return <Skeleton className="h-96 w-full rounded-md" />;
  }

  if (isError || !data) {
    return (
      <div className="h-64 rounded-md border border-slate-800 bg-slate-900 p-4">
        <ErrorState message="The system report could not be generated." onRetry={refetch} />
      </div>
    );
  }

  const bySeverity = data.active_alerts_by_severity as Record<string, number>;
  const totalAlerts = Object.values(bySeverity).reduce((acc, curr) => acc + curr, 0);
  const congestion = data.congestion_distribution as Record<CongestionLevel, number>;

  return (
    <Card>
      <CardHeader>
        <CardTitle>System report</CardTitle>
        <Button size="sm" variant="ghost" icon={Printer} onClick={() => window.print()}>
          Print
        </Button>
      </CardHeader>
      <CardContent className="space-y-8">
        <section
          aria-label="Report figures"
          className="grid grid-cols-2 lg:grid-cols-4 rounded-md border border-slate-800 divide-x divide-y lg:divide-y-0 divide-slate-800"
        >
          <Stat className="p-4" label="Active segments" value={data.active_segment_count} />
          <Stat className="p-4" label="Alerts in period" value={totalAlerts} tone={totalAlerts ? 'orange' : undefined} />
          <Stat className="p-4" label="Forecast completion" value={(data.prediction_completion_rate * 100).toFixed(1)} unit="%" />
          <Stat
            className="p-4"
            label="Busiest hour"
            value={data.busiest_hour ? new Date(data.busiest_hour).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'None'}
            hint={data.busiest_hour ? new Date(data.busiest_hour).toLocaleDateString([], { day: 'numeric', month: 'short' }) : 'No readings in this period'}
          />
        </section>

        <div className="grid gap-8 md:grid-cols-2">
          <section>
            <SectionHeading>Alerts by severity</SectionHeading>
            <Breakdown
              rows={SEVERITIES.map((s) => ({ key: s, label: humanize(s), count: bySeverity[s] ?? 0, color: SEVERITY_COLOR[s] }))}
            />
          </section>
          <section>
            <SectionHeading>Congestion by level</SectionHeading>
            <Breakdown
              rows={CONGESTION_LEVELS.map((l) => ({ key: l, label: CONGESTION_LABEL[l], count: congestion[l] ?? 0, color: CONGESTION_COLOR[l] }))}
            />
          </section>
        </div>
      </CardContent>
    </Card>
  );
}
