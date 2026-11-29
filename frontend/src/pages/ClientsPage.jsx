import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CalendarPlus,
  Check,
  KeyRound,
  Link2,
  Loader2,
  MessageCircle,
  Pencil,
  Plus,
  RefreshCw,
  SearchX,
  Timer,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { api, buildQuery } from "../api/client";
import { useToast } from "../context/ToastContext";
import {
  Avatar,
  Badge,
  Button,
  Card,
  ConfirmDialog,
  CopyButton,
  EmptyState,
  Field,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Pagination,
  SearchInput,
  Select,
  StatusBadge,
  Textarea,
  Toggle,
} from "../components/ui";
import {
  buildClientMessage,
  cn,
  dateInputToIso,
  daysUntil,
  formatDate,
  formatDateTime,
  generatePassword,
  generateUsername,
  relativeTime,
  toDateInput,
} from "../utils";

const PAGE_SIZE = 20;

function defaultExpiry() {
  return toDateInput(new Date(Date.now() + 30 * 86_400_000));
}

function ClientForm({
  open,
  onClose,
  client,
  bouquets,
  onSaved,
  onCreated,
  apiClient = api,
  basePath = "/clients",
}) {
  const { notify } = useToast();
  const [form, setForm] = useState({
    full_name: "",
    username: "",
    password: "",
    email: "",
    expires_at: defaultExpiry(),
    max_connections: 1,
    is_active: true,
    bouquet_ids: [],
    notes: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      full_name: client?.full_name || "",
      username: client?.username || generateUsername(),
      password: client ? "" : generatePassword(),
      email: client?.email || "",
      expires_at: client ? toDateInput(client.expires_at) : defaultExpiry(),
      max_connections: client?.max_connections ?? 1,
      is_active: client?.is_active ?? true,
      bouquet_ids: client?.bouquets?.map((bouquet) => bouquet.id) || [],
      notes: client?.notes || "",
    });
  }, [open, client]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function toggleBouquet(bouquetId) {
    setForm((current) => ({
      ...current,
      bouquet_ids: current.bouquet_ids.includes(bouquetId)
        ? current.bouquet_ids.filter((id) => id !== bouquetId)
        : [...current.bouquet_ids, bouquetId],
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!/^[A-Za-z0-9_.-]{3,32}$/.test(form.username.trim())) {
      setError("Usuário inválido. Use 3-32 caracteres: letras, números, ponto, hífen ou _.");
      return;
    }
    if (!client && form.password.length < 4) {
      setError("A senha deve ter pelo menos 4 caracteres.");
      return;
    }
    if (client && form.password && form.password.length < 4) {
      setError("A nova senha deve ter pelo menos 4 caracteres.");
      return;
    }
    if (!form.expires_at) {
      setError("Informe a data de expiração.");
      return;
    }

    setSaving(true);
    const payload = {
      username: form.username.trim(),
      full_name: form.full_name.trim() || null,
      email: form.email.trim() || null,
      expires_at: dateInputToIso(form.expires_at),
      max_connections: Number(form.max_connections) || 1,
      is_active: form.is_active,
      bouquet_ids: form.bouquet_ids,
      notes: form.notes.trim() || null,
    };
    if (form.password) payload.password = form.password;

    try {
      let saved;
      if (client) {
        saved = await apiClient.patch(`${basePath}/${client.id}`, payload);
        notify("Cliente atualizado.", "success");
      } else {
        saved = await apiClient.post(basePath, payload);
        notify("Cliente criado. As credenciais estão prontas.", "success");
      }
      onSaved(saved);
      onClose();
      if (!client && onCreated) onCreated(saved);
    } catch (err) {
      setError(err.message || "Não foi possível salvar o cliente.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={client ? "Editar cliente" : "Novo cliente"}
      description="Gere credenciais Xtream, defina vencimento, conexões simultâneas e o bouquet permitido."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="client-form" loading={saving}>
            {client ? "Salvar alterações" : "Criar cliente"}
          </Button>
        </>
      }
    >
      <form id="client-form" onSubmit={handleSubmit} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nome completo" hint="Opcional, apenas para identificação interna.">
            <Input
              value={form.full_name}
              onChange={(event) => update("full_name", event.target.value)}
              placeholder="João da Silva"
              maxLength={160}
            />
          </Field>
          <Field label="E-mail" hint="Opcional.">
            <Input
              type="email"
              value={form.email}
              onChange={(event) => update("email", event.target.value)}
              placeholder="cliente@exemplo.com"
              maxLength={160}
            />
          </Field>
        </div>

        <div className="rounded-xl border border-white/[0.06] bg-slate-950/30 p-4">
          <div className="mb-3 flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-brand-300" />
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Credenciais Xtream
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Usuário" required>
              <div className="flex gap-2">
                <Input
                  value={form.username}
                  onChange={(event) => update("username", event.target.value)}
                  placeholder="cliente01"
                  maxLength={32}
                  required
                />
                <Button
                  variant="secondary"
                  size="icon"
                  onClick={() => update("username", generateUsername())}
                  title="Gerar usuário"
                  aria-label="Gerar usuário"
                >
                  <RefreshCw className="h-4 w-4" />
                </Button>
              </div>
            </Field>
            <Field
              label={client ? "Nova senha" : "Senha"}
              hint={client ? "Deixe em branco para manter a senha atual." : "Mínimo de 4 caracteres."}
              required={!client}
            >
              <div className="flex gap-2">
                <Input
                  value={form.password}
                  onChange={(event) => update("password", event.target.value)}
                  placeholder={client ? "•••••••• (manter)" : "Senha de acesso"}
                  autoComplete="new-password"
                  maxLength={64}
                  required={!client}
                />
                <Button
                  variant="secondary"
                  size="icon"
                  onClick={() => update("password", generatePassword())}
                  title="Gerar senha"
                  aria-label="Gerar senha"
                >
                  <RefreshCw className="h-4 w-4" />
                </Button>
              </div>
            </Field>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Vencimento" required>
            <Input
              type="date"
              value={form.expires_at}
              onChange={(event) => update("expires_at", event.target.value)}
              required
            />
          </Field>
          <Field label="Conexões simultâneas" hint="1 a 100.">
            <Input
              type="number"
              min="1"
              max="100"
              value={form.max_connections}
              onChange={(event) => update("max_connections", event.target.value)}
            />
          </Field>
          <div className="flex items-end pb-1">
            <label className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3">
              <Toggle
                checked={form.is_active}
                onChange={(value) => update("is_active", value)}
                label="Cliente ativo"
              />
              <span>
                <span className="block text-sm text-slate-200">Ativo</span>
                <span className="block text-[11px] text-slate-500">Login liberado</span>
              </span>
            </label>
          </div>
        </div>

        <div>
          <div className="mb-2 flex items-center justify-between">
            <p className="field-label mb-0">Bouquets / controle de acesso</p>
            <Badge tone="brand">{form.bouquet_ids.length} selecionado(s)</Badge>
          </div>
          {bouquets.length === 0 ? (
            <div className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3.5 py-3 text-xs text-amber-200">
              Nenhum bouquet cadastrado. Sem bouquet, o cliente terá acesso a todas as categorias
              ativas.
              {basePath === "/clients" && (
                <>
                  {" "}
                  <Link to="/bouquets" className="underline underline-offset-2">
                    Criar bouquet
                  </Link>
                  .
                </>
              )}
            </div>
          ) : (
            <div className="grid max-h-48 gap-2 overflow-y-auto rounded-xl border border-white/[0.06] bg-slate-950/30 p-2 sm:grid-cols-2">
              {bouquets.map((bouquet) => {
                const selected = form.bouquet_ids.includes(bouquet.id);
                return (
                  <button
                    type="button"
                    key={bouquet.id}
                    onClick={() => toggleBouquet(bouquet.id)}
                    className={cn(
                      "flex items-center gap-2.5 rounded-lg border px-3 py-2 text-left text-sm transition",
                      selected
                        ? "border-brand-400/25 bg-brand-400/10 text-brand-100"
                        : "border-transparent bg-white/[0.02] text-slate-300 hover:bg-white/[0.05]",
                    )}
                  >
                    <span
                      className={cn(
                        "flex h-4 w-4 items-center justify-center rounded border",
                        selected
                          ? "border-brand-300 bg-brand-400 text-slate-950"
                          : "border-slate-600",
                      )}
                    >
                      {selected && <Check className="h-3 w-3" />}
                    </span>
                    <span className="min-w-0 flex-1 truncate">{bouquet.name}</span>
                    {!bouquet.is_active && <span className="text-[10px] text-slate-500">inativo</span>}
                  </button>
                );
              })}
            </div>
          )}
          <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
            Sem bouquets = acesso total às categorias ativas. Com bouquets = somente as categorias
            liberadas por eles.
          </p>
        </div>

        <Field label="Observações internas">
          <Textarea
            value={form.notes}
            onChange={(event) => update("notes", event.target.value)}
            placeholder="Ex.: contato via WhatsApp, forma de pagamento..."
            maxLength={2000}
          />
        </Field>

        {error && (
          <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3.5 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}
      </form>
    </Modal>
  );
}

function TrialModal({
  open,
  onClose,
  bouquets,
  onCreated,
  apiClient = api,
  trialPath = "/clients/trial",
}) {
  const { notify } = useToast();
  const [hours, setHours] = useState("2");
  const [bouquetIds, setBouquetIds] = useState([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setHours("2");
    setBouquetIds([]);
    setError("");
  }, [open]);

  function toggleBouquet(bouquetId) {
    setBouquetIds((current) =>
      current.includes(bouquetId)
        ? current.filter((id) => id !== bouquetId)
        : [...current, bouquetId],
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    const minutes = Math.round((Number(hours) || 0) * 60);
    if (minutes < 5 || minutes > 360) {
      setError("O teste deve ter entre 5 minutos e 6 horas.");
      return;
    }
    setSaving(true);
    try {
      const trial = await apiClient.post(trialPath, {
        duration_minutes: minutes,
        bouquet_ids: bouquetIds,
      });
      notify(`Teste criado para ${trial.username}. Válido por ${minutes} minutos.`, "success");
      onCreated(trial);
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível criar o teste.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Criar cliente de teste"
      description="Gera usuário e senha automaticamente. A validade máxima é de 6 horas."
      size="md"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="trial-form" loading={saving}>
            Criar teste
          </Button>
        </>
      }
    >
      <form id="trial-form" onSubmit={handleSubmit} className="space-y-5">
        <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] p-4">
          <div className="flex items-start gap-3">
            <Timer className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" />
            <div>
              <p className="text-sm font-medium text-amber-100">Acesso temporário</p>
              <p className="mt-1 text-[11px] leading-relaxed text-amber-100/70">
                O teste é criado ativo, com 1 conexão simultânea e credenciais geradas pelo sistema.
                Você poderá copiar e enviar os dados logo após a criação.
              </p>
            </div>
          </div>
        </div>

        <Field
          label="Duração do teste (horas)"
          required
          hint="Escolha entre 0,5 e 6 horas. O limite é aplicado também no servidor."
        >
          <div className="flex flex-wrap items-end gap-2">
            <Input
              type="number"
              min="0.5"
              max="6"
              step="0.5"
              value={hours}
              onChange={(event) => setHours(event.target.value)}
              className="max-w-32"
              required
            />
            {["1", "2", "6"].map((preset) => (
              <Button
                key={preset}
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => setHours(preset)}
              >
                {preset}h
              </Button>
            ))}
          </div>
        </Field>

        <div>
          <p className="field-label">Bouquets do teste</p>
          {bouquets.length === 0 ? (
            <div className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3.5 py-3 text-xs text-amber-200">
              Nenhum bouquet cadastrado. Sem bouquet, o teste terá acesso a todas as categorias
              ativas.
            </div>
          ) : (
            <div className="grid max-h-44 gap-2 overflow-y-auto rounded-xl border border-white/[0.06] bg-slate-950/30 p-2 sm:grid-cols-2">
              {bouquets.map((bouquet) => {
                const selected = bouquetIds.includes(bouquet.id);
                return (
                  <button
                    type="button"
                    key={bouquet.id}
                    onClick={() => toggleBouquet(bouquet.id)}
                    className={cn(
                      "flex items-center gap-2.5 rounded-lg border px-3 py-2 text-left text-sm transition",
                      selected
                        ? "border-brand-400/25 bg-brand-400/10 text-brand-100"
                        : "border-transparent bg-white/[0.02] text-slate-300 hover:bg-white/[0.05]",
                    )}
                  >
                    <span
                      className={cn(
                        "flex h-4 w-4 items-center justify-center rounded border",
                        selected
                          ? "border-brand-300 bg-brand-400 text-slate-950"
                          : "border-slate-600",
                      )}
                    >
                      {selected && <Check className="h-3 w-3" />}
                    </span>
                    <span className="min-w-0 flex-1 truncate">{bouquet.name}</span>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {error && (
          <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}
      </form>
    </Modal>
  );
}

function LinksModal({ open, onClose, client, apiClient = api, basePath = "/clients" }) {
  const [links, setLinks] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || !client) return;
    let active = true;
    setLoading(true);
    setError("");
    setLinks(null);
    apiClient
      .get(`${basePath}/${client.id}/links`)
      .then((data) => {
        if (active) setLinks(data);
      })
      .catch((err) => {
        if (active) setError(err.message || "Não foi possível gerar os links.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [open, client, apiClient, basePath]);

  const clientMessage =
    links && client ? buildClientMessage({ client, links }) : "";
  const whatsappUrl = clientMessage
    ? `https://wa.me/?text=${encodeURIComponent(clientMessage)}`
    : "";

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Credenciais de acesso"
      description={client ? `Links prontos para ${client.username}` : ""}
      size="lg"
      footer={
        <Button variant="secondary" onClick={onClose}>
          Fechar
        </Button>
      }
    >
      {loading ? (
        <LoadingState label="Gerando links..." />
      ) : error ? (
        <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-white/[0.06] bg-slate-950/40 p-3.5">
              <p className="text-[10px] uppercase tracking-wider text-slate-500">Servidor</p>
              <p className="mt-1 truncate font-mono text-xs text-slate-200">{links?.server_url}</p>
            </div>
            <div className="rounded-xl border border-white/[0.06] bg-slate-950/40 p-3.5">
              <p className="text-[10px] uppercase tracking-wider text-slate-500">Usuário</p>
              <p className="mt-1 truncate font-mono text-xs text-slate-200">{links?.username}</p>
            </div>
            <div className="rounded-xl border border-white/[0.06] bg-slate-950/40 p-3.5">
              <p className="text-[10px] uppercase tracking-wider text-slate-500">Senha</p>
              <p className="mt-1 truncate font-mono text-xs text-slate-200">{links?.password}</p>
            </div>
          </div>

          <div className="rounded-xl border border-brand-400/20 bg-gradient-to-br from-brand-400/[0.08] to-indigo-500/[0.04] p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm font-semibold text-brand-100">
                  Mensagem pronta para enviar ao cliente
                </p>
                <p className="mt-0.5 text-[11px] leading-relaxed text-slate-400">
                  Inclui servidor, usuário, senha, vencimento, plano, instruções de configuração e o
                  link da playlist M3U.
                </p>
              </div>
              <div className="flex shrink-0 flex-wrap items-center gap-2">
                <CopyButton value={clientMessage} label="Copiar mensagem" />
                {whatsappUrl && (
                  <a
                    href={whatsappUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-8 items-center justify-center gap-1.5 rounded-xl border border-emerald-400/20 bg-emerald-400/10 px-3 text-xs font-medium text-emerald-200 transition hover:bg-emerald-400/20"
                  >
                    <MessageCircle className="h-3.5 w-3.5" />
                    WhatsApp
                  </a>
                )}
              </div>
            </div>
            <pre className="mt-3 max-h-56 overflow-y-auto whitespace-pre-wrap rounded-lg border border-white/[0.06] bg-slate-950/60 p-3 font-sans text-[11px] leading-relaxed text-slate-300">
              {clientMessage}
            </pre>
            <p className="mt-2 text-[10px] text-slate-500">
              Copie e cole no WhatsApp, Telegram ou e-mail. Os links M3U e as instruções estão
              incluídos no texto.
            </p>
          </div>

          <div className="space-y-3">
            <LinkRow label="Playlist M3U" value={links?.m3u_url} />
            <LinkRow label="API do player (login Xtream)" value={links?.player_api_url} />
            <LinkRow label="EPG XMLTV" value={links?.xmltv_url} />
          </div>

          <div className="rounded-xl border border-brand-400/15 bg-brand-400/[0.04] p-3.5">
            <p className="text-xs font-medium text-brand-100">Como configurar no XCIPTV / Smarters</p>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
              Escolha <strong className="text-slate-300">Xtream Codes API</strong>, informe a URL do
              servidor <span className="font-mono text-slate-300">{links?.server_url}</span>, o usuário
              e a senha. Para players que só aceitam lista, use a URL M3U acima.
            </p>
          </div>

          <p className="text-[11px] leading-relaxed text-slate-500">
            Essas credenciais dão acesso ao catálogo do cliente. Não compartilhe este modal ou os
            links publicamente.
          </p>
        </div>
      )}
    </Modal>
  );
}

function LinkRow({ label, value }) {
  return (
    <div className="rounded-xl border border-white/[0.06] bg-slate-950/30 p-3">
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{label}</p>
        {value && <CopyButton value={value} label="Copiar" size="sm" />}
      </div>
      <p className="break-all font-mono text-[11px] leading-relaxed text-slate-300">{value || "—"}</p>
    </div>
  );
}

export default function ClientsPage({
  apiClient = api,
  basePath = "/clients",
  bouquetsPath = "/bouquets",
  trialPath = "/clients/trial",
  title = "Clientes",
  description = "Crie e gerencie credenciais Xtream, vencimentos, conexões simultâneas e o catálogo liberado.",
  canCreate = true,
  showReseller = true,
}) {
  const { notify } = useToast();
  const [clients, setClients] = useState([]);
  const [bouquets, setBouquets] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [trialOpen, setTrialOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [linksClient, setLinksClient] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [togglingId, setTogglingId] = useState(null);
  const [renewingId, setRenewingId] = useState(null);

  async function loadBouquets() {
    try {
      const data = await apiClient.get(bouquetsPath);
      setBouquets(data.items);
    } catch {
      // Non-critical: client form still works without bouquet choices.
    }
  }

  async function loadClients({ silent = false } = {}) {
    if (!silent) setLoading(true);
    setError("");
    try {
      const query = buildQuery({ page, page_size: PAGE_SIZE, search, status: statusFilter });
      const data = await apiClient.get(`${basePath}${query}`);
      setClients(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err.message || "Falha ao carregar clientes.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = `${title} — Nexus IPTV`;
    loadBouquets();
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => loadClients(), 250);
    return () => window.clearTimeout(timer);
  }, [page, search, statusFilter]);

  function refresh() {
    loadClients({ silent: true });
    loadBouquets();
  }

  function openCreate() {
    setEditing(null);
    setFormOpen(true);
  }

  function openEdit(client) {
    setEditing(client);
    setFormOpen(true);
  }

  async function handleToggle(client) {
    setTogglingId(client.id);
    try {
      const updated = await apiClient.patch(`${basePath}/${client.id}`, {
        is_active: !client.is_active,
      });
      setClients((current) => current.map((item) => (item.id === client.id ? updated : item)));
      notify(updated.is_active ? "Cliente ativado." : "Cliente desativado.", "success");
    } catch (err) {
      notify(err.message || "Não foi possível alterar o cliente.", "error");
    } finally {
      setTogglingId(null);
    }
  }

  async function handleRenew(client) {
    setRenewingId(client.id);
    try {
      const updated = await apiClient.post(`${basePath}/${client.id}/renew`, { months: 1 });
      setClients((current) => current.map((item) => (item.id === client.id ? updated : item)));
      notify(`Assinatura renovada até ${formatDate(updated.expires_at)}.`, "success");
    } catch (err) {
      notify(err.message || "Não foi possível renovar.", "error");
    } finally {
      setRenewingId(null);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await apiClient.delete(`${basePath}/${deleting.id}`);
      notify("Cliente excluído.", "success");
      setDeleting(null);
      if (clients.length === 1 && page > 1) setPage((current) => current - 1);
      else loadClients({ silent: true });
    } catch (err) {
      notify(err.message || "Não foi possível excluir o cliente.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  const hasFilters = Boolean(search || statusFilter);

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Assinantes"
        title={title}
        description={description}
        actions={
          <>
            <Button variant="secondary" onClick={refresh} disabled={loading}>
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
              Atualizar
            </Button>
            {canCreate && (
              <>
                <Button variant="secondary" onClick={() => setTrialOpen(true)}>
                  <Timer className="h-4 w-4" />
                  Criar teste
                </Button>
                <Button onClick={openCreate}>
                  <UserPlus className="h-4 w-4" />
                  Novo cliente
                </Button>
              </>
            )}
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
            placeholder="Buscar por usuário, nome ou e-mail..."
            className="w-full lg:max-w-sm"
          />
          <div className="flex flex-1 items-center gap-2">
            <Select
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value);
                setPage(1);
              }}
              className="w-full sm:w-44"
              aria-label="Filtrar por status"
            >
              <option value="">Todos os status</option>
              <option value="active">Ativos</option>
              <option value="expired">Expirados</option>
              <option value="disabled">Desativados</option>
            </Select>
            {hasFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setSearch("");
                  setStatusFilter("");
                  setPage(1);
                }}
              >
                Limpar
              </Button>
            )}
          </div>
          <Badge tone="slate">
            <Users className="h-3 w-3" />
            {total} cliente(s)
          </Badge>
        </div>

        {error ? (
          <EmptyState
            icon={Users}
            title="Erro ao carregar clientes"
            description={error}
            action={<Button onClick={() => loadClients()}>Tentar novamente</Button>}
          />
        ) : loading && clients.length === 0 ? (
          <LoadingState label="Carregando clientes..." />
        ) : clients.length === 0 ? (
          <EmptyState
            icon={hasFilters ? SearchX : Users}
            title={hasFilters ? "Nenhum cliente encontrado" : "Nenhum cliente cadastrado"}
            description={
              hasFilters
                ? "Tente outro termo de busca ou ajuste o filtro de status."
                : "Crie o primeiro cliente, defina o vencimento e libere o acesso no app favorito."
            }
            action={
              hasFilters ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setSearch("");
                    setStatusFilter("");
                    setPage(1);
                  }}
                >
                  Limpar filtros
                </Button>
              ) : (
                <Button onClick={openCreate}>
                  <Plus className="h-4 w-4" />
                  Criar cliente
                </Button>
              )
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[980px] border-collapse">
                <thead>
                  <tr>
                    <th className="table-head">Cliente</th>
                    <th className="table-head">Status</th>
                    <th className="table-head">Vencimento</th>
                    <th className="table-head">Conexões</th>
                    <th className="table-head">Bouquets</th>
                    <th className="table-head">Último acesso</th>
                    <th className="table-head text-right">Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {clients.map((client) => {
                    const remaining = daysUntil(client.expires_at);
                    const remainingMilliseconds = new Date(client.expires_at).getTime() - Date.now();
                    const remainingHours = Math.max(0, Math.ceil(remainingMilliseconds / 3_600_000));
                    return (
                      <tr key={client.id} className="transition hover:bg-white/[0.015]">
                        <td className="table-cell">
                          <div className="flex items-center gap-3">
                            <Avatar name={client.full_name || client.username} />
                            <div className="min-w-0">
                              <p className="max-w-[200px] truncate font-medium text-slate-100">
                                {client.full_name || client.username}
                              </p>
                              <p className="font-mono text-[11px] text-slate-500">@{client.username}</p>
                              {showReseller && client.reseller_name && (
                                <p className="mt-1 text-[10px] text-violet-300/70">
                                  Revenda: {client.reseller_name}
                                </p>
                              )}
                            </div>
                          </div>
                        </td>
                        <td className="table-cell">
                          <div className="flex flex-wrap items-center gap-2">
                            <StatusBadge status={client.status} />
                            {client.is_trial && (
                              <Badge tone="amber">
                                <Timer className="h-3 w-3" />
                                Teste
                              </Badge>
                            )}
                            <Toggle
                              checked={client.is_active}
                              onChange={() => handleToggle(client)}
                              disabled={togglingId === client.id}
                              label={`Ativar ${client.username}`}
                            />
                          </div>
                        </td>
                        <td className="table-cell">
                          <p className="text-xs text-slate-300">
                            {client.is_trial
                              ? formatDateTime(client.expires_at)
                              : formatDate(client.expires_at)}
                          </p>
                          <p
                            className={cn(
                              "text-[11px]",
                              remaining < 0
                                ? "text-rose-400"
                                : (client.is_trial ? remainingHours : remaining) <= 3
                                  ? "text-amber-300"
                                  : "text-slate-500",
                            )}
                          >
                            {remaining < 0
                              ? client.is_trial
                                ? "teste encerrado"
                                : `venceu há ${Math.abs(remaining)}d`
                              : client.is_trial
                                ? `${remainingHours}h restantes`
                                : `${remaining}d restantes`}
                          </p>
                        </td>
                        <td className="table-cell">
                          <span className="text-sm text-slate-200">{client.active_connections}</span>
                          <span className="text-slate-500"> / {client.max_connections}</span>
                          <p className="text-[10px] text-slate-500">simultâneas</p>
                        </td>
                        <td className="table-cell">
                          {client.bouquets.length === 0 ? (
                            <Badge tone="amber">Acesso total</Badge>
                          ) : (
                            <div className="flex max-w-[180px] flex-wrap gap-1">
                              {client.bouquets.slice(0, 2).map((bouquet) => (
                                <Badge key={bouquet.id} tone="violet">
                                  {bouquet.name}
                                </Badge>
                              ))}
                              {client.bouquets.length > 2 && (
                                <Badge tone="slate">+{client.bouquets.length - 2}</Badge>
                              )}
                            </div>
                          )}
                        </td>
                        <td className="table-cell">
                          <p className="text-xs text-slate-400">
                            {client.last_seen_at ? relativeTime(client.last_seen_at) : "Nunca"}
                          </p>
                          <p className="text-[10px] text-slate-600">
                            {client.last_seen_at ? formatDateTime(client.last_seen_at) : "sem login"}
                          </p>
                        </td>
                        <td className="table-cell">
                          <div className="flex items-center justify-end gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => setLinksClient(client)}
                              title="Credenciais e links"
                              aria-label={`Credenciais de ${client.username}`}
                            >
                              <Link2 className="h-4 w-4" />
                            </Button>
                            {!client.is_trial && (
                              <Button
                                variant="ghost"
                                size="icon"
                                onClick={() => handleRenew(client)}
                                disabled={renewingId === client.id}
                                title="Renovar +1 mês"
                                aria-label={`Renovar ${client.username}`}
                              >
                                {renewingId === client.id ? (
                                  <Loader2 className="h-4 w-4 animate-spin" />
                                ) : (
                                  <CalendarPlus className="h-4 w-4" />
                                )}
                              </Button>
                            )}
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => openEdit(client)}
                              title="Editar"
                              aria-label={`Editar ${client.username}`}
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              onClick={() => setDeleting(client)}
                              title="Excluir"
                              aria-label={`Excluir ${client.username}`}
                              className="hover:bg-rose-400/10 hover:text-rose-300"
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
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

      <ClientForm
        open={formOpen}
        onClose={() => setFormOpen(false)}
        client={editing}
        bouquets={bouquets}
        onSaved={refresh}
        onCreated={(client) => setLinksClient(client)}
        apiClient={apiClient}
        basePath={basePath}
      />

      <TrialModal
        open={trialOpen}
        onClose={() => setTrialOpen(false)}
        bouquets={bouquets}
        onCreated={(trial) => {
          refresh();
          setLinksClient(trial);
        }}
        apiClient={apiClient}
        trialPath={trialPath}
      />

      <LinksModal
        open={Boolean(linksClient)}
        onClose={() => setLinksClient(null)}
        client={linksClient}
        apiClient={apiClient}
        basePath={basePath}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Excluir cliente"
        description={
          deleting
            ? `O cliente "${deleting.username}" perderá o acesso imediatamente. Os logs históricos serão preservados.`
            : ""
        }
        confirmLabel="Excluir cliente"
      />
    </div>
  );
}
