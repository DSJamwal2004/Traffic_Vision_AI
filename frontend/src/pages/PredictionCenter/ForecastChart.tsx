import { useSegmentHistory } from '../../api/queries';
import type { PredictionRead } from '../../api/models';
import { Spinner } from '../../components/ui/Spinner';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine } from 'recharts';
import { BarChart2 } from 'lucide-react';

interface Props {
  segmentId: string;
  prediction: PredictionRead | null;
}

export function ForecastChart({ segmentId, prediction }: Props) {
  const { data: history, isLoading, isError } = useSegmentHistory(segmentId);

  if (isLoading) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 flex justify-center h-64 items-center bg-slate-900">
        <Spinner size={32} />
      </div>
    );
  }

  if (isError || !history || history.length === 0) {
    return (
      <div className="border border-slate-800 rounded-lg p-4 text-center text-sm text-slate-400 h-64 flex items-center justify-center bg-slate-900">
        Insufficient historical data to plot forecast context.
      </div>
    );
  }

  const chartData: Array<{ time: number; displayTime: string; observedSpeed: number | null; predictedSpeed: number | null; isFuture: boolean }> = history.map(item => ({
    time: new Date(item.bucket_start).getTime(),
    displayTime: new Date(item.bucket_start).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    observedSpeed: Math.round(item.avg_speed_kmh),
    predictedSpeed: null,
    isFuture: false
  }));

  const lastObservedTime = chartData.length > 0 ? chartData[chartData.length - 1].time : 0;

  if (prediction && prediction.status === 'COMPLETED' && prediction.predicted_avg_speed_kmh != null) {
    const predTime = new Date(prediction.prediction_for).getTime();
    chartData.push({
      time: predTime,
      displayTime: new Date(prediction.prediction_for).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      observedSpeed: null,
      predictedSpeed: Math.round(prediction.predicted_avg_speed_kmh),
      isFuture: true
    });
  }

  return (
    <div className="border border-slate-800 rounded-lg bg-slate-900 p-4">
      <h3 className="text-sm font-semibold text-slate-300 mb-4 flex items-center gap-2">
        <BarChart2 className="w-4 h-4" /> Speed: Observed vs Forecast
      </h3>
      
      <div className="h-64 w-full text-xs">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" vertical={false} />
            <XAxis 
              dataKey="displayTime" 
              stroke="#64748b" 
              tickMargin={8}
              minTickGap={30}
            />
            <YAxis 
              stroke="#3b82f6" 
              tickFormatter={(val) => `${val}`}
            />
            <Tooltip 
              contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', color: '#f8fafc' }}
              itemStyle={{ color: '#e2e8f0' }}
            />
            
            {/* Draw a vertical line at the cut-off */}
            <ReferenceLine x={chartData.find(d => d.time === lastObservedTime)?.displayTime} stroke="#475569" strokeDasharray="3 3" />
            
            {/* Observed line */}
            <Line 
              type="monotone" 
              dataKey="observedSpeed" 
              name="Observed (km/h)" 
              stroke="#3b82f6" 
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
              connectNulls={false}
            />
            
            {/* Predicted single point - use a line with dots or scatter if preferred, since it's just one point it will appear as a single dot */}
            <Line 
              type="monotone" 
              dataKey="predictedSpeed" 
              name="Predicted (km/h)" 
              stroke="#a855f7" 
              strokeWidth={2}
              strokeDasharray="5 5"
              dot={{ r: 5, fill: '#a855f7', stroke: '#0f172a', strokeWidth: 2 }}
              activeDot={{ r: 6 }}
              connectNulls={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
