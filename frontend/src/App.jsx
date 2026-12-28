import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import AppShell from "./components/AppShell";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Dashboard from "./pages/Dashboard";
import Portfolios from "./pages/Portfolios";
import PortfolioDetail from "./pages/PortfolioDetail";
import SipPlanner from "./pages/SipPlanner";
import FundOverlap from "./pages/FundOverlap";

function Protected({ children }) {
  return (
    <ProtectedRoute>
      <AppShell>{children}</AppShell>
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/" element={<Protected><Dashboard /></Protected>} />
          <Route path="/portfolios" element={<Protected><Portfolios /></Protected>} />
          <Route path="/portfolios/:id" element={<Protected><PortfolioDetail /></Protected>} />
          <Route path="/sip-planner" element={<Protected><SipPlanner /></Protected>} />
          <Route path="/fund-overlap" element={<Protected><FundOverlap /></Protected>} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
