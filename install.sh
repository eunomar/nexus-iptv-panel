#!/usr/bin/env bash
#
# Nexus IPTV - instalador para VPS Linux
#
# O arquivo publicado na release tem os placeholders __REPO_SLUG__ e
# __VERSION__ substituídos pelo GitHub Actions. Não use o arquivo do branch
# main diretamente em produção; use o asset install.sh da release.
#
set -Eeuo pipefail

REPO_SLUG="${NEXUS_REPO_SLUG:-eunomar/nexus-iptv-panel}"
RELEASE_VERSION="${NEXUS_VERSION:-v1.6.3}"
INSTALL_DIR="${NEXUS_INSTALL_DIR:-/opt/nexus-iptv}"
DOMAIN="${NEXUS_DOMAIN:-}"
ACME_EMAIL="${NEXUS_ACME_EMAIL:-}"
SKIP_DNS_CHECK=0
UPGRADE=0

RED=$'\033[0;31m'; GREEN=$'\033[0;32m'; YELLOW=$'\033[1;33m'; BLUE=$'\033[0;36m'; NC=$'\033[0m'
info() { printf '%s[nexus-iptv]%s %s\n' "$BLUE" "$NC" "$*"; }
ok() { printf '%s[ok]%s %s\n' "$GREEN" "$NC" "$*"; }
warn() { printf '%s[aviso]%s %s\n' "$YELLOW" "$NC" "$*"; }
die() { printf '%s[erro]%s %s\n' "$RED" "$NC" "$*" >&2; exit 1; }
trap 'printf "\\n%s[erro]%s a instalação foi interrompida na linha %s.\\n" "$RED" "$NC" "$LINENO" >&2' ERR

usage() {
  cat <<'EOF'
Uso:
  sudo bash install.sh --domain iptv.seudominio.com [--email admin@seudominio.com]

Opções:
  --domain DOMINIO       Domínio já apontado para o IP desta VPS (obrigatório).
  --email EMAIL          E-mail ACME/Let's Encrypt. Padrão: admin@DOMINIO.
  --dir CAMINHO          Diretório de instalação. Padrão: /opt/nexus-iptv.
  --skip-dns-check       Não aborta se o DNS não apontar diretamente para a VPS.
  --upgrade              Atualiza uma instalação existente preservando .env e dados.
  -h, --help             Mostra esta ajuda.

O domínio deve estar em DNS only (nuvem cinza) na Cloudflare durante a emissão
do certificado. O instalador valida o DNS e as portas 80/443 antes de começar.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain) [[ $# -ge 2 ]] || die "Faltou o valor de --domain"; DOMAIN="$2"; shift 2 ;;
    --email) [[ $# -ge 2 ]] || die "Faltou o valor de --email"; ACME_EMAIL="$2"; shift 2 ;;
    --dir) [[ $# -ge 2 ]] || die "Faltou o valor de --dir"; INSTALL_DIR="$2"; shift 2 ;;
    --skip-dns-check) SKIP_DNS_CHECK=1; shift ;;
    --upgrade) UPGRADE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "Opção desconhecida: $1 (use --help)" ;;
  esac
done

[[ $EUID -eq 0 ]] || die "Execute como root: sudo bash install.sh --domain SEU-DOMINIO"
[[ "$REPO_SLUG" != "__REPO_SLUG__" ]] || REPO_SLUG="eunomar/nexus-iptv-panel"
[[ "$RELEASE_VERSION" != "__VERSION__" ]] || RELEASE_VERSION="v1.6.3"

if [[ -z "$DOMAIN" ]]; then
  printf 'Informe o domínio já apontado para esta VPS (ex.: iptv.seudominio.com): '
  read -r DOMAIN
fi
DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN%%/*}"; DOMAIN="${DOMAIN%.}"; DOMAIN="${DOMAIN,,}"
[[ "$DOMAIN" =~ ^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$ ]] || die "Domínio inválido: $DOMAIN"
[[ -n "$ACME_EMAIL" ]] || ACME_EMAIL="admin@${DOMAIN}"
EMAIL_RE='^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
[[ "$ACME_EMAIL" =~ $EMAIL_RE ]] || die "E-mail ACME inválido: $ACME_EMAIL"

info "Versão: $RELEASE_VERSION"
info "Domínio: $DOMAIN"
info "Diretório: $INSTALL_DIR"

# ------------------------------------------------------------------ sistema
if [[ ! -r /etc/os-release ]]; then
  die "Não foi possível identificar o sistema operacional."
fi
. /etc/os-release
case "${ID:-}" in
  ubuntu|debian) ;;
  *) die "Sistema não suportado: ${ID:-desconhecido}. Use Ubuntu 22.04/24.04 ou Debian 12." ;;
esac
case "$(uname -m)" in
  x86_64|aarch64|arm64) ;;
  *) die "Arquitetura não suportada: $(uname -m). Use x86_64 ou arm64." ;;
esac

export DEBIAN_FRONTEND=noninteractive
need_cmd() { command -v "$1" >/dev/null 2>&1; }
apt_install() {
  apt-get update -qq
  apt-get install -y -qq ca-certificates curl openssl iproute2 "$@"
}

if ! need_cmd curl || ! need_cmd openssl || ! need_cmd ss; then
  info "Instalando dependências básicas..."
  apt_install
fi

# ------------------------------------------------------------------ DNS
PUBLIC_IP="$(curl -4 -fsS --max-time 12 https://api.ipify.org 2>/dev/null || true)"
if [[ -z "$PUBLIC_IP" ]]; then
  PUBLIC_IP="$(curl -4 -fsS --max-time 12 https://ifconfig.me/ip 2>/dev/null || true)"
fi
[[ -n "$PUBLIC_IP" ]] || warn "Não foi possível detectar o IP público desta VPS."

DNS_IPS="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u | paste -sd ' ' - || true)"
if [[ -z "$DNS_IPS" ]]; then
  die "O domínio $DOMAIN não resolve para nenhum IPv4. Configure o registro A antes de instalar."
fi
info "DNS de $DOMAIN: $DNS_IPS"
if [[ -n "$PUBLIC_IP" && " $DNS_IPS " != *" $PUBLIC_IP "* ]]; then
  cat >&2 <<EOF
${RED}O domínio não aponta diretamente para esta VPS.${NC}
  IP público desta VPS: $PUBLIC_IP
  IP(s) resolvidos:      $DNS_IPS

Na Cloudflare, deixe o registro A como "DNS only" (nuvem cinza) durante a
instalação. O proxy laranja impede a validação HTTP-01 do Caddy.

Se o DNS já estiver correto e você quiser continuar mesmo assim:
  sudo bash install.sh --domain $DOMAIN --skip-dns-check
EOF
  [[ $SKIP_DNS_CHECK -eq 1 ]] || exit 1
  warn "Continuando sem validação de DNS por --skip-dns-check."
fi

# ------------------------------------------------------------------ portas
if [[ $UPGRADE -eq 0 ]]; then
  if need_cmd ss; then
    BUSY="$(ss -ltn 2>/dev/null | awk 'NR > 1 && ($4 ~ /:80$/ || $4 ~ /:443$/)' | head -n 1 || true)"
    if [[ -n "$BUSY" ]]; then
      die "As portas 80/443 já estão em uso. Pare o serviço conflitante (Nginx/Apache/Caddy) antes de instalar."
    fi
  fi
fi

# ------------------------------------------------------------------ Docker
if ! need_cmd docker; then
  info "Instalando Docker..."
  curl -fsSL --retry 3 https://get.docker.com -o /tmp/get-docker.sh
  sh /tmp/get-docker.sh
  rm -f /tmp/get-docker.sh
fi
systemctl enable --now docker >/dev/null 2>&1 || true
need_cmd docker || die "Docker não foi instalado corretamente."
if ! docker compose version >/dev/null 2>&1; then
  info "Instalando Docker Compose plugin..."
  apt-get update -qq
  apt-get install -y -qq docker-compose-plugin || die "Docker Compose plugin não está disponível."
fi
docker compose version >/dev/null 2>&1 || die "Docker Compose plugin não está disponível."
ok "Docker disponível: $(docker --version | cut -d, -f1)"

# ------------------------------------------------------------------ arquivos
mkdir -p "$INSTALL_DIR"
cd "$INSTALL_DIR"
info "Criando arquivos de deploy..."

cat > "$INSTALL_DIR/docker-compose.ghcr.yml" <<'YAML'
name: nexus-iptv

# Instalação com imagens prontas publicadas no GitHub Container Registry.
# Use o install.sh para gerar o .env e preencher BACKEND_IMAGE/FRONTEND_IMAGE.

services:
  backend:
    image: ${BACKEND_IMAGE:?Defina BACKEND_IMAGE no .env}
    restart: unless-stopped
    init: true
    security_opt:
      - no-new-privileges:true
    environment:
      ENVIRONMENT: ${ENVIRONMENT:-production}
      DATABASE_URL: ${DATABASE_URL:-sqlite:////data/iptv.db}
      SECRET_KEY: ${SECRET_KEY:?Defina SECRET_KEY no arquivo .env}
      PASSWORD_ENCRYPTION_KEY: ${PASSWORD_ENCRYPTION_KEY:-}
      ADMIN_USERNAME: ${ADMIN_USERNAME:-admin}
      ADMIN_PASSWORD: ${ADMIN_PASSWORD:?Defina ADMIN_PASSWORD no arquivo .env}
      PUBLIC_BASE_URL: ${PUBLIC_BASE_URL:-}
      STREAM_MODE: ${STREAM_MODE:-redirect}
      ACCESS_LOG_RETENTION_DAYS: ${ACCESS_LOG_RETENTION_DAYS:-30}
      TIMEZONE: ${TIMEZONE:-America/Sao_Paulo}
      MEDIA_STORAGE_DIR: ${MEDIA_STORAGE_DIR:-/data/media}
      MAX_MEDIA_UPLOAD_MB: ${MAX_MEDIA_UPLOAD_MB:-512}
      MEDIA_PLAYLIST_USER_AGENT: "${MEDIA_PLAYLIST_USER_AGENT:-IPTV Smarters/1.0 (Linux; Android 10) ExoPlayer/2.11.4}"
      MEDIA_SCHEDULER_ENABLED: ${MEDIA_SCHEDULER_ENABLED:-true}
      CORS_ORIGINS: ${CORS_ORIGINS:-http://localhost:5173,http://127.0.0.1:5173}
    volumes:
      - iptv-data:/data
    expose:
      - "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 20s

  frontend:
    image: ${FRONTEND_IMAGE:?Defina FRONTEND_IMAGE no .env}
    restart: unless-stopped
    depends_on:
      backend:
        condition: service_healthy
    ports:
      - "${BIND_ADDRESS:-127.0.0.1}:${APP_PORT:-8080}:80"
    security_opt:
      - no-new-privileges:true

  caddy:
    image: caddy:2.8-alpine
    restart: unless-stopped
    depends_on:
      frontend:
        condition: service_healthy
    environment:
      DOMAIN: ${DOMAIN:?Defina DOMAIN no arquivo .env}
      ACME_EMAIL: ${ACME_EMAIL:-admin@localhost}
    ports:
      - "80:80"
      - "443:443"
      - "443:443/udp"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy-data:/data
      - caddy-config:/config
    security_opt:
      - no-new-privileges:true

volumes:
  iptv-data:
  caddy-data:
  caddy-config:
YAML

cat > "$INSTALL_DIR/Caddyfile" <<'CADDY'
{
    email {$ACME_EMAIL}
}

{$DOMAIN} {
    encode zstd gzip

    reverse_proxy frontend:80 {
        header_up X-Real-IP {remote_host}
    }

    header {
        Strict-Transport-Security "max-age=31536000"
        -Server
    }
}
CADDY

if [[ -f "$INSTALL_DIR/.env" && $UPGRADE -eq 0 ]]; then
  die "Já existe uma instalação em $INSTALL_DIR. Use --upgrade para atualizar preservando os dados."
fi

OWNER="${REPO_SLUG%%/*}"
OWNER="${OWNER,,}"
BACKEND_IMAGE="ghcr.io/${OWNER}/nexus-iptv-backend:${RELEASE_VERSION}"
FRONTEND_IMAGE="ghcr.io/${OWNER}/nexus-iptv-frontend:${RELEASE_VERSION}"

if [[ $UPGRADE -eq 1 && -f "$INSTALL_DIR/.env" ]]; then
  info "Atualizando instalação existente; .env e volumes serão preservados."
  if [[ -z "$DOMAIN" ]]; then
    DOMAIN="$(grep -E '^DOMAIN=' "$INSTALL_DIR/.env" | head -n1 | cut -d= -f2- || true)"
  fi
  # Atualiza somente as imagens e o domínio/e-mail; segredos permanecem.
  sed -i '/^BACKEND_IMAGE=/d;/^FRONTEND_IMAGE=/d;/^DOMAIN=/d;/^ACME_EMAIL=/d;/^PUBLIC_BASE_URL=/d' "$INSTALL_DIR/.env"
  {
    printf '\nBACKEND_IMAGE=%s\n' "$BACKEND_IMAGE"
    printf 'FRONTEND_IMAGE=%s\n' "$FRONTEND_IMAGE"
    printf 'DOMAIN=%s\n' "$DOMAIN"
    printf 'ACME_EMAIL=%s\n' "$ACME_EMAIL"
    printf 'PUBLIC_BASE_URL=https://%s\n' "$DOMAIN"
  } >> "$INSTALL_DIR/.env"
  chmod 600 "$INSTALL_DIR/.env"
  # Backup antes de migrations.
  if docker compose --env-file "$INSTALL_DIR/.env" -f "$INSTALL_DIR/docker-compose.ghcr.yml" ps --status running backend --quiet 2>/dev/null | grep -q .; then
    BACKUP="/data/iptv.db.pre-${RELEASE_VERSION}-$(date +%Y%m%d%H%M%S)"
    docker compose --env-file "$INSTALL_DIR/.env" -f "$INSTALL_DIR/docker-compose.ghcr.yml" exec -T backend \
      python -c "import sqlite3; s=sqlite3.connect('/data/iptv.db'); d=sqlite3.connect('$BACKUP'); s.backup(d); d.close(); s.close(); print('$BACKUP')" \
      2>/dev/null || warn "Não foi possível criar o backup automático; verifique o volume /data."
  fi
  ADMIN_PASSWORD=""
else
  info "Gerando segredos e definindo credenciais iniciais admin/admin..."
  SECRET_KEY="$(openssl rand -hex 32)"
  PASSWORD_ENCRYPTION_KEY="$(openssl rand -hex 32)"
  ADMIN_USERNAME="admin"
  ADMIN_PASSWORD="admin"
  umask 077
  cat > "$INSTALL_DIR/.env" <<EOF
APP_PORT=8080
BIND_ADDRESS=127.0.0.1

SECRET_KEY=$SECRET_KEY
ADMIN_USERNAME=$ADMIN_USERNAME
ADMIN_PASSWORD=$ADMIN_PASSWORD
PASSWORD_ENCRYPTION_KEY=$PASSWORD_ENCRYPTION_KEY

PUBLIC_BASE_URL=https://$DOMAIN
STREAM_MODE=redirect
TIMEZONE=America/Sao_Paulo
ENVIRONMENT=production
ACCESS_LOG_RETENTION_DAYS=30

MEDIA_STORAGE_DIR=/data/media
MAX_MEDIA_UPLOAD_MB=512
MEDIA_PLAYLIST_USER_AGENT="IPTV Smarters/1.0 (Linux; Android 10) ExoPlayer/2.11.4"
MEDIA_SCHEDULER_ENABLED=true

DOMAIN=$DOMAIN
ACME_EMAIL=$ACME_EMAIL

BACKEND_IMAGE=$BACKEND_IMAGE
FRONTEND_IMAGE=$FRONTEND_IMAGE
EOF
  chmod 600 "$INSTALL_DIR/.env"
fi

# ------------------------------------------------------------------ subir
cd "$INSTALL_DIR"
COMPOSE=(docker compose --env-file "$INSTALL_DIR/.env" -f "$INSTALL_DIR/docker-compose.ghcr.yml")
info "Baixando imagens do GHCR..."
if ! "${COMPOSE[@]}" pull; then
  cat >&2 <<EOF
${RED}Falha ao baixar as imagens do GHCR.${NC}
O proprietário do repositório precisa tornar os pacotes públicos:
  GitHub → Packages → nexus-iptv-backend/frontend → Package settings → Public.
Verifique também a tag $RELEASE_VERSION.
EOF
  exit 1
fi
info "Subindo containers..."
"${COMPOSE[@]}" up -d

info "Aguardando HTTPS e healthcheck em https://$DOMAIN ..."
HEALTH_OK=0
for _ in $(seq 1 60); do
  if curl -fsS --max-time 5 "https://${DOMAIN}/api/health" >/tmp/nexus-health.json 2>/dev/null; then
    HEALTH_OK=1
    break
  fi
  sleep 3
done

if [[ $HEALTH_OK -ne 1 ]]; then
  warn "O healthcheck ainda não respondeu. Últimos logs:"
  "${COMPOSE[@]}" logs --tail=80 caddy backend frontend || true
  die "A instalação não concluiu o healthcheck. Verifique DNS/portas/certificado e execute os logs acima."
fi

printf '\n'
ok "Instalação concluída: $(cat /tmp/nexus-health.json)"
printf '\n%sAcesso ao painel:%s https://%s/login\n' "$GREEN" "$NC" "$DOMAIN"

if [[ $UPGRADE -eq 0 ]]; then
  # Garante admin/admin mesmo se o volume já tiver um admin de instalação anterior.
  "${COMPOSE[@]}" exec -T \
    -e DEFAULT_ADMIN_USER="$ADMIN_USERNAME" \
    -e DEFAULT_ADMIN_PASSWORD="$ADMIN_PASSWORD" \
    backend python - <<'PY' || warn "Não foi possível confirmar o admin inicial; use a tela de login ou redefina manualmente."
import os
from app.database import SessionLocal
from app.models import AdminUser
from app.security import hash_password

username = (os.environ.get("DEFAULT_ADMIN_USER") or "admin").strip() or "admin"
password = os.environ["DEFAULT_ADMIN_PASSWORD"]

with SessionLocal() as db:
    user = db.query(AdminUser).filter(AdminUser.username == username).first()
    if user is None:
        user = AdminUser(
            username=username,
            password_hash=hash_password(password),
            role="admin",
            full_name="Administrador",
            is_active=True,
        )
        db.add(user)
    else:
        user.password_hash = hash_password(password)
        user.is_active = True
    db.commit()
PY
  CRED_FILE="/root/nexus-iptv-credentials.txt"
  umask 077
  cat > "$CRED_FILE" <<EOF
Nexus IPTV - credenciais iniciais
URL: https://$DOMAIN/login
Usuário: admin
Senha: admin
Criado em: $(date -u +%Y-%m-%dT%H:%M:%SZ)

ATENÇÃO: esta é uma senha padrão. Troque imediatamente em Configurações → Alterar senha.
EOF
  chmod 600 "$CRED_FILE"
  printf '\n%sATENÇÃO: usuário e senha iniciais são admin/admin.%s\n' "$YELLOW" "$NC"
  printf '%sTroque a senha imediatamente após o primeiro login.%s\n\n' "$YELLOW" "$NC"
  printf '%sUsuário:%s admin\n' "$GREEN" "$NC"
  printf '%sSenha inicial:%s admin\n' "$GREEN" "$NC"
  printf 'Credenciais salvas em: %s\n' "$CRED_FILE"
  printf '\nGuarde o arquivo .env. O PASSWORD_ENCRYPTION_KEY não pode ser trocado depois.\n'
else
  printf 'Atualização concluída sem alterar as credenciais existentes.\n'
fi

printf '\nPróximos passos:\n'
printf '  1. Acesse https://%s/login com admin/admin e troque a senha imediatamente.\n' "$DOMAIN"
printf '  2. Configure a fonte de canais/filmes no painel.\n'
printf '  3. Mantenha o DNS direto (Cloudflare DNS only) para renovações do certificado.\n'
printf '\nPara diagnóstico: cd %s && docker compose --env-file .env -f docker-compose.ghcr.yml ps\n' "$INSTALL_DIR"
