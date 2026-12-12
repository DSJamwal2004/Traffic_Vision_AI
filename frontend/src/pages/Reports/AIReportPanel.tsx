import { useAIReport } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { Button, SEVERITY_COLOR, SectionHeading, Stat, humanize } from '../../components/ui/primitives';
import { ArrowRight, Bot, Printer } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

interface Props {
  fromDt: string;
  toDt: string;
}

export function AIReportPanel({ fromDt, toDt }: Props) {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';
  const navigate = useNavigate();

  // Enable fetch only since the component is rendered explicitly by user click
  const { data, isLoading, isError, refetch } = useAIReport(isAuthorized, fromDt, toDt, true);

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center rounded-md border border-indigo-400/30 bg-slate-900">
        <div className="text-center">
          <Spinner size={28} className="text-indigo-300" />
          <p className="mt-3 text-sm text-indigo-200">Reading the period's traffic and alerts…</p>
        </div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="h-64 rounded-md border border-slate-800 bg-slate-900 p-4">
        <ErrorState message="The AI report could not be generated." onRetry={refetch} />
      </div>
    );
  }

  const highOrCritical = (data.active_alerts_by_severity['HIGH'] || 0) + (data.active_alerts_by_severity['CRITICAL'] || 0);

  return (
    <Card className="border-indigo-400/30">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Bot className="w-5 h-5 text-indigo-300" aria-hidden="true" />
          AI traffic analysis
        </CardTitle>
        <div className="flex items-center gap-3">
          <span className="hidden sm:inline text-sm text-slate-400">Generated {new Date(data.generated_at).toLocaleString()}</span>
          <Button size="sm" variant="ghost" icon={Printer} onClick={() => window.print()}>Print</Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-8">
        <section
          aria-label="Report figures"
          className="grid grid-cols-1 sm:grid-cols-3 rounded-md border border-slate-800 divide-y sm:divide-y-0 sm:divide-x divide-slate-800"
        >
          <Stat className="p-4" label="Segments analysed" value={data.active_segment_count} />
          <Stat className="p-4" label="Segments trending up" value={data.trend_distribution['INCREASING'] || 0} tone={data.trend_distribution['INCREASING'] ? 'amber' : undefined} />
          <Stat className="p-4" label="High or critical alerts" value={highOrCritical} tone={highOrCritical ? 'red' : undefined} />
        </section>

        <section>
          <SectionHeading>Findings and recommendations</SectionHeading>
          {data.insights.length === 0 ? (
            <p className="text-[15px] text-slate-400">Nothing stood out in this period: no segment needs action.</p>
          ) : (
            <ol className="space-y-3">
              {data.insights.map((insight, idx) => (
                <li key={idx} className="relative overflow-hidden rounded-md border border-slate-800 bg-slate-950/40 pl-5 pr-4 py-4">
                  <span aria-hidden="true" className="absolute left-0 top-0 bottom-0 w-1" style={{ backgroundColor: SEVERITY_COLOR[insight.risk_level] ?? '#80888f' }} />
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs">
                        <span className="font-semibold" style={{ color: SEVERITY_COLOR[insight.risk_level] }}>{humanize(insight.risk_level)} risk</span>
                        <span className="ml-2 text-indigo-200">{humanize(insight.insight_type)}</span>
                      </p>
                      <h4 className="mt-1 text-[15px] font-semibold text-slate-100">{insight.title}</h4>
                    </div>
                    <Button size="sm" variant="ghost" onClick={() => navigate(`/traffic?segment=${insight.segment_id}`)}>
                      Inspect segment <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </Button>
                  </div>
                  <p className="mt-2 text-[15px] text-slate-300 leading-relaxed max-w-prose">{insight.recommendation}</p>
                  {insight.evidence.length > 0 && (
                    <details className="mt-3 group">
                      <summary className="text-sm text-slate-400 hover:text-slate-200">Supporting evidence ({insight.evidence.length})</summary>
                      <ul className="mt-2 list-disc pl-5 text-sm text-slate-400 space-y-1">
                        {insight.evidence.map((ev, i) => <li key={i}>{ev}</li>)}
                      </ul>
                    </details>
                  )}
                </li>
              ))}
            </ol>
          )}
        </section>
      </CardContent>
    </Card>
  );
}
