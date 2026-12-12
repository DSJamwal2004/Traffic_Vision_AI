import { useAnalyticsSummary } from '../../api/queries';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Skeleton } from '../../components/ui/Skeleton';
import { ErrorState } from '../../components/ui/ErrorState';
import { CONGESTION_COLOR, CONGESTION_LABEL, CONGESTION_LEVELS } from '../../components/ui/congestion';
import { Stat } from '../../components/ui/primitives';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell
} from 'recharts';

const CONGESTED = ['MODERATE', 'HEAVY', 'STANDSTILL'] as const;

export function OverviewPanel() {
  const { data, isLoading, isError, refetch } = useAnalyticsSummary();

  if (isLoading) {
    return (
      <div className="space-y-6" aria-busy="true">
        <Skeleton className="h-28 w-full rounded-md" />
        <Skeleton className="h-80 w-full rounded-md" />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="h-64">
        <ErrorState message="The network summary could not be loaded." onRetry={refetch} />
      </div>
    );
  }

  const dist = data.congestion_distribution;
  const total = CONGESTION_LEVELS.reduce((sum, level) => sum + (dist[level] || 0), 0);
  const congested = CONGESTED.reduce((sum, level) => sum + (dist[level] || 0), 0);
  const share = (n: number) => (total ? Math.round((n / total) * 100) : 0);
  const rows = CONGESTION_LEVELS.map((level) => ({ level, name: CONGESTION_LABEL[level], count: dist[level] || 0 }));

  return (
    <div className="space-y-6">
      {/* One strip of figures, not four look-alike cards. */}
      <section
        aria-label="Network figures"
        className="grid grid-cols-2 lg:grid-cols-4 rounded-md border border-slate-800 bg-slate-900 divide-x divide-y lg:divide-y-0 divide-slate-800"
      >
        <Stat className="p-5" label="Segments monitored" value={data.total_segments} />
        <Stat className="p-5" label="Active alerts" value={data.active_alerts} tone={data.active_alerts ? 'orange' : undefined} />
        <Stat className="p-5" label="Critical alerts" value={data.critical_alerts} tone={data.critical_alerts ? 'red' : undefined} />
        <Stat
          className="p-5"
          label="Congested now"
          value={congested}
          tone={congested ? 'amber' : undefined}
          hint={`${share(congested)}% of the network moderate or worse`}
        />
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Congestion right now</CardTitle>
          <span className="text-sm text-slate-400">Latest reading on each segment</span>
        </CardHeader>
        <CardContent className="grid gap-8 lg:grid-cols-[1fr_280px]">
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 24, left: 8, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#2a2f35" horizontal={false} />
                <XAxis type="number" stroke="#a0a8b0" fontSize={12} tickLine={false} axisLine={false} allowDecimals={false} />
                <YAxis type="category" dataKey="name" stroke="#a0a8b0" fontSize={13} tickLine={false} axisLine={false} width={84} />
                <Tooltip
                  cursor={{ fill: '#2a2f35', opacity: 0.5 }}
                  contentStyle={{ backgroundColor: '#1a1d21', borderColor: '#3d434a', borderRadius: '6px' }}
                  itemStyle={{ color: '#e9ebed' }}
                  labelStyle={{ color: '#a0a8b0' }}
                  formatter={(value) => [`${value} segments`, 'Count']}
                />
                <Bar dataKey="count" radius={[0, 3, 3, 0]} barSize={22}>
                  {rows.map((row) => (
                    <Cell key={row.level} fill={CONGESTION_COLOR[row.level]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <ul className="space-y-3 self-center" aria-label="Congestion breakdown">
            {rows.map((row) => (
              <li key={row.level} className="flex items-center gap-3 text-sm">
                <span className="w-2.5 h-2.5 rounded-sm shrink-0" style={{ backgroundColor: CONGESTION_COLOR[row.level] }} aria-hidden="true" />
                <span className="text-slate-300 flex-1">{row.name}</span>
                <span className="font-display text-lg font-semibold tabular-nums text-slate-100">{row.count}</span>
                <span className="w-10 text-right tabular-nums text-slate-500">{share(row.count)}%</span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
