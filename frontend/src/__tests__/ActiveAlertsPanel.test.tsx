import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ActiveAlertsPanel } from '../pages/Dashboard/ActiveAlertsPanel';
import { useAlerts } from '../api/queries';
import { useAuth } from '../contexts/AuthContext';
import { BrowserRouter } from 'react-router-dom';

vi.mock('../api/queries', () => ({
  useAlerts: vi.fn()
}));

vi.mock('../contexts/AuthContext', () => ({
  useAuth: vi.fn()
}));

describe('ActiveAlertsPanel component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('hides manage link for PUBLIC_USER', () => {
    (useAlerts as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useAuth as any).mockReturnValue({ role: 'PUBLIC_USER' });
    
    render(
      <BrowserRouter>
        <ActiveAlertsPanel />
      </BrowserRouter>
    );
    
    expect(screen.queryByText(/Manage/i)).not.toBeInTheDocument();
  });

  it('shows manage link for ADMIN', () => {
    (useAlerts as any).mockReturnValue({ data: [], isLoading: false, isError: false });
    (useAuth as any).mockReturnValue({ role: 'ADMIN' });
    
    render(
      <BrowserRouter>
        <ActiveAlertsPanel />
      </BrowserRouter>
    );
    
    expect(screen.getByText(/Manage/i)).toBeInTheDocument();
  });

  it('renders active alerts', () => {
    const mockData = [
      {
        id: '1',
        title: 'Crash on I-95',
        status: 'ACTIVE',
        severity: 'CRITICAL',
        alert_type: 'ACCIDENT',
        created_at: '2023-10-27T10:00:00Z'
      }
    ];
    (useAlerts as any).mockReturnValue({ data: mockData, isLoading: false, isError: false });
    (useAuth as any).mockReturnValue({ role: 'PUBLIC_USER' });
    
    render(
      <BrowserRouter>
        <ActiveAlertsPanel />
      </BrowserRouter>
    );
    
    expect(screen.getByText('Crash on I-95')).toBeInTheDocument();
    expect(screen.getByText('CRITICAL')).toBeInTheDocument();
  });
});
