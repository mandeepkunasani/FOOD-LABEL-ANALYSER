import { useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router-dom";
import { Logo, Spinner, ErrorBox } from "../components/ui";
import { authApi, errorMessage } from "../lib/api";
import { useAuth } from "../store/auth";

function AuthCard({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-full flex-col items-center justify-center px-4 py-12">
      <Link to="/" className="mb-8">
        <Logo />
      </Link>
      <div className="card w-full max-w-md shadow-xl animate-rise">
        <h1 className="h-display text-3xl font-extrabold">{title}</h1>
        <p className="mt-1 text-sm text-muted">{subtitle}</p>
        <div className="mt-6">{children}</div>
      </div>
    </div>
  );
}

export function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const from = (useLocation().state as { from?: string } | null)?.from ?? "/scan";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const s = await authApi.login(email, password);
      useAuth.getState().set(s.user, s.access_token, from);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Welcome back" subtitle="Sign in to see your scans and health profile.">
      <form className="space-y-4" onSubmit={submit}>
        {error && <ErrorBox message={error} />}
        <label className="block">
          <span className="label">Email</span>
          <input className="input" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
        </label>
        <label className="block">
          <span className="label">Password</span>
          <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        <button className="btn-primary w-full py-3" disabled={busy}>
          {busy && <Spinner className="h-4 w-4" />} Sign in
        </button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        New to FoodDE?{" "}
        <Link to="/register" className="font-semibold text-basil-600 hover:underline">
          Create an account
        </Link>
      </p>
    </AuthCard>
  );
}

export function Register() {
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const weak = form.password.length > 0 && (form.password.length < 8 || !/\d/.test(form.password) || !/[a-z]/i.test(form.password));

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (weak) return;
    setBusy(true);
    setError(null);
    try {
      const s = await authApi.register(form);
      useAuth.getState().set(s.user, s.access_token, "/profile?welcome=1");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard title="Create your account" subtitle="Free. Your scans and health profile stay private to you.">
      <form className="space-y-4" onSubmit={submit}>
        {error && <ErrorBox message={error} />}
        <label className="block">
          <span className="label">Full name</span>
          <input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required maxLength={100} autoFocus />
        </label>
        <label className="block">
          <span className="label">Email</span>
          <input className="input" type="email" autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </label>
        <label className="block">
          <span className="label">Password</span>
          <input className="input" type="password" autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
          <span className={`mt-1 block text-xs ${weak ? "text-tomato" : "text-muted"}`}>At least 8 characters, with a letter and a number.</span>
        </label>
        <button className="btn-primary w-full py-3" disabled={busy}>
          {busy && <Spinner className="h-4 w-4" />} Create account
        </button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">
        Already have an account?{" "}
        <Link to="/login" className="font-semibold text-basil-600 hover:underline">
          Sign in
        </Link>
      </p>
    </AuthCard>
  );
}
