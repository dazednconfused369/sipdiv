import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { api } from "../lib/api";

export default function Portfolios() {
  const [portfolios, setPortfolios] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  function load() {
    api.get("/api/portfolios").then(({ data }) => {
      setPortfolios(data);
      setLoading(false);
    });
  }

  useEffect(load, []);

  async function handleCreate(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/portfolios", { name, holdings: [] });
      setName("");
      setShowForm(false);
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create portfolio.");
    }
  }

  return (
    <div>
      <header className="flex items-center justify-between mb-8">
        <h1 className="font-display text-3xl">Portfolios</h1>
        <button
          onClick={() => setShowForm((s) => !s)}
          className="flex items-center gap-2 bg-ink text-paper text-sm px-4 py-2.5 rounded-sm hover:bg-ink-soft transition-colors"
        >
          <Plus size={16} /> New portfolio
        </button>
      </header>

      {showForm && (
        <form onSubmit={handleCreate} className="border border-line rounded-sm p-5 mb-8 bg-white/50 flex gap-3 items-end">
          <div className="flex-1">
            <label className="text-xs text-ink/50 block mb-1.5">Portfolio name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Long-term Equity, Retirement Fund"
              className="w-full border border-line rounded-sm px-3 py-2 text-sm outline-none focus:border-marigold bg-white"
            />
          </div>
          <button type="submit" className="bg-marigold text-ink text-sm font-medium px-4 py-2 rounded-sm hover:bg-marigold-light transition-colors">
            Create
          </button>
        </form>
      )}
      {error && <p className="text-sm text-rust mb-4">{error}</p>}

      {loading ? (
        <p className="text-sm text-ink/50">Loading...</p>
      ) : portfolios.length === 0 ? (
        <p className="text-sm text-ink/50">No portfolios yet. Create one to get started.</p>
      ) : (
        <div className="grid grid-cols-2 gap-5">
          {portfolios.map((p) => (
            <Link
              key={p.id}
              to={`/portfolios/${p.id}`}
              className="border border-line rounded-sm p-5 bg-white/40 hover:border-marigold transition-colors"
            >
              <p className="font-medium mb-1">{p.name}</p>
              <p className="text-xs text-ink/50">{p.holdings.length} holdings</p>
              <p className="font-display text-xl mt-3 font-tabular">
                ₹{Math.round(p.total_current_value || 0).toLocaleString("en-IN")}
              </p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
