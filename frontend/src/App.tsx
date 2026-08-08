import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedLayout, { AuthLayout } from "./components/ProtectedLayout";
import Dashboard from "./pages/Dashboard";
import CashFlow from "./pages/CashFlow";
import Extract from "./pages/Extract";
import ExtractionDetail from "./pages/ExtractionDetail";
import History from "./pages/History";
import Landing from "./pages/Landing";
import Login from "./pages/Login";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<Login />} />
      </Route>
      <Route path="/app" element={<ProtectedLayout />}>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="cashflow" element={<CashFlow />} />
          <Route path="extract" element={<Extract />} />
          <Route path="history" element={<History />} />
          <Route path="extractions/:runId" element={<ExtractionDetail />} />
        </Route>
      </Route>
    </Routes>
  );
}
