import { useEffect, useState } from "react";
import {
  Activity,
  CalendarClock,
  Film,
  ListVideo,
  PlayCircle,
  RefreshCw,
  ScrollText,
  ShieldAlert,
  Signal,
  Trash2,
  Tv,
} from "lucide-react";
import { api, buildQuery } from "../api/client";
import { useToast } from "../context/ToastContext";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  LoadingState,
  PageHeader,
  Pagination,
  SearchInput,
  Select,
} from "../components/ui";
import { eventLabel, formatDateTime, relativeTime } from "../utils";

const PAGE_SIZE = 30;

const EVENTS = [
  { value: "login", label: "Login" },
  { value: "stream", label: "Stream" },
  { value: "vod", label: "Filme" },
  { value: "episode", label: "Episódio" },
  { value: "playlist", label: "Playlist M3U" },
  { value: "epg", label: "EPG" },
  { value: "auth_failed", label: "Falha de autenticação" },
];

const EVENT_ICONS = {
  login: PlayCircle,
  stream: Signal,
  vod: Film,
  episode: Tv,
  playlist: ListVideo,
  epg: CalendarClock,
  auth_failed: ShieldAlert,
};

const EVENT_TONES = {
  login: "brand",
  stream: "violet",
  vod: "violet",
  episode: "violet",
  playlist: "amber",
  epg: "slate",
  auth_failed: "rose",
};

export default function LogsPage() {
  const { notify } = useToast();
  const [logs, setLogs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [eventFilter, setEventFilter] = useState("");
  const [successFilter, setSuccessFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cleanupOpen, setCleanupOpen] = useState(false);
  const [cleanupLoading, setCleanupLoading] = useState(false);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const query = buildQuery({
        page,
        page_size: PAGE_SIZE,
        event: eventFilter,
        success: successFilter,
        search,
      });
      const data = await api.get(`/logs${query}`);
      setLogs(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err.message || "Falha ao carregar logs.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Logs — Nexus IPTV";
    const timer = window.setTimeout(load, 250);
    return () => window.clearTimeout(timer);
  }, [page, eventFilter, successFilter, search]);

  async function handleCleanup() {
    setCleanupLoading(true);
    try {
      const result = await api.delete("/logs");
      notify(result.message || "Todos os logs foram removidos.", "success");
      setCleanupOpen(false);
      if (page > 1) {
        setPage(1);
      } else {
        await load();
      }
    } catch (err) {
      notify(err.message || "Não foi possível limpar os logs.", "error");
    } finally {
      setCleanupLoading(false);
    }
  }

  const hasFilters = Boolean(eventFilter || successFilter || search);

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Monitoramento"
        title="Logs de acesso"
        description="Auditoria de logins, downloads de playlist, consultas de EPG e solicitações de stream."
        actions={
          <>
            <Button variant="secondary" onClick={load} disabled={loading}>
              <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
              Atualizar
            </Button>
            <Button variant="danger" onClick={() => setCleanupOpen(true)}>
              <Trash2 className="h-4 w-4" />
              Limpar logs
            </Button>
          </>
        }
      />

      <Card>
        <div className="flex flex-col gap-3 border-b border-white/[0.06] p-4 lg:flex-row lg:items-center">
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
            placeholder="Buscar por usuário, IP ou canal..."
            className="w-full lg:max-w-sm"
          />
          <div className="flex flex-1 flex-wrap items-center gap-2">
            <Select
              value={eventFilter}
              onChange={(event) => {
                setEventFilter(event.target.value);
                setPage(1);
              }}
              className="w-full sm:w-48"
              aria-label="Filtrar por evento"
            >
              <option value="">Todos os eventos</option>
              {EVENTS.map((event) => (
                <option key={event.value} value={event.value}>
                  {event.label}
                </option>
              ))}
            </Select>
            <Select
              value={successFilter}
              onChange={(event) => {
                setSuccessFilter(event.target.value);
                setPage(1);
              }}
              className="w-full sm:w-40"
              aria-label="Filtrar por resultado"
            >
              <option value="">Todos os resultados</option>
              <option value="true">Sucesso</option>
              <option value="false">Falha</option>
            </Select>
            {hasFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setSearch("");
                  setEventFilter("");
                  setSuccessFilter("");
                  setPage(1);
                }}
              >
                Limpar
              </Button>
            )}
          </div>
          <Badge tone="slate">{total} evento(s)</Badge>
        </div>

        {error ? (
          <EmptyState
            icon={ScrollText}
            title="Erro ao carregar logs"
            description={error}
            action={<Button onClick={load}>Tentar novamente</Button>}
          />
        ) : loading && logs.length === 0 ? (
          <LoadingState label="Consultando logs..." />
        ) : logs.length === 0 ? (
          <EmptyState
            icon={ScrollText}
            title={hasFilters ? "Nenhum log encontrado" : "Nenhuma atividade registrada"}
            description={
              hasFilters
                ? "Ajuste os filtros para visualizar outros eventos."
                : "Os acessos dos clientes aparecerão aqui após a primeira conexão."
            }
            action={
              hasFilters ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setSearch("");
                    setEventFilter("");
                    setSuccessFilter("");
                    setPage(1);
                  }}
                >
                  Limpar filtros
                </Button>
              ) : null
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[980px] border-collapse">
                <thead>
                  <tr>
                    <th className="table-head">Quando</th>
                    <th className="table-head">Evento</th>
                    <th className="table-head">Cliente</th>
                    <th className="table-head">IP</th>
                    <th className="table-head">Canal</th>
                    <th className="table-head">Detalhe</th>
                    <th className="table-head">Resultado</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((log) => {
                    const Icon = EVENT_ICONS[log.event] || Activity;
                    return (
                      <tr key={log.id} className="transition hover:bg-white/[0.015]">
                        <td className="table-cell whitespace-nowrap">
                          <p className="text-xs text-slate-300">{formatDateTime(log.created_at)}</p>
                          <p className="text-[10px] text-slate-600">{relativeTime(log.created_at)}</p>
                        </td>
                        <td className="table-cell">
                          <Badge tone={EVENT_TONES[log.event] || "slate"}>
                            <Icon className="h-3 w-3" />
                            {eventLabel(log.event)}
                          </Badge>
                        </td>
                        <td className="table-cell">
                          <span className="font-mono text-xs text-slate-300">
                            {log.username || "—"}
                          </span>
                        </td>
                        <td className="table-cell">
                          <span className="font-mono text-[11px] text-slate-500">
                            {log.ip_address || "—"}
                          </span>
                        </td>
                        <td className="table-cell">
                          <span className="max-w-[160px] truncate text-xs text-slate-400">
                            {log.channel_name || "—"}
                          </span>
                        </td>
                        <td className="table-cell">
                          <span
                            className="block max-w-[280px] truncate text-[11px] text-slate-500"
                            title={log.detail || ""}
                          >
                            {log.detail || "—"}
                          </span>
                        </td>
                        <td className="table-cell">
                          <Badge tone={log.success ? "emerald" : "rose"}>
                            {log.success ? "Sucesso" : "Falha"}
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} />
          </>
        )}
      </Card>

      <ConfirmDialog
        open={cleanupOpen}
        onClose={() => setCleanupOpen(false)}
        onConfirm={handleCleanup}
        loading={cleanupLoading}
        title="Limpar todos os logs"
        description="Todos os registros de acesso serão removidos permanentemente, independentemente de filtros, página ou data. Esta ação não pode ser desfeita."
        confirmLabel="Limpar todos"
      />
    </div>
  );
}
