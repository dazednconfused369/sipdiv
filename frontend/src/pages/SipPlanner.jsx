import { useCallback, useEffect, useRef, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell,
} from "recharts";
import { CalendarDays, Info } from "lucide-react";
import { api } from "../lib/api";

const SIGNAL_AUTO_REFRESH_MS = 15 * 60 * 1000; // 15 min matching backend TTL

/* ─── helpers ─────────────────────────────────────────────── */
function formatINR(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 0,
  }).format(value || 0);
}

function formatLongDate(isoDate) {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString("en-IN", {
    weekday: "short", day: "numeric", month: "short", year: "numeric",
  });
}

function apiErrorMessage(error, fallback) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item) => item.msg || "Invalid input").join(" ");
  if (!error.response) return "The API server is not reachable. Start the backend and check VITE_API_BASE_URL.";
  return fallback;
}

function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}

const REGIME_STYLE = {
  Undervalued: { badge: "bg-sage/15 text-sage",  dot: "#4CAF50", label: "Undervalued — buying the dip" },
  Fair:        { badge: "bg-ink/10 text-ink/70",  dot: "#9E9E9E", label: "Fair value — no tilt" },
  Overvalued:  { badge: "bg-rust/15 text-rust",   dot: "#FF5252", label: "Overvalued — de-risking" },
};

const ALLOC_COLORS = {
  "Large Cap Equity": "#3F6B58",
  "Mid Cap Equity": "#5B8A74",
  "Small Cap Equity": "#7DAA90",
  "Debt / Bonds": "#B0A090",
  "Gold": "#D89B3C",
  "International Equity": "#7B8FA6",
  "Liquid Fund": "#9BA8B5",
};

/* ─── Live autocomplete scheme picker ────────────────────── */
function SchemeAutocomplete({ selected, onSelect }) {
  const [query, setQuery] = useState(selected?.scheme_name || "");
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const [hi, setHi] = useState(-1);
  const ref = useRef(null);
  const searchId = useRef(0);

  useEffect(() => {
    if (selected) setQuery(selected.scheme_name);
  }, [selected]);

  useEffect(() => {
    function handleOut(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false);
    }
    document.addEventListener("mousedown", handleOut);
    return () => document.removeEventListener("mousedown", handleOut);
  }, []);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const doSearch = useCallback(debounce(async (q, requestId) => {
    if (q.trim().length < 2) { setSuggestions([]); setOpen(false); setLoading(false); return; }
    setLoading(true); setError("");
    try {
      const { data } = await api.get("/api/sip/date-schemes", { params: { q: q.trim() } });
      if (requestId !== searchId.current) return;
      setSuggestions(data);
      setOpen(data.length > 0);
      if (!data.length) setError("No matching schemes found. Try a shorter scheme or fund-house name.");
    } catch (err) {
      if (requestId !== searchId.current) return;
      setError(apiErrorMessage(err, "Scheme search is temporarily unavailable. Please try again."));
      setSuggestions([]); setOpen(false);
    } finally {
      if (requestId === searchId.current) setLoading(false);
    }
  }, 380), []);

  function onChange(e) {
    const q = e.target.value;
    const requestId = ++searchId.current;
    setQuery(q); setHi(-1);
    if (selected) onSelect(null);   // clear selection when user edits
    setError("");
    if (q.trim().length < 2) { setSuggestions([]); setOpen(false); setLoading(false); }
    doSearch(q, requestId);
  }

  function pick(scheme) {
    searchId.current += 1;
    setLoading(false);
    setQuery(scheme.scheme_name);
    setSuggestions([]); setOpen(false); setError("");
    onSelect(scheme);
  }

  function onKeyDown(e) {
    if (!open || !suggestions.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setHi(i => Math.min(i + 1, suggestions.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setHi(i => Math.max(i - 1, 0)); }
    else if (e.key === "Enter")   { e.preventDefault(); pick(suggestions[Math.max(hi, 0)]); }
    else if (e.key === "Escape")  { setOpen(false); }
  }

  return (
    <div ref={ref} style={{ position: "relative" }}>
      <label htmlFor="scheme-search" className="text-xs text-ink/50 block mb-1.5">
        Mutual fund scheme
      </label>
      <div style={{ position: "relative" }}>
        <input
          id="scheme-search" type="text" autoComplete="off"
          role="combobox" aria-autocomplete="list" aria-expanded={open}
          aria-controls="scheme-search-options"
          value={query} onChange={onChange} onKeyDown={onKeyDown}
          onFocus={() => suggestions.length > 0 && setOpen(true)}
          placeholder="Type to search — e.g. Parag Parikh, Mirae, Axis…"
          className="input" style={{ paddingRight: "2.25rem" }}
        />
        {loading && (
          <span aria-label="Searching…" style={{
            position: "absolute", right: "0.75rem", top: "50%",
            transform: "translateY(-50%)",
            width: "1rem", height: "1rem", border: "2px solid #DDD6C6",
            borderTopColor: "#D89B3C", borderRadius: "50%",
            animation: "sip-spin 0.7s linear infinite", display: "inline-block",
          }} />
        )}
        {selected && !loading && (
          <span style={{
            position: "absolute", right: "0.75rem", top: "50%",
            transform: "translateY(-50%)", color: "#3F6B58", fontWeight: 700,
          }}>✓</span>
        )}
      </div>

      {error && <p className="text-xs text-rust mt-1">{error}</p>}

      {selected && (
        <div style={{
          display: "inline-flex", alignItems: "center", gap: "0.4rem",
          background: "#EDF4F0", border: "1px solid #B5D4C8", borderRadius: "4px",
          padding: "0.25rem 0.65rem", fontSize: "0.78rem", color: "#2E5444", marginTop: "6px",
        }}>
          <span style={{ color: "#3F6B58" }}>✓</span>
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {selected.scheme_name}
          </span>
          <span style={{ color: "#7A9E92", fontSize: "0.7rem", flexShrink: 0 }}>
            #{selected.scheme_code}
          </span>
        </div>
      )}

      {open && suggestions.length > 0 && (
        <ul id="scheme-search-options" role="listbox" style={{
          position: "absolute", zIndex: 50, left: 0, right: 0, top: "calc(100% + 4px)",
          background: "#fff", border: "1px solid #DDD6C6", borderRadius: "6px",
          boxShadow: "0 8px 28px rgba(16,27,51,0.13)",
          maxHeight: "280px", overflowY: "auto",
          margin: 0, padding: "4px 0", listStyle: "none",
        }}>
          {suggestions.map((s, idx) => (
            <li
              key={s.scheme_code} role="option" aria-selected={idx === hi}
              onMouseEnter={() => setHi(idx)}
              onMouseDown={() => pick(s)}
              style={{
                display: "flex", alignItems: "baseline", justifyContent: "space-between",
                gap: "0.5rem", padding: "0.55rem 1rem", cursor: "pointer",
                background: idx === hi ? "#F7F4EC" : "transparent",
                transition: "background 0.1s",
              }}
            >
              <span style={{ fontSize: "0.83rem", color: "#101B33", lineHeight: 1.35 }}>{s.scheme_name}</span>
              <span style={{ fontSize: "0.7rem", color: "#9B9087", whiteSpace: "nowrap", flexShrink: 0 }}>
                #{s.scheme_code}
              </span>
            </li>
          ))}
        </ul>
      )}

      <style>{`@keyframes sip-spin { to { transform: translateY(-50%) rotate(360deg); } }`}</style>
    </div>
  );
}

/* ─── Main page ───────────────────────────────────────────── */
export default function SipPlanner() {
  /* SIP date */
  const [selectedScheme, setSelectedScheme] = useState(null);
  const [dateForm, setDateForm] = useState({
    monthly_amount: 5000,
    investment_month: `${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, "0")}`,
  });
  const [dateResult, setDateResult] = useState(null);
  const [dateError, setDateError]   = useState("");
  const [dateLoading, setDateLoading] = useState(false);

  /* Market signal */
  const [signal, setSignal]           = useState(null);
  const [signalError, setSignalError] = useState("");
  const [signalLoading, setSignalLoading] = useState(false);
  const [refreshCountdown, setRefreshCountdown] = useState(null);
  const countdownRef = useRef(null);
  const autoRefreshTimerRef = useRef(null);

  /* Plan generator */
  const [form, setForm]         = useState({ monthly_amount: 10000, duration_years: 10, goal_name: "", dynamic: true });
  const [result, setResult]     = useState(null);
  const [planError, setPlanError] = useState("");
  const [planLoading, setPlanLoading] = useState(false);

  /* Saved plans */
  const [plans, setPlans] = useState([]);
  const [plansError, setPlansError] = useState("");
  const [deletingPlanId, setDeletingPlanId] = useState(null);

  async function loadPlans() {
    try {
      const { data } = await api.get("/api/sip/plans");
      setPlans(data);
      setPlansError("");
    } catch (err) {
      setPlansError(apiErrorMessage(err, "Saved plans could not be loaded. Check that MongoDB is running, then retry."));
    }
  }

  function startCountdown(seconds) {
    clearInterval(countdownRef.current);
    setRefreshCountdown(seconds);
    countdownRef.current = setInterval(() => {
      setRefreshCountdown((prev) => {
        if (prev === null || prev <= 1) { clearInterval(countdownRef.current); return 0; }
        return prev - 1;
      });
    }, 1000);
  }

  function loadSignal(force = false) {
    setSignalLoading(true);
    api.get("/api/sip/market-signal", { params: force ? { refresh: true } : {} })
      .then(({ data }) => {
        setSignal(data);
        setSignalError("");
        startCountdown(data.next_refresh_in_seconds ?? (15 * 60));
      })
      .catch((err) => {
        setSignal(null);
        setSignalError(apiErrorMessage(err, "Live market data is unavailable."));
      })
      .finally(() => setSignalLoading(false));
  }

  useEffect(() => {
    loadPlans();
    loadSignal();
    autoRefreshTimerRef.current = setInterval(() => loadSignal(true), SIGNAL_AUTO_REFRESH_MS);
    return () => { clearInterval(autoRefreshTimerRef.current); clearInterval(countdownRef.current); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleDeletePlan(planId) {
    setDeletingPlanId(planId);
    setPlansError("");
    try {
      await api.delete(`/api/sip/plans/${encodeURIComponent(planId)}`);
      setPlans((current) => current.filter((plan) => plan.id !== planId));
    } catch (err) {
      setPlansError(apiErrorMessage(err, "This plan could not be deleted. Please retry."));
    } finally {
      setDeletingPlanId(null);
    }
  }

  async function handleDateSubmit(e) {
    e.preventDefault();
    setDateError(""); setDateResult(null);
    if (!selectedScheme) { setDateError("Search for and select a mutual fund scheme first."); return; }
    setDateLoading(true);
    try {
      const { data } = await api.post("/api/sip/date-recommendation", {
        scheme_code: Number(selectedScheme.scheme_code),
        monthly_amount: Number(dateForm.monthly_amount),
        investment_month: dateForm.investment_month,
      });
      setDateResult(data);
    } catch (err) {
      setDateError(apiErrorMessage(err, "Could not generate a SIP date recommendation."));
    } finally { setDateLoading(false); }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setPlanError(""); setPlanLoading(true);
    try {
      const { data } = await api.post("/api/sip/plan", {
        monthly_amount: Number(form.monthly_amount),
        duration_years: Number(form.duration_years),
        goal_name: form.goal_name || null,
        dynamic: form.dynamic,
      });
      setResult(data);
      await loadPlans();
    } catch (err) {
      setPlanError(apiErrorMessage(err, "Could not generate SIP plan."));
    } finally { setPlanLoading(false); }
  }

  const growthChartData = result ? [
    { name: "Invested",         value: result.projected_invested, fill: "#B0A090" },
    { name: "Projected corpus", value: result.projected_corpus,   fill: "#3F6B58" },
  ] : [];

  return (
    <div>
      <header className="mb-8">
        <h1 className="font-display text-3xl">SIP Planner</h1>
        <p className="text-sm text-ink/50 mt-1">
          Get a suggested monthly SIP allocation based on your risk profile and goal horizon.
        </p>
      </header>

      {/* ── SIP Date Recommendation ─────────────────────────── */}
      <section className="border border-line rounded-md bg-white/70 p-6 mb-6 shadow-sm">
        <div className="flex items-start gap-3 mb-5">
          <span className="grid place-items-center w-9 h-9 rounded-sm bg-marigold/15 text-marigold shrink-0">
            <CalendarDays size={18} strokeWidth={1.75} />
          </span>
          <div>
            <h2 className="font-display text-xl leading-tight">SIP date recommendation</h2>
            <p className="text-xs text-ink/50 mt-1">
              Search any mutual fund scheme, pick the month you plan to invest, and click Recommend.
              Any scheme with recent NAV history can be scored.
            </p>
          </div>
        </div>

        <div className="mb-4">
          <SchemeAutocomplete selected={selectedScheme} onSelect={setSelectedScheme} />
        </div>

        <form onSubmit={handleDateSubmit} className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
          <div>
            <label htmlFor="date-amount" className="text-xs text-ink/50 block mb-1.5">Monthly SIP amount (₹)</label>
            <input
              id="date-amount" type="number" required min={1}
              value={dateForm.monthly_amount}
              onChange={(e) => setDateForm({ ...dateForm, monthly_amount: e.target.value })}
              className="input"
            />
          </div>
          <div>
            <label htmlFor="investment-month" className="text-xs text-ink/50 block mb-1.5">Investment month</label>
            <input
              id="investment-month" type="month" required
              value={dateForm.investment_month}
              onChange={(e) => setDateForm({ ...dateForm, investment_month: e.target.value })}
              className="input"
            />
          </div>
          <button
            type="submit"
            disabled={dateLoading || !selectedScheme}
            className="bg-marigold text-ink text-sm font-medium px-4 py-2.5 rounded-sm hover:bg-marigold-light transition-colors disabled:opacity-50"
          >
            {dateLoading ? "Calculating…" : "Recommend SIP date"}
          </button>
        </form>

        <p className="text-xs text-ink/40 mt-3">
          Scores use NAV history through the end of the previous month. SIP amount is accepted for your reference; it is not a feature the trained model uses.
        </p>

        {dateError && <p role="alert" className="text-sm text-rust mt-4">{dateError}</p>}

        {dateResult && (() => {
          const scores = dateResult.candidate_dates.map((c) => c.predicted_relative_advantage_pct);
          const maxScore = Math.max(...scores);
          const minScore = Math.min(...scores);
          // Scale each bar between the weakest and strongest of the top five, with a visible floor.
          const meterWidth = (score) => (maxScore === minScore ? 100 : 20 + 80 * ((score - minScore) / (maxScore - minScore)));
          const gain = dateResult.predicted_difference_vs_fixed_day_pct;
          return (
            <div className="mt-6 space-y-4" aria-live="polite">
              {dateResult.caveats?.length > 0 && (
                <div className="flex gap-3 rounded-sm border border-marigold/40 bg-marigold-light/25 p-4 text-xs text-ink/75">
                  <Info size={16} strokeWidth={1.75} className="text-marigold shrink-0 mt-0.5" />
                  <ul className="space-y-1.5">
                    {dateResult.caveats.map((caveat) => <li key={caveat}>{caveat}</li>)}
                  </ul>
                </div>
              )}

              <div className="relative overflow-hidden rounded-md bg-gradient-to-br from-sage to-[#2A4D3E] text-paper p-6">
                <div className="absolute -right-10 -top-10 w-40 h-40 rounded-full bg-marigold/20 blur-2xl" aria-hidden="true" />
                <p className="text-xs text-paper/70 truncate relative">
                  {dateResult.scheme_name} · {formatINR(dateResult.monthly_amount)}/month · {dateResult.investment_month}
                </p>
                <p className="text-[0.7rem] uppercase tracking-[0.16em] text-marigold-light mt-5 relative">Recommended SIP date</p>
                <p className="font-display text-4xl mt-1 relative">{formatLongDate(dateResult.recommended_date)}</p>
                <p className="text-sm text-paper/80 mt-3 relative">
                  {dateResult.recommended_day === dateResult.fixed_day
                    ? "This is the standard 5th, which the model rates best for this scheme and month."
                    : `${gain >= 0 ? "+" : ""}${gain.toFixed(4)} points of relative NAV advantage over the standard 5th.`}
                </p>
              </div>

              <div>
                <p className="text-xs text-ink/50 mb-2">Top model-ranked days, compared with the standard 5th</p>
                <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
                  {dateResult.candidate_dates.map((candidate, index) => (
                    <div
                      key={candidate.day}
                      className={`rounded-sm p-4 border transition-shadow hover:shadow-sm ${
                        index === 0 ? "border-sage/40 bg-sage/10" : "border-line bg-paper/60"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="font-medium">{formatLongDate(candidate.date)}</p>
                        {index === 0 && (
                          <span className="text-[0.65rem] uppercase tracking-wider bg-sage text-paper px-2 py-0.5 rounded-full">Top pick</span>
                        )}
                        {candidate.day === dateResult.fixed_day && index !== 0 && (
                          <span className="text-[0.65rem] uppercase tracking-wider text-ink/50 border border-line px-2 py-0.5 rounded-full">Standard</span>
                        )}
                      </div>
                      <div className="h-1.5 bg-paper-dim rounded-full overflow-hidden mt-3">
                        <div
                          className={`h-full rounded-full transition-all duration-500 ${index === 0 ? "bg-sage" : "bg-ink/30"}`}
                          style={{ width: `${meterWidth(candidate.predicted_relative_advantage_pct)}%` }}
                        />
                      </div>
                      <p className="text-xs text-ink/55 mt-2">Model score: {candidate.predicted_relative_advantage_pct.toFixed(4)}%</p>
                      <p className={`text-xs mt-1 font-tabular ${candidate.difference_vs_fixed_day_pct >= 0 ? "text-sage" : "text-rust"}`}>
                        {candidate.difference_vs_fixed_day_pct >= 0 ? "+" : ""}{candidate.difference_vs_fixed_day_pct.toFixed(4)} points vs 5th
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              <p className="text-xs text-ink/45">
                Standard 5th score: {dateResult.fixed_day_predicted_relative_advantage_pct.toFixed(4)}% · NAV data as of {dateResult.feature_data_as_of}
                {dateResult.history_observations ? ` · ${dateResult.history_observations} NAV observations` : ""}. {dateResult.note}
              </p>
            </div>
          );
        })()}
      </section>

      {/* ── Market Signal ────────────────────────────────────── */}
      <div className="border border-line rounded-md bg-white/70 shadow-sm p-5 mb-6">
        <div className="flex items-center justify-between mb-3">
          <p className="text-sm font-medium">Smart SIP market signal</p>
          <div className="flex items-center gap-3">
            {signal && refreshCountdown !== null && (
              <span className="text-[0.7rem] text-ink/40 font-tabular">
                {refreshCountdown > 0
                  ? `Refreshes in ${Math.floor(refreshCountdown / 60)}m ${String(refreshCountdown % 60).padStart(2, "0")}s`
                  : "Refreshing…"}
              </span>
            )}
            <button
              type="button"
              onClick={() => loadSignal(true)}
              disabled={signalLoading}
              className="text-xs text-sage hover:underline disabled:opacity-50 flex items-center gap-1"
              aria-label="Force refresh market signal"
            >
              {signalLoading ? (
                <span style={{
                  display: "inline-block", width: "0.75rem", height: "0.75rem",
                  border: "2px solid #DDD6C6", borderTopColor: "#3F6B58",
                  borderRadius: "50%", animation: "sip-spin 0.7s linear infinite",
                }} />
              ) : "↻"} Refresh
            </button>
          </div>
        </div>
        {signal ? (
          <div>
            <div className="flex items-start gap-4 mb-3">
              <span className={`text-xs font-medium px-2.5 py-1 rounded-full whitespace-nowrap flex items-center gap-1.5 ${REGIME_STYLE[signal.regime]?.badge || "bg-ink/10"}`}>
                <span style={{
                  display: "inline-block", width: 7, height: 7, borderRadius: "50%",
                  background: REGIME_STYLE[signal.regime]?.dot || "#9E9E9E",
                  animation: "sip-pulse 2s ease-in-out infinite", flexShrink: 0,
                }} />
                {REGIME_STYLE[signal.regime]?.label || signal.regime}
              </span>
              <div className="text-xs text-ink/50">
                <p>{signal.explanation}</p>
              </div>
            </div>
            {/* Live indicators grid */}
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2 mt-2">
              {[
                { label: "Nifty 50 Close", value: signal.index_close?.toLocaleString("en-IN"), suffix: "" },
                { label: "RSI-14", value: signal.indicators?.rsi_14, suffix: "" },
                { label: "vs 200-DMA", value: signal.indicators?.dma200_dist_pct, suffix: "%", sign: true },
                { label: "vs 50-DMA", value: signal.indicators?.dma50_dist_pct, suffix: "%", sign: true },
                { label: "Volatility 21d", value: signal.indicators?.vol_21d_annualized_pct, suffix: "%" },
                { label: "52w Drawdown", value: signal.indicators?.drawdown_from_52w_high_pct, suffix: "%", sign: true },
                { label: "Confidence", value: Math.round((signal.confidence || 0) * 100), suffix: "%" },
                { label: "Equity multiplier", value: signal.equity_multiplier, suffix: "×" },
              ].map(({ label, value, suffix, sign }) => (
                <div key={label} style={{
                  background: "#F7F4EC", border: "1px solid #E8E2D5",
                  borderRadius: "6px", padding: "0.5rem 0.75rem",
                }}>
                  <p style={{ fontSize: "0.65rem", color: "#9B9087", marginBottom: "2px" }}>{label}</p>
                  <p style={{
                    fontSize: "0.85rem", fontWeight: 600, fontVariantNumeric: "tabular-nums",
                    color: sign && value > 0 ? "#3F6B58" : sign && value < 0 ? "#C0392B" : "#101B33",
                  }}>
                    {sign && value > 0 ? "+" : ""}{value}{suffix}
                  </p>
                </div>
              ))}
            </div>
            <p className="text-[0.65rem] text-ink/35 mt-2 font-tabular">
              Data as of {signal.as_of} ·
              {signal.from_cache ? ` cached ${signal.cache_age_seconds}s ago` : " just fetched"}
            </p>
          </div>
        ) : signalError ? (
          <div className="text-xs text-ink/50">
            <p>{signalError} Plan generation can still use your risk profile and goal horizon.</p>
            <button type="button" onClick={() => loadSignal(true)} className="text-sage hover:underline mt-1">Retry live signal</button>
          </div>
        ) : (
          <p className="text-xs text-ink/40">Loading live signal…</p>
        )}
        <style>{`@keyframes sip-pulse { 0%,100%{opacity:1;transform:scale(1)} 50%{opacity:.5;transform:scale(.8)} }`}</style>
      </div>

      {/* ── Plan Generator ───────────────────────────────────── */}
      <form
        onSubmit={handleSubmit}
        className="border border-line rounded-md bg-white/70 shadow-sm p-5 mb-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end"
      >
        <div>
          <label className="text-xs text-ink/50 block mb-1.5">Goal name (optional)</label>
          <input
            value={form.goal_name}
            onChange={(e) => setForm({ ...form, goal_name: e.target.value })}
            placeholder="Retirement, House..."
            className="input"
          />
        </div>
        <div>
          <label className="text-xs text-ink/50 block mb-1.5">Monthly amount (₹)</label>
          <input
            type="number" required min={500}
            value={form.monthly_amount}
            onChange={(e) => setForm({ ...form, monthly_amount: e.target.value })}
            className="input"
          />
        </div>
        <div>
          <label className="text-xs text-ink/50 block mb-1.5">Duration (years)</label>
          <input
            type="number" required min={1} max={50}
            value={form.duration_years}
            onChange={(e) => setForm({ ...form, duration_years: e.target.value })}
            className="input"
          />
        </div>
        <button
          type="submit" disabled={planLoading}
          className="bg-marigold text-ink text-sm font-medium px-4 py-2.5 rounded-sm hover:bg-marigold-light transition-colors disabled:opacity-50"
        >
          {planLoading ? "Generating…" : "Generate plan"}
        </button>
        <label className="sm:col-span-2 lg:col-span-4 flex items-center gap-2 text-xs text-ink/60 -mt-1 cursor-pointer">
          <input
            type="checkbox" checked={form.dynamic}
            onChange={(e) => setForm({ ...form, dynamic: e.target.checked })}
          />
          Smart SIP: tilt allocation using the live market regime signal
        </label>
      </form>

      {planError && <p className="text-sm text-rust mb-6">{planError}</p>}

      {/* ── Plan Results ─────────────────────────────────────── */}
      {result && (
        <div className="grid grid-cols-2 gap-8 mb-12">
          {/* Allocation breakdown */}
          <div className="border border-line rounded-md bg-white/70 shadow-sm p-5">
            <div className="flex items-center justify-between mb-4">
              <p className="text-sm font-medium">Suggested allocation</p>
              {result.market_regime && (
                <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${REGIME_STYLE[result.market_regime]?.badge || "bg-ink/10"}`}>
                  {result.market_regime}
                </span>
              )}
            </div>
            {result.market_regime_explanation && (
              <p className="text-xs text-ink/50 mb-3 italic">{result.market_regime_explanation}</p>
            )}
            {!result.market_regime && (
              <p className="text-xs text-ink/40 mb-3">Using your risk profile and duration only — enable Smart SIP above to factor in the live market regime.</p>
            )}
            <div className="space-y-3">
              {result.allocations.map((a) => (
                <div key={a.category}>
                  <div className="flex justify-between text-sm mb-1">
                    <span>{a.category}</span>
                    <span className="font-tabular">{a.allocation_pct}% · {formatINR(a.monthly_amount)}</span>
                  </div>
                  <div className="h-1.5 bg-paper-dim rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-500"
                      style={{ width: `${a.allocation_pct}%`, background: ALLOC_COLORS[a.category] || "#3F6B58" }}
                    />
                  </div>
                  <p className="text-xs text-ink/45 mt-1">{a.rationale}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Growth chart */}
          <div className="border border-line rounded-md bg-white/70 shadow-sm p-5">
            <p className="text-sm font-medium mb-1">Projected growth</p>
            <p className="text-xs text-ink/50 mb-4">Assumed {result.assumed_annual_return_pct}% annual return</p>
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={growthChartData} barCategoryGap="40%">
                <CartesianGrid strokeDasharray="3 3" stroke="#DDD6C6" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `₹${(v / 100000).toFixed(0)}L`} />
                <Tooltip formatter={(v) => formatINR(v)} />
                <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                  {growthChartData.map((entry, i) => <Cell key={i} fill={entry.fill} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <div className="flex justify-between mt-4 pt-4 border-t border-line text-sm">
              <div>
                <p className="text-ink/50 text-xs">Total invested</p>
                <p className="font-tabular font-medium">{formatINR(result.projected_invested)}</p>
              </div>
              <div className="text-right">
                <p className="text-ink/50 text-xs">Projected corpus</p>
                <p className="font-tabular font-medium text-sage text-lg">{formatINR(result.projected_corpus)}</p>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── Saved Plans ──────────────────────────────────────── */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-display text-xl">Saved plans</h2>
        <button type="button" onClick={loadPlans} className="text-xs text-sage hover:underline">Refresh</button>
      </div>
      {plansError && <p role="alert" className="text-sm text-rust mb-4">{plansError}</p>}
      {plans.length === 0 ? (
        !plansError && <p className="text-sm text-ink/50">No saved SIP plans yet. Generate a plan above to get started.</p>
      ) : (
        <div className="border border-line rounded-sm divide-y divide-line bg-white/40">
          {plans.map((p) => (
            <div key={p.id} className="flex items-center justify-between px-5 py-4">
              <div>
                <p className="font-medium">
                  {p.goal_name || "Untitled goal"}
                  {p.market_regime && (
                    <span className={`ml-2 text-xs font-medium px-2 py-0.5 rounded-full align-middle ${REGIME_STYLE[p.market_regime]?.badge || "bg-ink/10"}`}>
                      {p.market_regime}
                    </span>
                  )}
                </p>
                <p className="text-xs text-ink/50 mt-0.5">
                  {formatINR(p.monthly_amount)}/mo · {p.duration_years} years · {p.risk_appetite} risk
                </p>
              </div>
              <div className="flex items-center gap-4">
                <p className="font-tabular font-medium text-sage">{formatINR(p.projected_corpus)}</p>
                <button
                  type="button"
                  onClick={() => handleDeletePlan(p.id)}
                  disabled={deletingPlanId === p.id}
                  aria-label={`Delete ${p.goal_name || "Untitled goal"} plan`}
                  className="text-xs text-rust hover:underline disabled:opacity-50"
                >
                  {deletingPlanId === p.id ? "Deleting…" : "Delete"}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
