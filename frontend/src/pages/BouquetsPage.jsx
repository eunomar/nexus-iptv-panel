import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckSquare,
  FolderTree,
  ListFilter,
  Pencil,
  Plus,
  RefreshCw,
  Square,
  Trash2,
  Users,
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
import { cn } from "../utils";

function BouquetForm({ open, onClose, bouquet, categories, onSaved }) {
  const { notify } = useToast();
  const [form, setForm] = useState({
    name: "",
    description: "",
    sort_order: 0,
    is_active: true,
    category_ids: [],
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      name: bouquet?.name || "",
      description: bouquet?.description || "",
      sort_order: bouquet?.sort_order ?? 0,
      is_active: bouquet?.is_active ?? true,
      category_ids: bouquet?.categories?.map((category) => category.id) || [],
    });
  }, [open, bouquet]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function toggleCategory(categoryId) {
    setForm((current) => ({
      ...current,
      category_ids: current.category_ids.includes(categoryId)
        ? current.category_ids.filter((id) => id !== categoryId)
        : [...current.category_ids, categoryId],
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.name.trim()) {
      setError("Informe o nome do bouquet.");
      return;
    }
    setSaving(true);
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
      sort_order: Number(form.sort_order) || 0,
      is_active: form.is_active,
      category_ids: form.category_ids,
    };
    try {
      if (bouquet) {
        await api.patch(`/bouquets/${bouquet.id}`, payload);
        notify("Bouquet atualizado.", "success");
      } else {
        await api.post("/bouquets", payload);
        notify("Bouquet criado.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar o bouquet.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={bouquet ? "Editar bouquet" : "Novo bouquet"}
      description="Selecione as categorias que os clientes vinculados a este bouquet poderão acessar."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="bouquet-form" loading={saving}>
            {bouquet ? "Salvar alterações" : "Criar bouquet"}
          </Button>
        </>
      }
    >
      <form id="bouquet-form" onSubmit={handleSubmit} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nome" required>
            <Input
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
              placeholder="Ex.: Plano Básico, Plano Premium"
              maxLength={100}
              required
            />
          </Field>
          <Field label="Ordem" hint="Menor número aparece primeiro.">
            <Input
              type="number"
              min="0"
              max="9999"
              value={form.sort_order}
              onChange={(event) => update("sort_order", event.target.value)}
            />
          </Field>
        </div>

        <Field label="Descrição">
          <Textarea
            value={form.description}
            onChange={(event) => update("description", event.target.value)}
            placeholder="Descrição interna do plano..."
            maxLength={255}
          />
        </Field>

        <div>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <p className="field-label mb-0">Categorias incluídas</p>
            <div className="flex items-center gap-2">
              <Badge tone="brand">{form.category_ids.length} selecionada(s)</Badge>
              <button
                type="button"
                className="text-[11px] text-slate-500 underline-offset-2 hover:text-slate-300 hover:underline"
                onClick={() =>
                  setForm((current) => ({
                    ...current,
                    category_ids:
                      current.category_ids.length === categories.length
                        ? []
                        : categories.map((category) => category.id),
                  }))
                }
              >
                {form.category_ids.length === categories.length ? "Desmarcar todas" : "Marcar todas"}
              </button>
            </div>
          </div>

          {categories.length === 0 ? (
            <div className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3.5 py-3 text-xs text-amber-200">
              Nenhuma categoria cadastrada.{" "}
              <Link to="/categorias" className="underline underline-offset-2">
                Crie uma categoria
              </Link>{" "}
              antes de montar o bouquet.
            </div>
          ) : (
            <div className="grid max-h-72 gap-2 overflow-y-auto rounded-xl border border-white/[0.06] bg-slate-950/30 p-2 sm:grid-cols-2">
              {categories.map((category) => {
                const selected = form.category_ids.includes(category.id);
                return (
                  <button
                    type="button"
                    key={category.id}
                    onClick={() => toggleCategory(category.id)}
                    className={cn(
                      "flex items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition",
                      selected
                        ? "border-brand-400/25 bg-brand-400/10"
                        : "border-transparent bg-white/[0.02] hover:bg-white/[0.05]",
                    )}
                  >
                    {selected ? (
                      <CheckSquare className="h-4 w-4 shrink-0 text-brand-300" />
                    ) : (
                      <Square className="h-4 w-4 shrink-0 text-slate-600" />
                    )}
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm text-slate-200">{category.name}</span>
                      <span className="block text-[10px] text-slate-500">
                        {category.channel_count} canal(is)
                        {!category.is_active ? " · inativa" : ""}
                      </span>
                    </span>
                  </button>
                );
              })}
            </div>
          )}
          <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
            Um bouquet vazio <span className="text-amber-300">não libera nenhuma categoria</span>.
            Para acesso total, não vincule bouquets ao cliente.
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3">
          <Toggle
            checked={form.is_active}
            onChange={(value) => update("is_active", value)}
            label="Bouquet ativo"
          />
          <span>
            <span className="block text-sm text-slate-200">Bouquet ativo</span>
            <span className="block text-[11px] text-slate-500">
              Bouquets inativos não liberam categorias
            </span>
          </span>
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

export default function BouquetsPage() {
  const { notify } = useToast();
  const [bouquets, setBouquets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [togglingId, setTogglingId] = useState(null);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [bouquetData, categoryData] = await Promise.all([
        api.get("/bouquets"),
        api.get("/categories"),
      ]);
      setBouquets(bouquetData.items);
      setCategories(categoryData.items);
    } catch (err) {
      setError(err.message || "Falha ao carregar bouquets.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Bouquets — Nexus IPTV";
    load();
  }, []);

  function openCreate() {
    setEditing(null);
    setFormOpen(true);
  }

  function openEdit(bouquet) {
    setEditing(bouquet);
    setFormOpen(true);
  }

  async function handleToggle(bouquet) {
    setTogglingId(bouquet.id);
    try {
      const updated = await api.patch(`/bouquets/${bouquet.id}`, { is_active: !bouquet.is_active });
      setBouquets((current) => current.map((item) => (item.id === bouquet.id ? updated : item)));
      notify(updated.is_active ? "Bouquet ativado." : "Bouquet desativado.", "success");
    } catch (err) {
      notify(err.message || "Não foi possível alterar o bouquet.", "error");
    } finally {
      setTogglingId(null);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await api.delete(`/bouquets/${deleting.id}`);
      notify("Bouquet excluído.", "success");
      setDeleting(null);
      load();
    } catch (err) {
      notify(err.message || "Não foi possível excluir o bouquet.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Conteúdo"
        title="Bouquets"
        description="Monte planos de acesso combinando categorias. O cliente vinculado verá somente o que o bouquet liberar."
        actions={
          <>
            <Button variant="secondary" onClick={load} disabled={loading}>
              <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
              Atualizar
            </Button>
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" />
              Novo bouquet
            </Button>
          </>
        }
      />

      {error ? (
        <Card>
          <EmptyState
            icon={ListFilter}
            title="Erro ao carregar bouquets"
            description={error}
            action={<Button onClick={load}>Tentar novamente</Button>}
          />
        </Card>
      ) : loading ? (
        <Card>
          <LoadingState label="Carregando bouquets..." />
        </Card>
      ) : bouquets.length === 0 ? (
        <Card>
          <EmptyState
            icon={ListFilter}
            title="Nenhum bouquet cadastrado"
            description="Crie um bouquet para restringir o catálogo de um cliente. Sem bouquet, o cliente acessa todas as categorias ativas."
            action={
              <Button onClick={openCreate}>
                <Plus className="h-4 w-4" />
                Criar bouquet
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {bouquets.map((bouquet) => (
            <Card key={bouquet.id} className="surface-hover flex flex-col p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <div className="rounded-xl border border-violet-400/15 bg-violet-400/10 p-2.5 text-violet-300">
                    <ListFilter className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-sm font-semibold text-white">{bouquet.name}</h2>
                    <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-slate-500">
                      {bouquet.description || "Sem descrição."}
                    </p>
                  </div>
                </div>
                <Badge tone={bouquet.is_active ? "emerald" : "slate"}>
                  {bouquet.is_active ? "Ativo" : "Inativo"}
                </Badge>
              </div>

              <div className="mt-4 flex flex-wrap gap-1.5">
                {bouquet.categories.length === 0 ? (
                  <Badge tone="amber">Sem categorias · sem acesso</Badge>
                ) : (
                  <>
                    {bouquet.categories.slice(0, 4).map((category) => (
                      <Badge key={category.id} tone="brand">
                        {category.name}
                      </Badge>
                    ))}
                    {bouquet.categories.length > 4 && (
                      <Badge tone="slate">+{bouquet.categories.length - 4}</Badge>
                    )}
                  </>
                )}
              </div>

              <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl border border-white/[0.05] bg-slate-950/30 p-3">
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">Categorias</p>
                  <p className="mt-0.5 flex items-center gap-1 text-sm font-semibold text-slate-200">
                    <FolderTree className="h-3.5 w-3.5 text-slate-500" />
                    {bouquet.category_count}
                  </p>
                </div>
                <div>
                  <p className="text-[10px] uppercase tracking-wider text-slate-600">Clientes</p>
                  <p className="mt-0.5 flex items-center gap-1 text-sm font-semibold text-slate-200">
                    <Users className="h-3.5 w-3.5 text-slate-500" />
                    {bouquet.client_count}
                  </p>
                </div>
                <div className="flex items-end justify-end">
                  <Toggle
                    checked={bouquet.is_active}
                    onChange={() => handleToggle(bouquet)}
                    disabled={togglingId === bouquet.id}
                    label={`Ativar ${bouquet.name}`}
                  />
                </div>
              </div>

              <div className="mt-auto flex items-center justify-end gap-1 pt-3">
                <Button variant="ghost" size="sm" onClick={() => openEdit(bouquet)}>
                  <Pencil className="h-3.5 w-3.5" />
                  Editar
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setDeleting(bouquet)}
                  disabled={bouquet.client_count > 0}
                  title={
                    bouquet.client_count > 0
                      ? "Desvincule os clientes antes de excluir"
                      : "Excluir bouquet"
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

      <BouquetForm
        open={formOpen}
        onClose={() => setFormOpen(false)}
        bouquet={editing}
        categories={categories}
        onSaved={load}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Excluir bouquet"
        description={
          deleting
            ? `O bouquet "${deleting.name}" será removido permanentemente.`
            : ""
        }
        confirmLabel="Excluir bouquet"
      />
    </div>
  );
}
