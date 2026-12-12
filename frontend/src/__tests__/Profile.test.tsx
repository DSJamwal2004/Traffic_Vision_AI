import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Profile } from '../pages/Profile';
import { useAuth } from '../contexts/AuthContext';
import { userApi } from '../api/auth';
import { ApiClientError } from '../api/client';

const navigate = vi.fn();
vi.mock('react-router-dom', async (importOriginal) => ({
  ...(await importOriginal<typeof import('react-router-dom')>()),
  useNavigate: () => navigate,
}));
vi.mock('../contexts/AuthContext', () => ({ useAuth: vi.fn() }));
vi.mock('../api/auth', () => ({ userApi: { updateMe: vi.fn(), getMe: vi.fn() } }));

const user = {
  id: 'u1', full_name: 'Jane Smith', email: 'jane@example.com', role: 'TRAFFIC_CONTROLLER',
  is_active: true, is_verified: false, created_at: '2026-01-05T10:00:00Z', updated_at: '2026-01-05T10:00:00Z',
};
const logout = vi.fn().mockResolvedValue(undefined);

function renderProfile() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Profile page (AUDIT-020)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (useAuth as any).mockReturnValue({ user, isLoading: false, logout });
  });

  it('shows account details without security-sensitive fields', () => {
    renderProfile();
    expect(screen.getByText('jane@example.com')).toBeInTheDocument();
    expect(screen.getByText('Traffic controller')).toBeInTheDocument();
    expect(screen.getByText('Active')).toBeInTheDocument();
    expect(screen.queryByText(/hashed|token/i)).not.toBeInTheDocument();
  });

  it('shows a loading state', () => {
    (useAuth as any).mockReturnValue({ user: null, isLoading: true, logout });
    renderProfile();
    expect(screen.queryByText('jane@example.com')).not.toBeInTheDocument();
  });

  it('updates the display name via PUT /users/me', async () => {
    (userApi.updateMe as any).mockResolvedValue({ ...user, full_name: 'Jane Q. Smith' });
    renderProfile();
    fireEvent.change(screen.getByLabelText('Full name'), { target: { value: 'Jane Q. Smith' } });
    fireEvent.click(screen.getByText('Save name'));
    await waitFor(() => expect(userApi.updateMe).toHaveBeenCalledWith({ full_name: 'Jane Q. Smith' }));
    expect(await screen.findByText('Your name has been updated.')).toBeInTheDocument();
  });

  it('validates the password form before calling the API', () => {
    renderProfile();
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'short' } });
    fireEvent.click(screen.getByText('Change password', { selector: 'button' }));
    expect(screen.getByText('Enter your current password.')).toBeInTheDocument();
    expect(userApi.updateMe).not.toHaveBeenCalled();
  });

  it('sends current_password and signs out after a successful change', async () => {
    (userApi.updateMe as any).mockResolvedValue(user);
    renderProfile();
    fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'OldPass123' } });
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'NewPass123' } });
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'NewPass123' } });
    fireEvent.click(screen.getByText('Change password', { selector: 'button' }));
    await waitFor(() => expect(userApi.updateMe).toHaveBeenCalledWith({ current_password: 'OldPass123', password: 'NewPass123' }));
    await waitFor(() => expect(logout).toHaveBeenCalled());
    expect(navigate).toHaveBeenCalledWith('/login', expect.objectContaining({ replace: true }));
  });

  it('shows a field error for a wrong current password and stays signed in', async () => {
    (userApi.updateMe as any).mockRejectedValue(
      new ApiClientError({ status: 400, message: 'The current password is incorrect.', code: 'INVALID_CURRENT_PASSWORD' }),
    );
    renderProfile();
    fireEvent.change(screen.getByLabelText('Current password'), { target: { value: 'Wrong1234' } });
    fireEvent.change(screen.getByLabelText('New password'), { target: { value: 'NewPass123' } });
    fireEvent.change(screen.getByLabelText('Confirm new password'), { target: { value: 'NewPass123' } });
    fireEvent.click(screen.getByText('Change password', { selector: 'button' }));
    expect(await screen.findByText('The current password is incorrect.')).toBeInTheDocument();
    expect(logout).not.toHaveBeenCalled();
  });
});
