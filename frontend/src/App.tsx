import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { useAuthStore } from "./store/authStore";
import Sidebar from "./components/layout/Sidebar";
import Header from "./components/layout/Header";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Forecasts from "./pages/Forecasts";
import Drift from "./pages/Drift";
import Agents from "./pages/Agents";
import ReviewQueue from "./pages/ReviewQueue";
import Models from "./pages/Models";
import Fairness from "./pages/Fairness";
import FloatingChat from "./components/FloatingChat";

function ProtectedLayout() {
  const token = useAuthStore((s) => s.token);
  if (!token) return <Navigate to="/login" replace />;
  return (
    <div className="flex h-screen overflow-hidden" style={{ background: "#060B17" }}>
      <Sidebar />
      <div className="flex flex-col flex-1 overflow-hidden">
        <Header />
        <main className="flex-1 overflow-y-auto p-6" style={{ background: "#060B17" }}>
          <Outlet />
        </main>
      </div>
      <FloatingChat />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route element={<ProtectedLayout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/forecasts" element={<Forecasts />} />
          <Route path="/drift" element={<Drift />} />
          <Route path="/agents" element={<Agents />} />
          <Route path="/review-queue" element={<ReviewQueue />} />
          <Route path="/models" element={<Models />} />
          <Route path="/fairness" element={<Fairness />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
