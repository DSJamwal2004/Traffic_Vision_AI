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
    <div className="flex flex-col h-full overflow-hidden">
      
      {/* Header & Tabs */}
      <div className="flex-none px-4 md:px-6 pt-3 border-b border-slate-800">
        <div className="mb-3">
          <h2 className="sr-only">
            <BarChart3 className="w-6 h-6 text-slate-400" />
            System Analytics
          </h2>
          <p className="text-sm text-slate-400">How the corridor is performing now and over the past day.</p>
        </div>
        
        <div role="tablist" aria-label="Analytics views" className="flex overflow-x-auto hide-scrollbar gap-1 -mb-px">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              onClick={() => handleTabChange(tab.id as Tab)}
              className={`flex items-center gap-2 px-3 py-2.5 border-b-2 text-[15px] font-medium transition-colors duration-150 whitespace-nowrap ${
                activeTab === tab.id
                  ? 'border-blue-400 text-slate-50'
                  : 'border-transparent text-slate-400 hover:text-slate-100'
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Content Area */}
      <div role="tabpanel" className="flex-1 overflow-y-auto p-4 md:p-6">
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
