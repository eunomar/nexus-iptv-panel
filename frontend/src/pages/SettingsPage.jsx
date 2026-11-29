import { useEffect, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  Database,
  Globe2,
  KeyRound,
  LockKeyhole,
  RadioTower,
  Server,
  ShieldCheck,
  TriangleAlert,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import {
  Badge,
  Button,
  Card,
  CopyButton,
  Field,
  Input,
  LoadingState,
  PageHeader,
} from "../components/ui";
import { cn } from "../utils";

function EndpointRow({ method, path, description }) {
  const full = `${window.location.origin}${path}`;
  return (
    <div className="flex flex-col gap-2 border-t border-white/[0.05] py-3 first:border-t-0 sm:flex-row sm:items-center">
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <Badge tone={method === "GET" ? "brand" : "emerald"} className="mt-0.5 shrink-0 font-mono">
          {method}
        </Badge>
        <div className="min-w-0">
          <p className="break-all font-mono text-xs text-slate-300">{full}</p>
          <p className="mt-0.5 text-[11px] text-slate-500">{description}</p>
        </div>
      </div>
      <CopyButton value={full} label="Copiar" />
    </div>
  );
}

export default function SettingsPage() {
  const { admin } = useAuth();
  const { notify } = useToast();
  const [system, setSystem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    document.title = "Configurações — Nexus IPTV";
    api
      .get("/system/info")
      .then(setSystem)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  async function handlePasswordChange(event) {
    event.preventDefault();
    setError("");
    if (newPassword.length < 8) {
      setError("A nova senha deve ter pelo menos 8 caracteres.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("A confirmação da nova senha não confere.");
      return;
    }
    setSaving(true);
    try {
      const result = await api.post("/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      notify(result.message || "Senha alterada com sucesso.", "success");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err.message || "Não foi possível alterar a senha.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <>
        <PageHeader title="Configurações" description="Informações do servidor e segurança." />
        <Card>
          <LoadingState />
        </Card>
      </>
    );
  }

  const serverUrl = system?.public_base_url || window.location.origin;

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Sistema"
        title="Configurações"
        description="Consulte o modo de operação, endpoints públicos e gerencie a segurança do administrador."
        actions={
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="focus-ring inline-flex h-10 items-center justify-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-4 text-sm text-slate-200 transition hover:bg-white/[0.08]"
          >
            <BookOpen className="h-4 w-4" />
            Abrir Swagger
          </a>
        }
      />

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="space-y-5 xl:col-span-2">
          <Card>
            <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-white">Servidor e entrega</h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Parâmetros ativos carregados do ambiente
                </p>
              </div>
              <Server className="h-4 w-4 text-slate-500" />
            </div>
            <div className="grid gap-3 p-5 sm:grid-cols-2">
              {[
                {
                  icon: RadioTower,
                  label: "Modo de stream",
                  value: system?.stream_mode === "proxy" ? "Proxy" : "Redirect 302",
                  hint:
                    system?.stream_mode === "proxy"
                      ? "O backend repassa os bytes do vídeo."
                      : "O player é redirecionado para a origem.",
                },
                {
                  icon: ShieldCheck,
                  label: "Limite de conexões",
                  value: system?.strict_connection_limit ? "Estrito" : "Não estrito",
                  hint:
                    system?.strict_connection_limit
                      ? "Aplicado pelo proxy em tempo real."
                      : "Não é possível medir desconexões em redirect.",
                },
                {
                  icon: Database,
                  label: "Banco de dados",
                  value: system?.database === "postgresql" ? "PostgreSQL" : "SQLite",
                  hint: "Definido por DATABASE_URL.",
                },
                {
                  icon: Globe2,
                  label: "Fuso horário",
                  value: system?.timezone || "UTC",
                  hint: "Usado na API Xtream e nos vencimentos.",
                },
              ].map(({ icon: Icon, label, value, hint }) => (
                <div
                  key={label}
                  className="rounded-xl border border-white/[0.06] bg-slate-950/30 p-4"
                >
                  <div className="flex items-center justify-between">
                    <p className="text-[11px] uppercase tracking-wider text-slate-500">{label}</p>
                    <Icon className="h-4 w-4 text-slate-500" />
                  </div>
                  <p className="mt-2 text-base font-semibold text-slate-100">{value}</p>
                  <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">{hint}</p>
                </div>
              ))}
            </div>
            {system?.stream_mode !== "proxy" && (
              <div className="mx-5 mb-5 flex items-start gap-3 rounded-xl border border-amber-400/20 bg-amber-400/[0.07] p-3.5">
                <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
                <p className="text-[11px] leading-relaxed text-amber-100/80">
                  No modo <strong>redirect</strong>, o limite de conexões simultâneas não pode ser
                  aplicado com precisão, pois o player fala diretamente com a origem. Para exigir o
                  limite, use <code className="rounded bg-slate-950/40 px-1">STREAM_MODE=proxy</code>{" "}
                  (consome banda do servidor).
                </p>
              </div>
            )}
          </Card>

          <Card>
            <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-4">
              <div>
                <h2 className="text-sm font-semibold text-white">Endpoints públicos</h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  URLs que os players usam. Configure PUBLIC_BASE_URL em produção.
                </p>
              </div>
              <Globe2 className="h-4 w-4 text-slate-500" />
            </div>
            <div className="px-5 py-2">
              <EndpointRow method="GET" path="/player_api.php" description="Login e metadados Xtream Codes" />
              <EndpointRow
                method="GET"
                path="/get.php?username=USER&password=PASS&type=m3u_plus"
                description="Playlist M3U completa"
              />
              <EndpointRow method="GET" path="/xmltv.php" description="Guia EPG XMLTV" />
              <EndpointRow
                method="GET"
                path="/live/{username}/{password}/{stream_id}.ts"
                description="Entrega do stream (redirect/proxy)"
              />
            </div>
            <div className="mx-5 mb-5 rounded-xl border border-white/[0.06] bg-slate-950/30 p-3.5">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  Servidor para o app
                </p>
                <CopyButton value={serverUrl} label="Copiar" />
              </div>
              <p className="mt-1 break-all font-mono text-xs text-slate-300">{serverUrl}</p>
            </div>
          </Card>
        </div>

        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex items-center gap-3">
              <div className="rounded-xl border border-brand-400/15 bg-brand-400/10 p-2.5 text-brand-300">
                <KeyRound className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-semibold text-white">Alterar senha</h2>
                <p className="text-[11px] text-slate-500">Conta: {admin?.username}</p>
              </div>
            </div>
            <form onSubmit={handlePasswordChange} className="mt-5 space-y-3">
              <Field label="Senha atual">
                <Input
                  type="password"
                  value={currentPassword}
                  onChange={(event) => setCurrentPassword(event.target.value)}
                  autoComplete="current-password"
                  required
                />
              </Field>
              <Field label="Nova senha" hint="Mínimo de 8 caracteres.">
                <Input
                  type="password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </Field>
              <Field label="Confirmar nova senha">
                <Input
                  type="password"
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </Field>
              {error && (
                <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3 py-2 text-xs text-rose-200">
                  {error}
                </div>
              )}
              <Button type="submit" className="w-full" loading={saving}>
                <LockKeyhole className="h-4 w-4" />
                Atualizar senha
              </Button>
            </form>
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Versão</h2>
              <Badge tone="emerald">
                <CheckCircle2 className="h-3 w-3" />
                v{system?.version || "1.0.0"}
              </Badge>
            </div>
            <div className="mt-4 space-y-2.5 text-xs">
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Aplicação</span>
                <span className="text-slate-300">{system?.app_name}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Ambiente</span>
                <span className={cn("text-slate-300", system?.environment !== "production" && "text-amber-300")}>
                  {system?.environment}
                </span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-500">Documentação</span>
                <a href="/docs" target="_blank" rel="noreferrer" className="text-brand-300 hover:underline">
                  /docs
                </a>
              </div>
            </div>
            <p className="mt-4 border-t border-white/[0.05] pt-3 text-[11px] leading-relaxed text-slate-500">
              Para mudar o modo de stream, banco ou URL pública, edite as variáveis no{" "}
              <code className="rounded bg-slate-950/60 px-1">.env</code> e reinicie o backend.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}
