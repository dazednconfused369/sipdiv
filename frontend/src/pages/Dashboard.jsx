import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";

function formatINR(value) {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(
    value || 0
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [portfolios, setPortfolios] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get("/api/portfolios").then(({ data }) => {
      setPortfolios(data);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  const totalInvested = portfolios.reduce((sum, p) => sum + (p.total_invested || 0), 0);
  const totalCurrent = portfolios.reduce((sum, p) => sum + (p.total_current_value || 0), 0);
  const overallReturn = totalInvested > 0 ? ((totalCurrent - totalInvested) / totalInvested) * 100 : 0;

  return (
    <div>
      <header className="mb-10">
        <p className="text-sm text-ink/50">Welcome back,</p>
        <h1 className="font-display text-3xl mt-1">{user?.name}</h1>
      </header>

      <div className="grid grid-cols-3 gap-6 mb-10">
        <MetricCard label="Total invested" value={formatINR(totalInvested)} />
        <MetricCard label="Current value" value={formatINR(totalCurrent)} />
        <MetricCard
          label="Overall returns"
          value={`${overallReturn >= 0 ? "+" : ""}${overallReturn.toFixed(2)}%`}
          tone={overallReturn >= 0 ? "positive" : "negative"}
        />
      </div>

      <div className="flex items-center justify-between mb-4">
        <h2 className="font-display text-xl">Your portfolios</h2>
        <Link to="/portfolios" className="text-sm text-marigold hover:underline">
          Manage portfolios →
        </Link>
      </div>

      {loading ? (
        <p className="text-sm text-ink/50">Loading...</p>
      ) : portfolios.length === 0 ? (
        <EmptyState />
      ) : (
        <div className="border border-line rounded-sm divide-y divide-line bg-white/40">
          {portfolios.map((p) => (
            <Link
              key={p.id}
              to={`/portfolios/${p.id}`}
              className="flex items-center justify-between px-5 py-4 hover:bg-marigold-light/20 transition-colors"
            >
              <div>
                <p className="font-medium">{p.name}</p>
                <p className="text-xs text-ink/50 mt-0.5">{p.holdings.length} holdings</p>
              </div>
              <div className="text-right font-tabular">
                <p className="font-medium">{formatINR(p.total_current_value)}</p>
                <p className={`text-xs mt-0.5 ${p.overall_returns_pct >= 0 ? "text-sage" : "text-rust"}`}>
                  {p.overall_returns_pct >= 0 ? "+" : ""}
                  {p.overall_returns_pct}%
                </p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

function MetricCard({ label, value, tone }) {
  const toneClass = tone === "positive" ? "text-sage" : tone === "negative" ? "text-rust" : "text-ink";
  return (
    <div className="border border-line rounded-sm px-5 py-4 bg-white/40">
      <p className="text-xs text-ink/50 mb-2">{label}</p>
      <p className={`font-display text-2xl font-tabular ${toneClass}`}>{value}</p>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="border border-dashed border-line rounded-sm px-6 py-10 text-center">
      <p className="text-ink/60 text-sm mb-4">You haven't added a portfolio yet.</p>
      <Link
        to="/portfolios"
        className="inline-block bg-ink text-paper text-sm px-4 py-2 rounded-sm hover:bg-ink-soft transition-colors"
      >
        Create your first portfolio
      </Link>
    </div>
  );
}
