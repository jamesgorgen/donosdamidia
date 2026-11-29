#!/usr/bin/env bash
# Configura o domínio no Cloudflare: registros DNS do sítio público (GitHub Pages)
# e o Cloudflare Access da área da equipe. Pode ser rodado várias vezes.
# Precisa de: CLOUDFLARE_API_TOKEN, REVISORES (e-mails separados por vírgula). Escreve ACCESS_TEAM e ACCESS_AUD em $GITHUB_ENV.
set -euo pipefail
DOM=donosdamidia.tec.br
API=https://api.cloudflare.com/client/v4
cf() { curl -sS -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" -H "Content-Type: application/json" "$@"; }
falha() { echo "::error::$1"; exit 1; }

ZONA=$(cf "$API/zones?name=$DOM" | jq -r '.result[0].id // empty')
[ -n "$ZONA" ] || falha "O domínio $DOM não está no Cloudflare (ou a chave não tem acesso a ele). Adicione o domínio no painel do Cloudflare."
CONTA=$(cf "$API/zones/$ZONA" | jq -r '.result.account.id')
echo "CLOUDFLARE_ACCOUNT_ID=$CONTA" >> "$GITHUB_ENV"
STATUS=$(cf "$API/zones/$ZONA" | jq -r '.result.status')
echo "Zona $DOM: $STATUS"
[ "$STATUS" = "active" ] || echo "::warning::O domínio ainda não está ativo no Cloudflare: confira se os servidores DNS foram trocados no Registro.br."

# --- DNS do sítio público: GitHub Pages ---
registro() { # tipo nome conteúdo
  local id; id=$(cf "$API/zones/$ZONA/dns_records?type=$1&name=$2&content=$3" | jq -r '.result[0].id // empty')
  [ -n "$id" ] || cf -X POST "$API/zones/$ZONA/dns_records" --data "{\"type\":\"$1\",\"name\":\"$2\",\"content\":\"$3\",\"proxied\":false,\"ttl\":1}" | jq -e '.success' >/dev/null || falha "Não consegui criar o registro $1 $2"
}
for ip in 185.199.108.153 185.199.109.153 185.199.110.153 185.199.111.153; do registro A "$DOM" "$ip"; done
registro CNAME "www.$DOM" "${GITHUB_REPOSITORY_OWNER,,}.github.io"

# --- Cloudflare Access para a área da equipe ---
ORG=$(cf "$API/accounts/$CONTA/access/organizations" | jq -r '.result.auth_domain // empty')
if [ -z "$ORG" ]; then  # tenta criar a organização do Zero Trust (Cloudflare One) pela API
  R=$(cf -X POST "$API/accounts/$CONTA/access/organizations" --data '{"name":"Donos da Mídia","auth_domain":"donosdamidia.cloudflareaccess.com"}')
  echo "$R" | jq -c '.errors' ; ORG=$(echo "$R" | jq -r '.result.auth_domain // empty')
fi
[ -n "$ORG" ] || falha "Não consegui ativar o Cloudflare One (Zero Trust). Abra one.dash.cloudflare.com, escolha o nome de equipe donosdamidia e o plano Free, e rode de novo."
echo "ACCESS_TEAM=$ORG" >> "$GITHUB_ENV"
INCLUI=$(echo "$REVISORES" | tr ',' '\n' | sed 's/^ *//;s/ *$//' | grep -v '^$' | jq -R '{email:{email:.}}' | jq -s .)
[ "$(echo "$INCLUI" | jq length)" -gt 0 ] || falha "O secret REVISORES está vazio."
CORPO=$(jq -n --arg d "revisao.$DOM" --argjson inc "$INCLUI" '{name:"Donos da Mídia — revisão", domain:$d, type:"self_hosted", session_duration:"720h", app_launcher_visible:true,
  policies:[{name:"Equipe", decision:"allow", include:$inc, precedence:1}]}')
APP=$(cf "$API/accounts/$CONTA/access/apps" | jq -r --arg d "revisao.$DOM" '.result[] | select(.domain==$d) | .id' | head -1)
if [ -n "$APP" ]; then R=$(cf -X PUT "$API/accounts/$CONTA/access/apps/$APP" --data "$CORPO"); else R=$(cf -X POST "$API/accounts/$CONTA/access/apps" --data "$CORPO"); fi
echo "$R" | jq -e '.success' >/dev/null || { echo "$R" | jq '.errors'; falha "Não consegui configurar o Cloudflare Access."; }
echo "ACCESS_AUD=$(echo "$R" | jq -r '.result.aud')" >> "$GITHUB_ENV"
echo "Access configurado para $(echo "$INCLUI" | jq length) revisor(es)."
