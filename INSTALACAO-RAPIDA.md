# Instalação rápida — GitHub + GHCR

Este é o fluxo de uma linha para o cliente final. O instalador baixa imagens
prontas do GHCR, gera os segredos e define o login inicial admin/admin, configura o Caddy/HTTPS e
sobe o painel. A pessoa que instala informa apenas o domínio.

## Pré-requisitos do cliente

1. VPS Linux Ubuntu 22.04/24.04 ou Debian 12, com root.
2. Domínio com registro **A** apontando para o IP da VPS.
3. Portas **80 e 443** liberadas no firewall do provedor.
4. Na Cloudflare, o registro deve estar como **DNS only** (nuvem cinza). O proxy
   laranja impede a validação HTTP-01 do Let's Encrypt no fluxo atual.
5. Domínio já propagado.

## Instalação

O repositório usado neste fluxo é `eunomar/nexus-iptv-panel`; substitua
`iptv.seudominio.com` pelo domínio real:

```bash
curl -fsSL \
  https://github.com/eunomar/nexus-iptv-panel/releases/latest/download/install.sh \
  -o /tmp/nexus-install.sh
sudo bash /tmp/nexus-install.sh --domain iptv.seudominio.com
```

Também existe a forma direta:

```bash
curl -fsSL \
  https://github.com/eunomar/nexus-iptv-panel/releases/latest/download/install.sh \
  | sudo bash -s -- --domain iptv.seudominio.com
```

A primeira forma é mais segura: permite revisar o script antes de executar.

### Opções

```text
--domain DOMINIO       obrigatório se não for informado no prompt
--email EMAIL          opcional; padrão admin@DOMINIO
--upgrade              atualiza uma instalação existente sem apagar dados
--skip-dns-check       ignora a validação de DNS (não recomendado)
```

O cliente não precisa informar senha, chaves, e-mail ou Docker. O script gera
`SECRET_KEY` e `PASSWORD_ENCRYPTION_KEY` e define as credenciais iniciais:

```text
Usuário: admin
Senha: admin
```

No final ele mostra a URL e um aviso destacado para trocar a senha
imediatamente em **Configurações → Alterar senha**. As credenciais também
ficam em `/root/nexus-iptv-credentials.txt`.

## O que o instalador faz

- valida que está rodando como root;
- identifica Ubuntu/Debian;
- verifica se o domínio resolve para o IPv4 desta VPS;
- verifica se as portas 80/443 estão livres;
- instala Docker e Docker Compose se necessário;
- cria localmente o `docker-compose.ghcr.yml` e o `Caddyfile` embutidos no instalador;
- baixa as imagens do GHCR;
- gera `.env` com permissão `600`;
- configura `DOMAIN` e `PUBLIC_BASE_URL`;
- sobe backend, frontend e Caddy;
- aguarda o certificado HTTPS e o healthcheck;
- salva as credenciais iniciais.

## Atualização

Use o asset da release mais recente:

```bash
curl -fsSL \
  https://github.com/eunomar/nexus-iptv-panel/releases/latest/download/install.sh \
  -o /tmp/nexus-install.sh
sudo bash /tmp/nexus-install.sh --domain iptv.seudominio.com --upgrade
```

O `--upgrade` preserva `.env`, volume do banco e arquivos. Antes de recriar os
containers, o instalador tenta fazer um backup SQLite em `/data`.

## Preparação do repositório (feita uma vez pelo dono)

1. Crie um repositório **público** chamado `nexus-iptv-panel`.
2. Envie este projeto para o repositório.
3. Crie uma tag de release, por exemplo:

   ```bash
   git tag v1.6.3
   git push origin v1.6.3
   ```

4. O workflow `.github/workflows/release.yml` irá:
   - rodar o build das imagens;
   - publicar `ghcr.io/eunomar/nexus-iptv-backend:v1.6.3`;
   - publicar `ghcr.io/eunomar/nexus-iptv-frontend:v1.6.3`;
   - gerar o asset `install.sh` com repositório e versão já preenchidos;
   - criar a release no GitHub.

5. **Importante:** depois do primeiro push, torne os dois pacotes do GHCR
   públicos:

   ```text
   GitHub → seu perfil/org → Packages
   → nexus-iptv-backend → Package settings → Change visibility → Public
   → nexus-iptv-frontend → Package settings → Change visibility → Public
   ```

   Sem isso, o cliente recebe erro de `pull access denied` ao instalar.

6. Use o link do asset da release nas instruções:

   ```text
   https://github.com/eunomar/nexus-iptv-panel/releases/latest/download/install.sh
   ```

Não use o `install.sh` cru do branch `main`: ele contém os placeholders
`__REPO_SLUG__` e `__VERSION__`. O workflow da release gera o asset correto.

## Cloudflare

O fluxo usa **HTTP-01** do Caddy. Por isso:

- registro A deve estar em **DNS only** (nuvem cinza);
- portas 80 e 443 precisam chegar à VPS;
- se estiver laranja, o instalador detecta que o domínio resolve para IPs da
  Cloudflare e interrompe com instrução.

Para manter o proxy laranja e emitir certificado seria necessário DNS-01 com
token da Cloudflare e uma imagem Caddy com plugin Cloudflare. Isso deixa de ser
“somente domínio”, pois exige um token adicional. Esse modo pode ser uma
evolução separada.

## Imagens e versões

O `install.sh` usa a tag da própria release. Exemplo para `v1.6.3`:

```text
ghcr.io/eunomar/nexus-iptv-backend:v1.6.3
ghcr.io/eunomar/nexus-iptv-frontend:v1.6.3
```

As imagens também recebem `latest`. O instalador não compila nada na VPS.

## Diagnóstico

```bash
cd /opt/nexus-iptv
docker compose --env-file .env -f docker-compose.ghcr.yml ps
docker compose --env-file .env -f docker-compose.ghcr.yml logs --tail=100 caddy backend frontend
```

- **DNS não aponta para a VPS:** ajuste o A e aguarde a propagação.
- **Cloudflare/IPs diferentes:** coloque o registro em DNS only.
- **Porta 80/443 ocupada:** pare Nginx/Apache/Caddy do host.
- **Falha no GHCR:** torne os pacotes públicos.
- **Certificado não emitido:** confira DNS, portas e logs do Caddy.

## Segurança

- Nunca envie `.env`, banco, playlists ou backups para o GitHub.
- O `.env` é gerado na VPS, não vem no repositório.
- Guarde o `PASSWORD_ENCRYPTION_KEY`: sem ele as senhas dos clientes não podem
  ser recuperadas.
- O instalador não faz backup automaticamente de um banco que não esteja
  rodando; no upgrade ele tenta o backup antes de aplicar mudanças.
