import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, KeyRound, ShieldCheck, Timer, Users } from "lucide-react";
import { api } from "../api/client";
import { Badge, Button, Card, EmptyState, LoadingState, PageHeader } from "../components/ui";
import { cn } from "../utils";

function Metric({ icon: Icon, label, value, detail, tone = "brand" }) {
  const tones = {
    brand: "border-brand-400/15 bg-brand-400/10 text-brand-300",
    violet: "border-violet-400/15 bg-violet-400/10 text-violet-300",
    amber: "border-amber-400/15 bg-amber-400/10 text-amber-300",
    emerald: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  };
  return (
    <Card className="p-5">
      <div className={cn("mb-3 inline-flex rounded-xl border p-2.5", tones[tone])}>
        <Icon className="h-4 w-4" />
      </div>
      <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mt-1.5 text-2xl font-semibold tracking-tight text-white">{value}</p>
      <p className="mt-0.5 text-[11px] text-slate-500">{detail}</p>
    </Card>
  );
}

export default function ResellerDashboardPage() {
  const navigate = useNavigate();
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      setOverview(await api.get("/reseller/overview"));
    } catch (err) {
      setError(err.message || "Falha ao carregar os dados da revenda.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Dashboard da revenda — Nexus IPTV";
    load();
  }, []);

  if (loading) {
    return (
      <Card>
        <LoadingState label="Carregando sua revenda..." />
      </Card>
    );
  }

  if (error || !overview) {
    return (
      <Card>
        <EmptyState
          icon={KeyRound}
          title="Erro ao carregar a revenda"
          description={error || "Não foi possível obter os dados."}
          action={<Button onClick={load}>Tentar novamente</Button>}
        />
      </Card>
    );
  }

  const available = overview.login_credits;

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Revenda"
        title="Dashboard"
        description="Acompanhe seus créditos de login, os clientes criados e quantos logins ainda pode disponibilizar."
        actions={
          <Button onClick={() => navigate("/revenda/clientes")}>
            <Users className="h-4 w-4" />
            Gerenciar clientes
          </Button>
        }
      />

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="relative overflow-hidden border-brand-400/20 p-6 lg:col-span-2">
          <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-brand-400/10 blur-3xl" />
          <div className="relative flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <div className="flex items-center gap-2 text-brand-300">
                <KeyRound className="h-4 w-4" />
                <p className="text-[11px] font-medium uppercase tracking-[0.18em]">
                  Logins disponíveis
                </p>
              </div>
              <p className="mt-4 text-6xl font-semibold tracking-tight text-white">{available}</p>
              <p className="mt-2 text-sm text-slate-400">
                créditos disponíveis para criar novos clientes
              </p>
              <p className="mt-3 text-[11px] text-slate-500">
                {overview.client_count} cliente(s) normal(is) já criado(s) · testes não consomem
                créditos
              </p>
            </div>
            <Badge tone={available > 0 ? "emerald" : "rose"}>
              {available > 0 ? `${available} crédito(s) de login` : "Sem créditos"}
            </Badge>
          </div>
        </Card>

        <Card className="flex flex-col justify-between p-6">
          <div>
            <div className="flex items-center gap-2 text-amber-300">
              <Timer className="h-4 w-4" />
              <p className="text-[11px] font-medium uppercase tracking-[0.18em]">
                Testes ilimitados
              </p>
            </div>
            <p className="mt-4 text-3xl font-semibold text-white">{overview.trial_count}</p>
            <p className="mt-1 text-sm text-slate-400">teste(s) criado(s) por esta revenda</p>
            <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
              Criar testes não consome sua cota de logins. Cada teste tem validade máxima de 6 horas.
            </p>
          </div>
          <Button
            variant="secondary"
            className="mt-5 w-full"
            onClick={() => navigate("/revenda/clientes")}
          >
            Criar novo teste
            <ArrowRight className="h-4 w-4" />
          </Button>
        </Card>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Metric
          icon={Users}
          label="Clientes criados"
          value={overview.client_count}
          detail="clientes normais que ocupam a cota"
          tone="brand"
        />
        <Metric
          icon={ShieldCheck}
          label="Clientes ativos"
          value={overview.active_count}
          detail="clientes normais ativos e dentro da validade"
          tone="emerald"
        />
        <Metric
          icon={Timer}
          label="Testes criados"
          value={overview.trial_count}
          detail="testes ilimitados, sem consumir créditos"
          tone="violet"
        />
      </div>

      <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-white/[0.05] bg-white/[0.015] p-4 text-[11px] leading-relaxed text-slate-500">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-slate-600" />
        <p>
          Cada cliente normal criado consome <strong className="text-slate-300">1 crédito</strong>{" "}
          de login. Os créditos não expiram e não são devolvidos ao excluir um cliente. Para
          receber mais créditos, solicite ao administrador. Testes continuam ilimitados.
        </p>
      </div>
    </div>
  );
}
