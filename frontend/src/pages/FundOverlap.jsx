import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
  LabelList,
} from "recharts";
import { api } from "../lib/api";

const SEGMENT_COLORS = {
  fund1_unique_pct: "#3F6B58", // sage
  common_pct_fund1: "#D89B3C", // marigold
  common_pct_fund2: "#F0C888", // marigold-light
  fund2_unique_pct: "#AC4A34", // rust
};

function pctLabel(value) {
  return `${value}%`;
}

export default function FundOverlap() {
  const [categories, setCategories] = useState([]);
  const [category, setCategory] = useState("");
  const [funds, setFunds] = useState([]);
  const [fund1Id, setFund1Id] = useState("");
  const [fund2Id, setFund2Id] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.get("/api/funds/categories").then(({ data }) => setCategories(data));
  }, []);

  useEffect(() => {
    setFund1Id("");
    setFund2Id("");
    setResult(null);
    if (!category) {
      setFunds([]);
      return;
    }
    api.get("/api/funds", { params: { category } }).then(({ data }) => setFunds(data));
  }, [category]);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!fund1Id || !fund2Id) {
      setError("Select both Fund 1 and Fund 2.");
      return;
    }
    if (fund1Id === fund2Id) {
      setError("Select two different funds to compare.");
      return;
    }
    setLoading(true);
    try {
      const { data } = await api.get("/api/funds/overlap", {
        params: { fund1_id: fund1Id, fund2_id: fund2Id },
      });
      setResult(data);
    } catch (err) {
      setResult(null);
      setError(err.response?.data?.detail || "Could not compute overlap.");
    } finally {
      setLoading(false);
    }
  }

  const chartData = result
    ? [
        {
          name: `${result.fund1_name} vs ${result.fund2_name}`,
          fund1_unique_pct: result.fund1_unique_pct,
          common_pct_fund1: result.common_pct_fund1,
          common_pct_fund2: result.common_pct_fund2,
          fund2_unique_pct: result.fund2_unique_pct,
        },
      ]
    : [];

  return (
    <div>
      <header className="mb-8">
        <h1 className="font-display text-3xl">Fund Overlap</h1>
        <p className="text-sm text-ink/50 mt-1">
          Compare two funds in the same category to see how much of their portfolios overlap.
        </p>
      </header>

      <form
        onSubmit={handleSubmit}
        className="border border-line rounded-sm bg-white/40 p-5 mb-8 grid grid-cols-4 gap-4 items-end"
      >
        <div>
          <label className="text-xs text-ink/50 block mb-1.5">Category</label>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="input">
            <option value="">Select category…</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-xs text-ink/50 block mb-1.5">Fund 1</label>
          <select
            value={fund1Id}
            onChange={(e) => setFund1Id(e.target.value)}
            disabled={!category}
            className="input"
          >
            <option value="">Select fund…</option>
            {funds.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-xs text-ink/50 block mb-1.5">Fund 2</label>
          <select
            value={fund2Id}
            onChange={(e) => setFund2Id(e.target.value)}
            disabled={!category}
            className="input"
          >
            <option value="">Select fund…</option>
            {funds.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </div>
        <button
          type="submit"
          disabled={loading}
          className="bg-marigold text-ink text-sm font-medium px-4 py-2.5 rounded-sm hover:bg-marigold-light transition-colors disabled:opacity-50"
        >
          {loading ? "Comparing…" : "Compare"}
        </button>
      </form>
      {error && <p className="text-sm text-rust mb-6 -mt-4">{error}</p>}

      {result && (
        <>
          <div className="border border-line rounded-sm bg-white/40 p-5 mb-10">
            <div className="flex items-center justify-between mb-1">
              <p className="text-sm font-medium">Portfolio overlap</p>
              <p className="text-xs text-ink/50">as of {result.as_of_date}</p>
            </div>
            <p className="text-xs text-ink/50 mb-4">
              <span className="font-tabular font-medium text-ink">{result.total_overlap_pct}%</span> of each
              fund's portfolio weight is held in common stocks.
            </p>
            <ResponsiveContainer width="100%" height={140}>
              <BarChart data={chartData} layout="vertical" margin={{ left: 8, right: 24 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#DDD6C6" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} tickFormatter={pctLabel} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={0} tick={false} axisLine={false} />
                <Tooltip formatter={(v) => `${v}%`} />
                <Legend
                  formatter={(value) => {
                    const labels = {
                      fund1_unique_pct: `${result.fund1_name} only`,
                      common_pct_fund1: `Common (in ${result.fund1_name})`,
                      common_pct_fund2: `Common (in ${result.fund2_name})`,
                      fund2_unique_pct: `${result.fund2_name} only`,
                    };
                    return <span className="text-xs">{labels[value]}</span>;
                  }}
                />
                <Bar dataKey="fund1_unique_pct" stackId="overlap" fill={SEGMENT_COLORS.fund1_unique_pct} radius={[3, 0, 0, 3]}>
                  <LabelList dataKey="fund1_unique_pct" position="center" formatter={pctLabel} fill="#F7F4EC" fontSize={11} />
                </Bar>
                <Bar dataKey="common_pct_fund1" stackId="overlap" fill={SEGMENT_COLORS.common_pct_fund1}>
                  <LabelList dataKey="common_pct_fund1" position="center" formatter={pctLabel} fill="#101B33" fontSize={11} />
                </Bar>
                <Bar dataKey="common_pct_fund2" stackId="overlap" fill={SEGMENT_COLORS.common_pct_fund2}>
                  <LabelList dataKey="common_pct_fund2" position="center" formatter={pctLabel} fill="#101B33" fontSize={11} />
                </Bar>
                <Bar dataKey="fund2_unique_pct" stackId="overlap" fill={SEGMENT_COLORS.fund2_unique_pct} radius={[0, 3, 3, 0]}>
                  <LabelList dataKey="fund2_unique_pct" position="center" formatter={pctLabel} fill="#F7F4EC" fontSize={11} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <h2 className="font-display text-xl mb-4">Overlapping stocks</h2>
          {result.overlapping_stocks.length === 0 ? (
            <p className="text-sm text-ink/50">No common stocks found between these two funds.</p>
          ) : (
            <div className="border border-line rounded-sm bg-white/40 overflow-hidden">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-xs text-ink/50">
                    <th className="px-5 py-3 font-medium">Stock</th>
                    <th className="px-5 py-3 font-medium">Ticker</th>
                    <th className="px-5 py-3 font-medium text-right">{result.fund1_name}</th>
                    <th className="px-5 py-3 font-medium text-right">{result.fund2_name}</th>
                    <th className="px-5 py-3 font-medium text-right">Overlap</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {result.overlapping_stocks.map((row) => (
                    <tr key={row.stock_name}>
                      <td className="px-5 py-3">{row.stock_name}</td>
                      <td className="px-5 py-3 text-ink/50">{row.ticker || "—"}</td>
                      <td className="px-5 py-3 text-right font-tabular">{row.fund1_weight}%</td>
                      <td className="px-5 py-3 text-right font-tabular">{row.fund2_weight}%</td>
                      <td className="px-5 py-3 text-right font-tabular font-medium text-sage">
                        {row.overlap_weight}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
