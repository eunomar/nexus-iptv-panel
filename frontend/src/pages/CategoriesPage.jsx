import { useEffect, useState } from "react";
import {
  Film,
  FolderTree,
  Pencil,
  Plus,
  RadioTower,
  RefreshCw,
  Trash2,
  Tv,
  Tv2,
} from "lucide-react";
import { api } from "../api/client";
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
  Textarea,
  Toggle,
} from "../components/ui";
import { formatDate } from "../utils";

function CategoryForm({ open, onClose, category, onSaved }) {
  const { notify } = useToast();
  const [form, setForm] = useState({ name: "", description: "", sort_order: 0, is_active: true });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      name: category?.name || "",
      description: category?.description || "",
      sort_order: category?.sort_order ?? 0,
      is_active: category?.is_active ?? true,
    });
  }, [open, category]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.name.trim()) {
      setError("Informe o nome da categoria.");
      return;
    }
    setSaving(true);
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
      sort_order: Number(form.sort_order) || 0,
      is_active: form.is_active,
    };
    try {
      if (category) {
        await api.patch(`/categories/${category.id}`, payload);
        notify("Categoria atualizada.", "success");
      } else {
        await api.post("/categories", payload);
        notify("Categoria criada.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar a categoria.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={category ? "Editar categoria" : "Nova categoria"}
      description="Categorias agrupam canais e são a base dos bouquets de cada cliente."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="category-form" loading={saving}>
            {category ? "Salvar alterações" : "Criar categoria"}
          </Button>
        </>
      }
    >
      <form id="category-form" onSubmit={handleSubmit} className="space-y-4">
        <Field label="Nome" required>
          <Input
            value={form.name}
            onChange={(event) => update("name", event.target.value)}
            placeholder="Ex.: Esportes, Filmes, Globo"
            maxLength={100}
            required
          />
        </Field>
        <Field label="Descrição" hint="Opcional. Ajuda a identificar o conteúdo no painel.">
          <Textarea
            value={form.description}
            onChange={(event) => update("description", event.target.value)}
            placeholder="Canais de esportes ao vivo..."
            maxLength={255}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Ordem" hint="Menor número aparece primeiro.">
            <Input
              type="number"
              min="0"
              max="9999"
              value={form.sort_order}
              onChange={(event) => update("sort_order", event.target.value)}
            />
          </Field>
          <div className="flex items-end pb-1">
            <label className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3">
              <Toggle
                checked={form.is_active}
                onChange={(value) => update("is_active", value)}
                label="Categoria ativa"
              />
              <span>
                <span className="block text-sm text-slate-200">Categoria ativa</span>
                <span className="block text-[11px] text-slate-500">Disponível nos bouquets</span>
              </span>
            </label>
          </div>
        </div>
        {error && (
          <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3.5 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}
      </form>
    </Modal>
  );
}

function KindTabs({ kind, onChange }) {
  const tabs = [
    { id: "channels", label: "Canais ao vivo", icon: RadioTower },
    { id: "movie", label: "Filmes", icon: Film },
    { id: "series", label: "Séries", icon: Tv },
  ];
  return (
    <div className="mb-5 flex flex-wrap items-center gap-2">
      {tabs.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          type="button"
          onClick={() => onChange(id)}
          className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
            kind === id
              ? "border-brand-400/25 bg-brand-400/10 text-brand-100"
              : "border-white/[0.06] bg-white/[0.025] text-slate-400 hover:bg-white/[0.05] hover:text-slate-200"
          }`}
        >
          <Icon className="h-4 w-4" />
          {label}
        </button>
      ))}
    </div>
  );
}

function ManualCategoryForm({ open, onClose, category, kind, onSaved }) {
  const { notify } = useToast();
  const [form, setForm] = useState({ name: "", sort_order: 0, is_active: true });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      name: category?.name || "",
      sort_order: category?.sort_order ?? 0,
      is_active: category?.is_active ?? true,
    });
  }, [open, category]);

  async function handleSubmit(event) {
    event.preventDefault();
    if (!form.name.trim()) {
      setError("Informe o nome da categoria.");
      return;
    }
    setSaving(true);
    setError("");
    const payload = {
      name: form.name.trim(),
      sort_order: Number(form.sort_order) || 0,
      is_active: form.is_active,
    };
    try {
      if (category) {
        await api.patch(`/media/categories/${category.id}`, payload);
        notify("Categoria atualizada.", "success");
      } else {
        await api.post("/media/manual/categories", { ...payload, kind });
        notify("Categoria criada.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar a categoria.");
    } finally {
      setSaving(false);
    }
  }

  const label = kind === "movie" ? "filmes" : "séries";

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={category ? "Editar categoria" : `Nova categoria de ${label}`}
      description={`Categoria manual usada para cadastrar ${label} pelo painel.`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="manual-category-form" loading={saving}>
            {category ? "Salvar alterações" : "Criar categoria"}
          </Button>
        </>
      }
    >
      <form id="manual-category-form" onSubmit={handleSubmit} className="space-y-4">
        {category && !category.is_manual && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] px-3.5 py-2.5 text-xs leading-relaxed text-amber-100/80">
            Esta categoria veio da sincronização. Alterações podem ser substituídas na próxima
            sincronização da fonte.
          </div>
        )}
        <Field label="Nome" required>
          <Input
            value={form.name}
            onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))}
            placeholder={kind === "movie" ? "Ex.: Lançamentos, Ação" : "Ex.: Dramas, Animes"}
            maxLength={160}
            required
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Ordem" hint="Menor número aparece primeiro.">
            <Input
              type="number"
              min="0"
              max="9999"
              value={form.sort_order}
              onChange={(event) =>
                setForm((current) => ({ ...current, sort_order: event.target.value }))
              }
            />
          </Field>
          <div className="flex items-end pb-1">
            <label className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3">
              <Toggle
                checked={form.is_active}
                onChange={(value) => setForm((current) => ({ ...current, is_active: value }))}
                label="Categoria ativa"
              />
              <span>
                <span className="block text-sm text-slate-200">Categoria ativa</span>
                <span className="block text-[11px] text-slate-500">Aparece na API do player</span>
              </span>
            </label>
          </div>
        </div>
        {error && (
          <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3.5 py-2.5 text-sm text-rose-200">
            {error}
          </div>
        )}
      </form>
    </Modal>
  );
}

function ManualCategoriesView({ kind, onKindChange }) {
  const { notify } = useToast();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [togglingId, setTogglingId] = useState(null);
  const label = kind === "movie" ? "filmes" : "séries";

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await api.get(`/media/categories/all?kind=${kind}`);
      setCategories(data);
    } catch (err) {
      setError(err.message || "Falha ao carregar categorias.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Categorias — Nexus IPTV";
    load();
  }, [kind]);

  async function handleToggle(category) {
    setTogglingId(category.id);
    try {
      const updated = await api.patch(`/media/categories/${category.id}`, {
        is_active: !category.is_active,
      });
      setCategories((current) =>
        current.map((item) => (item.id === category.id ? updated : item)),
      );
      notify(updated.is_active ? "Categoria ativada." : "Categoria desativada.", "success");
    } catch (err) {
      notify(err.message || "Não foi possível alterar a categoria.", "error");
    } finally {
      setTogglingId(null);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await api.delete(`/media/categories/${deleting.id}`);
      notify("Categoria excluída.", "success");
      setDeleting(null);
      load();
    } catch (err) {
      notify(err.message || "Não foi possível excluir a categoria.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  const activeCount = categories.filter((item) => item.is_active).length;
  const contentCount = categories.reduce((sum, item) => sum + item.count, 0);

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Conteúdo"
        title="Categorias"
        description={`Categorias de ${label} manuais e sincronizadas. Use-as para organizar filmes e séries na API do player.`}
        actions={
          <>
            <Button variant="secondary" onClick={load} disabled={loading}>
              <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
              Atualizar
            </Button>
            <Button
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Nova categoria
            </Button>
          </>
        }
      />

      <KindTabs kind={kind} onChange={onKindChange} />

      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        {[
          { label: "Categorias", value: categories.length, icon: FolderTree },
          { label: "Ativas", value: activeCount, icon: Tv2 },
          { label: kind === "movie" ? "Filmes agrupados" : "Séries agrupadas", value: contentCount, icon: Film },
        ].map(({ label: itemLabel, value, icon: Icon }) => (
          <Card key={itemLabel} className="flex items-center gap-3 px-4 py-3.5">
            <div className="rounded-lg bg-white/[0.04] p-2 text-slate-400">
              <Icon className="h-4 w-4" />
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wider text-slate-500">{itemLabel}</p>
              <p className="text-lg font-semibold text-white">{value}</p>
            </div>
          </Card>
        ))}
      </div>

      {error ? (
        <Card>
          <EmptyState
            icon={FolderTree}
            title="Erro ao carregar categorias"
            description={error}
            action={<Button onClick={load}>Tentar novamente</Button>}
          />
        </Card>
      ) : loading ? (
        <Card>
          <LoadingState label="Carregando categorias..." />
        </Card>
      ) : categories.length === 0 ? (
        <Card>
          <EmptyState
            icon={FolderTree}
            title={`Nenhuma categoria de ${label}`}
            description={`Crie uma categoria manual para começar a cadastrar ${label}.`}
            action={
              <Button
                onClick={() => {
                  setEditing(null);
                  setFormOpen(true);
                }}
              >
                <Plus className="h-4 w-4" />
                Criar categoria
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {categories.map((category) => (
            <Card key={category.id} className="surface-hover p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <div className={`rounded-xl border p-2.5 ${
                    category.is_active
                      ? "border-brand-400/15 bg-brand-400/10 text-brand-300"
                      : "border-white/10 bg-white/[0.03] text-slate-500"
                  }`}>
                    <FolderTree className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <h2 className="truncate text-sm font-semibold text-white">{category.name}</h2>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {category.is_manual
                        ? "Categoria manual"
                        : `Sincronizada · ${category.source_name || "fonte M3U"}`}
                    </p>
                  </div>
                </div>
                <Badge tone={category.is_active ? "emerald" : "slate"}>
                  {category.is_active ? "Ativa" : "Inativa"}
                </Badge>
              </div>

              <div className="mt-4 flex items-center justify-between rounded-xl border border-white/[0.05] bg-slate-950/30 px-3 py-2.5">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">
                    {kind === "movie" ? "Filmes" : "Séries"}
                  </p>
                  <p className="text-sm font-semibold text-slate-200">{category.count}</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">Ordem</p>
                  <p className="text-sm font-semibold text-slate-200">{category.sort_order}</p>
                </div>
                <Toggle
                  checked={category.is_active}
                  onChange={() => handleToggle(category)}
                  disabled={togglingId === category.id}
                  label={`Ativar ${category.name}`}
                />
              </div>

              <div className="mt-3 flex items-center justify-end gap-1">
                <Button variant="ghost" size="sm" onClick={() => { setEditing(category); setFormOpen(true); }}>
                  <Pencil className="h-3.5 w-3.5" />
                  Editar
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleting(category)}
                  disabled={category.count > 0}
                  title={category.count > 0 ? "Remova os itens antes de excluir" : "Excluir categoria"}
                  className="hover:bg-rose-400/10 hover:text-rose-300"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Excluir
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <ManualCategoryForm
        open={formOpen}
        onClose={() => setFormOpen(false)}
        category={editing}
        kind={kind}
        onSaved={load}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Excluir categoria"
        description={deleting ? `A categoria "${deleting.name}" será removida.` : ""}
        confirmLabel="Excluir categoria"
      />
    </div>
  );
}

export default function CategoriesPage() {
  const { notify } = useToast();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [togglingId, setTogglingId] = useState(null);
  const [kind, setKind] = useState("channels");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await api.get("/categories");
      setCategories(data.items);
    } catch (err) {
      setError(err.message || "Falha ao carregar categorias.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Categorias — Nexus IPTV";
    load();
  }, []);

  function openCreate() {
    setEditing(null);
    setFormOpen(true);
  }

  function openEdit(category) {
    setEditing(category);
    setFormOpen(true);
  }

  async function handleToggle(category) {
    setTogglingId(category.id);
    try {
      const updated = await api.patch(`/categories/${category.id}`, {
        is_active: !category.is_active,
      });
      setCategories((current) =>
        current.map((item) => (item.id === category.id ? updated : item)),
      );
      notify(updated.is_active ? "Categoria ativada." : "Categoria desativada.", "success");
    } catch (err) {
      notify(err.message || "Não foi possível alterar a categoria.", "error");
    } finally {
      setTogglingId(null);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await api.delete(`/categories/${deleting.id}`);
      notify("Categoria excluída.", "success");
      setDeleting(null);
      load();
    } catch (err) {
      notify(err.message || "Não foi possível excluir a categoria.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  if (kind !== "channels") {
    return <ManualCategoriesView kind={kind} onKindChange={setKind} />;
  }

  const activeCount = categories.filter((item) => item.is_active).length;
  const channelCount = categories.reduce((sum, item) => sum + item.channel_count, 0);

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Conteúdo"
        title="Categorias"
        description="Agrupe canais por tema, região ou provedor. Os bouquets usam essas categorias para montar a grade de cada cliente."
        actions={
          <>
            <Button variant="secondary" onClick={load} disabled={loading}>
              <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
              Atualizar
            </Button>
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Nova categoria
            </Button>
          </>
        }
      />

      <KindTabs kind={kind} onChange={setKind} />

      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        {[
          { label: "Categorias", value: categories.length, icon: FolderTree },
          { label: "Ativas", value: activeCount, icon: Tv2 },
          { label: "Canais agrupados", value: channelCount, icon: Tv2 },
        ].map(({ label, value, icon: Icon }) => (
          <Card key={label} className="flex items-center gap-3 px-4 py-3.5">
            <div className="rounded-lg bg-white/[0.04] p-2 text-slate-400">
              <Icon className="h-4 w-4" />
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
              <p className="text-lg font-semibold text-white">{value}</p>
            </div>
          </Card>
        ))}
      </div>

      {error ? (
        <Card>
          <EmptyState
            icon={FolderTree}
            title="Erro ao carregar categorias"
            description={error}
            action={<Button onClick={load}>Tentar novamente</Button>}
          />
        </Card>
      ) : loading ? (
        <Card>
          <LoadingState label="Carregando categorias..." />
        </Card>
      ) : categories.length === 0 ? (
        <Card>
          <EmptyState
            icon={FolderTree}
            title="Nenhuma categoria cadastrada"
            description="Crie a primeira categoria para organizar os canais e liberar a criação de bouquets."
            action={
              <Button onClick={openCreate}>
                <Plus className="h-4 w-4" />
                Criar categoria
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {categories.map((category) => (
            <Card key={category.id} className="surface-hover p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <div
                    className={`rounded-xl border p-2.5 ${
                      category.is_active
                        ? "border-brand-400/15 bg-brand-400/10 text-brand-300"
                        : "border-white/10 bg-white/[0.03] text-slate-500"
                    }`}
                  >
                    <FolderTree className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <h2 className="truncate text-sm font-semibold text-white">{category.name}</h2>
                    <p className="mt-0.5 line-clamp-2 min-h-[32px] text-xs leading-relaxed text-slate-500">
                      {category.description || "Sem descrição."}
                    </p>
                  </div>
                </div>
                <Badge tone={category.is_active ? "emerald" : "slate"}>
                  {category.is_active ? "Ativa" : "Inativa"}
                </Badge>
              </div>

              <div className="mt-4 flex items-center justify-between rounded-xl border border-white/[0.05] bg-slate-950/30 px-3 py-2.5">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">Canais</p>
                  <p className="text-sm font-semibold text-slate-200">{category.channel_count}</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">Ordem</p>
                  <p className="text-sm font-semibold text-slate-200">{category.sort_order}</p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">Criada</p>
                  <p className="text-xs text-slate-400">{formatDate(category.created_at)}</p>
                </div>
                <Toggle
                  checked={category.is_active}
                  onChange={() => handleToggle(category)}
                  disabled={togglingId === category.id}
                  label={`Ativar ${category.name}`}
                />
              </div>

              <div className="mt-3 flex items-center justify-end gap-1">
                <Button variant="ghost" size="sm" onClick={() => openEdit(category)}>
                  <Pencil className="h-3.5 w-3.5" />
                  Editar
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleting(category)}
                  disabled={category.channel_count > 0}
                  title={
                    category.channel_count > 0
                      ? "Mova os canais desta categoria antes de excluir"
                      : "Excluir categoria"
                  }
                  className="hover:bg-rose-400/10 hover:text-rose-300"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Excluir
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <CategoryForm
        open={formOpen}
        onClose={() => setFormOpen(false)}
        category={editing}
        onSaved={load}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Excluir categoria"
        description={
          deleting
            ? `A categoria "${deleting.name}" será removida. Esta ação não pode ser desfeita.`
            : ""
        }
        confirmLabel="Excluir categoria"
      />
    </div>
  );
}
