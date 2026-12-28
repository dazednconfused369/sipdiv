import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { Plus, ArrowLeft, TriangleAlert, Sparkles, Info } from "lucide-react";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { api } from "../lib/api";

const COLORS = ["#101B33", "#D89B3C", "#3F6B58", "#AC4A34", "#7C6FA0", "#4E8098", "#B58900"];

function formatINR(value) {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(
    value || 0
  );
}

export default function PortfolioDetail() {
  const { id } = useParams();
  const [portfolio, setPortfolio] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [clusterAnalysis, setClusterAnalysis] = useState(null);
  const [clusterLoading, setClusterLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    ticker: "",
    asset_type: "equity",
    sector: "",
    quantity: "",
    avg_buy_price: "",
  });

  function load() {
    api.get(`/api/portfolios/${id}`).then(({ data }) => setPortfolio(data));
    api.get(`/api/diversification/${id}`).then(({ data }) => setAnalysis(data));
    setClusterLoading(true);
    api
      .get(`/api/diversification/${id}/clusters`)
      .then(({ data }) => setClusterAnalysis(data))
      .finally(() => setClusterLoading(false));
  }

  useEffect(load, [id]);

  async function handleAddHolding(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post(`/api/portfolios/${id}/holdings`, {
        holding: {
          ...form,
          quantity: Number(form.quantity),
          avg_buy_price: Number(form.avg_buy_price),
          sector: form.sector || null,
        },
      });
      setForm({ ticker: "", asset_type: "equity", sector: "", quantity: "", avg_buy_price: "" });
      setShowForm(false);
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add holding.");
    }
  }

  if (!portfolio) return <p className="text-sm text-ink/50">Loading...</p>;

  const assetClassData = Object.entries(analysis?.asset_class_breakdown || {}).map(([name, value]) => ({
    name,
    value,
  }));
  const sectorData = Object.entries(analysis?.sector_breakdown || {}).map(([name, value]) => ({ name, value }));

  return (
    <div>
      <Link to="/portfolios" className="flex items-center gap-1.5 text-sm text-ink/50 hover:text-ink mb-4">
        <ArrowLeft size={14} /> Back to portfolios
      </Link>

      <header className="flex items-center justify-between mb-8">
        <div>
          <h1 className="font-display text-3xl">{portfolio.name}</h1>
          <p className="text-sm text-ink/50 mt-1">
            {formatINR(portfolio.total_current_value)} · {portfolio.overall_returns_pct >= 0 ? "+" : ""}
            {portfolio.overall_returns_pct}% overall
          </p>
        </div>
        <button
          onClick={() => setShowForm((s) => !s)}
          className="flex items-center gap-2 bg-ink text-paper text-sm px-4 py-2.5 rounded-sm hover:bg-ink-soft transition-colors"
        >
          <Plus size={16} /> Add holding
        </button>
      </header>

      {showForm && (
        <form onSubmit={handleAddHolding} className="border border-line rounded-sm p-5 mb-8 bg-white/50 grid grid-cols-5 gap-3 items-end">
          <Field label="Ticker (NSE)">
            <input required placeholder="TCS" value={form.ticker}
              onChange={(e) => setForm({ ...form, ticker: e.target.value.toUpperCase() })}
              className="input" />
          </Field>
          <Field label="Asset type">
            <select value={form.asset_type} onChange={(e) => setForm({ ...form, asset_type: e.target.value })} className="input">
              <option value="equity">Equity</option>
              <option value="mutual_fund">Mutual Fund</option>
              <option value="etf">ETF</option>
              <option value="gold">Gold</option>
              <option value="bond">Bond</option>
              <option value="cash">Cash</option>
            </select>
          </Field>
          <Field label="Sector">
            <input placeholder="IT, Banking..." value={form.sector} onChange={(e) => setForm({ ...form, sector: e.target.value })} className="input" />
          </Field>
          <Field label="Quantity">
            <input required type="number" step="any" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} className="input" />
          </Field>
          <Field label="Avg. buy price (₹)">
            <input required type="number" step="any" value={form.avg_buy_price} onChange={(e) => setForm({ ...form, avg_buy_price: e.target.value })} className="input" />
          </Field>
          <div className="col-span-5">
            <button type="submit" className="bg-marigold text-ink text-sm font-medium px-4 py-2 rounded-sm hover:bg-marigold-light transition-colors">
              Add to portfolio
            </button>
          </div>
        </form>
      )}
      {error && <p className="text-sm text-rust mb-4">{error}</p>}

      <div className="grid grid-cols-3 gap-8 mb-10">
        <div className="col-span-2 border border-line rounded-sm bg-white/40">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-ink/50 text-xs">
                <th className="px-4 py-3 font-normal">Ticker</th>
                <th className="px-4 py-3 font-normal">Type</th>
                <th className="px-4 py-3 font-normal text-right">Qty</th>
                <th className="px-4 py-3 font-normal text-right">Current price</th>
                <th className="px-4 py-3 font-normal text-right">Value</th>
                <th className="px-4 py-3 font-normal text-right">Returns</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line font-tabular">
              {portfolio.holdings.map((h, i) => (
                <tr key={i}>
                  <td className="px-4 py-3 font-medium">{h.ticker}</td>
                  <td className="px-4 py-3 text-ink/60 capitalize">{h.asset_type.replace("_", " ")}</td>
                  <td className="px-4 py-3 text-right">{h.quantity}</td>
                  <td className="px-4 py-3 text-right">₹{h.current_price?.toFixed(2) || "—"}</td>
                  <td className="px-4 py-3 text-right">{formatINR(h.current_value)}</td>
                  <td className={`px-4 py-3 text-right ${h.returns_pct >= 0 ? "text-sage" : "text-rust"}`}>
                    {h.returns_pct >= 0 ? "+" : ""}
                    {h.returns_pct}%
                  </td>
                </tr>
              ))}
              {portfolio.holdings.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-ink/40">
                    No holdings yet. Add your first holding above.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="border border-line rounded-sm bg-white/40 p-5">
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs text-ink/50">Diversification score</p>
          </div>
          <p className="font-display text-4xl font-tabular">{analysis?.overall_score ?? "—"}<span className="text-lg text-ink/40">/100</span></p>
          <p className="text-xs text-ink/50 mt-1">Higher is better spread across sectors &amp; asset classes.</p>
        </div>
      </div>

      {analysis?.warnings?.length > 0 && (
        <div className="border border-rust/30 bg-rust-light/40 rounded-sm p-4 mb-10">
          <p className="flex items-center gap-2 text-sm font-medium text-rust mb-2">
            <TriangleAlert size={15} /> Concentration warnings
          </p>
          <ul className="text-sm text-ink/70 space-y-1 list-disc list-inside">
            {analysis.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {portfolio.holdings.length > 0 && (
        <div className="grid grid-cols-2 gap-8 mb-10">
          <ChartCard title="By asset class" data={assetClassData} />
          <ChartCard title="By sector" data={sectorData} />
        </div>
      )}

      {portfolio.holdings.length > 0 && (
        <BehavioralDiversification loading={clusterLoading} data={clusterAnalysis} ruleBasedScore={analysis?.overall_score} />
      )}
    </div>
  );
}

function BehavioralDiversification({ loading, data, ruleBasedScore }) {
  return (
    <div>
      <div className="flex items-center gap-2 mb-1">
        <Sparkles size={16} className="text-marigold" />
        <h2 className="font-display text-xl">Behavioral diversification (ML)</h2>
      </div>
      <p className="text-sm text-ink/50 mb-5">
        Clusters holdings by how their prices actually move together over the past year, instead
        of relying on declared sector labels.
      </p>

      {loading ? (
        <p className="text-sm text-ink/50">Analyzing price correlations...</p>
      ) : !data || data.status !== "ok" ? (
        <div className="border border-line rounded-sm bg-white/40 p-5 flex items-start gap-3">
          <Info size={16} className="text-ink/40 mt-0.5 shrink-0" />
          <p className="text-sm text-ink/60">
            {data?.message || "Not enough data to run correlation analysis on this portfolio yet."}
          </p>
        </div>
      ) : (
        <div>
          <div className="grid grid-cols-3 gap-8 mb-6">
            <div className="col-span-1 border border-line rounded-sm bg-white/40 p-5">
              <p className="text-xs text-ink/50 mb-2">Effective score</p>
              <p className="font-display text-4xl font-tabular">
                {data.effective_diversification_score}
                <span className="text-lg text-ink/40">/100</span>
              </p>
              {ruleBasedScore != null && (
                <p className="text-xs text-ink/45 mt-1.5">
                  vs {ruleBasedScore}/100 from labels alone
                </p>
              )}
            </div>

            <div className="col-span-2 border border-line rounded-sm bg-white/40 p-5">
              <p className="text-xs text-ink/50 mb-3">Behavioral clusters</p>
              <div className="space-y-2.5">
                {data.clusters.map((c) => (
                  <div key={c.cluster_id} className="flex items-center justify-between text-sm">
                    <div>
                      <span className="font-medium">{c.tickers.join(", ")}</span>
                      <span className="text-ink/45 text-xs ml-2">({c.sectors.join(", ")})</span>
                    </div>
                    <span className="font-tabular text-ink/70">{c.portfolio_pct}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {data.hidden_overlap_warnings.length > 0 && (
            <div className="border border-marigold/40 bg-marigold-light/20 rounded-sm p-4">
              <p className="flex items-center gap-2 text-sm font-medium text-ink mb-2">
                <TriangleAlert size={15} className="text-marigold" /> Hidden overlap detected
              </p>
              <ul className="text-sm text-ink/70 space-y-1.5 list-disc list-inside">
                {data.hidden_overlap_warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ChartCard({ title, data }) {
  return (
    <div className="border border-line rounded-sm bg-white/40 p-5">
      <p className="text-sm font-medium mb-3">{title}</p>
      <ResponsiveContainer width="100%" height={240}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={2}>
            {data.map((_, i) => (
              <Cell key={i} fill={COLORS[i % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip formatter={(v) => `${v}%`} />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

function Field({ label, children }) {
  return (
    <div>
      <label className="text-xs text-ink/50 block mb-1.5">{label}</label>
      {children}
    </div>
  );
}
