import { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import { OverviewPanel } from './OverviewPanel';
import { CongestionMapPanel } from './CongestionMapPanel';
import { PeakHoursPanel } from './PeakHoursPanel';
import { SegmentAnalysisPanel } from './SegmentAnalysisPanel';
import { PredictionAnalyticsPanel } from './PredictionAnalyticsPanel';
import { BarChart3, Map as MapIcon, Clock, Activity, Zap } from 'lucide-react';

type Tab = 'overview' | 'congestion' | 'peak-hours' | 'segment' | 'predictions';

export function AnalyticsWorkspace() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlTab = searchParams.get('tab') as Tab;
  const { role } = useAuth();
  const canViewPredictions = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  const [activeTab, setActiveTab] = useState<Tab>(
    (urlTab && ['overview', 'congestion', 'peak-hours', 'segment', 'predictions'].includes(urlTab))
      ? urlTab
      : 'overview'
  );

  useEffect(() => {
    if (urlTab && urlTab !== activeTab) {
      if (urlTab === 'predictions' && !canViewPredictions) {
        setSearchParams({ tab: 'overview' });
      } else {
        setActiveTab(urlTab);
      }
    }
  }, [urlTab, activeTab, canViewPredictions, setSearchParams]);

  const handleTabChange = (tab: Tab) => {
    setActiveTab(tab);
    const newParams = new URLSearchParams(searchParams);
    newParams.set('tab', tab);
    setSearchParams(newParams);
  };

  const tabs = [
    { id: 'overview', label: 'Overview', icon: <BarChart3 className="w-4 h-4" /> },
    { id: 'congestion', label: 'Congestion', icon: <MapIcon className="w-4 h-4" /> },
    { id: 'peak-hours', label: 'Peak Hours', icon: <Clock className="w-4 h-4" /> },
    { id: 'segment', label: 'Segment Analysis', icon: <Activity className="w-4 h-4" /> },
  ];

  if (canViewPredictions) {
    tabs.push({ id: 'predictions', label: 'Predictions', icon: <Zap className="w-4 h-4" /> });
  }

  return (
    <div className="flex flex-col h-full bg-slate-950 overflow-hidden">
      
      {/* Header & Tabs */}
      <div className="flex-none p-4 md:px-8 border-b border-slate-800 bg-slate-900">
        <div className="mb-4">
          <h1 className="text-xl font-bold text-slate-100 flex items-center gap-2">
            <BarChart3 className="w-6 h-6 text-purple-500" />
            System Analytics
          </h1>
          <p className="text-xs text-slate-400 mt-1">Network performance and historical patterns</p>
        </div>
        
        <div className="flex overflow-x-auto hide-scrollbar gap-2">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => handleTabChange(tab.id as Tab)}
              className={`flex items-center gap-2 px-4 py-2 rounded-t-lg border-b-2 text-sm font-medium transition-colors whitespace-nowrap ${
                activeTab === tab.id
                  ? 'border-purple-500 text-purple-400 bg-slate-800/50'
                  : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-800/30'
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-y-auto p-4 md:p-8 bg-slate-950">
        <div className="max-w-7xl mx-auto h-full">
          {activeTab === 'overview' && <OverviewPanel />}
          {activeTab === 'congestion' && <CongestionMapPanel />}
          {activeTab === 'peak-hours' && <PeakHoursPanel />}
          {activeTab === 'segment' && <SegmentAnalysisPanel />}
          {activeTab === 'predictions' && canViewPredictions && <PredictionAnalyticsPanel />}
        </div>
      </div>
    </div>
  );
}
