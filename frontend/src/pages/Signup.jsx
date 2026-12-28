import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Signup() {
  const { signup, loading } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    age: "",
    monthly_income: "",
    risk_appetite: "moderate",
  });
  const [error, setError] = useState("");

  function update(field, value) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    const payload = {
      ...form,
      age: form.age ? Number(form.age) : null,
      monthly_income: form.monthly_income ? Number(form.monthly_income) : null,
    };
    const result = await signup(payload);
    if (result.success) {
      navigate("/");
    } else {
      setError(result.error);
    }
  }

  return (
    <div className="min-h-screen bg-ink text-paper flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <p className="font-display text-3xl">Diversi<span className="text-marigold">fi</span></p>
          <p className="text-paper/50 text-sm mt-2">Create your account to get started</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-ink-soft border border-white/10 rounded-sm p-7 flex flex-col gap-4">
          {error && (
            <p className="text-sm bg-rust/20 text-rust-light border border-rust/40 rounded-sm px-3 py-2">{error}</p>
          )}
          <div>
            <label className="text-xs text-paper/60 block mb-1.5">Full name</label>
            <input
              required
              value={form.name}
              onChange={(e) => update("name", e.target.value)}
              className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm focus:border-marigold outline-none"
            />
          </div>
          <div>
            <label className="text-xs text-paper/60 block mb-1.5">Email</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => update("email", e.target.value)}
              className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm focus:border-marigold outline-none"
            />
          </div>
          <div>
            <label className="text-xs text-paper/60 block mb-1.5">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={form.password}
              onChange={(e) => update("password", e.target.value)}
              className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm focus:border-marigold outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-paper/60 block mb-1.5">Age</label>
              <input
                type="number"
                min={18}
                max={100}
                value={form.age}
                onChange={(e) => update("age", e.target.value)}
                className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm focus:border-marigold outline-none"
              />
            </div>
            <div>
              <label className="text-xs text-paper/60 block mb-1.5">Monthly income (₹)</label>
              <input
                type="number"
                min={0}
                value={form.monthly_income}
                onChange={(e) => update("monthly_income", e.target.value)}
                className="w-full bg-ink border border-white/15 rounded-sm px-3 py-2.5 text-sm focus:border-marigold outline-none"
              />
            </div>
          </div>
          <div>
            <label className="text-xs text-paper/60 block mb-1.5">Risk appetite</label>
            <div className="grid grid-cols-3 gap-2">
              {["low", "moderate", "high"].map((level) => (
                <button
                  type="button"
                  key={level}
                  onClick={() => update("risk_appetite", level)}
                  className={`py-2 rounded-sm text-sm capitalize border transition-colors ${
                    form.risk_appetite === level
                      ? "bg-marigold text-ink border-marigold font-medium"
                      : "border-white/15 text-paper/70 hover:border-white/30"
                  }`}
                >
                  {level}
                </button>
              ))}
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="mt-2 bg-marigold text-ink font-medium rounded-sm py-2.5 text-sm hover:bg-marigold-light transition-colors disabled:opacity-60"
          >
            {loading ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="text-center text-sm text-paper/50 mt-6">
          Already have an account?{" "}
          <Link to="/login" className="text-marigold hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
