import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Clapperboard,
  Download,
  ExternalLink,
  FileUp,
  ImageOff,
  Link2,
  Pencil,
  Plus,
  RadioTower,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { api, buildQuery } from "../api/client";
import { useToast } from "../context/ToastContext";
import {
  Badge,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  Field,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Pagination,
  SearchInput,
  Select,
  Toggle,
} from "../components/ui";
import { cn, formatDate } from "../utils";

const PAGE_SIZE = 20;

function ImportChannelsModal({ open, onClose, onImported }) {
  const { notify } = useToast();
  const [mode, setMode] = useState("csv");
  const [file, setFile] = useState(null);
  const [url, setUrl] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setMode("csv");
    setFile(null);
    setUrl("");
    setError("");
  }, [open]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (mode !== "url" && !file) {
      setError("Selecione um arquivo para importar.");
      return;
    }
    if (mode === "url" && !/^https?:\/\/.+/i.test(url.trim())) {
      setError("Informe uma URL HTTP(S) válida.");
      return;
    }

    setSaving(true);
    try {
      let result;
      if (mode === "url") {
        result = await api.post("/channels/import/m3u-url", { url: url.trim() });
      } else {
        const formData = new FormData();
        formData.append("file", file);
        result = await api.upload(
          mode === "csv" ? "/channels/import/csv" : "/channels/import/m3u",
          formData,
        );
      }
      const summary = [
        `${result.channels_created} canal(is) criado(s)`,
        `${result.channels_updated} atualizado(s)`,
        `${result.categories_created} categoria(s) criada(s)`,
      ];
      if (result.channels_skipped) summary.push(`${result.channels_skipped} ignorado(s)`);
      if (result.vod_skipped) summary.push(`${result.vod_skipped} filme/série ignorado(s)`);
      notify(`Importação concluída: ${summary.join(", ")}.`, "success");
      onImported();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível importar a lista.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Importar canais"
      description="Importe o CSV exportado pelo painel ou uma playlist M3U. Na M3U, apenas canais ao vivo são importados."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="channel-import-form" loading={saving}>
            Importar
          </Button>
        </>
      }
    >
      <form id="channel-import-form" onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-3 gap-2 rounded-xl border border-white/[0.06] bg-white/[0.02] p-1">
          {[
            { id: "csv", label: "CSV", icon: FileUp },
            { id: "m3u", label: "M3U arquivo", icon: RadioTower },
            { id: "url", label: "M3U URL", icon: Link2 },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setMode(id);
                setFile(null);
                setError("");
              }}
              className={cn(
                "flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition",
                mode === id
                  ? "bg-brand-400/10 text-brand-200"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200",
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>

        {mode === "url" ? (
          <Field
            label="URL da lista M3U"
            required
            hint="A URL será baixada pelo servidor usando o User-Agent de player configurado."
          >
            <Input
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              placeholder="http://provedor.com/get.php?username=...&password=...&type=m3u_plus"
              required
            />
          </Field>
        ) : (
          <Field
            label={mode === "csv" ? "Arquivo CSV" : "Arquivo M3U"}
            required
            hint={
              mode === "csv"
                ? "Use o CSV exportado pelo painel ou o modelo com as colunas categoria, nome e url."
                : "Arquivos .m3u/.m3u8. URLs contendo /movie/ ou /series/ são ignoradas."
            }
          >
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-white/[0.02] px-4 py-8 text-center transition hover:border-brand-400/30 hover:bg-brand-400/[0.03]">
              <FileUp className="mb-2 h-6 w-6 text-slate-500" />
              <span className="text-sm text-slate-300">
                {file ? file.name : `Selecionar ${mode === "csv" ? "CSV" : "M3U"}`}
              </span>
              <span className="mt-1 text-[11px] text-slate-500">Limite de 100 MB</span>
              <input
                type="file"
                accept={mode === "csv" ? ".csv,text/csv" : ".m3u,.m3u8,.txt"}
                onChange={(event) => setFile(event.target.files?.[0] || null)}
                className="sr-only"
              />
            </label>
          </Field>
        )}

        {mode !== "csv" && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] p-3 text-[11px] leading-relaxed text-amber-100/80">
            A importação M3U adiciona apenas canais ao vivo. Qualquer URL que contenha{" "}
            <code>/movie/</code> ou <code>/series/</code> é contabilizada como filme/série e não
            entra no catálogo de canais.
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}
      </form>
    </Modal>
  );
}

function ChannelLogo({ channel }) {
  const [failed, setFailed] = useState(false);
  if (!channel.logo || failed) {
    return (
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-white/[0.06] bg-white/[0.03] text-slate-600">
        <ImageOff className="h-4 w-4" />
      </div>
    );
  }
  return (
    <img
      src={channel.logo}
      alt=""
      loading="lazy"
      onError={() => setFailed(true)}
      className="h-9 w-9 shrink-0 rounded-lg border border-white/[0.06] bg-slate-950 object-contain p-1"
    />
  );
}

function ChannelForm({ open, onClose, channel, categories, onSaved }) {
  const { notify } = useToast();
  const [form, setForm] = useState({
    name: "",
    category_id: "",
    stream_url: "",
    logo: "",
    epg_id: "",
    sort_order: 0,
    is_active: true,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      name: channel?.name || "",
      category_id: channel?.category_id ? String(channel.category_id) : categories[0]?.id ? String(categories[0].id) : "",
      stream_url: channel?.stream_url || "",
      logo: channel?.logo || "",
      epg_id: channel?.epg_id || "",
      sort_order: channel?.sort_order ?? 0,
      is_active: channel?.is_active ?? true,
    });
  }, [open, channel, categories]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.name.trim()) {
      setError("Informe o nome do canal.");
      return;
    }
    if (!form.category_id) {
      setError("Selecione uma categoria.");
      return;
    }
    if (!/^https?:\/\/.+/i.test(form.stream_url.trim())) {
      setError("A URL do stream deve começar com http:// ou https://.");
      return;
    }

    setSaving(true);
    const payload = {
      name: form.name.trim(),
      category_id: Number(form.category_id),
      stream_url: form.stream_url.trim(),
      logo: form.logo.trim() || null,
      epg_id: form.epg_id.trim() || null,
      sort_order: Number(form.sort_order) || 0,
      is_active: form.is_active,
    };
    try {
      if (channel) {
        await api.patch(`/channels/${channel.id}`, payload);
        notify("Canal atualizado.", "success");
      } else {
        await api.post("/channels", payload);
        notify("Canal cadastrado.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar o canal.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <ChannelFormModal
      open={open}
      onClose={onClose}
      onSubmit={handleSubmit}
      form={form}
      update={update}
      channel={channel}
      categories={categories}
      saving={saving}
      error={error}
    />
  );
}

function ChannelFormModal({ open, onClose, onSubmit, form, update, channel, categories, saving, error }) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={channel ? "Editar canal" : "Novo canal"}
      description="O backend apenas redireciona para a fonte cadastrada; nenhum vídeo é armazenado."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="channel-form" loading={saving}>
            {channel ? "Salvar alterações" : "Cadastrar canal"}
          </Button>
        </>
      }
    >
      <form id="channel-form" onSubmit={onSubmit} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nome do canal" required>
            <Input
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
              placeholder="Ex.: Globo SP HD"
              maxLength={160}
              required
            />
          </Field>
          <Field label="Categoria" required>
            <Select
              value={form.category_id}
              onChange={(event) => update("category_id", event.target.value)}
              required
            >
              <option value="">Selecione...</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        {categories.length === 0 && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3.5 py-2.5 text-xs text-amber-200">
            Nenhuma categoria cadastrada.{" "}
            <Link to="/categorias" className="underline underline-offset-2">
              Crie uma categoria primeiro
            </Link>
            .
          </div>
        )}

        <Field
          label="URL do stream (fonte)"
          required
          hint="URL direta HTTP(S) fornecida pela sua origem. Ela não será exposta ao cliente final."
        >
          <Input
            value={form.stream_url}
            onChange={(event) => update("stream_url", event.target.value)}
            placeholder="https://origem.exemplo.com/live/canal.m3u8"
            className="font-mono text-xs"
            required
          />
        </Field>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Logo (URL)" hint="Imagem exibida no app do cliente.">
            <Input
              value={form.logo}
              onChange={(event) => update("logo", event.target.value)}
              placeholder="https://.../logo.png"
            />
          </Field>
          <Field label="EPG ID" hint="ID usado pelo XMLTV/guia de programação.">
            <Input
              value={form.epg_id}
              onChange={(event) => update("epg_id", event.target.value)}
              placeholder="globo.sp"
              className="font-mono text-xs"
            />
          </Field>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Ordem de exibição" hint="Menor número aparece primeiro.">
            <Input
              type="number"
              min="0"
              max="9999"
              value={form.sort_order}
              onChange={(event) => update("sort_order", event.target.value)}
            />
          </Field>
          <div className="flex items-end pb-1">
            <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3">
              <Toggle
                checked={form.is_active}
                onChange={(value) => update("is_active", value)}
                label="Canal ativo"
              />
              <span>
                <span className="block text-sm text-slate-200">Canal ativo</span>
                <span className="block text-[11px] text-slate-500">Visível para os clientes</span>
              </span>
            </label>
          </div>
        </div>

        {form.logo && (
          <div className="flex items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
            <img
              src={form.logo}
              alt="Prévia do logo"
              className="h-10 w-10 rounded-lg bg-slate-950 object-contain p-1 ring-1 ring-white/10"
              onError={(event) => {
                event.currentTarget.style.display = "none";
              }}
            />
            <div>
              <p className="text-xs font-medium text-slate-300">Prévia do logo</p>
              <p className="text-[11px] text-slate-500">A imagem é carregada diretamente no player.</p>
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3.5 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}
      </form>
    </Modal>
  );
}

export default function ChannelsPage() {
  const { notify } = useToast();
  const [channels, setChannels] = useState([]);
  const [categories, setCategories] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [togglingId, setTogglingId] = useState(null);
  const [importOpen, setImportOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [deleteAllOpen, setDeleteAllOpen] = useState(false);
  const [deleteAllLoading, setDeleteAllLoading] = useState(false);

  async function loadCategories() {
    try {
      const data = await api.get("/categories");
      setCategories(data.items);
    } catch {
      // The table still works without the filter list.
    }
  }

  useEffect(() => {
    document.title = "Canais — Nexus IPTV";
    loadCategories();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const query = buildQuery({
          page,
          page_size: PAGE_SIZE,
          search,
          category_id: categoryFilter,
          is_active: statusFilter,
        });
        const data = await api.get(`/channels${query}`, { signal: controller.signal });
        setChannels(data.items);
        setTotal(data.total);
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message || "Falha ao carregar canais.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 250);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [page, search, categoryFilter, statusFilter]);

  function refresh() {
    setLoading(true);
    const query = buildQuery({
      page,
      page_size: PAGE_SIZE,
      search,
      category_id: categoryFilter,
      is_active: statusFilter,
    });
    api
      .get(`/channels${query}`)
      .then((data) => {
        setChannels(data.items);
        setTotal(data.total);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
    loadCategories();
  }

  async function handleDeleteAll() {
    setDeleteAllLoading(true);
    try {
      const result = await api.delete("/channels/all");
      notify(result.message || "Todos os canais e categorias foram removidos.", "success");
      setDeleteAllOpen(false);
      setSearch("");
      setCategoryFilter("");
      setStatusFilter("");
      setPage(1);
      loadCategories();
      refresh();
    } catch (err) {
      notify(err.message || "Não foi possível apagar os canais.", "error");
    } finally {
      setDeleteAllLoading(false);
    }
  }

  async function handleExport() {
    setExporting(true);
    try {
      const filename = await api.download("/channels/export");
      notify(`Arquivo ${filename} exportado.`, "success");
    } catch (err) {
      notify(err.message || "Não foi possível exportar os canais.", "error");
    } finally {
      setExporting(false);
    }
  }

  function openCreate() {
    setEditing(null);
    setFormOpen(true);
  }

  function openEdit(channel) {
    setEditing(channel);
    setFormOpen(true);
  }

  async function handleToggle(channel) {
    setTogglingId(channel.id);
    try {
      const updated = await api.patch(`/channels/${channel.id}`, { is_active: !channel.is_active });
      setChannels((current) => current.map((item) => (item.id === channel.id ? updated : item)));
      notify(updated.is_active ? "Canal ativado." : "Canal desativado.", "success");
    } catch (err) {
      notify(err.message || "Não foi possível alterar o canal.", "error");
    } finally {
      setTogglingId(null);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await api.delete(`/channels/${deleting.id}`);
      notify("Canal excluído.", "success");
      setDeleting(null);
      if (channels.length === 1 && page > 1) setPage((current) => current - 1);
      else refresh();
    } catch (err) {
      notify(err.message || "Não foi possível excluir o canal.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  const hasFilters = Boolean(search || categoryFilter || statusFilter);

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Conteúdo"
        title="Canais"
        description="Cadastre fontes de stream, organize por categoria e defina a ordem exibida nos players."
        actions={
          <>
            <Button variant="secondary" onClick={refresh} disabled={loading}>
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
              Atualizar
            </Button>
            <Button variant="secondary" onClick={handleExport} disabled={exporting}>
              <Download className="h-4 w-4" />
              {exporting ? "Exportando..." : "Exportar CSV"}
            </Button>
            <Button variant="secondary" onClick={() => setImportOpen(true)}>
              <FileUp className="h-4 w-4" />
              Importar
            </Button>
            <Button
              variant="danger"
              onClick={() => setDeleteAllOpen(true)}
              disabled={deleteAllLoading || (total === 0 && categories.length === 0)}
              title="Apagar todos os canais e categorias"
            >
              <Trash2 className="h-4 w-4" />
              Apagar todos
            </Button>
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo canal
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
            placeholder="Buscar por nome, EPG ou URL..."
            className="w-full lg:max-w-sm"
          />
          <div className="flex flex-1 flex-wrap items-center gap-2">
            <Select
              value={categoryFilter}
              onChange={(event) => {
                setCategoryFilter(event.target.value);
                setPage(1);
              }}
              className="w-full sm:w-48"
              aria-label="Filtrar por categoria"
            >
              <option value="">Todas as categorias</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
            <Select
              value={statusFilter}
              onChange={(event) => {
                setStatusFilter(event.target.value);
                setPage(1);
              }}
              className="w-full sm:w-40"
              aria-label="Filtrar por status"
            >
              <option value="">Todos os status</option>
              <option value="true">Ativos</option>
              <option value="false">Inativos</option>
            </Select>
            {hasFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setSearch("");
                  setCategoryFilter("");
                  setStatusFilter("");
                  setPage(1);
                }}
              >
                Limpar
              </Button>
            )}
          </div>
          <Badge tone="slate">{total} canal(is)</Badge>
        </div>

        {error ? (
          <EmptyState
            icon={Clapperboard}
            title="Erro ao carregar canais"
            description={error}
            action={<Button onClick={refresh}>Tentar novamente</Button>}
          />
        ) : loading && channels.length === 0 ? (
          <LoadingState label="Carregando canais..." />
        ) : channels.length === 0 ? (
          <EmptyState
            icon={RadioTower}
            title={hasFilters ? "Nenhum canal encontrado" : "Nenhum canal cadastrado"}
            description={
              hasFilters
                ? "Ajuste os filtros ou limpe a busca para ver outros canais."
                : "Adicione a primeira fonte de stream. O vídeo continua na origem; o painel só orquestra."
            }
            action={
              hasFilters ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setSearch("");
                    setCategoryFilter("");
                    setStatusFilter("");
                    setPage(1);
                  }}
                >
                  Limpar filtros
                </Button>
              ) : (
                <Button onClick={openCreate}>
                  <Plus className="h-4 w-4" />
                  Cadastrar canal
                </Button>
              )
            }
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px] border-collapse">
                <thead>
                  <tr>
                    <th className="table-head">Canal</th>
                    <th className="table-head">Categoria</th>
                    <th className="table-head">EPG ID</th>
                    <th className="table-head">Fonte</th>
                    <th className="table-head">Ativo</th>
                    <th className="table-head text-right">Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {channels.map((channel) => (
                    <tr key={channel.id} className="transition hover:bg-white/[0.015]">
                      <td className="table-cell">
                        <div className="flex items-center gap-3">
                          <ChannelLogo channel={channel} />
                          <div className="min-w-0">
                            <p className="max-w-[260px] truncate font-medium text-slate-100">
                              {channel.name}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              #{channel.id} · ordem {channel.sort_order} ·{" "}
                              {formatDate(channel.updated_at)}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="table-cell">
                        <Badge tone="brand">{channel.category?.name || "Sem categoria"}</Badge>
                      </td>
                      <td className="table-cell">
                        <span className="font-mono text-[11px] text-slate-400">
                          {channel.epg_id || "—"}
                        </span>
                      </td>
                      <td className="table-cell">
                        <a
                          href={channel.stream_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex max-w-[220px] items-center gap-1.5 truncate font-mono text-[11px] text-slate-500 transition hover:text-brand-300"
                          title={channel.stream_url}
                        >
                          <ExternalLink className="h-3 w-3 shrink-0" />
                          <span className="truncate">{channel.stream_url}</span>
                        </a>
                      </td>
                      <td className="table-cell">
                        <Toggle
                          checked={channel.is_active}
                          onChange={() => handleToggle(channel)}
                          disabled={togglingId === channel.id}
                          label={`Ativar ${channel.name}`}
                        />
                      </td>
                      <td className="table-cell">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => openEdit(channel)}
                            aria-label={`Editar ${channel.name}`}
                            title="Editar"
                          >
                            <Pencil className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => setDeleting(channel)}
                            className="hover:bg-rose-400/10 hover:text-rose-300"
                            aria-label={`Excluir ${channel.name}`}
                            title="Excluir"
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} />
          </>
        )}
      </Card>

      <ChannelForm
        open={formOpen}
        onClose={() => setFormOpen(false)}
        channel={editing}
        categories={categories}
        onSaved={refresh}
      />

      <ImportChannelsModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onImported={() => {
          setPage(1);
          refresh();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Excluir canal"
        description={
          deleting
            ? `O canal "${deleting.name}" será removido permanentemente. Clientes que já possuem a playlist precisarão atualizá-la.`
            : ""
        }
        confirmLabel="Excluir canal"
      />

      <ConfirmDialog
        open={deleteAllOpen}
        onClose={() => setDeleteAllOpen(false)}
        onConfirm={handleDeleteAll}
        loading={deleteAllLoading}
        title="Apagar todos os canais e categorias"
        description="Todos os canais e todas as categorias serão removidos permanentemente. Os bouquets continuarão cadastrados, mas ficarão sem categorias. Os logs históricos serão preservados. Esta ação não pode ser desfeita."
        confirmLabel="Apagar tudo"
      />
    </div>
  );
}
