import { useState, useEffect } from 'react';
import { useAuth } from '../../contexts/AuthContext';

import { SystemReportPanel } from './SystemReportPanel';
import { AIReportPanel } from './AIReportPanel';
import { FileText, Bot, Calendar, AlertCircle } from 'lucide-react';

export function ReportsWorkspace() {
  const { role } = useAuth();
  const isAuthorized = role === 'ADMIN' || role === 'TRAFFIC_CONTROLLER';

  // Default to Last 24 Hours
  const [fromDt, setFromDt] = useState<string>('');
  const [toDt, setToDt] = useState<string>('');

  const [activeReport, setActiveReport] = useState<'SYSTEM' | 'AI' | null>(null);

  useEffect(() => {
    // Initialize default range: Last 24 hours
    const to = new Date();
    const from = new Date(to.getTime() - 24 * 60 * 60 * 1000);
    // Format to datetime-local expected string (YYYY-MM-DDTHH:mm)
    const pad = (n: number) => n.toString().padStart(2, '0');
    
    const formatDt = (d: Date) => 
      `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

    setFromDt(formatDt(from));
    setToDt(formatDt(to));
  }, []);

  if (!isAuthorized) {
    return (
      <div className="p-8 h-full bg-slate-950">
        <div className="h-full flex items-center justify-center border border-dashed border-red-900/50 rounded-xl bg-red-950/20 text-red-400">
          You do not have permission to view or generate system reports.
        </div>
      </div>
    );
  }

  // Ensure 'Z' is appended or proper ISO format for backend if necessary, 
  // but let's stick to the local time parsed as ISO for the query.
  const getIsoString = (dt: string) => {
    if (!dt) return '';
    try {
      return new Date(dt).toISOString();
    } catch {
      return '';
    }
  };

  const isoFrom = getIsoString(fromDt);
  const isoTo = getIsoString(toDt);

  const isValidRange = isoFrom && isoTo && new Date(isoFrom) < new Date(isoTo);

  return (
    <div className="flex flex-col h-full bg-slate-950 overflow-hidden">
      
      {/* Header */}
      <div className="flex-none p-4 md:px-8 border-b border-slate-800 bg-slate-900">
        <h1 className="text-xl font-bold text-slate-100 flex items-center gap-2 mb-4">
          <FileText className="w-6 h-6 text-purple-500" />
          Reporting Center
        </h1>

        <div className="flex flex-col md:flex-row gap-4 items-end">
          <div className="flex gap-4 w-full md:w-auto">
            <div className="flex-1 md:w-48">
              <label className="block text-xs font-medium text-slate-400 mb-1">From</label>
              <input 
                type="datetime-local" 
                value={fromDt}
                onChange={(e) => setFromDt(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-md p-2 text-sm text-slate-200 focus:border-purple-500 focus:outline-none"
              />
            </div>
            <div className="flex-1 md:w-48">
              <label className="block text-xs font-medium text-slate-400 mb-1">To</label>
              <input 
                type="datetime-local" 
                value={toDt}
                onChange={(e) => setToDt(e.target.value)}
                className="w-full bg-slate-950 border border-slate-700 rounded-md p-2 text-sm text-slate-200 focus:border-purple-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="flex gap-3 mt-4 md:mt-0">
            <button
              onClick={() => setActiveReport('SYSTEM')}
              disabled={!isValidRange}
              className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <FileText className="w-4 h-4 text-blue-400" />
              Generate System Report
            </button>
            <button
              onClick={() => setActiveReport('AI')}
              disabled={!isValidRange}
              className="flex items-center gap-2 px-4 py-2 bg-purple-600/20 hover:bg-purple-600/30 text-purple-300 border border-purple-500/30 rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Bot className="w-4 h-4 text-purple-400" />
              Generate AI Report
            </button>
          </div>
        </div>

        {!isValidRange && fromDt && toDt && (
          <div className="mt-3 flex items-center gap-2 text-red-400 text-xs">
            <AlertCircle className="w-4 h-4" />
            "From" date must be earlier than "To" date.
          </div>
        )}
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-y-auto p-4 md:p-8 bg-slate-950">
        <div className="max-w-5xl mx-auto h-full">
          {!activeReport ? (
            <div className="h-64 flex flex-col items-center justify-center border border-dashed border-slate-800 rounded-xl bg-slate-900/50 text-slate-500">
              <Calendar className="w-12 h-12 text-slate-700 mb-4" />
              <p>Select a date range and generate a report to view insights.</p>
            </div>
          ) : (
            <div className="space-y-6">
              {/* Display exact resolved timestamp so user is aware */}
              <div className="bg-slate-900 border border-slate-800 rounded-lg p-4 flex gap-8 text-sm">
                <div>
                  <span className="text-slate-500 font-medium mr-2">Resolved From:</span>
                  <span className="text-slate-300 font-mono">{new Date(isoFrom).toLocaleString()}</span>
                </div>
                <div>
                  <span className="text-slate-500 font-medium mr-2">Resolved To:</span>
                  <span className="text-slate-300 font-mono">{new Date(isoTo).toLocaleString()}</span>
                </div>
              </div>

              {activeReport === 'SYSTEM' && (
                <SystemReportPanel fromDt={isoFrom} toDt={isoTo} />
              )}
              {activeReport === 'AI' && (
                <AIReportPanel fromDt={isoFrom} toDt={isoTo} />
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
