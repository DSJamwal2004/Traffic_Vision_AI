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
    <Card className="h-[600px] flex flex-col">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Clock className="w-5 h-5 text-slate-400" />
          Traffic by hour
        </CardTitle>
        <span className="text-sm text-slate-400">Average vehicles and speed across the network, per hour</span>
      </CardHeader>
      <CardContent className="flex-1">
        {chartData.length === 0 ? (
          <div className="h-full flex items-center justify-center text-slate-500">
            No peak hour data available.
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#2a2f35" vertical={false} />
              <XAxis 
                dataKey="timeLabel" 
                stroke="#a0a8b0" 
                fontSize={12} 
                tickLine={false} 
                axisLine={false}
                dy={10}
              />
              <YAxis 
                yAxisId="volume"
                orientation="left"
                stroke="#a0a8b0" 
                fontSize={12} 
                tickLine={false} 
                axisLine={false}
                tickFormatter={(val) => `${val}`}
              />
              <YAxis 
                yAxisId="speed"
                orientation="right"
                stroke="#a0a8b0" 
                fontSize={12} 
                tickLine={false} 
                axisLine={false}
                tickFormatter={(val) => `${val} km/h`}
              />
              <Tooltip 
                cursor={{ fill: "#2a2f35", opacity: 0.5 }}
                contentStyle={{ backgroundColor: "#1a1d21", borderColor: "#3d434a", borderRadius: "6px" }}
                itemStyle={{ color: "#e9ebed" }}
                labelStyle={{ color: "#a0a8b0", marginBottom: "4px" }}
              />
              <Legend wrapperStyle={{ paddingTop: '20px' }} />
              <Bar 
                yAxisId="volume" 
                dataKey="volume" 
                name="Vehicles (average)" 
                fill="#4a7fea" 
                radius={[4, 4, 0, 0]} 
                barSize={30}
              />
              <Line 
                yAxisId="speed" 
                type="monotone" 
                dataKey="speed" 
                name="Speed (km/h)" 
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
