import { useEffect, useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Eye,
  EyeOff,
  Layers3,
  LockKeyhole,
  RadioTower,
  ShieldCheck,
  Tv2,
  UserRound,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { Button, Field, Input, Logo, Spinner } from "../components/ui";

const FEATURES = [
  { icon: Tv2, title: "Canais organizados", text: "Categorias, logos, EPG ID e ativação por canal." },
  { icon: Layers3, title: "Bouquets por cliente", text: "Controle exatamente o que cada assinante enxerga." },
  { icon: RadioTower, title: "Compatível com Xtream", text: "XCIPTV, Smarters e qualquer player com get.php." },
];

export default function LoginPage() {
  const { admin, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    document.title = "Entrar — Nexus IPTV";
  }, []);

  if (!loading && admin) {
    return <Navigate to={admin.role === "reseller" ? "/revenda" : "/"} replace />;
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="h-7 w-7" />
      </div>
    );
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const account = await login(username, password);
      if (account.role === "reseller") {
        navigate("/revenda", { replace: true });
        return;
      }
      const from = location.state?.from;
      navigate(from && from !== "/login" ? from : "/", { replace: true });
    } catch (err) {
      setError(err.message || "Não foi possível entrar.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="relative flex min-h-screen overflow-hidden">
      <div className="pointer-events-none absolute -left-40 -top-40 h-[32rem] w-[32rem] rounded-full bg-brand-500/10 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-48 right-0 h-[34rem] w-[34rem] rounded-full bg-indigo-500/10 blur-3xl" />

      <section className="relative hidden w-[52%] flex-col justify-between border-r border-white/[0.06] p-12 lg:flex xl:p-16">
        <Logo />
        <div className="max-w-xl">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-brand-400/20 bg-brand-400/5 px-3 py-1.5 text-[11px] font-medium text-brand-200">
            <ShieldCheck className="h-3.5 w-3.5" />
            Painel administrativo seguro
          </p>
          <h1 className="text-4xl font-semibold leading-[1.12] tracking-tight text-white xl:text-5xl">
            Sua operação IPTV,
            <br />
            <span className="bg-gradient-to-r from-brand-300 via-cyan-200 to-indigo-300 bg-clip-text text-transparent">
              simples e sob controle.
            </span>
          </h1>
          <div className="mt-10 grid gap-3">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <div
                key={title}
                className="flex items-start gap-3 rounded-2xl border border-white/[0.06] bg-white/[0.025] p-4 backdrop-blur-sm"
              >
                <div className="rounded-xl border border-white/10 bg-slate-950/50 p-2 text-brand-300">
                  <Icon className="h-4 w-4" />
                </div>
                <div>
                  <p className="text-sm font-medium text-slate-200">{title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{text}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
        <p className="text-xs text-slate-600">Nexus IPTV Panel · v1.0</p>
      </section>

      <section className="relative flex w-full items-center justify-center px-4 py-10 sm:px-8 lg:w-[48%]">
        <div className="w-full max-w-md">
          <div className="mb-8 flex justify-center lg:hidden">
            <Logo />
          </div>
          <div className="surface p-6 sm:p-8">
            <div className="mb-7">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-2xl border border-brand-400/20 bg-brand-400/10 text-brand-300">
                <LockKeyhole className="h-5 w-5" />
              </div>
              <h2 className="text-2xl font-semibold tracking-tight text-white">Acessar o painel</h2>
              <p className="mt-1.5 text-sm text-slate-400">
                Use as credenciais de administrador para continuar.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <Field label="Usuário" required>
                <div className="relative">
                  <UserRound className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
                  <Input
                    value={username}
                    onChange={(event) => setUsername(event.target.value)}
                    placeholder="admin"
                    autoComplete="username"
                    autoFocus
                    required
                    className="pl-10"
                  />
                </div>
              </Field>

              <Field label="Senha" required>
                <div className="relative">
                  <Input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder="••••••••"
                    autoComplete="current-password"
                    required
                    className="pr-11"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((current) => !current)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-500 transition hover:bg-white/5 hover:text-slate-300"
                    aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </Field>

              {error && (
                <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3.5 py-2.5 text-sm text-rose-200">
                  {error}
                </div>
              )}

              <Button type="submit" size="lg" className="w-full" loading={submitting}>
                Entrar no painel
                {!submitting && <ArrowRight className="h-4 w-4" />}
              </Button>
            </form>

          </div>

          <p className="mt-6 text-center text-[11px] text-slate-600">
            Nexus IPTV não hospeda conteúdo. Gerencie apenas fontes autorizadas.
          </p>
        </div>
      </section>
    </div>
  );
}
