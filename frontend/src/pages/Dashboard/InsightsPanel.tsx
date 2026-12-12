import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Skeleton } from '../../components/ui/Skeleton';
import { useInsights } from '../../api/queries';
import { isOperatorRole } from '../../api/roles';
import { useAuth } from '../../contexts/AuthContext';
import { Lightbulb, AlertCircle, ShieldAlert, Zap, SearchX } from 'lucide-react';

interface InsightsPanelProps {
  segmentId: string | null;
}

export function InsightsPanel({ segmentId }: InsightsPanelProps) {
  const { role } = useAuth();
  const canViewInsights = isOperatorRole(role);
  const { data: insight, isLoading, isError, refetch } = useInsights(segmentId, canViewInsights);

  if (!canViewInsights) {
    return (
      <Card className="h-full flex items-center justify-center text-slate-500 p-6 text-center">
        Operational insights are available to traffic controllers and administrators.
      </Card>
    );
  }

  if (!segmentId) {
    return (
      <Card className="h-full flex items-center justify-center text-slate-500 p-6 text-center">
        Select a segment to view AI operational insights
      </Card>
    );
  }

  if (isLoading) {
    return (
      <Card className="h-full">
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Lightbulb className="w-4 h-4"/> Operational Insight</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Skeleton className="h-6 w-3/4" />
          <Skeleton className="h-20 w-full" />
          <Skeleton className="h-4 w-1/2" />
        </CardContent>
      </Card>
    );
  }

  if (isError) {
    // If it's a 404, it might just mean no insight is available, but our useQuery throws an error.
    // Let's treat it as unavailable for now.
    return (
      <Card className="h-full">
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Lightbulb className="w-4 h-4"/> Operational Insight</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col items-center justify-center text-slate-500 py-6">
          <SearchX className="w-8 h-8 mb-2 opacity-50" />
          <p>Insight unavailable</p>
          <button onClick={() => refetch()} className="text-xs text-blue-400 mt-2 hover:underline">Retry</button>
        </CardContent>
      </Card>
    );
  }

  if (!insight) {
    return (
      <Card className="h-full flex items-center justify-center text-slate-500 p-6 text-center">
        No operational insight generated for this segment yet
      </Card>
    );
  }

  const getRiskIcon = (level: string) => {
    switch (level) {
      case 'CRITICAL': return <ShieldAlert className="w-5 h-5 text-red-400" />;
      case 'HIGH': return <AlertCircle className="w-5 h-5 text-orange-400" />;
      case 'MEDIUM': return <AlertCircle className="w-5 h-5 text-yellow-400" />;
      case 'LOW': return <Zap className="w-5 h-5 text-blue-400" />;
      default: return <Lightbulb className="w-5 h-5 text-slate-400" />;
    }
  };

  const getRiskBadge = (level: string) => {
    switch (level) {
      case 'CRITICAL': return <Badge variant="error">Critical Risk</Badge>;
      case 'HIGH': return <Badge variant="warning">High Risk</Badge>;
      case 'MEDIUM': return <Badge variant="warning">Medium Risk</Badge>;
      case 'LOW': return <Badge variant="info">Low Risk</Badge>;
      default: return <Badge>{level}</Badge>;
    }
  };

  return (
    <Card className="h-full flex flex-col border-indigo-500/20 bg-indigo-950/10">
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-indigo-100">
          <Lightbulb className="w-4 h-4 text-indigo-400" />
          AI Insight
        </CardTitle>
        {getRiskBadge(insight.risk_level)}
      </CardHeader>
      <CardContent className="flex-1 overflow-y-auto">
        <div className="flex items-start gap-3 mb-4">
          <div className="mt-1">
            {getRiskIcon(insight.risk_level)}
          </div>
          <div>
            <h4 className="text-sm font-semibold text-slate-200 mb-1">{insight.title}</h4>
            <p className="text-sm text-slate-300 leading-relaxed">{insight.recommendation}</p>
          </div>
        </div>

        {insight.evidence && insight.evidence.length > 0 && (
          <div className="mt-4 bg-slate-900/50 rounded p-3 border border-slate-800">
            <h5 className="text-xs font-medium text-slate-400 mb-2">Evidence</h5>
            <ul className="space-y-1.5">
              {insight.evidence.map((item, idx) => (
                <li key={idx} className="text-xs text-slate-300 flex items-start gap-2">
                  <span className="text-indigo-500/50 mt-0.5">•</span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}
        
        <div className="mt-4 text-xs text-slate-500 text-right">
          Generated: {new Date(insight.generated_at).toLocaleString()}
        </div>
      </CardContent>
    </Card>
  );
}
