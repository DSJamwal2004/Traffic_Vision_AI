import { useState } from 'react';
import { useSegments, useSegmentHistory, useSegmentTrends } from '../../api/queries';
import { useAuth } from '../../contexts/AuthContext';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { Activity, TrendingUp } from 'lucide-react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
  Legend
} from 'recharts';

export function SegmentAnalysisPanel() {
  const { role } = useAuth();
  const canViewTrends = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';
  const [pickedSegmentId, setSelectedSegmentId] = useState<string | null>(null);

  const { data: segments, isLoading: isSegmentsLoading } = useSegments();
  // Open on the first segment instead of an empty "select a segment" box.
  const selectedSegmentId = pickedSegmentId ?? segments?.[0]?.id ?? null;
  const { data: history, isLoading: isHistoryLoading } = useSegmentHistory(selectedSegmentId);
  const { data: trends, isLoading: isTrendsLoading } = useSegmentTrends(selectedSegmentId, canViewTrends);

  const historyData = history?.map(h => {
    const d = new Date(h.bucket_start);
    return {
      timeLabel: d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      volume: h.avg_vehicle_count,
      speed: h.avg_speed_kmh,
      rawTime: d.getTime()
    };
  }).sort((a, b) => a.rawTime - b.rawTime) || [];

  const trendsData = trends?.hourly_trends.map(t => ({
    hour: `${t.hour_of_day.toString().padStart(2, '0')}:00`,
    current: t.current_avg_vehicle_count,
    prior: t.prior_avg_vehicle_count,
    delta: t.delta_percent,
    direction: t.trend_direction
  })) || [];

  return (
    <div className="space-y-6">
      
      {/* Selector */}
      <div className="flex flex-col md:flex-row md:items-center gap-3">
          <label htmlFor="segmentanalysispanel-analyze-segment" className="text-[15px] font-medium text-slate-300 min-w-max">Segment</label>
          <select id="segmentanalysispanel-analyze-segment"
            value={selectedSegmentId || ''}
            onChange={(e) => setSelectedSegmentId(e.target.value || null)}
            className="field md:w-96"
          >
            
            {segments?.map(s => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          {isSegmentsLoading && <Spinner size={16} />}
      </div>

      {!selectedSegmentId && (
        <div className="h-64 flex items-center justify-center border border-dashed border-slate-800 rounded-lg bg-slate-900/50 text-slate-500">
          Select a segment to view historical performance and trends.
        </div>
      )}

      {selectedSegmentId && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          
          {/* History Chart */}
          <Card className="bg-slate-900 border-slate-800 xl:col-span-2">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Activity className="w-5 h-5 text-blue-400" />
                Vehicles over the last 24 hours
              </CardTitle>
            </CardHeader>
            <CardContent>
              {isHistoryLoading ? (
                <div className="h-64 flex justify-center items-center"><Spinner size={32} /></div>
              ) : historyData.length === 0 ? (
                <div className="h-64 flex justify-center items-center text-slate-500">No historical data available.</div>
              ) : (
                <div className="h-72 w-full mt-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={historyData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                      <defs>
                        <linearGradient id="colorVolume" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#4a7fea" stopOpacity={0.3}/>
                          <stop offset="95%" stopColor="#4a7fea" stopOpacity={0}/>
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#2a2f35" vertical={false} />
                      <XAxis dataKey="timeLabel" stroke="#a0a8b0" fontSize={12} tickLine={false} axisLine={false} />
                      <YAxis stroke="#a0a8b0" fontSize={12} tickLine={false} axisLine={false} />
                      <Tooltip 
                        contentStyle={{ backgroundColor: '#1a1d21', borderColor: '#3d434a', borderRadius: '8px' }}
                        itemStyle={{ color: '#f8fafc' }}
                      />
                      <Area type="monotone" dataKey="volume" name="Vehicles" stroke="#4a7fea" fillOpacity={1} fill="url(#colorVolume)" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Trends Chart (RBAC Restricted) */}
          {canViewTrends && (
            <Card className="bg-slate-900 border-slate-800 xl:col-span-2">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <TrendingUp className="w-5 h-5 text-slate-400" />
                  This week against last week
                </CardTitle>
                <span className="text-sm text-slate-400">Average vehicles per hour of day</span>
              </CardHeader>
              <CardContent>
                {isTrendsLoading ? (
                  <div className="h-64 flex justify-center items-center"><Spinner size={32} /></div>
                ) : trendsData.length === 0 ? (
                  <div className="h-64 flex justify-center items-center text-slate-500">No trend data available.</div>
                ) : (
                  <div className="h-80 w-full mt-4">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={trendsData} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#2a2f35" vertical={false} />
                        <XAxis dataKey="hour" stroke="#a0a8b0" fontSize={12} tickLine={false} axisLine={false} dy={10} />
                        <YAxis stroke="#a0a8b0" fontSize={12} tickLine={false} axisLine={false} />
                        <Tooltip 
                          cursor={{ fill: '#2a2f35', opacity: 0.4 }}
                          contentStyle={{ backgroundColor: '#1a1d21', borderColor: '#3d434a', borderRadius: '8px' }}
                          itemStyle={{ color: '#f8fafc' }}
                        />
                        <Legend wrapperStyle={{ paddingTop: '10px' }} />
                        <Bar dataKey="prior" name="Last week" fill="#5a6168" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="current" name="This week" fill="#4a7fea" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

        </div>
      )}
    </div>
  );
}
