import { useAIReport } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { Bot, Lightbulb } from 'lucide-react';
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
      <div className="flex h-64 items-center justify-center bg-slate-900 border border-purple-500/30 rounded-xl">
        <div className="text-center">
          <Spinner size={32} />
          <p className="mt-4 text-sm text-purple-400 animate-pulse">AI is analyzing traffic patterns...</p>
        </div>
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="h-64 bg-slate-900 border border-slate-800 rounded-xl p-4">
        <ErrorState message="Failed to generate AI report" onRetry={refetch} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Card className="bg-slate-900 border-purple-500/30 relative overflow-hidden">
        <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-purple-600 to-blue-500"></div>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-purple-400">
            <Bot className="w-6 h-6" />
            AI Traffic Analysis
          </CardTitle>
          <p className="text-xs text-slate-400 flex items-center gap-2">
            Generated at {new Date(data.generated_at).toLocaleString()}
          </p>
        </CardHeader>
        <CardContent className="space-y-8">
          
          {/* Summary KPIs */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-slate-950/50 p-4 rounded-lg border border-slate-800/80">
              <p className="text-xs text-slate-400 mb-1">Segments Analyzed</p>
              <p className="text-2xl font-bold text-slate-100">{data.active_segment_count}</p>
            </div>
            <div className="bg-slate-950/50 p-4 rounded-lg border border-slate-800/80">
              <p className="text-xs text-slate-400 mb-1">Increasing Trends</p>
              <p className="text-2xl font-bold text-slate-100">{data.trend_distribution['INCREASING'] || 0}</p>
            </div>
            <div className="bg-slate-950/50 p-4 rounded-lg border border-slate-800/80">
              <p className="text-xs text-slate-400 mb-1">High/Critical Alerts</p>
              <p className="text-2xl font-bold text-slate-100">
                {(data.active_alerts_by_severity['HIGH'] || 0) + (data.active_alerts_by_severity['CRITICAL'] || 0)}
              </p>
            </div>
          </div>

          {/* AI Insights List */}
          <div>
            <h3 className="text-lg font-semibold text-slate-200 flex items-center gap-2 mb-4">
              <Lightbulb className="w-5 h-5 text-yellow-400" />
              Key Insights & Recommendations
            </h3>
            
            {data.insights.length === 0 ? (
              <p className="text-slate-500 italic">No significant insights derived for this period.</p>
            ) : (
              <div className="space-y-4">
                {data.insights.map((insight, idx) => (
                  <div key={idx} className="bg-slate-950 p-4 rounded-lg border border-slate-800 hover:border-slate-700 transition-colors">
                    <div className="flex justify-between items-start mb-2">
                      <div className="flex items-center gap-2">
                        <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                          insight.risk_level === 'CRITICAL' ? 'bg-red-500/20 text-red-400' :
                          insight.risk_level === 'HIGH' ? 'bg-orange-500/20 text-orange-400' :
                          insight.risk_level === 'MEDIUM' ? 'bg-yellow-500/20 text-yellow-400' :
                          'bg-blue-500/20 text-blue-400'
                        }`}>
                          {insight.risk_level}
                        </span>
                        <span className="text-xs text-purple-400 font-medium">
                          {insight.insight_type.replace(/_/g, ' ')}
                        </span>
                      </div>
                      <button 
                        onClick={() => navigate(`/traffic?segment=${insight.segment_id}`)}
                        className="text-xs text-blue-400 hover:text-blue-300 font-mono"
                      >
                        Inspect Segment
                      </button>
                    </div>
                    <h4 className="text-slate-200 font-medium mb-1">{insight.title}</h4>
                    <p className="text-slate-400 text-sm mb-3">{insight.recommendation}</p>
                    
                    {insight.evidence.length > 0 && (
                      <div className="bg-slate-900/50 p-3 rounded border border-slate-800/50">
                        <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider mb-2">Supporting Evidence</p>
                        <ul className="list-disc list-inside text-xs text-slate-400 space-y-1">
                          {insight.evidence.map((ev, i) => (
                            <li key={i}>{ev}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
