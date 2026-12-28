import { NavLink, useNavigate } from "react-router-dom";
import { LayoutGrid, Wallet, PiggyBank, GitCompare, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const navItems = [
  { to: "/", label: "Overview", icon: LayoutGrid },
  { to: "/portfolios", label: "Portfolios", icon: Wallet },
  { to: "/sip-planner", label: "SIP Planner", icon: PiggyBank },
  { to: "/fund-overlap", label: "Fund Overlap", icon: GitCompare },
];

export default function AppShell({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="min-h-screen flex bg-paper text-ink">
      <aside className="w-64 shrink-0 bg-ink text-paper flex flex-col justify-between">
        <div>
          <div className="px-6 py-7 border-b border-white/10">
            <p className="font-display text-2xl leading-none">Diversi<span className="text-marigold">fi</span></p>
            <p className="text-xs text-paper/50 mt-1 tracking-wide">Portfolio &amp; SIP Intelligence</p>
          </div>
          <nav className="px-3 py-6 flex flex-col gap-1">
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-sm text-sm transition-colors ${
                    isActive
                      ? "bg-marigold text-ink font-medium"
                      : "text-paper/70 hover:bg-white/5 hover:text-paper"
                  }`
                }
              >
                <Icon size={17} strokeWidth={1.75} />
                {label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="px-6 py-5 border-t border-white/10">
          <p className="text-sm font-medium truncate">{user?.name}</p>
          <p className="text-xs text-paper/50 truncate mb-3">{user?.email}</p>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 text-xs text-paper/60 hover:text-marigold transition-colors"
          >
            <LogOut size={14} /> Sign out
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto">
        <div className="max-w-6xl mx-auto px-8 py-10">{children}</div>
      </main>
    </div>
  );
}
