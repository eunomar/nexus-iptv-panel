export function cn(...classes) {
  return classes.filter(Boolean).join(" ");
}

export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

export function relativeTime(value) {
  if (!value) return "Nunca";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Nunca";
  const diff = date.getTime() - Date.now();
  const abs = Math.abs(diff);
  const formatter = new Intl.RelativeTimeFormat("pt-BR", { numeric: "auto" });
  if (abs < 60_000) return formatter.format(Math.round(diff / 1000), "second");
  if (abs < 3_600_000) return formatter.format(Math.round(diff / 60_000), "minute");
  if (abs < 86_400_000) return formatter.format(Math.round(diff / 3_600_000), "hour");
  if (abs < 2_592_000_000) return formatter.format(Math.round(diff / 86_400_000), "day");
  return formatter.format(Math.round(diff / 2_592_000_000), "month");
}

export function daysUntil(value) {
  if (!value) return 0;
  return Math.ceil((new Date(value).getTime() - Date.now()) / 86_400_000);
}

export function toDateInput(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

export function dateInputToIso(value) {
  if (!value) return null;
  const date = new Date(`${value}T23:59:59`);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

export function initials(value) {
  const parts = String(value || "A")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (parts.length === 0) return "A";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function generateUsername() {
  const chars = "abcdefghijklmnopqrstuvwxyz0123456789";
  let suffix = "";
  for (let i = 0; i < 6; i += 1) suffix += chars[Math.floor(Math.random() * chars.length)];
  return `user_${suffix}`;
}

export function generatePassword(length = 12) {
  const chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@$%&*";
  const values = new Uint32Array(length);
  if (window.crypto?.getRandomValues) {
    window.crypto.getRandomValues(values);
  } else {
    for (let i = 0; i < length; i += 1) values[i] = Math.floor(Math.random() * 2 ** 32);
  }
  return Array.from(values, (value) => chars[value % chars.length]).join("");
}

export function formatInterval(minutes) {
  const total = Number(minutes) || 0;
  const days = Math.floor(total / 1440);
  const hours = Math.floor((total % 1440) / 60);
  const mins = total % 60;
  const parts = [];
  if (days) parts.push(`${days}d`);
  if (hours) parts.push(`${hours}h`);
  if (mins) parts.push(`${mins}min`);
  return parts.join(" ") || "0min";
}

export function buildClientMessage({ client, links }) {
  const name = client?.full_name?.trim() || client?.username || "cliente";
  const plan =
    client?.bouquets?.length > 0
      ? client.bouquets.map((bouquet) => bouquet.name).join(", ")
      : "Acesso total";

  return [
    client?.is_trial
      ? `Olá, ${name}! Seu teste de IPTV está pronto.`
      : `Olá, ${name}! Seu acesso à IPTV está pronto.`,
    "",
    "📺 DADOS DE ACESSO",
    `Servidor: ${links.server_url}`,
    `Usuário: ${links.username}`,
    `Senha: ${links.password}`,
    client?.is_trial
      ? `Válido até: ${formatDateTime(client.expires_at)}`
      : `Vencimento: ${formatDate(client.expires_at)}`,
    `Conexões simultâneas: ${client.max_connections}`,
    `Plano: ${plan}`,
    ...(client?.is_trial
      ? ["", "⏱️ Este é um acesso de teste. Após o vencimento, o acesso será encerrado."]
      : []),
    "",
    "📱 COMO CONFIGURAR (XCIPTV / IPTV SMARTERS)",
    "1. Instale o aplicativo XCIPTV ou IPTV Smarters no seu aparelho.",
    '2. Escolha a opção "Xtream Codes API" (ou "Login com Xtream Codes").',
    "3. Informe o servidor, o usuário e a senha exatamente como estão acima.",
    "4. Salve e aguarde o carregamento dos canais.",
    "",
    "🔗 ALTERNATIVA POR PLAYLIST M3U",
    "Se o seu aplicativo pedir uma lista M3U, use este link:",
    links.m3u_url,
    "",
    "Guarde esta mensagem. Em caso de dúvidas, entre em contato com o suporte.",
    "Não compartilhe seus dados de acesso.",
  ].join("\n");
}

export const EVENT_META = {
  login: { label: "Login", tone: "brand" },
  stream: { label: "Stream", tone: "violet" },
  vod: { label: "Filme", tone: "violet" },
  episode: { label: "Episódio", tone: "violet" },
  playlist: { label: "Playlist", tone: "amber" },
  epg: { label: "EPG", tone: "slate" },
  auth_failed: { label: "Auth falhou", tone: "rose" },
};

export function eventLabel(event) {
  return EVENT_META[event]?.label || event;
}
