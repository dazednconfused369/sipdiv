import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { login, loading } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    const result = await login(email, password);
    if (result.success) {
      navigate("/");
    } else {
      setError(result.error);
    }
  }

  return (
    <div className="min-h-screen bg-ink text-paper flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-10 text-center">
          <p className="font-display text-3xl">Diversi<span className="text-marigold">fi</span></p>
          <p className="text-paper/50 text-sm mt-2">Sign in to manage your investments</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-ink-soft border border-white/10 rounded-sm p-7 flex flex-col gap-4">
          {error && (
            <p className="text-sm bg-rust/20 text-rust-light border border-rust/40 rounded-sm px-3 py-2">{error}</p>
          )}
          <div>
            <label className="text-xs text-paper/60 block mb-1.5">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm text-paper focus:border-marigold outline-none"
              placeholder="you@example.com"
            />
          </div>
          <div>
            <label className="text-xs text-paper/60 block mb-1.5">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm text-paper focus:border-marigold outline-none"
              placeholder="••••••••"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="mt-2 bg-marigold text-ink font-medium rounded-sm py-2.5 text-sm hover:bg-marigold-light transition-colors disabled:opacity-60"
          >
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <p className="text-center text-sm text-paper/50 mt-6">
          New here?{" "}
          <Link to="/signup" className="text-marigold hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
