import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  BookOpen,
  ChevronRight,
  Clapperboard,
  FolderTree,
  LayoutDashboard,
  ListFilter,
  LogOut,
  Menu,
  RadioTower,
  ScrollText,
  Settings,
  Store,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/client";
import { Avatar, Badge, Logo } from "./ui";
import { cn } from "../utils";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/canais", label: "Canais", icon: RadioTower },
  { to: "/midias", label: "Filmes e Séries", icon: Clapperboard },
  { to: "/clientes", label: "Clientes", icon: Users },
  { to: "/categorias", label: "Categorias", icon: FolderTree },
  { to: "/bouquets", label: "Bouquets", icon: ListFilter },
  { to: "/revendas", label: "Revendas", icon: Store },
  { to: "/logs", label: "Logs de acesso", icon: ScrollText },
  { to: "/configuracoes", label: "Configurações", icon: Settings },
];

const RESELLER_NAV_ITEMS = [
  { to: "/revenda", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/revenda/clientes", label: "Meus clientes", icon: Users },
];

const PAGE_META = {
  "/": { title: "Dashboard", section: "Visão geral" },
  "/canais": { title: "Canais", section: "Conteúdo" },
  "/midias": { title: "Filmes e Séries", section: "Conteúdo" },
  "/clientes": { title: "Clientes", section: "Assinantes" },
  "/categorias": { title: "Categorias", section: "Conteúdo" },
  "/bouquets": { title: "Bouquets", section: "Conteúdo" },
  "/revendas": { title: "Revendas", section: "Gerenciamento" },
  "/revenda": { title: "Dashboard", section: "Revenda" },
  "/revenda/clientes": { title: "Meus clientes", section: "Revenda" },
  "/logs": { title: "Logs de acesso", section: "Monitoramento" },
  "/configuracoes": { title: "Configurações", section: "Sistema" },
};

function SidebarContent({ onNavigate }) {
  const { admin, logout } = useAuth();
  const isReseller = admin?.role === "reseller";
  const items = isReseller ? RESELLER_NAV_ITEMS : NAV_ITEMS;
  const [quota, setQuota] = useState(null);

  useEffect(() => {
    if (!isReseller) return undefined;
    let active = true;
    api
      .get("/reseller/overview")
      .then((data) => {
        if (active) setQuota(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [isReseller]);

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-20 items-center px-5">
        <Logo />
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-3">
        <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-600">
          {isReseller ? "Revenda" : "Gerenciamento"}
        </p>
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                "group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition",
                isActive
                  ? "bg-brand-400/10 text-brand-200 ring-1 ring-inset ring-brand-400/15"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200",
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon
                  className={cn(
                    "h-[18px] w-[18px] shrink-0 transition",
                    isActive ? "text-brand-300" : "text-slate-500 group-hover:text-slate-300",
                  )}
                />
                <span className="flex-1">{label}</span>
                {isActive && <ChevronRight className="h-3.5 w-3.5 text-brand-400/60" />}
              </>
            )}
          </NavLink>
        ))}

        <div className="pt-5">
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-600">
            Recursos
          </p>
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-slate-400 transition hover:bg-white/[0.04] hover:text-slate-200"
          >
            <BookOpen className="h-[18px] w-[18px] text-slate-500" />
            <span className="flex-1">API / Swagger</span>
            <span className="text-[10px] text-slate-600">↗</span>
          </a>
        </div>
      </nav>

      <div className="border-t border-white/[0.06] p-3">
        <div className="mb-2 flex items-center gap-2 px-2 py-1">
          <span className="relative flex h-2 w-2">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-50" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
          </span>
          <span className="text-[11px] text-slate-500">Servidor operacional</span>
        </div>
        <div className="flex items-center gap-3 rounded-xl bg-white/[0.03] p-2.5">
          <Avatar name={admin?.username || "Admin"} />
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-medium text-slate-200">
              {admin?.full_name || admin?.username || "admin"}
            </p>
            <p className="text-[10px] text-slate-500">
              {isReseller
                ? quota
                  ? `Revendedor · ${quota.login_credits} crédito(s)`
                  : `Revendedor · ${admin?.login_credits ?? 0} crédito(s)`
                : "Administrador"}
            </p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="focus-ring rounded-lg p-2 text-slate-500 transition hover:bg-rose-400/10 hover:text-rose-300"
            aria-label="Sair do painel"
            title="Sair"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const meta = PAGE_META[location.pathname] || { title: "Painel", section: "Nexus IPTV" };

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-white/[0.06] bg-slate-950/80 backdrop-blur-xl lg:block">
        <SidebarContent />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-slate-950/75 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-label="Fechar menu"
          />
          <aside className="absolute inset-y-0 left-0 w-72 border-r border-white/10 bg-slate-950 shadow-2xl animate-slide-in">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 rounded-lg p-2 text-slate-500 hover:bg-white/5 hover:text-slate-200"
              aria-label="Fechar menu"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-white/[0.06] bg-slate-950/70 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="focus-ring rounded-lg p-2 text-slate-400 transition hover:bg-white/5 hover:text-white lg:hidden"
            aria-label="Abrir menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="flex min-w-0 items-center gap-2 text-sm">
            <span className="hidden text-slate-600 sm:inline">{meta.section}</span>
            <ChevronRight className="hidden h-3.5 w-3.5 text-slate-700 sm:inline" />
            <span className="truncate font-medium text-slate-200">{meta.title}</span>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <Badge tone="emerald" className="hidden sm:inline-flex">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              Online
            </Badge>
            <a
              href="/docs"
              target="_blank"
              rel="noreferrer"
              className="hidden rounded-lg border border-white/10 px-2.5 py-1.5 text-[11px] text-slate-400 transition hover:border-white/20 hover:text-white sm:block"
            >
              API Docs
            </a>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>

        <footer className="mx-auto flex w-full max-w-[1440px] items-center justify-between px-4 pb-6 text-[11px] text-slate-600 sm:px-6 lg:px-8">
          <span className="inline-flex items-center gap-1.5">
            <Clapperboard className="h-3.5 w-3.5" />
            Nexus IPTV Panel
          </span>
          <span>O servidor não hospeda mídia · streams via proxy/redirect</span>
        </footer>
      </div>
    </div>
  );
}
