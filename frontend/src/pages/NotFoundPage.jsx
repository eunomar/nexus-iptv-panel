import { Link } from "react-router-dom";
import { Compass } from "lucide-react";
import { EmptyState } from "../components/ui";

export default function NotFoundPage() {
  return (
    <EmptyState
      icon={Compass}
      title="Página não encontrada"
      description="O caminho que você tentou acessar não existe neste painel."
      action={
        <Link
          to="/"
          className="inline-flex h-10 items-center justify-center rounded-xl bg-brand-400 px-4 text-sm font-medium text-slate-950 transition hover:bg-brand-300"
        >
          Voltar ao dashboard
        </Link>
      }
    />
  );
}
