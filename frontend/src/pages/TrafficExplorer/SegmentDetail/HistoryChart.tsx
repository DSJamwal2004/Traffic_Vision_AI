import { useSegmentHistory } from '../../../api/queries';
import { Spinner } from '../../../components/ui/Spinner';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { BarChart2 } from 'lucide-react';

export function HistoryChart({ segmentId }: { segmentId: string }) {
  const { data: history, isLoading, isError } = useSegmentHistory(segmentId);

  if (isLoading) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 flex justify-center h-48 items-center">
        <Spinner size={24} />
      </div>
    );
  }

  if (isError || !history || history.length === 0) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 text-center text-sm text-slate-400 h-48 flex items-center justify-center">
        No historical data available for the last 24 hours.
      </div>
    );
  }

  const chartData = history.map(item => ({
    time: new Date(item.bucket_start).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    speed: Math.round(item.avg_speed_kmh),
    volume: item.avg_vehicle_count
  }));

  return (
    <div className="border border-slate-800 rounded-lg bg-slate-950 p-4">
      <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
        <BarChart2 className="w-4 h-4" /> History (Last 24h)
      </h3>
      
      <div className="h-48 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 5, right: 0, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
            <XAxis 
              dataKey="time" 
              stroke="#64748b" 
              fontSize={10} 
              tickMargin={8}
              minTickGap={30}
            />
            <YAxis 
              yAxisId="left" 
              stroke="#3b82f6" 
              fontSize={10} 
              tickFormatter={(val) => `${val}`}
              label={{ value: 'Vehicles', angle: -90, position: 'insideLeft', fill: '#64748b', fontSize: 10 }}
            />
            <YAxis 
              yAxisId="right" 
              orientation="right"
              stroke="#10b981" 
              fontSize={10} 
              tickFormatter={(val) => `${val}`}
              label={{ value: 'km/h', angle: 90, position: 'insideRight', fill: '#64748b', fontSize: 10 }}
            />
            <Tooltip 
              contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', fontSize: '12px', color: '#f8fafc' }}
              itemStyle={{ color: '#e2e8f0' }}
            />
            <Line yAxisId="left" type="monotone" dataKey="volume" stroke="#3b82f6" name="Volume" strokeWidth={2} dot={false} />
            <Line yAxisId="right" type="monotone" dataKey="speed" stroke="#10b981" name="Speed (km/h)" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
