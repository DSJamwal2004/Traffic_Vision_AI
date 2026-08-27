import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { Dashboard } from '../pages/Dashboard';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter } from 'react-router-dom';

// Mock the child components to simplify dashboard testing
vi.mock('../pages/Dashboard/KPISummary', () => ({
  KPISummary: () => <div data-testid="kpi-summary">KPISummary</div>
}));
vi.mock('../pages/Dashboard/TrafficMap', () => ({
  TrafficMap: () => <div data-testid="traffic-map">TrafficMap</div>
}));
vi.mock('../pages/Dashboard/CurrentTrafficPanel', () => ({
  CurrentTrafficPanel: () => <div data-testid="current-traffic">CurrentTraffic</div>
}));
vi.mock('../pages/Dashboard/ForecastSummary', () => ({
  ForecastSummary: () => <div data-testid="forecast-summary">ForecastSummary</div>
}));
vi.mock('../pages/Dashboard/ActiveAlertsPanel', () => ({
  ActiveAlertsPanel: () => <div data-testid="active-alerts">ActiveAlerts</div>
}));
vi.mock('../pages/Dashboard/InsightsPanel', () => ({
  InsightsPanel: () => <div data-testid="insights-panel">InsightsPanel</div>
}));

// Mock queries
vi.mock('../api/queries', () => ({
  useCongestionHeatmap: () => ({ data: [] }),
  useSegments: () => ({ data: [] }),
}));

describe('Dashboard component', () => {
  const queryClient = new QueryClient();

  it('renders all sections of the dashboard', () => {
    render(
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <Dashboard />
        </BrowserRouter>
      </QueryClientProvider>
    );

    expect(screen.getByTestId('kpi-summary')).toBeInTheDocument();
    expect(screen.getByTestId('traffic-map')).toBeInTheDocument();
    expect(screen.getByTestId('current-traffic')).toBeInTheDocument();
    expect(screen.getByTestId('forecast-summary')).toBeInTheDocument();
    expect(screen.getByTestId('active-alerts')).toBeInTheDocument();
    expect(screen.getByTestId('insights-panel')).toBeInTheDocument();
  });
});
