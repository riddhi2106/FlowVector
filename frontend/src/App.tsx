import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedLayout, { AuthLayout } from "./components/ProtectedLayout";
import Dashboard from "./pages/Dashboard";
import History from "./pages/History";
import Login from "./pages/Login";
import Upload from "./pages/Upload";

export default function App() {
  return (
    <Routes>
      <Route element={<AuthLayout />}>
        <Route path="/login" element={<Login />} />
      </Route>
      <Route element={<ProtectedLayout />}>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="upload" element={<Upload />} />
          <Route path="history" element={<History />} />
        </Route>
      </Route>
    </Routes>
  );
}
