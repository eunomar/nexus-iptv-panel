import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  CalendarClock,
  Clapperboard,
  Clock3,
  Film,
  FolderTree,
  ListVideo,
  PlayCircle,
  RadioTower,
  RefreshCw,
  ShieldAlert,
  Signal,
  Tv,
  Users,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { useToast } from "../context/ToastContext";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  LoadingState,
  PageHeader,
  Skeleton,
  StatusBadge,
} from "../components/ui";
import { daysUntil, eventLabel, formatDate, formatDateTime, relativeTime } from "../utils";

function StatCard({ icon: Icon, label, value, detail, tone = "brand", loading }) {
  const tones = {
    brand: "border-brand-400/15 bg-brand-400/10 text-brand-300",
    emerald: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
    violet: "border-violet-400/15 bg-violet-400/10 text-violet-300",
    amber: "border-amber-400/15 bg-amber-400/10 text-amber-300",
  };
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-500">{label}</p>
          {loading ? (
            <Skeleton className="mt-3 h-8 w-16" />
          ) : (
            <p className="mt-2 text-3xl font-semibold tracking-tight text-white">{value}</p>
          )}
          <p className="mt-1.5 text-xs text-slate-500">{detail}</p>
        </div>
        <div className={`rounded-xl border p-2.5 ${tones[tone] || tones.brand}`}>
          <Icon className="h-5 w-5" />
        </div>
      </div>
    </Card>
  );
}

const EVENT_ICONS = {
  login: PlayCircle,
  stream: Signal,
  vod: Film,
  episode: Tv,
  playlist: ListVideo,
  epg: CalendarClock,
  auth_failed: ShieldAlert,
};

export default function DashboardPage() {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const { notify } = useToast();

  async function load(showSpinner = true) {
    if (showSpinner) setLoading(true);
    setError("");
    try {
      const data = await api.get("/dashboard/stats");
      setStats(data);
    } catch (err) {
      setError(err.message || "Falha ao carregar o dashboard.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Dashboard — Nexus IPTV";
    load();
  }, []);

  async function refresh() {
    await load(false);
    notify("Dashboard atualizado.", "success");
  }

  if (loading && !stats) {
    return (
      <>
        <PageHeader title="Dashboard" description="Carregando visão geral da operação..." />
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((key) => (
            <Skeleton key={key} className="h-36" />
          ))}
        </div>
        <LoadingState label="Buscando métricas..." />
      </>
    );
  }

  if (error && !stats) {
    return (
      <EmptyState
        icon={ShieldAlert}
        title="Não foi possível carregar o dashboard"
        description={error}
        action={<Button onClick={() => load()}>Tentar novamente</Button>}
      />
    );
  }

  const maxCategory = Math.max(1, ...(stats?.category_breakdown || []).map((item) => item.count));
  const system = stats?.system;

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Visão geral"
        title="Dashboard"
        description="Acompanhe o catálogo, assinantes e atividade do servidor em tempo real."
        actions={
          <>
            <Button variant="secondary" size="md" onClick={refresh}>
              <RefreshCw className="h-4 w-4" />
              Atualizar
            </Button>
            <Link
              to="/canais"
              className="focus-ring inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-brand-400 px-4 text-sm font-medium text-slate-950 shadow-glow transition hover:bg-brand-300"
            >
              <Clapperboard className="h-4 w-4" />
              Novo canal
            </Link>
          </>
        }
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={RadioTower}
          label="Canais ativos"
          value={stats.channels_active}
          detail={`${stats.channels_total} cadastrados · ${stats.categories_total} categorias`}
        />
        <StatCard
          icon={Users}
          label="Clientes ativos"
          value={stats.clients_active}
          detail={`${stats.clients_total} no total · ${stats.clients_expired} expirados`}
          tone="emerald"
        />
        <StatCard
          icon={Zap}
          label="Streams (24h)"
          value={stats.streams_24h}
          detail={`${stats.logins_24h} logins nas últimas 24 h`}
          tone="violet"
        />
        <StatCard
          icon={Activity}
          label="Conexões agora"
          value={stats.connections_now}
          detail={
            system?.strict_connection_limit
              ? "Limite estrito ativo (modo proxy)"
              : "Contagem do modo proxy · redirect não rastreia"
          }
          tone="amber"
        />
      </div>

      {stats.channels_total === 0 && (
        <Card className="mt-5 flex flex-col items-start justify-between gap-4 border-brand-400/15 bg-brand-400/[0.04] p-5 sm:flex-row sm:items-center">
          <div className="flex items-start gap-3">
            <div className="rounded-xl bg-brand-400/10 p-2.5 text-brand-300">
              <Clapperboard className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-medium text-white">Comece cadastrando seu primeiro canal</p>
              <p className="mt-0.5 text-xs text-slate-400">
                Crie uma categoria, adicione o stream e depois gere as credenciais do cliente.
              </p>
            </div>
          </div>
          <Link
            to="/canais"
            className="inline-flex items-center gap-2 rounded-xl border border-brand-400/30 px-3.5 py-2 text-xs font-medium text-brand-200 transition hover:bg-brand-400/10"
          >
            Cadastrar canal
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </Card>
      )}

      <div className="mt-5 grid gap-5 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-white">Atividade recente</h2>
              <p className="mt-0.5 text-xs text-slate-500">Últimos eventos de acesso dos clientes</p>
            </div>
            <Link
              to="/logs"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-300 transition hover:text-brand-200"
            >
              Ver todos <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {stats.recent_logs.length === 0 ? (
            <EmptyState
              icon={Clock3}
              title="Nenhuma atividade ainda"
              description="Quando um cliente conectar ou baixar a playlist, os eventos aparecerão aqui."
              className="py-12"
            />
          ) : (
            <div className="divide-y divide-white/[0.05]">
              {stats.recent_logs.map((log) => {
                const Icon = EVENT_ICONS[log.event] || Activity;
                return (
                  <div key={log.id} className="flex items-center gap-3 px-5 py-3">
                    <div
                      className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                        log.success
                          ? "bg-white/[0.04] text-slate-400"
                          : "bg-rose-400/10 text-rose-300"
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm text-slate-200">
                          {log.username || "Desconhecido"}
                        </p>
                        <Badge tone={log.success ? "slate" : "rose"}>{eventLabel(log.event)}</Badge>
                        {!log.success && <span className="text-[11px] text-rose-300">falhou</span>}
                      </div>
                      <p className="truncate text-[11px] text-slate-500">
                        {log.channel_name ? `${log.channel_name} · ` : ""}
                        {log.detail || "—"}
                      </p>
                    </div>
                    <span className="shrink-0 text-[11px] text-slate-600" title={formatDateTime(log.created_at)}>
                      {relativeTime(log.created_at)}
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        <div className="space-y-5">
          <Card>
            <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-white">Catálogo por categoria</h2>
                <p className="mt-0.5 text-xs text-slate-500">Distribuição de canais</p>
              </div>
              <FolderTree className="h-4 w-4 text-slate-500" />
            </div>
            <div className="space-y-3 px-5 py-4">
              {stats.category_breakdown.length === 0 ? (
                <p className="py-4 text-center text-xs text-slate-500">Nenhuma categoria cadastrada.</p>
              ) : (
                stats.category_breakdown.map((item) => (
                  <div key={item.name}>
                    <div className="mb-1.5 flex items-center justify-between text-xs">
                      <span className="max-w-[75%] truncate text-slate-300">{item.name}</span>
                      <span className="text-slate-500">{item.count}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.05]">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-brand-400 to-indigo-400"
                        style={{ width: `${Math.max(4, (item.count / maxCategory) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))
              )}
            </div>
          </Card>

          <Card>
            <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-white">Assinaturas a vencer</h2>
                <p className="mt-0.5 text-xs text-slate-500">Próximos 7 dias</p>
              </div>
              <CalendarClock className="h-4 w-4 text-slate-500" />
            </div>
            {stats.expiring_clients.length === 0 ? (
              <p className="px-5 py-6 text-center text-xs text-slate-500">
                Nenhuma assinatura vence nos próximos 7 dias.
              </p>
            ) : (
              <div className="divide-y divide-white/[0.05]">
                {stats.expiring_clients.map((client) => (
                  <div key={client.id} className="flex items-center justify-between gap-3 px-5 py-3">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-slate-200">{client.username}</p>
                      <p className="text-[11px] text-slate-500">{formatDate(client.expires_at)}</p>
                    </div>
                    <Badge tone={daysUntil(client.expires_at) <= 2 ? "rose" : "amber"}>
                      {Math.max(0, daysUntil(client.expires_at))}d
                    </Badge>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>

      <div className="mt-5">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Resumo do servidor</h2>
            <StatusBadge status="active" />
          </div>
          <div className="mt-4 space-y-3 text-xs">
            {[
              ["Aplicação", `${system?.app_name} v${system?.version}`],
              ["Ambiente", system?.environment],
              ["Banco de dados", system?.database],
              ["Fuso horário", system?.timezone],
              ["Bouquets", stats.bouquets_total],
              ["Clientes desativados", stats.clients_disabled],
            ].map(([label, value]) => (
              <div key={label} className="flex items-center justify-between gap-3">
                <span className="text-slate-500">{label}</span>
                <span className="truncate text-right text-slate-300">{value}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
