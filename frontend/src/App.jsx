import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import { api } from "./api/client";
import Layout from "./components/Layout";
import { Spinner } from "./components/ui";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import ChannelsPage from "./pages/ChannelsPage";
import MediaPage from "./pages/MediaPage";
import ClientsPage from "./pages/ClientsPage";
import CategoriesPage from "./pages/CategoriesPage";
import BouquetsPage from "./pages/BouquetsPage";
import ResellersPage from "./pages/ResellersPage";
import LogsPage from "./pages/LogsPage";
import ResellerDashboardPage from "./pages/ResellerDashboardPage";
import SettingsPage from "./pages/SettingsPage";
import NotFoundPage from "./pages/NotFoundPage";

function ProtectedRoute({ role = "admin" }) {
  const { admin, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="h-7 w-7" />
      </div>
    );
  }
  if (!admin) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  if (admin.role !== role) {
    return <Navigate to={role === "admin" ? "/revenda" : "/"} replace />;
  }
  return <Outlet />;
}

function ResellerClientsPage() {
  return (
    <ClientsPage
      apiClient={api}
      basePath="/reseller/clients"
      bouquetsPath="/reseller/bouquets"
      trialPath="/reseller/clients/trial"
      title="Meus clientes"
      description="Clientes e testes criados pela sua revenda. Testes ilimitados e login limitado pela cota definida pelo administrador."
      showReseller={false}
    />
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedRoute role="admin" />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="canais" element={<ChannelsPage />} />
          <Route path="midias" element={<MediaPage />} />
          <Route path="clientes" element={<ClientsPage />} />
          <Route path="categorias" element={<CategoriesPage />} />
          <Route path="bouquets" element={<BouquetsPage />} />
          <Route path="revendas" element={<ResellersPage />} />
          <Route path="logs" element={<LogsPage />} />
          <Route path="configuracoes" element={<SettingsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Route>
      <Route element={<ProtectedRoute role="reseller" />}>
        <Route element={<Layout />}>
          <Route path="revenda" element={<ResellerDashboardPage />} />
          <Route path="revenda/clientes" element={<ResellerClientsPage />} />
          <Route path="*" element={<Navigate to="/revenda" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}
