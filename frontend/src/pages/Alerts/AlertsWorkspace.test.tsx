import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { AlertsWorkspace } from './AlertsWorkspace';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../../contexts/AuthContext';

const queryClient = new QueryClient();

const mockUser = {
  id: '123',
  full_name: 'Test Controller',
  email: 'test@traffic.local',
  role: 'TRAFFIC_CONTROLLER',
  is_active: true,
  is_verified: true,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString()
};

const mockAlerts = [
  {
    id: 'a1',
    title: 'Accident on I-95',
    description: 'Multi-car collision',
    status: 'ACTIVE',
    severity: 'HIGH',
    alert_type: 'ACCIDENT',
    segment_id: 'seg1',
    created_at: new Date().toISOString()
  },
  {
    id: 'a2',
    title: 'Roadworks on Main St',
    description: 'Lane closed',
    status: 'RESOLVED',
    severity: 'MEDIUM',
    alert_type: 'ROADWORKS',
    segment_id: 'seg2',
    created_at: new Date().toISOString()
  }
];

// AUDIT-018: the workspace reads one server-side page plus the server total.
const useAlertsPageMock = vi.fn((_filters: unknown, _page: number) => ({
  data: { items: mockAlerts, total: 120 },
  isLoading: false,
  isError: false
}));

vi.mock('../../api/queries', () => ({
  ALERTS_PAGE_SIZE: 50,
  useAlertsPage: (filters: unknown, page: number) => useAlertsPageMock(filters, page),
  useAlert: (id: string) => {
    if (id === 'non-existent-id') {
      return {
        data: null,
        isLoading: false,
        isError: true,
        refetch: vi.fn()
      };
    }
    return {
      data: {
        id,
        title: 'Accident on I-95',
        status: 'ACTIVE',
        severity: 'HIGH',
        alert_type: 'ACCIDENT',
        created_at: new Date().toISOString()
      },
      isLoading: false,
      isError: false,
      refetch: vi.fn()
    };
  },
  useSegment: () => ({
    data: null,
    isLoading: false
  }),
  useSegments: () => ({ data: [] }),
  useResolveAlert: () => ({ mutate: vi.fn(), isPending: false }),
  useDismissAlert: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteAlert: () => ({ mutate: vi.fn(), isPending: false }),
  useReportIncident: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({
    user: mockUser,
    isAuthenticated: true,
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
  }),
  AuthProvider: ({ children }: any) => <>{children}</>
}));

describe('AlertsWorkspace', () => {
  it('renders alerts and opens report modal', () => {
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <AuthProvider>
            <AlertsWorkspace />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    // Should render the workspace title
    expect(screen.getByText('Alerts & Incidents')).toBeInTheDocument();

    // Should render the list of alerts
    expect(screen.getByText('Accident on I-95')).toBeInTheDocument();
    expect(screen.getByText('Roadworks on Main St')).toBeInTheDocument();

    // Controller should see the "Report Incident" button
    const reportBtn = screen.getByText('Report incident');
    expect(reportBtn).toBeInTheDocument();
    
    // Open modal
    fireEvent.click(reportBtn);
    expect(screen.getByText('Affected Segment *')).toBeInTheDocument();
  });

  it('sends filters and the page number to the server instead of filtering locally', () => {
    useAlertsPageMock.mockClear();
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <AuthProvider>
            <AlertsWorkspace />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(screen.getByText('1–50 of 120')).toBeInTheDocument();
    expect(screen.getByText('Page 1 / 3')).toBeInTheDocument();

    fireEvent.click(screen.getByLabelText('Next page'));
    expect(useAlertsPageMock).toHaveBeenLastCalledWith(expect.objectContaining({ status: '' }), 1);

    const callsBefore = useAlertsPageMock.mock.calls.length;
    fireEvent.change(screen.getByLabelText('Filter by status'), { target: { value: 'ACTIVE' } });
    // A filter change goes to the server and resets to the first page in the same
    // render: the new filter is never requested at the old offset.
    const afterChange = useAlertsPageMock.mock.calls.slice(callsBefore);
    expect(afterChange.length).toBeGreaterThan(0);
    for (const [filters, page] of afterChange) {
      if ((filters as { status: string }).status === 'ACTIVE') expect(page).toBe(0);
    }
    expect(useAlertsPageMock).toHaveBeenLastCalledWith(expect.objectContaining({ status: 'ACTIVE' }), 0);
    // Rows come from the server response as-is (no client-side status filtering).
    expect(screen.getByText('Roadworks on Main St')).toBeInTheDocument();
  });

  it('renders alert detail when deep linked with valid alert_id', () => {
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/alerts?alert_id=a1']}>
          <AuthProvider>
            <AlertsWorkspace />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    // Should render the alert details panel
    expect(screen.getAllByText('Accident on I-95').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('Severity')).toBeInTheDocument();
    expect(screen.getAllByText('High').length).toBeGreaterThanOrEqual(1);
  });

  it('renders controlled not-found state when deep linked with invalid alert_id without crashing', () => {
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/alerts?alert_id=non-existent-id']}>
          <AuthProvider>
            <AlertsWorkspace />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>
    );

    // Should render the workspace title and controlled not-found view
    expect(screen.getByText('Alerts & Incidents')).toBeInTheDocument();
    expect(screen.getByText('Alert not found or unavailable.')).toBeInTheDocument();
  });
});

