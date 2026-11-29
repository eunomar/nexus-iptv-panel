import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CalendarClock,
  CalendarDays,
  CalendarPlus,
  CheckCircle2,
  ChevronDown,
  CloudUpload,
  Database,
  Film,
  ImageOff,
  Layers3,
  Link2,
  Loader2,
  Pencil,
  Plus,
  RefreshCw,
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
  Field,
  Input,
  LoadingState,
  Modal,
  PageHeader,
  Pagination,
  SearchInput,
  Select,
  Textarea,
  Toggle,
} from "../components/ui";
import { cn, formatDateTime, formatInterval, relativeTime } from "../utils";

const PAGE_SIZE = 24;

function SourceStatus({ status }) {
  if (status === "syncing") {
    return (
      <Badge tone="brand">
        <Loader2 className="h-3 w-3 animate-spin" />
        Sincronizando
      </Badge>
    );
  }
  if (status === "success") {
    return (
      <Badge tone="emerald">
        <CheckCircle2 className="h-3 w-3" />
        Sincronizado
      </Badge>
    );
  }
  if (status === "error") {
    return (
      <Badge tone="rose">
        <AlertTriangle className="h-3 w-3" />
        Erro
      </Badge>
    );
  }
  return (
    <Badge tone="slate">
      <CalendarDays className="h-3 w-3" />
      Aguardando
    </Badge>
  );
}

function StatCard({ icon: Icon, label, value, detail, tone = "brand" }) {
  const tones = {
    brand: "border-brand-400/15 bg-brand-400/10 text-brand-300",
    violet: "border-violet-400/15 bg-violet-400/10 text-violet-300",
    amber: "border-amber-400/15 bg-amber-400/10 text-amber-300",
    emerald: "border-emerald-400/15 bg-emerald-400/10 text-emerald-300",
  };
  return (
    <Card className="p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</p>
          <p className="mt-1.5 text-2xl font-semibold tracking-tight text-white">
            {Number(value || 0).toLocaleString("pt-BR")}
          </p>
          <p className="mt-0.5 text-[11px] text-slate-500">{detail}</p>
        </div>
        <div className={cn("rounded-xl border p-2.5", tones[tone] || tones.brand)}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </Card>
  );
}

function SourceModal({ open, onClose, onCreated }) {
  const { notify } = useToast();
  const [mode, setMode] = useState("url");
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);
  const [autoSync, setAutoSync] = useState(false);
  const [intervalHours, setIntervalHours] = useState("6");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setMode("url");
    setName("");
    setUrl("");
    setFile(null);
    setAutoSync(false);
    setIntervalHours("6");
    setError("");
  }, [open]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!name.trim()) {
      setError("Informe um nome para identificar esta fonte.");
      return;
    }
    if (mode === "url" && !/^https?:\/\/.+/i.test(url.trim())) {
      setError("Informe uma URL de playlist válida.");
      return;
    }
    if (mode === "file" && !file) {
      setError("Selecione o arquivo .m3u ou .m3u8.");
      return;
    }
    if (mode === "file" && file.size > 512 * 1024 * 1024) {
      setError("O arquivo excede o limite de 512 MB.");
      return;
    }
    const intervalMinutes = Math.round((Number(intervalHours) || 6) * 60);
    if (mode === "url" && autoSync && intervalMinutes < 5) {
      setError("O intervalo mínimo é de 5 minutos.");
      return;
    }

    setSaving(true);
    try {
      let source;
      if (mode === "url") {
        source = await api.post("/media/sources", {
          name: name.trim(),
          url: url.trim(),
          auto_sync_enabled: autoSync,
          sync_interval_minutes: Math.max(5, intervalMinutes),
        });
      } else {
        const formData = new FormData();
        formData.append("name", name.trim());
        formData.append("file", file);
        source = await api.upload("/media/sources/upload", formData);
      }
      await api.post(`/media/sources/${source.id}/sync`);
      notify("Fonte criada. A sincronização foi iniciada.", "success");
      onCreated();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível adicionar a fonte.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Adicionar lista M3U"
      description="Envie um arquivo ou informe a URL da playlist. Filmes, séries e episódios serão importados automaticamente."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="media-source-form" loading={saving}>
            {saving ? "Enviando..." : "Adicionar e sincronizar"}
          </Button>
        </>
      }
    >
      <form id="media-source-form" onSubmit={handleSubmit} className="space-y-5">
        <div className="grid grid-cols-2 gap-2 rounded-xl border border-white/[0.06] bg-slate-950/40 p-1.5">
          {[
            { value: "url", label: "URL da playlist", icon: Link2 },
            { value: "file", label: "Enviar arquivo", icon: CloudUpload },
          ].map(({ value, label, icon: Icon }) => (
            <button
              type="button"
              key={value}
              onClick={() => setMode(value)}
              className={cn(
                "flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition",
                mode === value
                  ? "bg-brand-400/15 text-brand-100 ring-1 ring-inset ring-brand-400/25"
                  : "text-slate-500 hover:bg-white/[0.04] hover:text-slate-300",
              )}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>

        <Field label="Nome da fonte" required hint="Ex.: Catálogo principal, Lista do provedor X.">
          <Input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Minha lista de filmes e séries"
            maxLength={160}
            required
          />
        </Field>

        {mode === "url" ? (
          <Field
            label="URL da playlist M3U"
            required
            hint="A URL precisa estar acessível pelo servidor. Aceita http:// ou https://."
          >
            <Input
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              placeholder="https://provedor.com/playlist.m3u"
              className="font-mono text-xs"
              required
            />
          </Field>
        ) : (
          <Field
            label="Arquivo da playlist"
            required
            hint="Aceita .m3u e .m3u8, até 512 MB. O arquivo fica armazenado no servidor para futuras sincronizações."
          >
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-slate-950/40 px-4 py-7 text-center transition hover:border-brand-400/40 hover:bg-brand-400/[0.03]">
              <CloudUpload className="mb-2 h-6 w-6 text-brand-300" />
              <span className="text-sm text-slate-200">
                {file ? file.name : "Clique para selecionar a playlist"}
              </span>
              <span className="mt-1 text-[11px] text-slate-500">
                {file
                  ? `${(file.size / 1024 / 1024).toFixed(1)} MB`
                  : "M3U / M3U8 · máximo 512 MB"}
              </span>
              <input
                type="file"
                accept=".m3u,.m3u8,audio/x-mpegurl,application/vnd.apple.mpegurl,text/plain"
                className="hidden"
                onChange={(event) => setFile(event.target.files?.[0] || null)}
              />
            </label>
          </Field>
        )}

        {mode === "url" && (
          <div className="rounded-xl border border-white/[0.06] bg-white/[0.025] p-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-medium text-slate-200">Sincronização automática</p>
                <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">
                  Reimporta esta URL periodicamente para atualizar filmes e séries.
                </p>
              </div>
              <Toggle
                checked={autoSync}
                onChange={setAutoSync}
                label="Sincronização automática"
              />
            </div>
            {autoSync && (
              <div className="mt-3 max-w-xs">
                <Field label="Intervalo em horas" hint="Mínimo de 5 minutos (0,1 hora).">
                  <Input
                    type="number"
                    min="0.1"
                    max="168"
                    step="0.1"
                    value={intervalHours}
                    onChange={(event) => setIntervalHours(event.target.value)}
                  />
                </Field>
                <p className="mt-1 text-[11px] text-brand-300">
                  A cada {formatInterval(Math.max(5, Math.round((Number(intervalHours) || 6) * 60)))}
                </p>
              </div>
            )}
          </div>
        )}

        <div className="flex items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.025] p-3.5">
          <Database className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
          <p className="text-[11px] leading-relaxed text-slate-500">
            O catálogo é sincronizado em segundo plano. Listas grandes podem levar alguns minutos;
            você pode acompanhar o status em <strong className="text-slate-300">Fontes M3U</strong>.
            Uma nova sincronização substitui os itens daquela fonte.
          </p>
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

function SourceCard({ source, syncing, onSync, onDelete, onSchedule }) {
  const isSyncing = source.last_sync_status === "syncing" || syncing;
  return (
    <Card className="p-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex min-w-0 items-start gap-3">
          <div className="rounded-xl border border-brand-400/15 bg-brand-400/10 p-2.5 text-brand-300">
            <Database className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h3 className="truncate text-sm font-semibold text-white">{source.name}</h3>
            <p className="mt-0.5 truncate text-[11px] text-slate-500">
              {source.source_type === "upload" ? "Arquivo enviado" : source.url}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <SourceStatus status={source.last_sync_status} />
              <Badge tone="slate">{source.source_type === "upload" ? "Upload" : "URL"}</Badge>
              {source.source_type === "url" && source.auto_sync_enabled && (
                <Badge tone="violet">
                  <CalendarClock className="h-3 w-3" />
                  Automático
                </Badge>
              )}
            </div>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onSync(source)}
            disabled={isSyncing}
            title="Sincronizar novamente"
          >
            {isSyncing ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" />
            )}
            {isSyncing ? "Sincronizando" : "Sincronizar agora"}
          </Button>
          {source.source_type === "url" && (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => onSchedule(source)}
              title="Configurar agendamento"
            >
              <CalendarClock className="h-4 w-4" />
            </Button>
          )}
          <Button
            variant="ghost"
            size="icon"
            onClick={() => onDelete(source)}
            disabled={isSyncing}
            title="Excluir fonte"
            className="hover:bg-rose-400/10 hover:text-rose-300"
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl border border-white/[0.05] bg-slate-950/30 p-3">
        <div>
          <p className="text-[10px] uppercase tracking-wider text-slate-600">Filmes</p>
          <p className="mt-0.5 text-sm font-semibold text-slate-200">
            {Number(source.movie_count).toLocaleString("pt-BR")}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase tracking-wider text-slate-600">Séries</p>
          <p className="mt-0.5 text-sm font-semibold text-slate-200">
            {Number(source.series_count).toLocaleString("pt-BR")}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase tracking-wider text-slate-600">Episódios</p>
          <p className="mt-0.5 text-sm font-semibold text-slate-200">
            {Number(source.episode_count).toLocaleString("pt-BR")}
          </p>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
        <span>
          {source.last_sync_finished_at
            ? `Última sync ${relativeTime(source.last_sync_finished_at)} · ${formatDateTime(
                source.last_sync_finished_at,
              )}`
            : "Nunca sincronizada"}
        </span>
        {source.sync_duration_seconds != null && (
          <span>{source.sync_duration_seconds}s de processamento</span>
        )}
      </div>

      {source.source_type === "url" && (
        <div className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-white/[0.04] bg-white/[0.015] px-3 py-2 text-[11px] text-slate-500">
          <CalendarClock className="h-3.5 w-3.5 text-slate-600" />
          {source.auto_sync_enabled ? (
            <span>
              A cada {formatInterval(source.sync_interval_minutes)}
              {source.next_sync_at
                ? ` · próxima ${relativeTime(source.next_sync_at)} (${formatDateTime(source.next_sync_at)})`
                : " · aguardando agendamento"}
            </span>
          ) : (
            <span>Sincronização automática desativada</span>
          )}
        </div>
      )}

      {source.last_sync_error && (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-rose-400/15 bg-rose-400/[0.06] p-2.5 text-[11px] leading-relaxed text-rose-200">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span className="break-words">{source.last_sync_error}</span>
        </div>
      )}
    </Card>
  );
}

function ScheduleModal({ source, onClose, onSaved }) {
  const { notify } = useToast();
  const [enabled, setEnabled] = useState(false);
  const [hours, setHours] = useState("6");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!source) return;
    setEnabled(Boolean(source.auto_sync_enabled));
    setHours(String(Math.max(0.1, (source.sync_interval_minutes || 360) / 60)));
    setError("");
  }, [source]);

  async function handleSave(event) {
    event.preventDefault();
    const interval = Math.max(5, Math.round((Number(hours) || 6) * 60));
    if (enabled && interval < 5) {
      setError("O intervalo mínimo é de 5 minutos.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      const updated = await api.patch(`/media/sources/${source.id}`, {
        auto_sync_enabled: enabled,
        sync_interval_minutes: interval,
      });
      notify(
        enabled
          ? `Agendamento salvo: a cada ${formatInterval(updated.sync_interval_minutes)}.`
          : "Sincronização automática desativada.",
        "success",
      );
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar o agendamento.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={Boolean(source)}
      onClose={onClose}
      title="Agendamento de sincronização"
      description={source ? source.name : ""}
      size="sm"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="schedule-form" loading={saving}>
            Salvar agendamento
          </Button>
        </>
      }
    >
      <form id="schedule-form" onSubmit={handleSave} className="space-y-4">
        <div className="flex items-center gap-3 rounded-xl border border-white/[0.06] bg-slate-950/30 px-3.5 py-3">
          <Toggle
            checked={enabled}
            onChange={setEnabled}
            label="Ativar sincronização automática"
          />
          <div>
            <p className="text-sm text-slate-200">Sincronizar automaticamente</p>
            <p className="text-[11px] text-slate-500">
              O servidor baixa a URL e atualiza o catálogo no intervalo definido.
            </p>
          </div>
        </div>

        <Field label="Intervalo em horas" hint="Mínimo de 5 minutos (0,1 hora).">
          <Input
            type="number"
            min="0.1"
            max="168"
            step="0.1"
            value={hours}
            onChange={(event) => setHours(event.target.value)}
            disabled={!enabled}
          />
        </Field>

        {enabled && (
          <div className="rounded-xl border border-brand-400/15 bg-brand-400/[0.04] p-3 text-[11px] leading-relaxed text-brand-100">
            O catálogo será sincronizado a cada{" "}
            <strong>{formatInterval(Math.max(5, Math.round((Number(hours) || 6) * 60)))}</strong>.
            O botão <strong>Sincronizar agora</strong> continua disponível para executar a qualquer
            momento.
          </div>
        )}

        {source?.next_sync_at && enabled && (
          <p className="text-[11px] text-slate-500">
            Próxima execução atual: {formatDateTime(source.next_sync_at)}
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

function ManualMovieForm({ open, onClose, movie, onSaved }) {
  const { notify } = useToast();
  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState({
    name: "",
    category_id: "",
    stream_url: "",
    cover: "",
    year: "",
    is_active: true,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      name: movie?.name || "",
      category_id: movie?.category_id ? String(movie.category_id) : "",
      stream_url: movie?.stream_url || "",
      cover: movie?.cover || "",
      year: movie?.year || "",
      is_active: movie?.is_active ?? true,
    });
    const editing = Boolean(movie);
    api
      .get("/media/categories/all?kind=movie")
      .then((all) => {
        const unique = all;
        const usable =
          editing && !movie.is_manual
            ? unique.filter((item) => item.source_id === movie.source_id)
            : unique;
        if (editing && movie.category_id && !usable.some((item) => item.id === movie.category_id)) {
          usable.unshift({
            id: movie.category_id,
            name: movie.category_name,
            source_id: movie.source_id,
          });
        }
        setCategories(usable);
        if (!editing && usable[0]) {
          setForm((current) => ({
            ...current,
            category_id: current.category_id || String(usable[0].id),
          }));
        }
      })
      .catch(() => setCategories([]));
  }, [open, movie]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.name.trim() || !form.category_id || !form.stream_url.trim()) {
      setError("Informe nome, categoria e URL do filme.");
      return;
    }
    const payload = {
      name: form.name.trim(),
      category_id: Number(form.category_id),
      stream_url: form.stream_url.trim(),
      cover: form.cover.trim() || null,
      year: form.year ? Number(form.year) : null,
      is_active: form.is_active,
    };
    setSaving(true);
    try {
      if (movie) {
        await api.patch(`/media/movies/${movie.id}`, payload);
        notify("Filme atualizado.", "success");
      } else {
        await api.post("/media/manual/movies", payload);
        notify("Filme cadastrado no catálogo manual.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar o filme.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={movie ? "Editar filme" : "Cadastrar filme manualmente"}
      description="O filme entra no catálogo Xtream e usa a URL de stream informada."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="manual-movie-form" loading={saving}>
            {movie ? "Salvar alterações" : "Cadastrar filme"}
          </Button>
        </>
      }
    >
      <form id="manual-movie-form" onSubmit={handleSubmit} className="space-y-4">
        {movie && !movie.is_manual && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] px-3.5 py-2.5 text-xs leading-relaxed text-amber-100/80">
            Este filme veio de uma fonte M3U. A edição vale para o catálogo atual e pode ser
            substituída na próxima sincronização da fonte.
          </div>
        )}
        {categories.length === 0 && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3.5 py-2.5 text-xs text-amber-200">
            Nenhuma categoria manual de filmes. Crie uma em Categorias → Filmes antes de cadastrar.
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nome do filme" required>
            <Input
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
              placeholder="Ex.: Filme Exemplo (2026)"
              required
            />
          </Field>
          <Field
            label="Categoria"
            required
            hint="Escolha uma categoria manual ou uma categoria vinda da sincronização."
          >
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
        <Field label="URL do stream" required hint="URL direta do vídeo usada pelo player.">
          <Input
            value={form.stream_url}
            onChange={(event) => update("stream_url", event.target.value)}
            placeholder="https://origem.com/movie/filme.mp4"
            required
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Capa (URL)" hint="Opcional.">
            <Input
              value={form.cover}
              onChange={(event) => update("cover", event.target.value)}
              placeholder="https://.../capa.jpg"
            />
          </Field>
          <Field label="Ano" hint="Opcional.">
            <Input
              type="number"
              min="1880"
              max="2100"
              value={form.year}
              onChange={(event) => update("year", event.target.value)}
            />
          </Field>
        </div>
        <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-slate-950/30 px-3.5 py-3">
          <div>
            <p className="text-sm text-slate-200">Filme ativo</p>
            <p className="text-[11px] text-slate-500">Disponível na API do player.</p>
          </div>
          <Toggle
            checked={form.is_active}
            onChange={(value) => update("is_active", value)}
            label="Filme ativo"
          />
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

function ManualSeriesForm({ open, onClose, series, onSaved }) {
  const { notify } = useToast();
  const [categories, setCategories] = useState([]);
  const [form, setForm] = useState({
    name: "",
    category_id: "",
    cover: "",
    plot: "",
    year: "",
    rating: "",
    is_active: true,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setForm({
      name: series?.name || "",
      category_id: series?.category_id ? String(series.category_id) : "",
      cover: series?.cover || "",
      plot: series?.plot || "",
      year: series?.year || "",
      rating: series?.rating ?? "",
      is_active: series?.is_active ?? true,
    });
    const editing = Boolean(series);
    api
      .get("/media/categories/all?kind=series")
      .then((all) => {
        const unique = all;
        const usable =
          editing && !series.is_manual
            ? unique.filter((item) => item.source_id === series.source_id)
            : unique;
        if (editing && series.category_id && !usable.some((item) => item.id === series.category_id)) {
          usable.unshift({
            id: series.category_id,
            name: series.category_name,
            source_id: series.source_id,
          });
        }
        setCategories(usable);
        if (!editing && usable[0]) {
          setForm((current) => ({
            ...current,
            category_id: current.category_id || String(usable[0].id),
          }));
        }
      })
      .catch(() => setCategories([]));
  }, [open, series]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.name.trim() || !form.category_id) {
      setError("Informe nome e categoria da série.");
      return;
    }
    const payload = {
      name: form.name.trim(),
      category_id: Number(form.category_id),
      cover: form.cover.trim() || null,
      plot: form.plot.trim() || null,
      year: form.year ? Number(form.year) : null,
      rating: form.rating !== "" ? Number(form.rating) : null,
      is_active: form.is_active,
    };
    setSaving(true);
    try {
      if (series) {
        await api.patch(`/media/series/${series.id}`, payload);
        notify("Série atualizada.", "success");
      } else {
        await api.post("/media/manual/series", payload);
        notify("Série cadastrada. Abra a série para adicionar temporadas e episódios.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar a série.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={series ? "Editar série" : "Cadastrar série manualmente"}
      description="Depois de criar a série, abra-a para adicionar temporadas e episódios."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="manual-series-form" loading={saving}>
            {series ? "Salvar alterações" : "Cadastrar série"}
          </Button>
        </>
      }
    >
      <form id="manual-series-form" onSubmit={handleSubmit} className="space-y-4">
        {series && !series.is_manual && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.06] px-3.5 py-2.5 text-xs leading-relaxed text-amber-100/80">
            Esta série veio de uma fonte M3U. A edição vale para o catálogo atual e pode ser
            substituída na próxima sincronização da fonte.
          </div>
        )}
        {categories.length === 0 && (
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/10 px-3.5 py-2.5 text-xs text-amber-200">
            Nenhuma categoria manual de séries. Crie uma em Categorias → Séries antes de cadastrar.
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nome da série" required>
            <Input
              value={form.name}
              onChange={(event) => update("name", event.target.value)}
              placeholder="Ex.: Série Exemplo"
              required
            />
          </Field>
          <Field
            label="Categoria"
            required
            hint="Escolha uma categoria manual ou uma categoria vinda da sincronização."
          >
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
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Capa (URL)" hint="Opcional.">
            <Input
              value={form.cover}
              onChange={(event) => update("cover", event.target.value)}
              placeholder="https://.../capa.jpg"
            />
          </Field>
          <Field label="Ano" hint="Opcional.">
            <Input
              type="number"
              min="1880"
              max="2100"
              value={form.year}
              onChange={(event) => update("year", event.target.value)}
            />
          </Field>
        </div>
        <Field label="Sinopse" hint="Opcional. Aparece na API Xtream.">
          <Textarea
            value={form.plot}
            onChange={(event) => update("plot", event.target.value)}
            placeholder="Descrição da série..."
            maxLength={4000}
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Nota" hint="Opcional, 0 a 10.">
            <Input
              type="number"
              min="0"
              max="10"
              step="0.1"
              value={form.rating}
              onChange={(event) => update("rating", event.target.value)}
            />
          </Field>
          <div className="flex items-end pb-1">
            <label className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-white/[0.06] bg-white/[0.025] px-3.5 py-3">
              <Toggle
                checked={form.is_active}
                onChange={(value) => update("is_active", value)}
                label="Série ativa"
              />
              <span>
                <span className="block text-sm text-slate-200">Série ativa</span>
                <span className="block text-[11px] text-slate-500">Disponível na API do player</span>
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

function ManualEpisodeForm({ seriesId, episode, onClose, onSaved }) {
  const { notify } = useToast();
  const [form, setForm] = useState({
    season: 1,
    episode: 1,
    title: "",
    stream_url: "",
    is_active: true,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!seriesId) return;
    setError("");
    setForm({
      season: episode?.season ?? 1,
      episode: episode?.episode ?? 1,
      title: episode?.title || "",
      stream_url: episode?.stream_url || "",
      is_active: episode?.is_active ?? true,
    });
  }, [seriesId, episode]);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.title.trim() || !form.stream_url.trim()) {
      setError("Informe título e URL do episódio.");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        season: Number(form.season),
        episode: Number(form.episode),
        title: form.title.trim(),
        stream_url: form.stream_url.trim(),
        is_active: form.is_active,
      };
      if (episode) {
        await api.patch(`/media/series/${seriesId}/episodes/${episode.id}`, payload);
        notify("Episódio atualizado.", "success");
      } else {
        await api.post(`/media/series/${seriesId}/episodes`, payload);
        notify("Episódio adicionado.", "success");
      }
      onSaved();
      onClose();
    } catch (err) {
      setError(err.message || "Não foi possível salvar o episódio.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open={Boolean(seriesId)}
      onClose={onClose}
      title={episode ? "Editar episódio" : "Adicionar episódio"}
      description="Temporada, número e URL usados na API Xtream."
      size="md"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancelar
          </Button>
          <Button type="submit" form="manual-episode-form" loading={saving}>
            {episode ? "Salvar episódio" : "Adicionar episódio"}
          </Button>
        </>
      }
    >
      <form id="manual-episode-form" onSubmit={handleSubmit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Temporada" required>
            <Input
              type="number"
              min="1"
              max="100"
              value={form.season}
              onChange={(event) => update("season", event.target.value)}
              required
            />
          </Field>
          <Field label="Episódio" required>
            <Input
              type="number"
              min="1"
              max="10000"
              value={form.episode}
              onChange={(event) => update("episode", event.target.value)}
              required
            />
          </Field>
        </div>
        <Field label="Título" required>
          <Input
            value={form.title}
            onChange={(event) => update("title", event.target.value)}
            placeholder="Ex.: Episódio 1"
            required
          />
        </Field>
        <Field label="URL do stream" required>
          <Input
            value={form.stream_url}
            onChange={(event) => update("stream_url", event.target.value)}
            placeholder="https://origem.com/series/episodio.mp4"
            required
          />
        </Field>
        <div className="flex items-center justify-between rounded-xl border border-white/[0.06] bg-slate-950/30 px-3.5 py-3">
          <div>
            <p className="text-sm text-slate-200">Episódio ativo</p>
            <p className="text-[11px] text-slate-500">Disponível na API do player.</p>
          </div>
          <Toggle
            checked={form.is_active}
            onChange={(value) => update("is_active", value)}
            label="Episódio ativo"
          />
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

function Poster({ src, alt, className }) {
  const [failed, setFailed] = useState(false);
  if (!src || failed) {
    return (
      <div
        className={cn(
          "flex items-center justify-center bg-gradient-to-br from-slate-800 to-slate-950 text-slate-600",
          className,
        )}
      >
        <ImageOff className="h-7 w-7" />
      </div>
    );
  }
  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
      className={cn("bg-slate-900 object-cover", className)}
    />
  );
}

function MovieGrid({ refreshKey, onEdit, onDelete }) {
  const [movies, setMovies] = useState([]);
  const [categories, setCategories] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/media/categories?kind=movie").then((data) => setCategories(data)).catch(() => {});
  }, [refreshKey]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const data = await api.get(
          `/media/movies${buildQuery({
            page,
            page_size: PAGE_SIZE,
            search,
            category_id: category,
          })}`,
          { signal: controller.signal },
        );
        setMovies(data.items);
        setTotal(data.total);
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message || "Falha ao carregar filmes.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 250);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [page, search, category, refreshKey]);

  return (
    <Card>
      <div className="flex flex-col gap-3 border-b border-white/[0.06] p-4 lg:flex-row lg:items-center">
        <SearchInput
          value={search}
          onChange={(value) => {
            setSearch(value);
            setPage(1);
          }}
          placeholder="Buscar filme..."
          className="w-full lg:max-w-sm"
        />
        <Select
          value={category}
          onChange={(event) => {
            setCategory(event.target.value);
            setPage(1);
          }}
          className="w-full sm:w-64"
          aria-label="Filtrar filmes por categoria"
        >
          <option value="">Todas as categorias</option>
          {categories.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name} ({item.count})
            </option>
          ))}
        </Select>
        <div className="flex-1" />
        <Badge tone="slate">{Number(total).toLocaleString("pt-BR")} filme(s)</Badge>
      </div>

      {error ? (
        <EmptyState icon={Film} title="Erro ao carregar filmes" description={error} />
      ) : loading && movies.length === 0 ? (
        <LoadingState label="Carregando filmes..." />
      ) : movies.length === 0 ? (
        <EmptyState
          icon={Film}
          title="Nenhum filme encontrado"
          description={
            total === 0
              ? "Adicione uma lista M3U e aguarde a sincronização para o catálogo aparecer."
              : "Ajuste a busca ou o filtro de categoria."
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
            {movies.map((movie) => (
              <div key={movie.id} className="group min-w-0">
                <div className="relative overflow-hidden rounded-xl border border-white/[0.06] bg-slate-900">
                  <Poster
                    src={movie.cover}
                    alt={movie.name}
                    className="aspect-[2/3] w-full transition duration-300 group-hover:scale-[1.03]"
                  />
                  <div className="absolute right-2 top-2 flex gap-1 opacity-0 transition group-hover:opacity-100">
                    <Button
                      variant="secondary"
                      size="icon"
                      className="h-7 w-7 border-white/10 bg-slate-950/80"
                      onClick={() => onEdit(movie)}
                      title="Editar filme"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="secondary"
                      size="icon"
                      className="h-7 w-7 border-white/10 bg-slate-950/80 hover:text-rose-300"
                      onClick={() => onDelete(movie)}
                      title="Excluir filme"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950 via-slate-950/60 to-transparent p-3 pt-10">
                    <p className="line-clamp-2 text-xs font-medium text-white">{movie.name}</p>
                    <p className="mt-1 text-[10px] text-slate-400">
                      {movie.year || "Sem ano"} · {movie.container_extension.toUpperCase()}
                    </p>
                  </div>
                </div>
                <p className="mt-1.5 truncate text-[10px] text-slate-500" title={movie.category_name}>
                  {movie.category_name}
                </p>
              </div>
            ))}
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} />
        </>
      )}
    </Card>
  );
}

function SeriesCard({ series, onOpen }) {
  return (
    <button
      type="button"
      onClick={() => onOpen(series)}
      className="group overflow-hidden rounded-xl border border-white/[0.06] bg-slate-900/60 text-left transition hover:border-brand-400/25 hover:bg-slate-900"
    >
      <div className="relative">
        <Poster
          src={series.cover}
          alt={series.name}
          className="aspect-[2/3] w-full transition duration-300 group-hover:scale-[1.03]"
        />
        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950 via-slate-950/70 to-transparent p-3 pt-10">
          <p className="line-clamp-2 text-xs font-medium text-white">{series.name}</p>
          <p className="mt-1 text-[10px] text-slate-400">
            {series.season_count} temporada(s) · {series.episode_count} ep.
          </p>
        </div>
      </div>
      <p className="truncate px-3 py-2 text-[10px] text-slate-500" title={series.category_name}>
        {series.category_name}
      </p>
    </button>
  );
}

function SeriesDetailModal({ series, onClose, onChanged, onEditSeries }) {
  const { notify } = useToast();
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [episodeOpen, setEpisodeOpen] = useState(false);
  const [editingEpisode, setEditingEpisode] = useState(null);
  const [deletingEpisode, setDeletingEpisode] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteSeriesOpen, setDeleteSeriesOpen] = useState(false);
  const [deleteSeriesLoading, setDeleteSeriesLoading] = useState(false);

  async function loadDetail() {
    if (!series) return;
    setLoading(true);
    setError("");
    try {
      setDetail(await api.get(`/media/series/${series.id}`));
    } catch (err) {
      setError(err.message || "Falha ao carregar a série.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!series) return;
    setDetail(null);
    setEpisodeOpen(false);
    setEditingEpisode(null);
    setDeletingEpisode(null);
    setDeleteSeriesOpen(false);
    loadDetail();
  }, [series]);

  async function handleDeleteSeries() {
    if (!series) return;
    setDeleteSeriesLoading(true);
    try {
      await api.delete(`/media/series/${series.id}`);
      notify("Série excluída.", "success");
      setDeleteSeriesOpen(false);
      onChanged?.();
      onClose();
    } catch (err) {
      notify(err.message || "Não foi possível excluir a série.", "error");
    } finally {
      setDeleteSeriesLoading(false);
    }
  }

  async function handleDeleteEpisode() {
    if (!deletingEpisode) return;
    setDeleteLoading(true);
    try {
      await api.delete(
        `/media/series/${series.id}/episodes/${deletingEpisode.id}`,
      );
      notify("Episódio excluído.", "success");
      setDeletingEpisode(null);
      await loadDetail();
      onChanged?.();
    } catch (err) {
      notify(err.message || "Não foi possível excluir o episódio.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  return (
    <>
      <Modal
        open={Boolean(series)}
        onClose={onClose}
        title={series?.name || "Série"}
      description={series ? `${series.season_count} temporada(s) · ${series.episode_count} episódio(s)` : ""}
      size="xl"
      footer={
        <Button variant="secondary" onClick={onClose}>
          Fechar
        </Button>
      }
    >
      {loading ? (
        <LoadingState label="Carregando episódios..." />
      ) : error ? (
        <div className="rounded-xl border border-rose-400/20 bg-rose-400/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-col gap-4 rounded-xl border border-white/[0.06] bg-slate-950/30 p-4 sm:flex-row">
            <Poster
              src={detail?.cover}
              alt={detail?.name}
              className="h-40 w-28 shrink-0 rounded-lg border border-white/[0.06]"
            />
            <div className="min-w-0">
              <h3 className="text-base font-semibold text-white">{detail?.name}</h3>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge tone="brand">{detail?.category_name}</Badge>
                <Badge tone="slate">{detail?.source_name}</Badge>
                <Badge tone="violet">{detail?.episode_count} episódios</Badge>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-slate-500">
                Os episódios abaixo estão disponíveis na API Xtream e serão reproduzidos pela URL
                original do provedor.
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => onEditSeries?.(detail)}
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Editar série
                </Button>
                <Button
                  size="sm"
                  onClick={() => {
                    setEditingEpisode(null);
                    setEpisodeOpen(true);
                  }}
                >
                  <CalendarPlus className="h-3.5 w-3.5" />
                  Adicionar episódio
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  className="hover:bg-rose-400/10 hover:text-rose-300"
                  onClick={() => setDeleteSeriesOpen(true)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Excluir série
                </Button>
                {!detail?.is_manual && (
                  <Badge tone="amber">Episódios editáveis; a sync pode sobrescrever</Badge>
                )}
              </div>
            </div>
          </div>

          <div className="space-y-2">
            {detail?.seasons?.map((season, index) => (
              <details
                key={season.season}
                open={index === 0}
                className="group rounded-xl border border-white/[0.06] bg-slate-950/20"
              >
                <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3">
                  <ChevronDown className="h-4 w-4 text-slate-500 transition group-open:rotate-180" />
                  <span className="flex-1 text-sm font-medium text-slate-200">{season.name}</span>
                  <Badge tone="slate">{season.episode_count} ep.</Badge>
                </summary>
                <div className="max-h-72 overflow-y-auto border-t border-white/[0.05]">
                  {season.episodes.map((episode) => (
                    <div
                      key={episode.id}
                      className="flex items-center gap-3 border-b border-white/[0.04] px-4 py-2.5 last:border-0"
                    >
                      <span className="w-14 shrink-0 font-mono text-[10px] text-brand-300">
                        T{String(episode.season).padStart(2, "0")}E
                        {String(episode.episode).padStart(2, "0")}
                      </span>
                      <span className="min-w-0 flex-1 truncate text-xs text-slate-300" title={episode.title}>
                        {episode.title}
                      </span>
                      <span className="text-[10px] uppercase text-slate-600">
                        {episode.container_extension}
                      </span>
                      <span className="flex items-center gap-0.5">
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => {
                            setEditingEpisode(episode);
                            setEpisodeOpen(true);
                          }}
                          title="Editar episódio"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => setDeletingEpisode(episode)}
                          title="Excluir episódio"
                          className="hover:bg-rose-400/10 hover:text-rose-300"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </span>
                    </div>
                  ))}
                </div>
              </details>
            ))}
          </div>
        </div>
      )}
      </Modal>

      <ManualEpisodeForm
        seriesId={episodeOpen ? series?.id : null}
        episode={editingEpisode}
        onClose={() => {
          setEpisodeOpen(false);
          setEditingEpisode(null);
        }}
        onSaved={async () => {
          await loadDetail();
          onChanged?.();
        }}
      />

      <ConfirmDialog
        open={Boolean(deletingEpisode)}
        onClose={() => setDeletingEpisode(null)}
        onConfirm={handleDeleteEpisode}
        loading={deleteLoading}
        title="Excluir episódio"
        description={
          deletingEpisode
            ? `O episódio T${String(deletingEpisode.season).padStart(2, "0")}E${String(
                deletingEpisode.episode,
              ).padStart(2, "0")} será removido.`
            : ""
        }
        confirmLabel="Excluir episódio"
      />

      <ConfirmDialog
        open={deleteSeriesOpen}
        onClose={() => setDeleteSeriesOpen(false)}
        onConfirm={handleDeleteSeries}
        loading={deleteSeriesLoading}
        title="Excluir série"
        description="A série e todos os seus episódios serão removidos. Se ela veio de uma fonte M3U, pode voltar na próxima sincronização."
        confirmLabel="Excluir série"
      />
    </>
  );
}

function SeriesGrid({ refreshKey, onChanged, onEditSeries }) {
  const [items, setItems] = useState([]);
  const [categories, setCategories] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    api.get("/media/categories?kind=series").then((data) => setCategories(data)).catch(() => {});
  }, [refreshKey]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const data = await api.get(
          `/media/series${buildQuery({
            page,
            page_size: PAGE_SIZE,
            search,
            category_id: category,
          })}`,
          { signal: controller.signal },
        );
        setItems(data.items);
        setTotal(data.total);
      } catch (err) {
        if (err.name !== "AbortError") setError(err.message || "Falha ao carregar séries.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 250);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [page, search, category, refreshKey]);

  return (
    <>
      <Card>
        <div className="flex flex-col gap-3 border-b border-white/[0.06] p-4 lg:flex-row lg:items-center">
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
            placeholder="Buscar série..."
            className="w-full lg:max-w-sm"
          />
          <Select
            value={category}
            onChange={(event) => {
              setCategory(event.target.value);
              setPage(1);
            }}
            className="w-full sm:w-64"
            aria-label="Filtrar séries por categoria"
          >
            <option value="">Todas as categorias</option>
            {categories.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} ({item.count})
              </option>
            ))}
          </Select>
          <div className="flex-1" />
          <Badge tone="slate">{Number(total).toLocaleString("pt-BR")} série(s)</Badge>
        </div>

        {error ? (
          <EmptyState icon={Tv} title="Erro ao carregar séries" description={error} />
        ) : loading && items.length === 0 ? (
          <LoadingState label="Carregando séries..." />
        ) : items.length === 0 ? (
          <EmptyState
            icon={Tv}
            title="Nenhuma série encontrada"
            description={
              total === 0
                ? "Adicione uma lista M3U e sincronize para importar as séries e episódios."
                : "Ajuste a busca ou o filtro de categoria."
            }
          />
        ) : (
          <>
            <div className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
              {items.map((series) => (
                <SeriesCard key={series.id} series={series} onOpen={setSelected} />
              ))}
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPageChange={setPage} />
          </>
        )}
      </Card>
      <SeriesDetailModal
        series={selected}
        onClose={() => setSelected(null)}
        onChanged={onChanged}
        onEditSeries={(item) => {
          setSelected(null);
          onEditSeries?.(item);
        }}
      />
    </>
  );
}

export default function MediaPage() {
  const { notify } = useToast();
  const [tab, setTab] = useState("sources");
  const [sources, setSources] = useState([]);
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sourceModal, setSourceModal] = useState(false);
  const [manualMovieOpen, setManualMovieOpen] = useState(false);
  const [manualSeriesOpen, setManualSeriesOpen] = useState(false);
  const [editingMovie, setEditingMovie] = useState(null);
  const [editingSeries, setEditingSeries] = useState(null);
  const [deletingMovie, setDeletingMovie] = useState(null);
  const [movieDeleteLoading, setMovieDeleteLoading] = useState(false);
  const [scheduling, setScheduling] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [syncingId, setSyncingId] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const wasSyncing = useRef(false);

  async function loadSources({ silent = false } = {}) {
    if (!silent) setLoading(true);
    setError("");
    try {
      const [overviewData, sourceData] = await Promise.all([
        api.get("/media/overview"),
        api.get("/media/sources"),
      ]);
      setOverview(overviewData);
      setSources(sourceData.items);
    } catch (err) {
      setError(err.message || "Falha ao carregar o catálogo.");
    } finally {
      if (!silent) setLoading(false);
    }
  }

  useEffect(() => {
    document.title = "Filmes e Séries — Nexus IPTV";
    loadSources();
  }, []);

  const anySyncing = sources.some((source) => source.last_sync_status === "syncing");

  useEffect(() => {
    if (!anySyncing) return undefined;
    const timer = window.setInterval(() => loadSources({ silent: true }), 3000);
    return () => window.clearInterval(timer);
  }, [anySyncing]);

  useEffect(() => {
    const timer = window.setInterval(() => loadSources({ silent: true }), 20000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (wasSyncing.current && !anySyncing) {
      setRefreshKey((value) => value + 1);
      notify("Sincronização concluída.", "success");
    }
    wasSyncing.current = anySyncing;
  }, [anySyncing, notify]);

  async function handleSync(source) {
    setSyncingId(source.id);
    try {
      await api.post(`/media/sources/${source.id}/sync`);
      notify(`Sincronização de "${source.name}" iniciada.`, "success");
      setRefreshKey((value) => value + 1);
      await loadSources({ silent: true });
    } catch (err) {
      notify(err.message || "Não foi possível sincronizar.", "error");
    } finally {
      setSyncingId(null);
    }
  }

  async function handleDeleteMovie() {
    if (!deletingMovie) return;
    setMovieDeleteLoading(true);
    try {
      await api.delete(`/media/movies/${deletingMovie.id}`);
      notify("Filme excluído.", "success");
      setDeletingMovie(null);
      setRefreshKey((value) => value + 1);
      loadSources({ silent: true });
    } catch (err) {
      notify(err.message || "Não foi possível excluir o filme.", "error");
    } finally {
      setMovieDeleteLoading(false);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteLoading(true);
    try {
      await api.delete(`/media/sources/${deleting.id}`);
      notify("Fonte removida.", "success");
      setDeleting(null);
      await loadSources({ silent: true });
      setRefreshKey((value) => value + 1);
    } catch (err) {
      notify(err.message || "Não foi possível remover a fonte.", "error");
    } finally {
      setDeleteLoading(false);
    }
  }

  const tabs = [
    { id: "sources", label: "Fontes M3U", icon: Database, count: overview?.sources },
    { id: "movies", label: "Filmes", icon: Film, count: overview?.movies },
    { id: "series", label: "Séries", icon: Tv, count: overview?.series },
  ];

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Conteúdo"
        title="Filmes e Séries"
        description="Importe playlists M3U, sincronize o catálogo e disponibilize filmes, séries e episódios na API Xtream dos clientes."
        actions={
          <>
            <Button
              variant="secondary"
              onClick={() => loadSources()}
              disabled={loading}
              title="Atualizar dados"
            >
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
              Atualizar
            </Button>
            <Button
              variant="secondary"
              onClick={() => {
                setEditingMovie(null);
                setManualMovieOpen(true);
              }}
            >
              <Film className="h-4 w-4" />
              Novo filme
            </Button>
            <Button
              variant="secondary"
              onClick={() => {
                setEditingSeries(null);
                setManualSeriesOpen(true);
              }}
            >
              <Tv className="h-4 w-4" />
              Nova série
            </Button>
            <Button onClick={() => setSourceModal(true)}>
              <Plus className="h-4 w-4" />
              Adicionar lista M3U
            </Button>
          </>
        }
      />

      <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={Film}
          label="Filmes"
          value={overview?.movies}
          detail={`${overview?.movie_categories || 0} categorias`}
        />
        <StatCard
          icon={Tv}
          label="Séries"
          value={overview?.series}
          detail={`${overview?.series_categories || 0} categorias`}
          tone="violet"
        />
        <StatCard
          icon={Layers3}
          label="Episódios"
          value={overview?.episodes}
          detail="Disponíveis na API Xtream"
          tone="amber"
        />
        <StatCard
          icon={Database}
          label="Fontes M3U"
          value={overview?.sources}
          detail={
            anySyncing
              ? `${sources.filter((source) => source.last_sync_status === "syncing").length} sincronizando`
              : "Catálogo atualizado"
          }
          tone="emerald"
        />
      </div>

      <div className="mb-5 flex flex-wrap items-center gap-2">
        {tabs.map(({ id, label, icon: Icon, count }) => (
          <button
            type="button"
            key={id}
            onClick={() => setTab(id)}
            className={cn(
              "inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition",
              tab === id
                ? "border-brand-400/25 bg-brand-400/10 text-brand-100"
                : "border-white/[0.06] bg-white/[0.025] text-slate-400 hover:bg-white/[0.05] hover:text-slate-200",
            )}
          >
            <Icon className="h-4 w-4" />
            {label}
            {count != null && (
              <span className="rounded-full bg-white/[0.06] px-1.5 py-0.5 text-[10px] text-slate-400">
                {Number(count).toLocaleString("pt-BR")}
              </span>
            )}
          </button>
        ))}
      </div>

      {error && (
        <div className="mb-4 rounded-xl border border-rose-400/20 bg-rose-400/10 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      {tab === "sources" && (
        <>
          {loading && sources.length === 0 ? (
            <Card>
              <LoadingState label="Carregando fontes..." />
            </Card>
          ) : sources.length === 0 ? (
            <Card>
              <EmptyState
                icon={CloudUpload}
                title="Nenhuma playlist importada"
                description="Adicione uma lista M3U por URL ou envie o arquivo. O sistema identifica filmes, séries e episódios automaticamente."
                action={
                  <Button onClick={() => setSourceModal(true)}>
                    <Plus className="h-4 w-4" />
                    Adicionar primeira playlist
                  </Button>
                }
              />
            </Card>
          ) : (
            <div className="space-y-3">
              {sources.map((source) => (
                <SourceCard
                  key={source.id}
                  source={source}
                  syncing={syncingId === source.id}
                  onSync={handleSync}
                  onDelete={setDeleting}
                  onSchedule={setScheduling}
                />
              ))}
            </div>
          )}
        </>
      )}

      {tab === "movies" && (
        <MovieGrid
          refreshKey={refreshKey}
          onEdit={(movie) => {
            setEditingMovie(movie);
            setManualMovieOpen(true);
          }}
          onDelete={setDeletingMovie}
        />
      )}
      {tab === "series" && (
        <SeriesGrid
          refreshKey={refreshKey}
          onChanged={() => {
            setRefreshKey((value) => value + 1);
            loadSources({ silent: true });
          }}
          onEditSeries={(series) => {
            setEditingSeries(series);
            setManualSeriesOpen(true);
          }}
        />
      )}

      <SourceModal
        open={sourceModal}
        onClose={() => setSourceModal(false)}
        onCreated={() => {
          setTab("sources");
          loadSources({ silent: true });
        }}
      />

      <ScheduleModal
        source={scheduling}
        onClose={() => setScheduling(null)}
        onSaved={() => loadSources({ silent: true })}
      />

      <ManualMovieForm
        open={manualMovieOpen}
        onClose={() => {
          setManualMovieOpen(false);
          setEditingMovie(null);
        }}
        movie={editingMovie}
        onSaved={() => {
          setTab("movies");
          setRefreshKey((value) => value + 1);
          loadSources({ silent: true });
        }}
      />

      <ManualSeriesForm
        open={manualSeriesOpen}
        onClose={() => {
          setManualSeriesOpen(false);
          setEditingSeries(null);
        }}
        series={editingSeries}
        onSaved={() => {
          setTab("series");
          setRefreshKey((value) => value + 1);
          loadSources({ silent: true });
        }}
      />

      <ConfirmDialog
        open={Boolean(deletingMovie)}
        onClose={() => setDeletingMovie(null)}
        onConfirm={handleDeleteMovie}
        loading={movieDeleteLoading}
        title="Excluir filme"
        description={
          deletingMovie
            ? `O filme "${deletingMovie.name}" será removido do catálogo.${
                deletingMovie.is_manual
                  ? ""
                  : " Se ele veio de uma fonte M3U, pode voltar na próxima sincronização."
              }`
            : ""
        }
        confirmLabel="Excluir filme"
      />

      <ConfirmDialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        onConfirm={handleDelete}
        loading={deleteLoading}
        title="Remover fonte de mídia"
        description={
          deleting
            ? `A fonte "${deleting.name}" e todo o catálogo de filmes/séries importado por ela serão removidos. Esta ação não pode ser desfeita.`
            : ""
        }
        confirmLabel="Remover fonte"
      />
    </div>
  );
}
