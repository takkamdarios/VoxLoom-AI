"use client";

import { Loader } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { api, ApiError } from "@/lib/api";
import { safeNext } from "@/lib/safe-next";
import { resolveWorkspaceId } from "@/lib/workspace-storage";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const me = await api.login({ email: email.trim(), password });
      resolveWorkspaceId(me.workspaces);
      const next = safeNext(new URLSearchParams(window.location.search).get("next"));
      router.replace(next);
      router.refresh();
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 401
          ? "Invalid email or password."
          : err instanceof Error
            ? err.message
            : "Sign in failed.",
      );
      setBusy(false);
    }
  }

  return (
    <div className="vl-card p-7">
      <h1 className="text-xl font-bold tracking-tight">Sign in</h1>
      <p className="mt-1 text-sm text-muted">Welcome back to your VoxLoom workspace.</p>

      <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
        <div>
          <label htmlFor="email" className="vl-label">Email</label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            className="vl-input"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
            disabled={busy}
          />
        </div>
        <div>
          <label htmlFor="password" className="vl-label">Password</label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            className="vl-input"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            disabled={busy}
          />
        </div>

        {error && (
          <p role="alert" className="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}

        <button type="submit" className="vl-btn-primary w-full" disabled={busy || !email || !password}>
          {busy && <Loader size={16} className="animate-spin" aria-hidden="true" />}
          {busy ? "Signing in…" : "Sign in"}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        New to VoxLoom?{" "}
        <Link href="/register" className="font-semibold text-cyan hover:underline">
          Create a workspace
        </Link>
      </p>
    </div>
  );
}
