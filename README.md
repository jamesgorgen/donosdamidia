# Donos da Mídia

Quem são os donos dos veículos de comunicação do Brasil: emissoras de rádio e TV, jornais, revistas e sites, ligados aos sócios registrados na Receita Federal.

- **Sítio público:** https://donosdamidia.tec.br (GitHub Pages)
- **Área da equipe:** https://revisao.donosdamidia.tec.br (Cloudflare, acesso por e-mail)

## Como funciona

| Pasta | O que é |
|---|---|
| `site/` | O sítio (HTML, JavaScript e os dados em `site/data/`). |
| `worker/` | Servidor no Cloudflare: área da equipe e API das decisões da revisão (banco D1). |
| `scripts/` | Rotinas em Python que geram os dados a partir das bases abertas (MCom, Receita, TSE, ANJ, Aner, Atlas da Notícia). |
| `ferramentas/` | Publicação: DNS, Cloudflare Access e montagem da versão pública. |

A cada envio para a branch `main`, o GitHub Actions publica as duas partes. A versão pública não leva a área de revisão nem os indícios de ligação com parlamentares ainda não verificados; ela busca as decisões em `api.donosdamidia.tec.br`.

## Segredos do repositório (Settings → Secrets and variables → Actions)

- `CLOUDFLARE_API_TOKEN`: chave do Cloudflare com permissão de Workers, D1, Access e DNS.
- `REVISORES`: e-mails da equipe, separados por vírgula. Para incluir ou tirar alguém, edite e rode de novo o fluxo *Publicar*.

## Fontes

Ministério das Comunicações (dados abertos de radiodifusão), Receita Federal (CNPJ), TSE e Câmara/Senado, Associação Nacional de Jornais, Associação Nacional de Editores de Revistas, Atlas da Notícia (Projor) e IBGE.
