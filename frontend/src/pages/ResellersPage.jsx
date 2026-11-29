import { useEffect, useState } from "react";
import {
  CalendarClock,
  Check,
  CreditCard,
  Pencil,
  Plus,
  RefreshCw,
  Store,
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
  Toggle,
} from "../components/ui";
import { cn, formatDateTime, relativeTime } from "../utils";

function ResellerForm({ open, onClose, reseller, onSaved }) {
  const { notify } = useToast();
  const [form, setForm] = useState({
    username: "",
    password: "",
    full_name: "",
    login_credits: 0,
    is_active: true,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setForm({
      username: reseller?.username || "",
      password: "",
      full_name: reseller?.full_name || "",
      login_credits: reseller?.login_credits ?? 0,
      is_active: reseller?.is_active ?? true,
    });
    setError("");
  }, [open, reseller]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!/^[A-Za-z0-9_.-]{3,32}$/.test(form.username.trim())) {
      setError("Usuário inválido. Use 3-32 caracteres: letras, números, ponto, hífen ou _.");
      return;
    }
    if (!reseller && form.password.length < 8) {
      setError("A senha deve ter pelo menos 8 caracteres.");
      return;
    }
    if (form.password && form.password.length < 8) {
      setError("A nova senha deve ter pelo menos 8 caracteres.");
      return;
    }
    const credits = Number(form.login_credits);
    if (!reseller && (!Number.isInteger(credits) || credits < 0)) {
      setError("Os créditos iniciais devem ser um número inteiro maior ou igual a zero.");
      return;
    }

    const payload = {
      username: form.username.trim(),
      full_name: form.full_name.trim() || null,
      is_active: form.is_active,
    };
    if (!reseller) payload.login_credits = credits;
    if (form.password) payload.password = form.password;

    setSaving(true);
    try {
      if (reseller) {
        await api.patch(`/resellers/${reseller.id}`, payload);
        notify("Revendedor atualizado.", "success");
      } else {
        await api.post("/resellers", payload);
        notify("Revendedor criado.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar o revendedor.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={reseller ? "Editar revendedor" : "Novo revendedor"}
      description="Defina os créditos iniciais de login. Cada cliente normal consome 1 crédito; testes são ilimitados."
      size="md"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="reseller-form" loading={saving}>
            {reseller ? "Salvar alterações" : "Criar revendedor"}
          </Button>
        </>
      }
    >
      <form id="reseller-form" onSubmit={handleSubmit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Usuário de acesso" required>
            <Input
              value={form.username}
              onChange={(event) => update("username", event.target.value)}
              placeholder="revenda.silva"
              autoComplete="off"
              required
            />
          </Field>
          <Field
            label={reseller ? "Nova senha" : "Senha"}
            required={!reseller}
            hint={reseller ? "Deixe vazio para manter a senha atual." : "Mínimo de 8 caracteres."}
          >
            <Input
              type="password"
              value={form.password}
              onChange={(event) => update("password", event.target.value)}
              autoComplete="new-password"
              required={!reseller}
            />
          </Field>
        </div>

        <Field label="Nome / identificação" hint="Opcional, aparece no painel do revendedor.">
          <Input
            value={form.full_name}
            onChange={(event) => update("full_name", event.target.value)}
            placeholder="Revenda Exemplo"
          />
        </Field>

        {reseller ? (
          <div className="rounded-xl border border-brand-400/15 bg-brand-400/[0.04] p-3.5">
            <p className="text-sm text-slate-200">
              Créditos disponíveis: <strong>{reseller.login_credits}</strong>
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              Use o botão <strong className="text-slate-300">Creditar</strong> na lista para adicionar
              mais logins. Os créditos não expiram.
            </p>
          </div>
        ) : (
          <Field
            label="Créditos iniciais de login"
            hint="Quantos clientes normais a revenda poderá criar. Cada cliente consome 1 crédito; testes são ilimitados."
            required
          >
            <Input
              type="number"
              min="0"
              step="1"
              value={form.login_credits}
              onChange={(event) => update("login_credits", event.target.value)}
              required
            />
          </Field>
        )}

        <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-slate-950/30 px-3.5 py-3">
          <div>
            <p className="text-sm text-slate-200">Revendedor ativo</p>
            <p className="text-[11px] text-slate-500">Desative para bloquear o acesso ao painel.</p>
          </div>
          <Toggle
            checked={form.is_active}
            onChange={(value) => update("is_active", value)}
            label="Revendedor ativo"
          />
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

function CreditModal({ reseller, onClose, onSaved }) {
  const { notify } = useToast();
  const [amount, setAmount] = useState("10");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!reseller) return;
    setAmount("10");
    setError("");
  }, [reseller]);

  async function handleSubmit(event) {
    event.preventDefault();
    const credits = Number(amount);
    if (!Number.isInteger(credits) || credits <= 0) {
      setError("Informe uma quantidade inteira maior que zero.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const updated = await api.post(`/resellers/${reseller.id}/credits`, {
        amount: credits,
      });
      notify(`${credits} crédito(s) adicionado(s) a ${reseller.username}.`, "success");
      onSaved(updated);
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível adicionar os créditos.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={Boolean(reseller)}
      onClose={onClose}
      title="Creditar logins"
      description={reseller ? `Revenda ${reseller.username}` : ""}
      size="sm"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="credit-form" loading={saving}>
            Adicionar créditos
          </Button>
        </>
      }
    >
      <form id="credit-form" onSubmit={handleSubmit} className="space-y-4">
        <div className="rounded-xl border border-brand-400/15 bg-brand-400/[0.04] p-3.5">
          <p className="text-sm text-slate-200">
            Saldo atual: <strong>{reseller?.login_credits ?? 0}</strong> crédito(s)
          </p>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
            Os créditos são permanentes até serem usados na criação de clientes normais. Eles não
            expiram e não são devolvidos ao excluir um cliente.
          </p>
        </div>
        <Field
          label="Quantidade a creditar"
          hint="Cada cliente normal criado consome 1 crédito. Testes não consomem."
          required
        >
          <Input
            type="number"
            min="1"
            step="1"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            required
          />
        </Field>
        {reseller && (
          <p className="text-[11px] text-slate-500">
            Novo saldo após creditar:{" "}
            <strong className="text-slate-300">
              {(reseller.login_credits || 0) + Math.max(0, Number(amount) || 0)}
            </strong>
          </p>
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

export default function ResellersPage() {
  const { notify } = useToast();
  const [resellers, setResellers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [crediting, setCrediting] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const data = await api.get("/resellers");
      setResellers(data.items);
    } catch (err) {
      setError(err.message || "Falha ao carregar revendas.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Revendas — Nexus IPTV";
    load();
  }, []);

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await api.delete(`/resellers/${deleting.id}`);
      notify("Revendedor removido.", "success");
      setDeleting(null);
      await load();
    } catch (err) {
      notify(err.message || "Não foi possível remover o revendedor.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Parceiros"
        title="Revendas"
        description="Crie acessos de revenda, credite logins e acompanhe o saldo. Testes não consomem créditos."
        actions={
          <>
            <Button variant="secondary" onClick={load} disabled={loading}>
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
              Atualizar
            </Button>
            <Button
              onClick={() => {
                setEditing(null);
                setFormOpen(true);
              }}
            >
              <Plus className="h-4 w-4" />
              Nova revenda
            </Button>
          </>
        }
      />

      {error ? (
        <Card>
          <EmptyState
            icon={Store}
            title="Erro ao carregar revendas"
            description={error}
            action={<Button onClick={load}>Tentar novamente</Button>}
          />
        </Card>
      ) : loading && resellers.length === 0 ? (
        <Card>
          <LoadingState label="Carregando revendas..." />
        </Card>
      ) : resellers.length === 0 ? (
        <Card>
          <EmptyState
            icon={Store}
            title="Nenhuma revenda cadastrada"
            description="Crie uma revenda, defina os créditos iniciais e permita que ela faça login para cadastrar clientes."
            action={
              <Button
                onClick={() => {
                  setEditing(null);
                  setFormOpen(true);
                }}
              >
                <Plus className="h-4 w-4" />
                Criar primeira revenda
              </Button>
            }
          />
        </Card>
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[980px] border-collapse">
              <thead>
                <tr>
                  <th className="table-head">Revenda</th>
                  <th className="table-head">Status</th>
                  <th className="table-head">Créditos disponíveis</th>
                  <th className="table-head">Clientes</th>
                  <th className="table-head">Testes</th>
                  <th className="table-head">Último acesso</th>
                  <th className="table-head text-right">Ações</th>
                </tr>
              </thead>
              <tbody>
                {resellers.map((reseller) => (
                  <tr key={reseller.id} className="transition hover:bg-white/[0.015]">
                    <td className="table-cell">
                      <div className="flex items-center gap-3">
                        <div className="rounded-xl border border-brand-400/15 bg-brand-400/10 p-2 text-brand-300">
                          <Store className="h-4 w-4" />
                        </div>
                        <div>
                          <p className="font-medium text-slate-100">
                            {reseller.full_name || reseller.username}
                          </p>
                          <p className="font-mono text-[11px] text-slate-500">@{reseller.username}</p>
                        </div>
                      </div>
                    </td>
                    <td className="table-cell">
                      <Badge tone={reseller.is_active ? "emerald" : "rose"}>
                        {reseller.is_active ? "Ativa" : "Bloqueada"}
                      </Badge>
                    </td>
                    <td className="table-cell">
                      <p className="text-lg font-semibold text-slate-100">
                        {reseller.login_credits}
                      </p>
                      <p className="text-[10px] text-slate-500">
                        crédito(s) para novos logins
                      </p>
                      <Button
                        variant="secondary"
                        size="sm"
                        className="mt-2"
                        onClick={() => setCrediting(reseller)}
                        title="Adicionar créditos de login"
                      >
                        <CreditCard className="h-3.5 w-3.5" />
                        Creditar
                      </Button>
                    </td>
                    <td className="table-cell">
                      <div className="flex items-center gap-2 text-sm text-slate-200">
                        <Users className="h-3.5 w-3.5 text-slate-500" />
                        {reseller.active_count} ativo(s)
                      </div>
                      <p className="text-[10px] text-slate-500">{reseller.client_count} total</p>
                    </td>
                    <td className="table-cell">
                      <Badge tone="violet">
                        <CalendarClock className="h-3 w-3" />
                        {reseller.trial_count} teste(s)
                      </Badge>
                    </td>
                    <td className="table-cell">
                      <p className="text-xs text-slate-400">
                        {reseller.last_login_at ? relativeTime(reseller.last_login_at) : "Nunca"}
                      </p>
                      <p className="text-[10px] text-slate-600">
                        {reseller.last_login_at ? formatDateTime(reseller.last_login_at) : "sem login"}
                      </p>
                    </td>
                    <td className="table-cell">
                      <div className="flex items-center justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => {
                            setEditing(reseller);
                            setFormOpen(true);
                          }}
                          title="Editar revenda"
                        >
                          <Pencil className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => setDeleting(reseller)}
                          title="Excluir revenda"
                          className="hover:bg-rose-400/10 hover:text-rose-300"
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
        </Card>
      )}

      <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-white/[0.05] bg-white/[0.015] p-4 text-[11px] leading-relaxed text-slate-500">
        <Check className="mt-0.5 h-4 w-4 shrink-0 text-slate-600" />
        <p>
          Cada cliente normal criado consome 1 crédito de login. Os créditos não expiram e não são
          devolvidos ao excluir um cliente. O administrador pode creditar mais logins a qualquer
          momento. Os testes têm validade máxima de 6 horas e são ilimitados.
        </p>
      </div>

      <ResellerForm
        open={formOpen}
        onClose={() => setFormOpen(false)}
        reseller={editing}
        onSaved={load}
      />

      <CreditModal
        reseller={crediting}
        onClose={() => setCrediting(null)}
        onSaved={load}
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Excluir revenda"
        description={
          deleting
            ? `A revenda "${deleting.username}" perderá o acesso. Só é possível excluir quando não houver clientes ou testes vinculados.`
            : ""
        }
        confirmLabel="Excluir revenda"
      />
    </div>
  );
}
