# Nexus IPTV Panel

Painel web de gerenciamento de IPTV inspirado em XUI.one / Xtream UI, porém **deliberadamente simplificado**. O sistema cadastra canais, organiza categorias, cria bouquets, gera credenciais de clientes e expõe uma API compatível com Xtream Codes para players como **XCIPTV**, **IPTV Smarters** e similares.

> **O Nexus não hospeda vídeo.** Ele é um orquestrador: guarda a URL da fonte e entrega ao player um redirecionamento `302` (padrão) ou faz proxy do stream quando o modo estrito é habilitado. Use somente fontes que você tem direito de distribuir.

![Dashboard do Nexus IPTV](docs/screenshots/dashboard.png)

| Canais | Clientes |
| --- | --- |
| ![Tela de canais](docs/screenshots/channels.png) | ![Tela de clientes](docs/screenshots/clients.png) |

![Módulo de filmes e séries com fontes M3U](docs/screenshots/media-sources.png)

## Índice

- [Recursos](#recursos)
- [Arquitetura](#arquitetura)
- [Estrutura de pastas](#estrutura-de-pastas)
- [Início rápido com Docker](#início-rápido-com-docker)
- [Configurando o XCIPTV / Smarters](#configurando-o-xciptv--smarters)
- [Desenvolvimento local](#desenvolvimento-local)
- [Modelo de banco de dados](#modelo-de-banco-de-dados)
- [API administrativa](#api-administrativa)
- [API Xtream compatível](#api-xtream-compatível)
- [Regras de negócio e limitações](#regras-de-negócio-e-limitações)
- [Segurança](#segurança)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [PostgreSQL opcional](#postgresql-opcional)
- [Deploy em produção](#deploy-em-produção)
- [Backup](#backup)
- [Testes](#testes)
- [Solução de problemas](#solução-de-problemas)
- [Próximos passos](#próximos-passos)

## Recursos

### Canais
- Cadastro manual com nome, URL do stream, categoria, logo (URL) e EPG ID.
- Ativação/desativação individual e ordem de exibição.
- Agrupamento por categorias com ordenação própria.
- URL de origem validada (`http://` ou `https://`).
- Nenhum vídeo é armazenado ou processado no modo padrão.

### Filmes e Séries
- Fontes M3U por **URL** ou **upload de arquivo** (até 512 MB).
- **Agendamento automático por fonte URL**, com intervalo definido em horas/minutos, próxima execução visível e botão de sincronização manual.
- Sincronização em segundo plano com status, contadores, duração e mensagem de erro no painel.
- Parser que identifica filmes, categorias, séries, temporadas e episódios (`S01E01`, `T01E01`, `1x01`, inclusive episódios com 4 dígitos).
- Catálogo administrativo com busca, filtro por categoria, pôsteres e detalhes de temporadas/episódios.
- Saída Xtream completa para VOD: categorias, filmes, informações, séries e episódios.
- Entrega de filmes/episódios pelo mesmo modo `redirect`/`proxy` dos canais ao vivo.
- A playlist original fica armazenada no servidor para permitir nova sincronização sem novo upload.

### Clientes
- Usuário e senha manuais ou gerados automaticamente.
- Vencimento por data, limite de conexões simultâneas e status ativo/inativo.
- Vinculação a um ou mais bouquets.
- **Sem bouquet = acesso a todas as categorias ativas.**
- Renovação rápida de +1 mês pelo painel.
- **Criar teste rápido** ao lado de “Novo cliente”: duração configurável de 5 minutos até 6 horas, credenciais automáticas, 1 conexão e bouquets opcionais.
- Credenciais e links prontos para copiar (M3U, player API e XMLTV).
- **Mensagem pronta para enviar ao cliente**, com servidor, login, vencimento, plano, instruções para XCIPTV/Smarters e link M3U. Botões para copiar tudo ou abrir no WhatsApp.
- Senhas de clientes criptografadas no banco com Fernet.

### Revendas
- O administrador principal cria revendedores em **Revendas**, credita logins e pode bloquear/editar o acesso.
- O revendedor entra pelo mesmo `/login` e vê o **Dashboard da revenda** e **Meus clientes**.
- O dashboard mostra em destaque **quantos créditos de login ainda estão disponíveis**, além de clientes criados, ativos e testes.
- Cada cliente normal consome **1 crédito**; os créditos não expiram e não são devolvidos ao excluir um cliente.
- O administrador pode adicionar mais créditos a qualquer momento pelo botão **Creditar**.
- **Testes não consomem créditos e são ilimitados**, com validade máxima de 6 horas.
- Cada revendedor só enxerga, edita, renova ou exclui os próprios clientes; não acessa canais, bouquets, configurações ou logs administrativos.
- Ao excluir uma revenda com clientes, a API bloqueia a operação para evitar perda de vínculo.

### Canais: CSV e M3U
- **Exportar CSV** gera um arquivo com categoria, status, ordem, nome, URL, logo, EPG ID e status do canal.
- **Importar CSV** cria categorias/canais ausentes e atualiza canais existentes pela URL do stream.
- **Importar M3U** aceita arquivo `.m3u/.m3u8` ou URL, usando o User-Agent de player configurado.
- Na importação M3U, URLs que contenham `/movie/` ou `/series/` são descartadas e contabilizadas como filme/série; somente canais ao vivo entram.
- Importações são aditivas/upsert: não apagam canais existentes que não estejam na lista.
- **Apagar todos** remove todos os canais e categorias de uma vez, mediante confirmação. Os bouquets permanecem, mas ficam sem categorias; os logs históricos são preservados.

### Saída para players
- `GET /get.php?username=...&password=...&type=m3u_plus` → playlist M3U. Ao abrir no navegador, o arquivo `.m3u` é baixado automaticamente (`Content-Disposition: attachment`).
- `GET /player_api.php` e `/panel_api.php` → login e metadados Xtream.
- Ações `get_live_categories`, `get_live_streams`, `get_vod_categories`, `get_vod_streams`, `get_vod_info`, `get_series_categories`, `get_series`, `get_series_info` e EPG.
- `GET /xmltv.php` → XMLTV com canais, logos e EPG IDs.
- `GET /live/{username}/{password}/{stream_id}.{ext}` → entrega do canal.
- `GET /movie/{username}/{password}/{movie_id}.{ext}` → entrega do filme.
- `GET /series/{username}/{password}/{episode_id}.{ext}` → entrega do episódio.

### Painel
- Login JWT com senha bcrypt.
- Dashboard com métricas, distribuição por categoria, vencimentos e atividade recente.
- CRUD completo de canais, clientes, categorias e bouquets.
- Módulo de filmes e séries com sincronização de playlists M3U.
- Categorias separadas para **canais ao vivo, filmes e séries**, com categorias manuais de VOD.
- Cadastro manual de filmes e séries; a categoria pode ser manual ou vinda da sincronização.
- Em **qualquer série**, manual ou importada, é possível adicionar, editar e excluir episódios.
- **Qualquer filme ou série pode ser editado ou excluído**; itens manuais vinculados a categorias sincronizadas são preservados nas próximas sincronizações.
- O catálogo manual usa uma fonte interna oculta e aparece normalmente na API Xtream.
- Logs de acesso com filtros por evento (incluindo filmes e episódios), resultado, cliente, IP e canal.
- **Limpar logs** apaga todos os registros de acesso de uma vez, ignorando filtros e paginação.
- Interface React + Tailwind responsiva (desktop e mobile).
- Swagger em `/docs`.

## Arquitetura

```text
┌─────────────────────────────────────────────────────────────────────┐
│                         Navegador (admin)                           │
│                  React + Vite + Tailwind + JWT                      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ /api/*
┌───────────────────────────────▼─────────────────────────────────────┐
│                     Nginx (frontend container)                      │
│  SPA estática · /api/* · /player_api.php · /get.php · /live/*        │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ HTTP interno
┌───────────────────────────────▼─────────────────────────────────────┐
│                       FastAPI (backend)                             │
│  JWT/admin · CRUDs · M3U · Xtream API · EPG · logs · stream broker  │
│                                                                     │
│  STREAM_MODE=redirect ──► 302 para a URL de origem                  │
│  STREAM_MODE=proxy    ──► httpx streaming + limite de conexões      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                    ┌───────────▼───────────┐
                    │ SQLite (padrão)       │
                    │ PostgreSQL (opcional) │
                    └───────────────────────┘
                                │
                    ┌───────────▼───────────┐
                    │ Servidor de origem    │
                    │ (fora do Nexus)       │
                    └───────────────────────┘
```

### Os dois modos de stream

| Modo | Como funciona | Banda no seu servidor | Limite de conexões |
|---|---|---|---|
| `redirect` (padrão) | Responde `302 Location: URL-de-origem` | Praticamente zero | **Não é estrito** — o player fala direto com a origem |
| `proxy` | Baixa da origem e repassa os bytes | Consome banda | **Estrito em processo único** |

Essa diferença é intencional e aparece no painel. Leia [Regras de negócio e limitações](#regras-de-negócio-e-limitações) antes de escolher.

### Decisões técnicas

- **FastAPI** foi escolhido por async I/O no proxy, validação Pydantic, OpenAPI automático e baixo overhead.
- **SQLite** como padrão para instalação de um comando; **PostgreSQL** suportado pela mesma camada SQLAlchemy.
- **JWT** para o administrador e credenciais Xtream por query string, como o protocolo exige.
- **Fernet** para senhas de clientes, porque o protocolo Xtream precisa da senha original em cada requisição. Hash bcrypt é usado apenas na conta administrativa.
- **Logs no banco** com retenção configurável, sem armazenar senhas.
- **Nginx** entrega o SPA e faz proxy same-origin, evitando CORS no deploy.

## Estrutura de pastas

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI, lifespan, CORS, health
│   │   ├── config.py            # Settings via .env / ambiente
│   │   ├── database.py          # Engine, sessão, criação de tabelas
│   │   ├── models.py            # SQLAlchemy: tabelas e relações
│   │   ├── schemas.py           # Pydantic de entrada/saída
│   │   ├── security.py          # bcrypt, JWT, Fernet, geração de credenciais
│   │   ├── dependencies.py      # get_current_admin
│   │   ├── serializers.py       # Serialização segura para o painel
│   │   ├── routers/
│   │   │   ├── auth.py          # login, /me, troca de senha
│   │   │   ├── dashboard.py     # métricas
│   │   │   ├── categories.py    # CRUD de categorias
│   │   │   ├── bouquets.py      # CRUD de bouquets
│   │   │   ├── channels.py      # CRUD de canais
│   │   │   ├── clients.py       # CRUD, renovação e links
│   │   │   ├── logs.py          # consulta e limpeza
│   │   │   ├── media.py         # fontes, filmes, séries e upload M3U
│   │   │   ├── system.py        # informações do servidor
│   │   │   └── xtream.py        # get.php, player_api, VOD, xmltv e streams
│   │   └── services/
│   │       ├── activity.py      # logs de acesso e último acesso
│   │       ├── m3u_media.py     # parser de filmes/séries da playlist
│   │       ├── media_sync.py    # download, parse e sincronização em lote
│   │       ├── media_scheduler.py # agendador automático das fontes URL
│   │       ├── media_xtream.py  # payloads Xtream de VOD e séries
│   │       ├── seed.py          # admin inicial
│   │       ├── stream.py        # proxy, leases e limite de conexões
│   │       └── xtream.py        # regras de bouquet, M3U, EPG e payloads
│   ├── tests/                   # 17 testes de integração
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pytest.ini
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/client.js
│   │   ├── components/          # Layout, Modal, inputs, tabela, etc.
│   │   ├── context/             # Auth JWT e Toasts
│   │   ├── pages/               # Login, Dashboard, Canais, Filmes/Séries...
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   ├── index.css
│   │   └── utils.js
│   ├── nginx.conf
│   ├── Dockerfile
│   ├── tailwind.config.js
│   └── vite.config.js
├── docker-compose.yml
├── docker-compose.postgres.yml
├── docker-compose.tls.yml
├── Caddyfile
├── .env.example
└── README.md
```

## Início rápido com Docker

### Pré-requisitos

- Docker Engine 24+ com Docker Compose v2.
- Porta `8888` livre (ou escolha outra em `APP_PORT`).

### 1. Configurar

```bash
cp .env.example .env
```

Edite `.env` e troque **obrigatoriamente**:

```env
SECRET_KEY=uma-chave-aleatoria-longa
ADMIN_PASSWORD=uma-senha-forte
```

Gere a chave com:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

> `PASSWORD_ENCRYPTION_KEY` é opcional. Se preenchida, mantenha-a para sempre: sem ela, as senhas dos clientes não podem ser descriptografadas. Se ficar vazia, o sistema usa `SECRET_KEY`.

### 2. Subir

```bash
docker compose up -d --build
docker compose ps
```

Aguarde o healthcheck do backend. O painel estará em:

**http://localhost:8888**

Documentação da API: **http://localhost:8888/docs**

Logs:

```bash
docker compose logs -f backend
docker compose logs -f frontend
```

### 3. Primeiro acesso

- Usuário: valor de `ADMIN_USERNAME` (padrão `admin`)
- Senha: valor de `ADMIN_PASSWORD`

Depois de entrar, vá em **Configurações → Alterar senha**.

### 4. Fluxo mínimo de uso

1. **Categorias** → crie, por exemplo, `Globo`, `Esportes`, `Filmes`.
2. **Canais** → cadastre nome, categoria, URL do stream, logo e EPG ID.
3. **Bouquets** → selecione as categorias que cada plano pode ver.
4. **Filmes e Séries** → adicione a playlist M3U por URL ou upload e aguarde a sincronização.
5. **Clientes** → crie o assinante, defina vencimento e conexões, vincule ao bouquet.
6. Abra **Credenciais e links** e copie os dados para o aplicativo.
7. Teste a URL M3U no navegador/player.

### Atualizar

```bash
git pull
docker compose up -d --build
```

Os dados ficam no volume `nexus-iptv_iptv-data` (SQLite) ou `postgres-data`.

## Configurando o XCIPTV / Smarters

No aplicativo, escolha **Xtream Codes API** (não “M3U URL”):

| Campo | Valor |
|---|---|
| Nome/Perfil | qualquer nome |
| URL do servidor | `http://SEU-IP:8888` ou seu domínio HTTPS |
| Usuário | usuário criado no painel |
| Senha | senha criada no painel |

Exemplo de URL pública:

```text
http://192.168.0.10:8888
```

O app chamará `/player_api.php` automaticamente. Se ele aceitar somente lista M3U, use a URL exibida no modal de credenciais:

```text
http://SEU-IP:8888/get.php?username=USER&password=PASS&type=m3u_plus&output=ts
```

> Para funcionar fora da sua rede, libere a porta no firewall/roteador ou publique atrás de um domínio com HTTPS. Em produção, prefira domínio e proxy reverso.

## Desenvolvimento local

### Backend (porta 9000)

Requer Python 3.12+.

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements-dev.txt
cp .env.example .env      # Windows: copy .env.example .env
uvicorn app.main:app --reload --port 9000
```

Por que 9000? Em algumas instalações Windows a faixa `7981–8080` é reservada pelo sistema e a porta 8000 falha com `WinError 10013`. O proxy do Vite já aponta para 9000.

API: `http://127.0.0.1:9000` · Swagger: `http://127.0.0.1:9000/docs`

O banco local padrão é `backend/data/iptv.db`. O admin inicial é criado no primeiro boot com as variáveis `ADMIN_*` do `.env`.

### Frontend (porta 5173)

```bash
cd frontend
npm install
npm run dev
```

Acesse **http://localhost:5173**. O Vite encaminha `/api`, `/player_api.php`, `/get.php`, `/xmltv.php` e `/live` para `http://127.0.0.1:9000`. Para outro host/porta:

```bash
VITE_BACKEND_URL=http://127.0.0.1:9000 npm run dev
```

Build de produção:

```bash
npm run build
```

### Testes

```bash
cd backend
pytest
```

Resultado esperado: **27 passed**. Os testes usam um SQLite temporário em `backend/tests/.testdata/` e cobrem:

- autenticação JWT e login inválido;
- CRUD de categorias, canais e clientes;
- bloqueio de exclusão de categoria/bouquet em uso;
- login Xtream, categorias, streams e M3U;
- restrição por bouquet, bouquet vazio e acesso total sem bouquet;
- cliente expirado/desativado;
- redirect `302` e proxy com bytes da origem;
- limite de conexões do gerenciador de leases;
- upload, sincronização, codificação UTF-8/Windows-1252 e catálogo de filmes/séries;
- agendamento por fonte, cálculo da próxima execução e claim do scheduler;
- criação de teste, limite de 6h, bloqueio de renovação e flag `is_trial` no Xtream;
- criação de revenda, login com papel `reseller`, isolamento de clientes, consumo/adição de créditos e testes ilimitados;
- dashboard com saldo de logins, exportação CSV, reimportação/atualização, importação M3U que ignora `/movie/` e `/series/` e exclusão total de canais/categorias;
- categorias manuais e sincronizadas de filmes/séries visíveis no módulo Categorias, cadastro manual de filme/série, temporadas/episódios, edição universal de filmes/séries e exposição no Xtream;
- edição de metadados de filme/série importados, exclusão de qualquer filme/série, adição/edição/exclusão de episódios de série importada, categoria sincronizada em item manual e preservação do item manual após sync;
- exclusão de **todos** os logs pelo endpoint de limpeza;
- ações Xtream de VOD e séries e entrega de filme/episódio;
- logs e dashboard.

## Modelo de banco de dados

Diagrama lógico:

```mermaid
erDiagram
    admin_users {
        int id PK
        string username UK
        string password_hash
        bool is_active
        datetime last_login_at
    }
    categories {
        int id PK
        string name UK
        string description
        int sort_order
        bool is_active
    }
    channels {
        int id PK
        int category_id FK
        string name
        text stream_url
        string logo
        string epg_id
        bool is_active
        int sort_order
    }
    bouquets {
        int id PK
        string name UK
        string description
        bool is_active
        int sort_order
    }
    clients {
        int id PK
        string username UK
        string password_encrypted
        string full_name
        string email
        int max_connections
        datetime expires_at
        bool is_active
        datetime last_seen_at
    }
    access_logs {
        int id PK
        int client_id FK
        string username_snapshot
        string event
        bool success
        string ip_address
        int channel_id FK
        string detail
        datetime created_at
    }
    media_sources {
        int id PK
        string name
        string source_type
        text url
        string file_path
        string last_sync_status
        int movie_count
        int series_count
        int episode_count
    }
    media_categories {
        int id PK
        int source_id FK
        string kind
        string name
        int sort_order
    }
    movies {
        int id PK
        int source_id FK
        int category_id FK
        string external_id
        string name
        int year
        string cover
        text stream_url
        string container_extension
    }
    series {
        int id PK
        int source_id FK
        int category_id FK
        string external_id
        string name
        string cover
        int episode_count
        int season_count
    }
    episodes {
        int id PK
        int series_id FK
        string external_id
        int season
        int episode
        string title
        text stream_url
        string container_extension
    }
    media_sources ||--o{ media_categories : agrupa
    media_sources ||--o{ movies : contém
    media_sources ||--o{ series : contém
    media_categories ||--o{ movies : classifica
    media_categories ||--o{ series : classifica
    series ||--o{ episodes : possui
    categories ||--o{ channels : contém
    bouquets }o--o{ categories : libera
    clients }o--o{ bouquets : possui
    clients ||--o{ access_logs : gera
    channels ||--o{ access_logs : referencia
```

### Tabelas principais

| Tabela | Campos importantes | Observações |
|---|---|---|
| `admin_users` | `username`, `password_hash`, `role`, `full_name`, `login_credits`, `is_active` | `role=admin` ou `role=reseller`; o saldo de logins fica em `login_credits`. `max_clients` permanece apenas para migração legada. |
| `categories` | `name` (única), `description`, `sort_order`, `is_active` | Agrupamento exibido no player. |
| `channels` | `name`, `stream_url`, `category_id`, `logo`, `epg_id`, `is_active` | `category_id` usa `ON DELETE RESTRICT`; canais precisam ser movidos antes de excluir a categoria. |
| `bouquets` | `name` (único), `description`, `is_active` | Planos de acesso. |
| `bouquet_categories` | `bouquet_id`, `category_id` | N:N; define o que o bouquet libera. |
| `clients` | `username` (único), `password_encrypted`, `expires_at`, `max_connections`, `is_trial`, `is_active`, `last_seen_at`, `reseller_id` | Senha Fernet; data em UTC; testes têm validade máxima de 6h; `reseller_id` define o dono. |
| `client_bouquets` | `client_id`, `bouquet_id` | N:N; vazio significa acesso total. |
| `clients.is_trial` | booleano | Identifica testes; a API Xtream retorna `is_trial: "1"`. |
| `access_logs` | `event`, `success`, `username_snapshot`, `ip_address`, `channel_id`, `detail`, `created_at` | Auditoria; `client_id`/`channel_id` ficam nulos se o registro original for excluído. |
| `media_sources` | `name`, `source_type`, `url`, `file_path`, `last_sync_status`, `auto_sync_enabled`, `sync_interval_minutes`, `next_sync_at`, contadores | Cada fonte guarda a URL/arquivo, o status e o agendamento. |
| `media_categories` | `source_id`, `kind`, `name`, `normalized_name`, `sort_order` | Categorias de filmes e séries por fonte. |
| `movies` | `source_id`, `category_id`, `external_id`, `name`, `year`, `cover`, `stream_url` | IDs Xtream estáveis dentro da fonte (`movies.id`). |
| `series` | `source_id`, `category_id`, `external_id`, `name`, `cover`, `season_count` | Séries agrupadas por categoria e título. |
| `episodes` | `series_id`, `external_id`, `season`, `episode`, `title`, `stream_url` | Episódios entregues por `/series/...`. |

### Regras de integridade

- Excluir categoria com canais → `409 Conflict`.
- Excluir bouquet vinculado a clientes → `409 Conflict`.
- Excluir cliente → logs permanecem com `client_id = NULL` e `username_snapshot`.
- Categoria/bouquet duplicados (case-insensitive) → `409`.
- Expiração e conexões são validadas a cada autenticação.
- O backend cria o schema automaticamente no boot. Para evoluções grandes, introduza Alembic.

### Por que a senha do cliente não é hash?

O protocolo Xtream envia `username` e `password` em **toda** requisição (`get.php`, `player_api.php`, `/live/...`). O servidor precisa comparar a senha original. Por isso ela é cifrada de forma reversível com Fernet, derivada de `PASSWORD_ENCRYPTION_KEY`/`SECRET_KEY`. A senha administrativa, que só é usada no login do painel, usa bcrypt.

## API administrativa

Base: `/api`. Todas as rotas, exceto login e health, exigem:

```http
Authorization: Bearer <JWT>
```

| Método | Rota | Descrição |
|---|---|---|
| `POST` | `/api/auth/login` | Login do administrador ou revendedor |
| `GET` | `/api/auth/me` | Conta atual (admin ou revenda) |
| `POST` | `/api/auth/change-password` | Troca de senha |
| `GET` | `/api/dashboard/stats` | Métricas e atividade |
| `GET/POST` | `/api/categories` | Listar/criar categorias |
| `PATCH/DELETE` | `/api/categories/{id}` | Editar/excluir categoria |
| `GET/POST` | `/api/channels` | Listar/criar canais |
| `GET` | `/api/channels/export` | Exportar canais + categorias em CSV |
| `POST` | `/api/channels/import/csv` | Importar CSV (multipart) |
| `POST` | `/api/channels/import/m3u` | Importar M3U por arquivo (multipart) |
| `POST` | `/api/channels/import/m3u-url` | Importar M3U por URL |
| `DELETE` | `/api/channels/all` | Apagar todos os canais e categorias |
| `GET/PATCH/DELETE` | `/api/channels/{id}` | Detalhe/editar/excluir canal |
| `GET/POST` | `/api/resellers` | Listar/criar revendas |
| `PATCH/DELETE` | `/api/resellers/{id}` | Editar/excluir revenda |
| `GET` | `/api/reseller/overview` | Créditos e uso do revendedor autenticado |
| `POST` | `/api/resellers/{id}/credits` | Adicionar créditos de login a uma revenda |
| `GET` | `/api/reseller/bouquets` | Bouquets disponíveis para a revenda |
| `GET/POST` | `/api/reseller/clients` | Clientes da revenda autenticada |
| `POST` | `/api/reseller/clients/trial` | Teste da revenda (ilimitado) |
| `GET/PATCH/DELETE` | `/api/reseller/clients/{id}` | Cliente da própria revenda |
| `POST` | `/api/reseller/clients/{id}/renew` | Renovar cliente da revenda |
| `GET` | `/api/reseller/clients/{id}/links` | Links do cliente da revenda |
| `GET/POST` | `/api/bouquets` | Listar/criar bouquets |
| `PATCH/DELETE` | `/api/bouquets/{id}` | Editar/excluir bouquet |
| `GET/POST` | `/api/clients` | Listar/criar clientes |
| `POST` | `/api/clients/trial` | Criar teste de 5–360 minutos |
| `GET/PATCH/DELETE` | `/api/clients/{id}` | Detalhe/editar/excluir cliente |
| `POST` | `/api/clients/{id}/renew` | Renovar (`{"months": 1}`) |
| `GET` | `/api/clients/{id}/links` | M3U, player API, XMLTV |
| `GET` | `/api/logs` | Logs com filtros e paginação |
| `DELETE` | `/api/logs` | Limpar **todos** os logs (usado pelo botão do painel) |
| `DELETE` | `/api/logs/cleanup?older_than_days=30` | Limpeza opcional de logs antigos por API |
| `GET` | `/api/media/overview` | Contadores do catálogo de filmes/séries |
| `GET/POST` | `/api/media/sources` | Listar/criar fontes M3U por URL |
| `POST` | `/api/media/sources/upload` | Upload de playlist M3U (multipart) |
| `PATCH/DELETE` | `/api/media/sources/{id}` | Editar URL, agendamento ou remover fonte |
| `POST` | `/api/media/sources/{id}/sync` | Sincronização manual em background |
| `GET` | `/api/media/categories?kind=movie\|series` | Categorias ativas com contadores |
| `GET` | `/api/media/categories/all?kind=movie\|series` | Todas as categorias de VOD, manuais e sincronizadas |
| `PATCH/DELETE` | `/api/media/categories/{id}` | Editar/excluir categoria de VOD |
| `GET` | `/api/media/movies` | Filmes com busca, categoria e paginação |
| `GET` | `/api/media/series` | Séries com busca, categoria e paginação |
| `GET` | `/api/media/series/{id}` | Temporadas e episódios de uma série |
| `PATCH` | `/api/media/movies/{id}` | Editar qualquer filme (manual ou importado) |
| `DELETE` | `/api/media/movies/{id}` | Excluir qualquer filme |
| `DELETE` | `/api/media/series/{id}` | Excluir qualquer série e seus episódios |
| `PATCH` | `/api/media/series/{id}` | Editar qualquer série (manual ou importada) |
| `POST` | `/api/media/series/{id}/episodes` | Adicionar episódio em qualquer série |
| `PATCH/DELETE` | `/api/media/series/{id}/episodes/{episode_id}` | Editar/excluir episódio de qualquer série |
| `GET/POST` | `/api/media/manual/categories` | Categorias manuais de filmes/séries (`kind=movie\|series`) |
| `PATCH/DELETE` | `/api/media/manual/categories/{id}` | Editar/excluir categoria manual |
| `POST` | `/api/media/manual/movies` | Cadastrar filme manual |
| `PATCH/DELETE` | `/api/media/manual/movies/{id}` | Editar/excluir filme manual |
| `POST` | `/api/media/manual/series` | Cadastrar série manual |
| `PATCH/DELETE` | `/api/media/manual/series/{id}` | Editar/excluir série manual |
| `POST` | `/api/media/manual/series/{id}/episodes` | Adicionar episódio/temporada |
| `PATCH/DELETE` | `/api/media/manual/series/{id}/episodes/{episode_id}` | Editar/excluir episódio |
| `GET` | `/api/system/info` | Modo, versão, banco, timezone |
| `GET` | `/api/health` | Healthcheck público |

Exemplo de login:

```bash
curl -X POST http://localhost:8888/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"SUA_SENHA"}'
```

Exemplo de criação de canal:

```bash
curl -X POST http://localhost:8888/api/channels \
  -H "Authorization: Bearer SEU_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Globo SP HD",
    "stream_url": "https://origem.exemplo.com/live/globo.m3u8",
    "category_id": 1,
    "logo": "https://origem.exemplo.com/globo.png",
    "epg_id": "globo.sp",
    "is_active": true,
    "sort_order": 1
  }'
```

Swagger completo: `/docs`.

## API Xtream compatível

Essas rotas **não** usam JWT. A autenticação é feita por `username` e `password` na query string, como no protocolo original.

### Playlist M3U

```http
GET /get.php?username=USER&password=PASS&type=m3u_plus&output=ts
```

Resposta:

```text
#EXTM3U
#EXTINF:-1 tvg-id="globo.sp" tvg-name="Globo SP HD" tvg-logo="https://..." group-title="Globo",Globo SP HD
http://seu-servidor:8888/live/USER/PASS/1.m3u8
```

A resposta inclui `Content-Disposition: attachment; filename="USUARIO.m3u"`. No navegador, isso dispara o download automático da lista em vez de exibir o texto. Players de IPTV continuam consumindo a URL normalmente.

A extensão final é derivada da URL de origem (`.m3u8`, `.mp4`, `.ts` etc.). O cliente autenticado só recebe as categorias permitidas pelos bouquets.

### Enviar credenciais ao cliente

Depois de criar/editar um cliente, abra **Credenciais e links**. O painel monta uma mensagem completa com:

- servidor, usuário e senha;
- data de vencimento e conexões simultâneas;
- plano/bouquets;
- passo a passo para XCIPTV/Smarters;
- URL da playlist M3U.

Use **Copiar mensagem** para colar no WhatsApp, Telegram ou e-mail, ou o botão **WhatsApp** para abrir a conversa com o texto pronto.

### Login / metadados

```http
GET /player_api.php?username=USER&password=PASS
```

Retorna `user_info` (auth, status, vencimento, máximo de conexões) e `server_info` (host, porta, protocolo, timezone). Credenciais inválidas também retornam HTTP 200 com `auth: 0` e uma mensagem, que é o comportamento esperado por vários players.

Ações implementadas:

| `action` | Resposta |
|---|---|
| `get_live_categories` | Categorias liberadas |
| `get_live_streams` | Canais liberados; aceita `category_id` |
| `get_short_epg` | `epg_listings: []` (sem programas importados) |
| `get_simple_data_table` | `epg_listings: []` |
| `get_epg` | `epg_listings: []` |
| `get_vod_categories` | Categorias de filmes importadas |
| `get_vod_streams` | Filmes; aceita `category_id` |
| `get_vod_info` | Informações do filme por `vod_id` (ou `stream_id`) |
| `get_series_categories` | Categorias de séries |
| `get_series` | Séries; aceita `category_id` |
| `get_series_info` | Temporadas e episódios por `series_id` |

O alias `/panel_api.php` aponta para o mesmo handler.

### Stream

```http
GET /live/{username}/{password}/{stream_id}.{ext}
```

- Valida cliente, vencimento, status, permissão de categoria e canal ativo.
- Registra o acesso.
- `redirect`: `302` para a URL original.
- `proxy`: repassa o stream e aplica o limite de conexões.
- Retorna `401/403` para credenciais/assinatura inválidas, `404` para canal fora do bouquet e `429` ao exceder o limite em proxy.

### Filmes e episódios

```http
GET /movie/{username}/{password}/{movie_id}.{ext}
GET /series/{username}/{password}/{episode_id}.{ext}
```

Os players Xtream montam essas URLs a partir de `stream_id` (filmes) e do `id` do episódio em
`get_series_info`. A entrega usa o mesmo `STREAM_MODE` dos canais: `redirect` devolve `302` para a
origem e `proxy` repassa os bytes com controle de conexões. Os eventos aparecem nos logs como
`Filme` e `Episódio`.

### Sincronização de filmes e séries

1. Abra **Filmes e Séries → Adicionar lista M3U**.
2. Informe a URL ou envie o arquivo `.m3u/.m3u8`.
3. Aguarde o status **Sincronizado** em **Fontes M3U**.

O parser reconhece as entradas `/movie/` e `/series/`, agrupa episódios por categoria + título e
extrai temporada/episódio de nomes como `S01E01`, `T01E01`, `1x01` e `S21E1000`. O catálogo é
substituído de forma transacional: se a nova playlist falhar, os dados anteriores permanecem.

### Agendamento automático (fonte URL)

Na tela de fontes, clique no ícone de calendário de uma fonte **URL**:

- ative **Sincronizar automaticamente**;
- informe o intervalo em horas (mínimo de 5 minutos);
- salve.

O painel exibe o intervalo e a próxima execução. O botão **Sincronizar agora** continua
disponível para forçar uma atualização imediata. Ao desativar o agendamento, a fonte permanece
manual.

O scheduler roda dentro do backend e verifica fontes vencidas a cada 30 segundos. Fontes com
`sincronizando` são ignoradas para evitar execuções concorrentes. Se o processo reiniciar, uma
fonte vencida é executada na próxima verificação. O Dockerfile usa **1 worker**; para várias
réplicas, mova o agendamento para um worker externo/Redis.

Também é possível configurar via API:

```bash
curl -X PATCH https://SEU-DOMINIO/api/media/sources/1 \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"auto_sync_enabled": true, "sync_interval_minutes": 360}'
```

### Catálogo manual de filmes e séries

Em **Categorias**, as abas **Canais ao vivo**, **Filmes** e **Séries** mostram as categorias de
VOD manuais e as categorias geradas pela sincronização das fontes M3U. As categorias sincronizadas
aparecem com o nome da fonte e podem ser editadas/ativadas; uma nova sincronização pode recriar ou
sobrescrever nome/ordem/status. A criação de novas categorias manuais continua disponível.

Em **Filmes e Séries**, os botões **Novo filme** e **Nova série** cadastram conteúdo manual:

- filme: nome, **qualquer categoria disponível** (manual ou sincronizada), URL do stream, capa, ano e status;
- série: nome, **qualquer categoria disponível** (manual ou sincronizada), capa, sinopse, ano, nota e status;
- quando uma categoria sincronizada é escolhida, o item manual é mantido no catálogo e preservado nas próximas sincronizações daquela fonte;
- ao abrir qualquer série, use **Adicionar episódio** para informar temporada, episódio, título e URL;
- episódios de séries manuais ou importadas podem ser editados/excluídos no detalhe da série;
- em séries importadas, a próxima sincronização da fonte M3U pode substituir episódios adicionados ou editados;
- filmes manuais e importados podem ser excluídos pelo card na aba Filmes; os importados podem voltar após uma sincronização;
- séries manuais e importadas podem ser excluídas no detalhe da série;
- **qualquer filme ou série, inclusive importado, pode ser editado** pelo botão de lápis; a categoria precisa pertencer à mesma fonte;
- editar um item importado é permitido, mas uma nova sincronização da fonte M3U pode substituir os campos alterados.

O sistema cria uma fonte interna `Catálogo manual` (`source_type=manual`), oculta na lista de
fontes M3U. Ela é ativa para a API Xtream, portanto filmes, séries e episódios manuais aparecem
em `get_vod_streams`, `get_series` e `get_series_info`. A sincronização de uma fonte M3U não apaga
o catálogo manual.

### EPG

```http
GET /xmltv.php?username=USER&password=PASS
```

Gera um XMLTV válido com `<channel>`, `<display-name>` e `<icon>` para os canais liberados. **Não há importação de grade de programação**: o campo `EPG ID` é preservado para uso futuro. Por isso os endpoints de EPG retornam listas vazias. Se você já tem um XMLTV externo, ele pode ser usado no player em paralelo.

## Regras de negócio e limitações

### Acesso por bouquet

- Cliente **sem nenhum bouquet** → vê todas as categorias ativas.
- Cliente com bouquet(s) ativo(s) → vê apenas a união das categorias desses bouquets.
- Bouquet ativo porém vazio → não libera nenhuma categoria (não é acesso total).
- Bouquet inativo → não libera categorias.
- Categoria inativa ou canal inativo → não aparece e não pode ser assistido.
- Excluir um bouquet em uso é bloqueado para evitar que o cliente “volte” ao acesso total acidentalmente.

### Teste rápido

- Botão **Criar teste** na tela de clientes, ao lado de **Novo cliente**.
- Duração configurável de 5 minutos a 6 horas; o backend rejeita qualquer valor acima de 360 minutos.
- Usuário `trial_*` e senha são gerados automaticamente; o modal de credenciais abre após a criação.
- O teste usa 1 conexão simultânea, pode receber bouquets e mostra o badge **Teste** na listagem.
- A resposta Xtream inclui `is_trial: "1"`.
- Testes não podem ser renovados pelo botão de renovação; a data também não pode ser estendida além de 6 horas a partir da criação.
- A expiração é aplicada normalmente por `expires_at`, sem precisar de scheduler.

### Revendas

- **Revendas** é uma área exclusiva do administrador principal.
- Cada revenda tem usuário/senha próprios, saldo de créditos de login e status ativo/bloqueado.
- O revendedor acessa `/login` normalmente e é direcionado para **/revenda/clientes**.
- Cada cliente normal criado consome 1 crédito. Testes não consomem créditos. Excluir um cliente não devolve o crédito.
- Testes da revenda são ilimitados, com validade máxima de 6 horas.
- O revendedor só vê e gerencia os clientes com `reseller_id` igual ao próprio ID.
- O dashboard dele exibe o saldo de créditos (`login_credits`), clientes criados, ativos e testes.
- O administrador adiciona créditos em **Revendas → botão Creditar**; o saldo permanece até ser consumido.
- O administrador vê todos os clientes e a origem “Revenda: nome” na listagem.
- Excluir uma revenda que ainda possui clientes/testes retorna `409`; remova ou transfira os clientes antes.

### Importação e exportação de canais

- **Exportar CSV** gera `canais-AAAA-MM-DD.csv` em UTF-8 com BOM (compatível com Excel).
- **Importar CSV** aceita as colunas `categoria`, `categoria_ativa`, `ordem_categoria`, `nome`, `url`, `logo`, `epg_id`, `ativo`, `ordem_canal` (também aceita aliases em inglês).
- A importação cria categorias que não existem e faz **upsert** de canais pela URL: a mesma URL atualiza o canal em vez de duplicar.
- **Importar M3U** aceita arquivo ou URL, com limite de 100 MB.
- Na M3U, entradas com `/movie/` ou `/series/` na URL são contabilizadas em `vod_skipped` e não são importadas como canal.
- A importação é aditiva: canais existentes fora da lista permanecem.

### Acesso a filmes e séries

- O catálogo de VOD é global: todos os clientes ativos enxergam as fontes e categorias de mídia ativas.
- Os bouquets atuais restringem **canais ao vivo**; restrições de categorias de filmes/séries por cliente podem ser adicionadas em uma próxima evolução.
- Desativar uma fonte em `media_sources` esconde todo o catálogo daquela fonte sem apagar os dados.
- Cada sincronização substitui o catálogo da fonte e gera novos IDs internos. Após uma nova sync, o player deve atualizar o catálogo.
- O arquivo M3U enviado é mantido em `MEDIA_STORAGE_DIR` para futuras sincronizações. O limite padrão é 512 MB.
- Os pôsteres usam a URL do provedor; imagens TMDB em HTTP são normalizadas para HTTPS.

### Limite de conexões

O limite é armazenado por cliente e verificado em cada solicitação de stream. Ele é **estrito apenas no modo `proxy`**, onde o backend mantém um lease em memória e libera quando a conexão termina.

No modo `redirect`, tecnicamente é impossível saber quando o player desconectou, porque o vídeo não passa pelo servidor. O painel mostra `0` conexões ativas e o limite não bloqueia. Se o controle de conexões for um requisito rígido, use:

```env
STREAM_MODE=proxy
```

Trade-offs do proxy:

- consome banda e CPU do servidor;
- o registro de conexões é **por processo**. O Dockerfile usa 1 worker de propósito. Para várias instâncias, mova os leases para Redis;
- streams HLS com playlist `.m3u8` e segmentos relativos podem não funcionar bem atrás do proxy, pois o player resolveria os segmentos contra o servidor do Nexus. Prefira `redirect` para HLS ou use fontes com segmentos absolutos;
- para MPEG-TS direto, o proxy funciona bem.

### Vencimento e fuso

- Datas são persistidas em UTC.
- O painel envia o fim do dia local (`23:59:59`) escolhido no formulário.
- `exp_date` da API Xtream é um timestamp Unix.
- `TIMEZONE` controla o `server_info.timezone` e a exibição de hora no payload.

### EPG

O cadastro guarda `EPG ID` e gera a estrutura de canais do XMLTV. A grade de programas não é importada nem armazenada nesta versão. Isso é suficiente para os players exibirem o canal e o logo; a programação aparecerá vazia até um importador XMLTV ser adicionado.

## Segurança

- Senha do admin: **bcrypt** com custo 12.
- JWT HS256 com expiração de 12 horas (configurável).
- Senhas de clientes: **Fernet** em repouso.
- Logs não armazenam senhas nem a URL completa do stream.
- Rotas admin exigem Bearer token.
- CORS restrito; headers `nosniff`, `DENY` e `no-referrer` no backend e Nginx.
- Containers rodam com usuário não-root (backend) e `no-new-privileges`.
- Banco e backend não são expostos diretamente no Compose; apenas o Nginx publica a porta.

Checklist de produção:

1. Troque `SECRET_KEY` e `ADMIN_PASSWORD` antes do primeiro boot.
2. Use HTTPS (Caddy, Traefik, Nginx externo ou certificado no proxy).
3. Defina `PUBLIC_BASE_URL` com o domínio HTTPS para os links gerados.
4. Mantenha `PASSWORD_ENCRYPTION_KEY` (se usada) estável e faça backup.
5. Restrinja o acesso administrativo por firewall/VPN quando possível.
6. Configure rate limit para `/api/auth/login` no proxy reverso.
7. Faça backup do banco e teste a restauração.
8. Use apenas conteúdo autorizado.

> O JWT do painel é guardado em `localStorage` (padrão SPA). Isso exige atenção a XSS: não adicione scripts de terceiros ao painel. Para ambientes de alta segurança, migre para cookies `HttpOnly` + CSRF.

## Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `APP_PORT` | `8888` | Porta pública do Nginx no Compose |
| `BIND_ADDRESS` | `0.0.0.0` | Interface do painel; use `127.0.0.1` com Caddy |
| `DOMAIN` | — | Domínio do Caddy/HTTPS |
| `ACME_EMAIL` | — | E-mail da conta Let's Encrypt |
| `DATABASE_URL` | `sqlite:////data/iptv.db` | SQLAlchemy URL |
| `SECRET_KEY` | desenvolvimento | Assina JWT e deriva a chave Fernet se não houver chave dedicada |
| `PASSWORD_ENCRYPTION_KEY` | vazio | Chave dedicada para senhas dos clientes; mantenha estável |
| `ADMIN_USERNAME` | `admin` | Usuário criado no primeiro boot |
| `ADMIN_PASSWORD` | `admin123` | Senha inicial do admin; troque |
| `PUBLIC_BASE_URL` | vazio | URL pública usada nos links; vazio = inferir do Host |
| `STREAM_MODE` | `redirect` | `redirect` ou `proxy` |
| `TIMEZONE` | `America/Sao_Paulo` | Fuso no payload Xtream |
| `ACCESS_LOG_RETENTION_DAYS` | `30` | Referência de retenção para limpeza |
| `MEDIA_STORAGE_DIR` | `/data/media` no Compose | Onde ficam as playlists enviadas |
| `MAX_MEDIA_UPLOAD_MB` | `512` | Tamanho máximo da playlist |
| `MEDIA_PLAYLIST_USER_AGENT` | UA do IPTV Smarters | User-Agent usado ao baixar playlists por URL |
| `MEDIA_SCHEDULER_ENABLED` | `true` | Liga o agendador automático em background |
| `CORS_ORIGINS` | localhost | Origens permitidas em dev |
| `ENVIRONMENT` | `production` no Compose | Rótulo de ambiente |
| `DEBUG` | `false` | Logs detalhados |

O backend lê `backend/.env` e também o `.env` da raiz. No Compose, as variáveis vêm do `.env` da raiz.

## PostgreSQL opcional

O padrão é SQLite, mas PostgreSQL é suportado. No `.env`, defina uma senha forte:

```env
POSTGRES_PASSWORD=uma-senha-forte-sem-caracteres-especiais
```

Suba com o override:

```bash
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up -d --build
```

O backend recebe:

```text
postgresql+psycopg://nexus:SENHA@db:5432/nexus_iptv
```

Se a senha tiver `@`, `:` ou `/`, ela precisa ser codificada para URL. Para produção, defina `POSTGRES_PASSWORD` com um valor robusto e faça backup do volume `postgres-data`.

## Deploy em produção

> **Instalação em uma linha (GitHub + GHCR):** veja [INSTALACAO-RAPIDA.md](INSTALACAO-RAPIDA.md).
> O instalador valida DNS/portas, instala Docker, baixa imagens prontas, gera a senha
> do admin e configura o HTTPS.

> Guia passo a passo manual para instalar em uma VPS Linux, configurar DNS/HTTPS e entender
> o domínio usado nos clientes e testes: [INSTALACAO-VPS.txt](INSTALACAO-VPS.txt).

### HTTPS automático com Caddy

O projeto inclui um override de produção com **Caddy + Let's Encrypt**. O Caddy publica
`80/443`, redireciona HTTP para HTTPS, emite o certificado e faz a renovação sozinho.

Pré-requisitos:

1. Registro DNS `A` do domínio apontando para o IP da VPS.
2. Portas `80` e `443` liberadas no firewall do provedor.
3. Nenhum outro serviço ocupando `80` ou `443` no host.

No `.env`:

```env
APP_PORT=8080
BIND_ADDRESS=127.0.0.1
DOMAIN=iptv.seudominio.com
ACME_EMAIL=seu@email.com
ENVIRONMENT=production
PUBLIC_BASE_URL=
```

`BIND_ADDRESS=127.0.0.1` mantém o painel interno acessível apenas pelo Caddy. Deixe
`PUBLIC_BASE_URL` vazio para os links usarem automaticamente o host e o protocolo da
requisição (`https://iptv.seudominio.com`).

Subir com TLS:

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build
```

Verificar certificado e logs:

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml ps
docker compose -f docker-compose.yml -f docker-compose.tls.yml logs -f caddy
curl -I https://iptv.seudominio.com
```

O `Caddyfile` incluído encaminha para o container `frontend:80`. O Caddy envia
`X-Forwarded-Proto: https` e `X-Forwarded-Host`; o Nginx do painel repassa os headers
ao FastAPI. Para adicionar `www`, crie o DNS e inclua o nome no `Caddyfile`.

### Firewall

Com o Caddy, publique apenas `80/443` e mantenha o painel em `127.0.0.1:8080`.
Sem proxy, libere `APP_PORT` no firewall e use HTTPS o quanto antes.

### Escala

- 1 processo do backend é obrigatório para o limite estrito em memória.
- Para várias réplicas, mova os leases de conexão para Redis e mantenha sessões/logs no PostgreSQL.
- Para milhares de streams simultâneos em proxy, dimensione banda, file descriptors e timeouts do Nginx.

## Backup

### SQLite

```bash
docker compose stop backend
docker run --rm \
  -v nexus-iptv_iptv-data:/data \
  -v "$PWD:/backup" \
  alpine tar czf /backup/nexus-iptv-$(date +%F).tar.gz -C /data .
docker compose start backend
```

### PostgreSQL

```bash
docker compose exec -T db pg_dump -U nexus nexus_iptv > backup-$(date +%F).sql
```

Guarde também o `.env` (segredos) em local seguro. Sem a chave de criptografia correta, as senhas dos clientes não podem ser recuperadas.

## Instalação rápida (GitHub + GHCR)

O repositório inclui:

- `install.sh` — instalador para o cliente final;
- `docker-compose.ghcr.yml` — instalação usando imagens prontas;
- `.github/workflows/release.yml` — build multiarch e publicação no GHCR;
- `.github/workflows/ci.yml` — testes e build contínuos.

O cliente executa:

```bash
curl -fsSL \
  https://github.com/eunomar/nexus-iptv-panel/releases/latest/download/install.sh \
  -o /tmp/nexus-install.sh
sudo bash /tmp/nexus-install.sh --domain iptv.seudominio.com
```

O comando direto também funciona, mas baixar e revisar é mais seguro. O fluxo
completo, incluindo preparação do repositório, GHCR e Cloudflare, está em
[INSTALACAO-RAPIDA.md](INSTALACAO-RAPIDA.md).

## Testes

Backend:

```bash
cd backend
pytest
```

Saída esperada:

```text
27 passed
```

Frontend (build de produção):

```bash
cd frontend
npm run build
```

O build validado gera `dist/index.html` e assets em `dist/assets/`.

## Solução de problemas

### `WinError 10013` ao iniciar o backend no Windows

A porta 8000 pode estar reservada pelo Hyper-V/WSL. Use `--port 9000` (o Vite já aponta para 9000).

### Links gerados apontam para `localhost`

Defina `PUBLIC_BASE_URL` com o endereço que o player usará. Se estiver vazio, o sistema infere do `Host`/`X-Forwarded-Host`; por isso o proxy reverso precisa preservar esses headers.

### Login funciona, mas o app não carrega canais

- Confirme que o cliente tem bouquet com categoria ativa e canal ativo.
- Teste `player_api.php` no navegador e verifique `"auth":1`.
- Teste a URL M3U; se ela abrir, o problema é configuração do app.
- Verifique se `PUBLIC_BASE_URL` é acessível pelo aparelho (IP da rede, não `localhost`, quando o player está em outro dispositivo).

### O limite de conexões não bloqueia

No modo `redirect` isso é esperado. Use `STREAM_MODE=proxy`. O limite é por processo; mantenha 1 worker.

### Streams HLS não funcionam no modo proxy

Use `redirect` para HLS. O proxy não reescreve playlists/segmentos relativos.

### Sincronização por URL retorna 404, mas o link funciona no navegador/script

Alguns provedores bloqueiam User-Agents de navegador e liberam apenas os de players.
O backend usa por padrão:

```text
IPTV Smarters/1.0 (Linux; Android 10) ExoPlayer/2.11.4
```

Você pode sobrescrever com `MEDIA_PLAYLIST_USER_AGENT`. Se o valor mudar no `.env`,
reinicie o backend:

```bash
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d backend
```

### Nomes com caracteres especiais aparecem errados no app

O importador aceita playlists UTF-8 e Windows-1252 linha a linha. Depois de corrigir a
codificação, **sincronize novamente a fonte**. A API Xtream responde com
`application/json; charset=utf-8` e escapa caracteres não ASCII (`\u00e9`), o que evita
mojibake em players Android mais antigos. Se o aplicativo continuar mostrando os nomes
antigos, limpe o cache do catálogo/EPG ou remova e adicione o perfil novamente.

### Filmes/séries com tela preta no app

Verifique primeiro se a rota VOD está chegando ao backend, e não ao SPA:

```bash
curl -I https://SEU-DOMINIO/movie/SEU_USER/SUA_SENHA/1.mp4
```

O esperado é `302` (redirect) ou `403` sem credenciais — nunca `200 text/html`.
Se retornar HTML, o proxy reverso precisa encaminhar `/movie/` e `/series/` para o
backend, como no `frontend/nginx.conf` deste projeto. Os players costumam manter
cache do catálogo: após corrigir, limpe o cache/reinstale o catálogo no aplicativo.

Teste a URL final com `ffprobe` para confirmar que o redirecionamento chega a um
vídeo válido:

```bash
ffprobe -v error -show_entries stream=codec_type,codec_name -of json \
  "https://SEU-DOMINIO/movie/USER/PASS/1.mp4"
```

### EPG vazio no app

Esta versão entrega o XMLTV com canais, mas não importa a grade de programas. Use um XMLTV externo no player ou aguarde o importador.

### `401` ao chamar a API admin

O token expirou ou o `SECRET_KEY` mudou. Faça login novamente. Tokens antigos não são revalidados após troca de senha.

### Erro de permissão no Docker com volume

Confirme que o volume está acessível ao UID `10001` do container. Em Linux, ajuste o dono do diretório host se usar bind mount.

## Próximos passos

- Importador XMLTV e cache de EPG.
- Restrição de categorias de filmes/séries por bouquet.
- Importador de metadados (TMDB) para sinopse, elenco e notas.
- Limite distribuído de conexões com Redis.
- Webhooks/notificações de vencimento.
- 2FA para administradores.
- Auditoria de ações administrativas.
- Migrações Alembic e testes E2E no CI.
- Suporte a headers/Referer por canal de origem.

## Licença e uso responsável

Projeto entregue como base educacional e operacional. Você é responsável pelas fontes cadastradas, pela observância de direitos autorais, contratos de distribuição e legislação local. O software não fornece, hospeda nem distribui conteúdo.
