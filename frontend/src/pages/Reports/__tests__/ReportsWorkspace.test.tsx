import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ReportsWorkspace } from '../ReportsWorkspace';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import * as queries from '../../../api/queries';

vi.mock('../../../api/queries', () => ({
  useFullReport: vi.fn(),
  useAIReport: vi.fn(),
}));

vi.mock('../../../contexts/AuthContext', () => ({
  useAuth: vi.fn(),
}));

import { useAuth } from '../../../contexts/AuthContext';

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false } }
});

describe('ReportsWorkspace', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (queries.useFullReport as any).mockReturnValue({ data: null, isLoading: true });
    (queries.useAIReport as any).mockReturnValue({ data: null, isLoading: true });
  });

  const renderWithRole = (role: 'ADMIN' | 'TRAFFIC_CONTROLLER' | 'PUBLIC_USER') => {
    (useAuth as any).mockReturnValue({
      role,
      user: { id: 'user-1', full_name: 'Test User' },
      isAuthenticated: true,
      isLoading: false,
    });

    return render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <ReportsWorkspace />
        </MemoryRouter>
      </QueryClientProvider>
    );
  };

  afterEach(() => {
    localStorage.clear();
  });

  it('denies access to PUBLIC_USER', () => {
    renderWithRole('PUBLIC_USER');
    expect(screen.getByText(/Reports are for controllers/i)).toBeInTheDocument();
  });

  it('renders report center for ADMIN and initializes date range', () => {
    renderWithRole('ADMIN');
    expect(screen.getByText('Reporting Center')).toBeInTheDocument();
    
    // Check for Generate buttons
    const sysBtn = screen.getByRole('button', { name: /Generate System Report/i });
    const aiBtn = screen.getByRole('button', { name: /Generate AI Report/i });
    
    expect(sysBtn).toBeInTheDocument();
    expect(aiBtn).toBeInTheDocument();
    
    // They should be enabled because default 24h range is valid
    expect(sysBtn).not.toBeDisabled();
    expect(aiBtn).not.toBeDisabled();
  });

  it('shows system report when Generate System Report is clicked', () => {
    renderWithRole('ADMIN');
    
    const sysBtn = screen.getByRole('button', { name: /Generate System Report/i });
    fireEvent.click(sysBtn);
    
    // Since we mocked useFullReport to return isLoading: true
    // the system report panel should mount and useFullReport should be called
    expect(queries.useFullReport).toHaveBeenCalled();
  });

  it('shows AI report when Generate AI Report is clicked', () => {
    renderWithRole('TRAFFIC_CONTROLLER');
    
    const aiBtn = screen.getByRole('button', { name: /Generate AI Report/i });
    fireEvent.click(aiBtn);
    
    expect(queries.useAIReport).toHaveBeenCalled();
  });

});
