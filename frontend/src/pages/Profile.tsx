import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, CheckCircle2, KeyRound, Loader2, ShieldCheck, User as UserIcon } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { userApi } from '../api/auth';
import { ApiClientError } from '../api/client';
import type { UserRead } from '../api/models';
import { validateFullName, validatePasswordChange, type PasswordChangeErrors } from '../api/profile-validation';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';

const ROLE_LABELS: Record<UserRead['role'], string> = {
  ADMIN: 'Administrator',
  TRAFFIC_CONTROLLER: 'Traffic controller',
  PUBLIC_USER: 'Public user',
};

/** Human-readable message for a failed update; never echoes submitted values. */
export function describeProfileError(error: unknown): string {
  if (error instanceof ApiClientError) {
    if (error.code === 'INVALID_CURRENT_PASSWORD') return 'The current password is incorrect.';
    if (error.status === 422) {
      // Backend 422 body: { detail, error_code: 'VALIDATION_ERROR', errors: [{ field, message }] }
      const first = Array.isArray(error.detail?.errors) ? error.detail.errors[0]?.message : null;
      return typeof first === 'string' ? first.replace(/^Value error, /, '') : 'Some fields are invalid.';
    }
    if (error.status === 0) return 'Network error. Check your connection and try again.';
    return error.message || 'The update failed. Please try again.';
  }
  return 'The update failed. Please try again.';
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' });
}

const inputClass = 'field';

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="mt-1 text-xs text-red-400" role="alert">
      {message}
    </p>
  );
}

export function Profile() {
  const { user, isLoading, logout } = useAuth();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [nameError, setNameError] = useState<string | null>(null);
  const [nameStatus, setNameStatus] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passwordErrors, setPasswordErrors] = useState<PasswordChangeErrors>({});
  const [passwordStatus, setPasswordStatus] = useState<string | null>(null);

  useEffect(() => {
    if (user) setFullName(user.full_name);
  }, [user]);

  const nameMutation = useMutation({
    mutationFn: (full_name: string) => userApi.updateMe({ full_name }),
    onSuccess: (updated) => {
      queryClient.setQueryData(['user', 'me'], updated);
      setNameStatus({ kind: 'success', text: 'Your name has been updated.' });
    },
    onError: (error) => setNameStatus({ kind: 'error', text: describeProfileError(error) }),
  });

  const passwordMutation = useMutation({
    mutationFn: (data: { current_password: string; password: string }) => userApi.updateMe(data),
    onSuccess: async () => {
      // The server revoked every existing token, including this one (AUDIT-016).
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      await logout();
      navigate('/login', { replace: true, state: { notice: 'Password changed. Sign in with your new password.' } });
    },
    onError: (error) => {
      setCurrentPassword('');
      if (error instanceof ApiClientError && error.code === 'INVALID_CURRENT_PASSWORD') {
        setPasswordErrors({ currentPassword: 'The current password is incorrect.' });
        setPasswordStatus(null);
      } else {
        setPasswordStatus(describeProfileError(error));
      }
    },
  });

  if (isLoading) {
    return (
      <div className="flex justify-center p-12">
        <Spinner size={32} />
      </div>
    );
  }

  if (!user) {
    // ProtectedRoute normally redirects first; this covers a session that expired mid-render.
    return (
      <div className="p-6 text-center text-slate-400">
        Your session has ended. Please sign in again to view your profile.
      </div>
    );
  }

  const nameUnchanged = fullName.trim() === user.full_name;

  const submitName = (e: React.FormEvent) => {
    e.preventDefault();
    setNameStatus(null);
    const error = validateFullName(fullName);
    setNameError(error);
    if (error || nameUnchanged) return;
    nameMutation.mutate(fullName.trim());
  };

  const submitPassword = (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordStatus(null);
    const errors = validatePasswordChange(currentPassword, newPassword, confirmPassword);
    setPasswordErrors(errors);
    if (Object.keys(errors).length > 0) return;
    passwordMutation.mutate({ current_password: currentPassword, password: newPassword });
  };

  return (
    <div className="max-w-3xl mx-auto p-4 md:p-6 space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <UserIcon className="w-4 h-4" /> Account
          </CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div>
              <dt className="text-slate-500">Email</dt>
              <dd className="text-slate-200 break-all">{user.email}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Role</dt>
              <dd className="text-slate-200">{ROLE_LABELS[user.role] ?? user.role}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Status</dt>
              <dd className="flex gap-2 items-center">
                {user.is_active ? <Badge variant="success">Active</Badge> : <Badge variant="error">Inactive</Badge>}
                {user.is_verified ? <Badge variant="info">Email verified</Badge> : <Badge>Email not verified</Badge>}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Member since</dt>
              <dd className="text-slate-200">{formatDate(user.created_at)}</dd>
            </div>
          </dl>
          <p className="mt-4 text-xs text-slate-500">
            Your email address and role are managed by an administrator.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Display name</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={submitName} noValidate className="space-y-3">
            <div>
              <label htmlFor="profile-full-name" className="field-label">Full name</label>
              <input
                id="profile-full-name"
                className={inputClass}
                value={fullName}
                maxLength={255}
                autoComplete="name"
                onChange={(e) => {
                  setFullName(e.target.value);
                  setNameError(null);
                  setNameStatus(null);
                }}
                aria-invalid={!!nameError}
                aria-describedby={nameError ? 'profile-full-name-error' : undefined}
                disabled={nameMutation.isPending}
              />
              <FieldError id="profile-full-name-error" message={nameError ?? undefined} />
            </div>
            {nameStatus && (
              <p
                role="status"
                className={`text-sm flex items-center gap-2 ${nameStatus.kind === 'success' ? 'text-green-400' : 'text-red-400'}`}
              >
                {nameStatus.kind === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                {nameStatus.text}
              </p>
            )}
            <button
              type="submit"
              disabled={nameMutation.isPending || nameUnchanged}
              className="btn btn-primary"
            >
              {nameMutation.isPending && <Loader2 className="w-4 h-4 animate-spin" />}
              Save name
            </button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="w-4 h-4" /> Change password
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={submitPassword} noValidate className="space-y-3">
            <div>
              <label htmlFor="profile-current-password" className="field-label">Current password</label>
              <input
                id="profile-current-password"
                type="password"
                className={inputClass}
                value={currentPassword}
                autoComplete="current-password"
                onChange={(e) => setCurrentPassword(e.target.value)}
                aria-invalid={!!passwordErrors.currentPassword}
                aria-describedby={passwordErrors.currentPassword ? 'profile-current-password-error' : undefined}
                disabled={passwordMutation.isPending}
              />
              <FieldError id="profile-current-password-error" message={passwordErrors.currentPassword} />
            </div>
            <div>
              <label htmlFor="profile-new-password" className="field-label">New password</label>
              <input
                id="profile-new-password"
                type="password"
                className={inputClass}
                value={newPassword}
                autoComplete="new-password"
                onChange={(e) => setNewPassword(e.target.value)}
                aria-invalid={!!passwordErrors.newPassword}
                aria-describedby="profile-new-password-hint"
                disabled={passwordMutation.isPending}
              />
              <p id="profile-new-password-hint" className="mt-1 text-xs text-slate-500">
                8 or more characters with at least one letter and one digit (maximum 72 bytes).
              </p>
              <FieldError id="profile-new-password-error" message={passwordErrors.newPassword} />
            </div>
            <div>
              <label htmlFor="profile-confirm-password" className="field-label">Confirm new password</label>
              <input
                id="profile-confirm-password"
                type="password"
                className={inputClass}
                value={confirmPassword}
                autoComplete="new-password"
                onChange={(e) => setConfirmPassword(e.target.value)}
                aria-invalid={!!passwordErrors.confirmPassword}
                disabled={passwordMutation.isPending}
              />
              <FieldError id="profile-confirm-password-error" message={passwordErrors.confirmPassword} />
            </div>
            {passwordStatus && (
              <p role="status" className="text-sm text-red-400 flex items-center gap-2">
                <AlertCircle className="w-4 h-4" /> {passwordStatus}
              </p>
            )}
            <p className="text-xs text-slate-500 flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5" />
              Changing your password signs you out on every device.
            </p>
            <button
              type="submit"
              disabled={passwordMutation.isPending}
              className="btn btn-primary"
            >
              {passwordMutation.isPending && <Loader2 className="w-4 h-4 animate-spin" />}
              Change password
            </button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
