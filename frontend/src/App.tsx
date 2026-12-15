import { lazy, Suspense, useEffect, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Shell } from "./components/Shell";
import { Spinner } from "./components/ui";
import { refreshSession } from "./lib/api";
import { useAuth } from "./store/auth";
import { Landing } from "./pages/Landing";
import { Login, Register } from "./pages/Auth";
import { ScanPage } from "./pages/Scan";
import { ResultPage } from "./pages/Result";
import { HistoryPage } from "./pages/History";
import { ComparePage } from "./pages/Compare";
const InsightsPage = lazy(() => import("./pages/Insights").then((m) => ({ default: m.InsightsPage })));
import { ProfilePage } from "./pages/Profile";

function Loader() {
  return <div className="flex min-h-[60vh] items-center justify-center"><Spinner className="h-6 w-6 text-basil-600" /></div>;
}

function Private({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const loc = useLocation();
  if (status === "loading") return <Loader />;
  if (status === "out") return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />;
  return <>{children}</>;
}

function Public({ children }: { children: ReactNode }) {
  const status = useAuth((s) => s.status);
  const next = useAuth((s) => s.next);
  if (status === "loading") return <Loader />;
  if (status === "in") return <Navigate to={next ?? "/scan"} replace />;
  return <>{children}</>;
}

export default function App() {
  useEffect(() => {
    void refreshSession(); // silent sign-in from the httpOnly refresh cookie
  }, []);
  return (
    <Routes>
      <Route path="/" element={<Public><Landing /></Public>} />
      <Route path="/login" element={<Public><Login /></Public>} />
      <Route path="/register" element={<Public><Register /></Public>} />
      <Route element={<Private><Shell /></Private>}>
        <Route path="/scan" element={<ScanPage />} />
        <Route path="/scans/:id" element={<ResultPage />} />
        <Route path="/history" element={<HistoryPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/insights" element={<Suspense fallback={<Loader />}><InsightsPage /></Suspense>} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
