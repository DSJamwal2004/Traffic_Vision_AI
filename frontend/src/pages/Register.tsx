import { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { AlertCircle, Loader2, CheckCircle2 } from 'lucide-react';
import { BrandMark } from '../components/ui/BrandMark';

export function Register() {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { register } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      await register({ full_name: fullName, email, password });
      setSuccess(true);
      setTimeout(() => {
        navigate('/login');
      }, 2000);
    } catch (err: any) {
      setError(err.detail?.[0]?.msg || err.message || 'Registration failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[1.1fr_1fr] bg-asphalt">
      <aside className="hidden lg:flex flex-col justify-between p-12 border-r border-slate-800">
        <div className="flex items-center gap-3">
          <BrandMark className="w-10 h-10" />
          <span className="font-display text-2xl font-bold tracking-wide text-slate-50">Traffic Vision AI</span>
        </div>
        <div className="vms rounded-md px-8 py-10 max-w-xl">
          <p className="vms-figure text-4xl xl:text-5xl font-bold uppercase leading-tight tracking-wider">New account</p>
          <p className="vms-label mt-6 text-base">Accounts start with public access. An administrator grants controller rights.</p>
        </div>
        <p className="text-sm text-slate-500 max-w-md">Control room console for the Pune west corridor.</p>
      </aside>

      <div className="flex items-center justify-center py-12 px-4 sm:px-8">
        <div className="max-w-sm w-full space-y-8">
          <div>
            <BrandMark className="w-10 h-10 mb-6 lg:hidden" />
            <h1 className="text-4xl font-bold text-slate-50 tracking-wide">Create an account</h1>
            <p className="mt-2 text-slate-400">It takes a minute. You can sign in straight after.</p>
          </div>

          {success ? (
            <div role="status" className="rounded-md border border-green-500/40 bg-green-500/10 p-6 flex flex-col items-center text-center gap-3">
              <CheckCircle2 className="h-10 w-10 text-green-400" aria-hidden="true" />
              <h2 className="font-display text-xl font-semibold text-green-300">Account created</h2>
              <p className="text-sm text-slate-300">Taking you to sign in…</p>
            </div>
          ) : (
            <form className="space-y-6" onSubmit={handleSubmit}>
              {error && (
                <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-4 flex items-start gap-3">
                  <AlertCircle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" aria-hidden="true" />
                  <p className="text-sm text-red-300">{error}</p>
                </div>
              )}

              <div className="space-y-4">
                <div>
                  <label className="field-label" htmlFor="fullName">Full name</label>
                  <input
                    id="fullName"
                    name="fullName"
                    type="text"
                    autoComplete="name"
                    required
                    minLength={2}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    className="field"
                    placeholder="Jane Doe"
                  />
                </div>
                <div>
                  <label className="field-label" htmlFor="email">Email address</label>
                  <input
                    id="email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="field"
                    placeholder="jane.doe@example.com"
                  />
                </div>
                <div>
                  <label className="field-label" htmlFor="password">Password</label>
                  <input
                    id="password"
                    name="password"
                    type="password"
                    autoComplete="new-password"
                    required
                    minLength={8}
                    aria-describedby="password-hint"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="field"
                  />
                  <p id="password-hint" className="mt-1.5 text-sm text-slate-500">At least 8 characters, with a letter and a digit.</p>
                </div>
              </div>

              <button type="submit" disabled={isSubmitting} className="btn btn-primary w-full">
                {isSubmitting ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" /> : 'Create account'}
              </button>

              <p className="text-center text-sm text-slate-400">
                Already have an account?{' '}
                <Link to="/login" className="font-medium text-blue-300 hover:text-blue-200">Sign in</Link>
              </p>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
