import { useAnalyticsSummary } from '../../api/queries';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { Network, AlertTriangle, AlertOctagon, Activity } from 'lucide-react';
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

export function OverviewPanel() {
  const { data, isLoading, isError, refetch } = useAnalyticsSummary();

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="h-64">
        <ErrorState message="Failed to load analytics summary" onRetry={refetch} />
      </div>
    );
  }

  const congestionData = Object.entries(data.congestion_distribution).map(([level, count]) => ({
    name: level.replace('_', ' '),
    count,
    level,
  }));

  const getColor = (level: string) => {
    switch (level) {
      case 'FREE_FLOW': return '#22c55e'; // green-500
      case 'LIGHT': return '#3b82f6'; // blue-500
      case 'MODERATE': return '#eab308'; // yellow-500
      case 'HEAVY': return '#f97316'; // orange-500
      case 'STANDSTILL': return '#ef4444'; // red-500
      default: return '#64748b'; // slate-500
    }
  };

  return (
    <div className="space-y-6">
      
      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-400 mb-1">Total Segments</p>
                <h3 className="text-2xl font-bold text-slate-100">{data.total_segments}</h3>
              </div>
              <div className="w-10 h-10 rounded-full bg-blue-900/30 flex items-center justify-center">
                <Network className="w-5 h-5 text-blue-400" />
              </div>
            </div>
          </CardContent>
        </Card>
        
        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-400 mb-1">Active Alerts</p>
                <h3 className="text-2xl font-bold text-slate-100">{data.active_alerts}</h3>
              </div>
              <div className="w-10 h-10 rounded-full bg-orange-900/30 flex items-center justify-center">
                <AlertTriangle className="w-5 h-5 text-orange-400" />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-400 mb-1">Critical Alerts</p>
                <h3 className="text-2xl font-bold text-slate-100">{data.critical_alerts}</h3>
              </div>
              <div className="w-10 h-10 rounded-full bg-red-900/30 flex items-center justify-center">
                <AlertOctagon className="w-5 h-5 text-red-400" />
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-400 mb-1">Total Congested</p>
                <h3 className="text-2xl font-bold text-slate-100">
                  {(data.congestion_distribution['MODERATE'] || 0) + (data.congestion_distribution['HEAVY'] || 0) + (data.congestion_distribution['STANDSTILL'] || 0)}
                </h3>
              </div>
              <div className="w-10 h-10 rounded-full bg-yellow-900/30 flex items-center justify-center">
                <Activity className="w-5 h-5 text-yellow-400" />
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Congestion Distribution Chart */}
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle>Congestion Distribution</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-72 w-full mt-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={congestionData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
                <XAxis 
                  dataKey="name" 
                  stroke="#94a3b8" 
                  fontSize={12} 
                  tickLine={false} 
                  axisLine={false}
                  dy={10}
                />
                <YAxis 
                  stroke="#94a3b8" 
                  fontSize={12} 
                  tickLine={false} 
                  axisLine={false}
                  allowDecimals={false}
                />
                <Tooltip 
                  cursor={{ fill: '#334155', opacity: 0.4 }}
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '8px' }}
                  itemStyle={{ color: '#f8fafc' }}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {congestionData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={getColor(entry.level)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
