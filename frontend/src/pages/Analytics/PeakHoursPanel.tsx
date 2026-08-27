import { usePeakHours } from '../../api/queries';
import { Card, CardHeader, CardTitle, CardContent } from '../../components/ui/Card';
import { Spinner } from '../../components/ui/Spinner';
import { ErrorState } from '../../components/ui/ErrorState';
import { Clock } from 'lucide-react';
import {
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend
} from 'recharts';

export function PeakHoursPanel() {
  const { data, isLoading, isError, refetch } = usePeakHours();

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="h-96">
        <ErrorState message="Failed to load peak hours data" onRetry={refetch} />
      </div>
    );
  }

  // Format data for chart
  const chartData = data.map(item => {
    // Backend hour is an ISO datetime string representing the hour bucket
    const date = new Date(item.hour);
    return {
      timeLabel: date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      volume: Math.round(item.avg_vehicle_count),
      speed: Math.round(item.avg_speed_kmh),
      rawTime: date.getTime()
    };
  }).sort((a, b) => a.rawTime - b.rawTime);

  return (
    <Card className="bg-slate-900 border-slate-800 h-[600px] flex flex-col">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Clock className="w-5 h-5 text-purple-400" />
          Network Peak Hours
        </CardTitle>
        <p className="text-xs text-slate-400">Average volume vs speed across the network</p>
      </CardHeader>
      <CardContent className="flex-1">
        {chartData.length === 0 ? (
          <div className="h-full flex items-center justify-center text-slate-500">
            No peak hour data available.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
              <XAxis 
                dataKey="timeLabel" 
                stroke="#94a3b8" 
                fontSize={12} 
                tickLine={false} 
                axisLine={false}
                dy={10}
              />
              <YAxis 
                yAxisId="volume"
                orientation="left"
                stroke="#94a3b8" 
                fontSize={12} 
                tickLine={false} 
                axisLine={false}
                tickFormatter={(val) => `${val}`}
              />
              <YAxis 
                yAxisId="speed"
                orientation="right"
                stroke="#94a3b8" 
                fontSize={12} 
                tickLine={false} 
                axisLine={false}
                tickFormatter={(val) => `${val} km/h`}
              />
              <Tooltip 
                cursor={{ fill: '#334155', opacity: 0.4 }}
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '8px' }}
                itemStyle={{ color: '#f8fafc' }}
                labelStyle={{ color: '#94a3b8', marginBottom: '4px' }}
              />
              <Legend wrapperStyle={{ paddingTop: '20px' }} />
              <Bar 
                yAxisId="volume" 
                dataKey="volume" 
                name="Avg Volume (vehicles)" 
                fill="#3b82f6" 
                radius={[4, 4, 0, 0]} 
                barSize={30}
              />
              <Line 
                yAxisId="speed" 
                type="monotone" 
                dataKey="speed" 
                name="Avg Speed (km/h)" 
                stroke="#22c55e" 
                strokeWidth={3}
                dot={{ r: 4, fill: '#22c55e', strokeWidth: 0 }}
                activeDot={{ r: 6 }}
              />
            </ComposedChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  );
}
