import { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { AlertCircle, Loader2 } from 'lucide-react';
import { BrandMark } from '../components/ui/BrandMark';

export function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || '/dashboard';
  // Set by the Profile page after a password change (all sessions were revoked).
  const notice: string | null = typeof location.state?.notice === 'string' ? location.state.notice : null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);
    
    try {
      await login({ email, password });
      navigate(from, { replace: true });
    } catch (err: any) {
      setError(err.detail?.[0]?.msg || err.message || 'Login failed. Please check your credentials.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[1.1fr_1fr] bg-asphalt">
      {/* Message-board panel: what this console is for. */}
      <aside className="hidden lg:flex flex-col justify-between p-12 border-r border-slate-800">
        <div className="flex items-center gap-3">
          <BrandMark className="w-10 h-10" />
          <span className="font-display text-2xl font-bold tracking-wide text-slate-50">Traffic Vision AI</span>
        </div>
        <div className="vms rounded-md px-8 py-10 max-w-xl">
          <p className="vms-figure text-4xl xl:text-5xl font-bold uppercase leading-tight tracking-wider">
            Hinjewadi to<br />University
          </p>
          <p className="vms-label mt-6 text-base">Live congestion, 60-minute forecasts and incident alerts</p>
        </div>
        <p className="text-sm text-slate-500 max-w-md">
          Control room console for the Pune west corridor.
        </p>
      </aside>

      <div className="flex items-center justify-center py-12 px-4 sm:px-8">
      <div className="max-w-sm w-full space-y-8">
        <div>
          <BrandMark className="w-10 h-10 mb-6 lg:hidden" />
          <h1 className="text-4xl font-bold text-slate-50 tracking-wide">
            Sign in
          </h1>
          <p className="mt-2 text-slate-400">
            Use your control room account.
          </p>
        </div>

        <form className="mt-8 space-y-6" onSubmit={handleSubmit}>
          {notice && !error && (
            <div role="status" className="bg-green-500/10 border border-green-500/50 rounded-md p-4 text-sm text-green-400">
              {notice}
            </div>
          )}
          {error && (
            <div className="bg-red-500/10 border border-red-500/50 rounded-md p-4 flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />
              <p className="text-sm text-red-500">{error}</p>
            </div>
          )}
          
          <div className="space-y-4">
            <div>
              <label className="field-label" htmlFor="email">
                Email address
              </label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="field"
                placeholder="traffic.controller@example.com"
              />
            </div>
            <div>
              <label className="field-label" htmlFor="password">
                Password
              </label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="field"
                placeholder="••••••••"
              />
            </div>
          </div>

          <div>
            <button
              type="submit"
              disabled={isSubmitting}
              className="btn btn-primary w-full"
            >
              {isSubmitting ? (
                <Loader2 className="h-5 w-5 animate-spin" />
              ) : (
                'Sign in'
              )}
            </button>
          </div>
          
          <div className="text-center text-sm text-slate-400">
            Don't have an account?{' '}
            <Link to="/register" className="font-medium text-blue-300 hover:text-blue-200">
              Register here
            </Link>
          </div>
        </form>
      </div>
      </div>
    </div>
  );
}
