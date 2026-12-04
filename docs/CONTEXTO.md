# Donos da Mídia — documento de passagem

Estado do projeto em 29 de novembro de 2026, para retomar o trabalho numa nova conversa.
Coordenação: James Görgen.

---

## 1. O que é

O Donos da Mídia mostra quem controla os veículos de comunicação do Brasil, município por município. Cobre emissoras de rádio e TV, jornais, revistas, sites e veículos nativos de redes sociais. Liga cada veículo à empresa responsável, aos sócios e ao grupo a que pertence, e cruza essas informações com políticos com mandato.

É a retomada do projeto criado por Daniel Herz e publicado pelo Epcom em 2002 (site original: donosdamidia.com.br, fora do ar desde 2008).

| Endereço | O que é | Onde roda |
|---|---|---|
| https://donosdamidia.tec.br | Sítio público | GitHub Pages |
| https://revisao.donosdamidia.tec.br | Área da equipe: sítio completo e revisão | Cloudflare Worker, protegido pelo Cloudflare Access |
| https://api.donosdamidia.tec.br | API de leitura das decisões publicadas e dos indícios confirmados | O mesmo Worker |
| contato@donosdamidia.tec.br | E-mail de contato | Proton Mail (domínio próprio) |
| https://github.com/jamesgorgen/donosdamidia | Código e dados publicados | GitHub (público) |

Até o lançamento, o sítio público está **fora dos buscadores** (`noindex`). Para liberar a indexação, crie no repositório a variável `INDEXAR` com o valor `1`, em *Settings → Secrets and variables → Actions → Variables*. A área da equipe e a API nunca são indexadas.

---

## 2. Infraestrutura

### Domínio e DNS
- Domínio registrado no Registro.br, com os servidores DNS apontando para o **Cloudflare** (`jose.ns.cloudflare.com` e o par indicado no painel). Registros de DNS se editam no Cloudflare, não no Registro.br.
- Registros do sítio público: quatro **A** para o GitHub Pages (185.199.108.153, .109, .110, .111) e um **CNAME** `www` apontando para `jamesgorgen.github.io`. Ficam com a nuvem cinza (*DNS only*) e foram criados pela automação de publicação.
- `revisao` e `api` são domínios próprios do Worker, criados pelo `wrangler deploy`.
- E-mail: registros MX, SPF, DKIM (três CNAME com nuvem cinza) e DMARC do **Proton**. O Email Routing do Cloudflare foi desativado para este domínio; o do domínio dos Exterminadores continua ativo e não deve ser mexido.

### Cloudflare
- **Worker** `donosdamidia` (`worker/index.js`, `wrangler.toml`). Ele serve os arquivos de `site/` na área da equipe e a API.
- **Banco D1** `donosdamidia`, id `6d7a5dc8-0ecc-4621-a2b5-a0719a914a21`. Tem uma tabela só:
  `docs(col, id, data, atualizado, autor)`, com `col` igual a `publicado` ou `revisoes`.
- **Cloudflare Access** (Cloudflare One / Zero Trust, plano Free, equipe `donosdamidia`): aplicação para `revisao.donosdamidia.tec.br`, com a política reutilizável "Equipe Donos da Mídia". Cada revisor entra com o e-mail e recebe um código. O Worker confere o token do Access em cada gravação.
- O conector do Cloudflare usado pelo Claude consegue consultar e escrever no D1. Não consegue publicar o Worker, mexer em DNS nem no Access; isso é feito pela automação do GitHub.

### GitHub
- A cada envio para `main`, o fluxo **Publicar** (`.github/workflows/publicar.yml`) roda dois trabalhos:
  1. **Cloudflare:** `ferramentas/cloudflare.sh` confere o domínio, cria os registros DNS do Pages e configura o Access com a lista de revisores. Depois roda `wrangler deploy`.
  2. **Pages:** `ferramentas/build_publico.py` monta a versão pública em `_site/` e publica no GitHub Pages. Nesse passo ele baixa as decisões de `api.donosdamidia.tec.br/api/publicado` e grava a cópia de reserva (`data/decisoes.json` e os indícios confirmados em `data/politicos.json`). Se a API falhar, usa a cópia do repositório.
- O fluxo também roda **todo dia às 6h17 (Brasília)**, só com o trabalho *Pages*, para renovar a cópia de reserva com as decisões do dia. O trabalho *Cloudflare* não roda nesse horário.
- **Segredos do repositório:**
  - `CLOUDFLARE_API_TOKEN`: chave com Workers Scripts, D1, Access (Apps and Policies, e Organizations), Zone Read, DNS e Workers Routes.
  - `REVISORES`: e-mails da equipe separados por vírgula. Para incluir ou tirar alguém, edite o segredo e rode o fluxo *Publicar* de novo (*Actions → Publicar → Run workflow*).
- O resultado das publicações pode ser consultado sem login pela API pública do GitHub (`/repos/jamesgorgen/donosdamidia/actions/runs`), já que o repositório é público.

### Versão antiga no Claude
Antes da migração, o sítio e a revisão rodavam como um artefato do Claude, "Donos da Mídia" (slug `9f5919bd-3457-4c9c-9063-350c175a682e`), com banco próprio. As 11 decisões feitas lá foram copiadas para o D1. Aquele banco não alimenta o sítio público: **toda revisão deve ser feita em revisao.donosdamidia.tec.br**. Ainda falta desativar a revisão no artefato antigo ou apagá-lo.

---

## 3. Estrutura do repositório

| Pasta ou arquivo | Conteúdo |
|---|---|
| `site/index.html` | Todo o sítio: CSS, ícones em SVG, rotas e páginas, num arquivo só. |
| `site/backend.js` | Imita a interface `window.claude.use('db' \| 'user')` sobre a API do Worker. No sítio público só lê; na área da equipe lê e grava. Fora do domínio donosdamidia.tec.br não faz nada. |
| `site/revisao.js` | Revisão de grupos: confirmar, renomear, controladores, fundir, excluir empresas, indícios de parlamentares. |
| `site/revisao_impressos.js` | Revisão de jornais, revistas e sites. |
| `site/data/*.json` | Dados do sítio (formatos na seção 4). |
| `site/img/` | Logotipo e favicon do Donos da Mídia original, cedidos por James Görgen, dono da marca. |
| `worker/index.js` | API e verificação do Access. |
| `ferramentas/` | Publicação: `cloudflare.sh` e `build_publico.py`. |
| `scripts/` | Rotinas em Python que geram os dados (seção 4). |
| `base/` | Dados de base que não devem se perder: `emissoras.csv.gz` e `grupos.csv.gz` (saída do cruzamento, **onde nascem os ids de grupo**), listas da ANJ e da Aner e as tabelas auxiliares da Receita. |
| `docs/CONTEXTO.md` | Este documento. |

### Rotas do sítio
`#inicio`, `#grupos`, `#g-<id>`, `#veiculos` (aba "Rádio e TV"), `#e-<cnpj básico>`, `#impressos` (aba "Jornais"), `#sites`, `#j-<id>` (ficha de jornal, revista ou site), `#pessoas`, `#p-<id>`, `#m-<ibge>`, `#concentracao`, `#politicos`, `#metodo`, `#sobre` ("Sobre o projeto"), `#revisao` e `#revisao-imp` (só na área da equipe).

### Identidade visual
- Paleta da marca, fixa em todos os navegadores (não segue o modo escuro do sistema): marrom `#4a2418`, mostarda `#e7b043`, ferrugem `#b5582a` / `#9a3f1d`, fundo creme `#fffcf5`.
- A página inicial segue o sítio original: fundo mostarda com brilho radial, logotipo grande e oito círculos marrons com ícones cheios em mostarda. São eles: Início, Grupos, Rádio e TV, Jornais e revistas, Sites, Pessoas, Concentração e Políticos.

---

## 4. Dados

### Fontes
| Fonte | Uso | Data |
|---|---|---|
| MCom, dados abertos de radiodifusão (SCR e RADCOM) | Emissoras e retransmissoras ativas | nov/2026 |
| Receita Federal, CNPJ (via branch `analises-saida-midia3` do repositório `exterminadores-do-futuro`: `universo.json.gz`, `qsa.json.gz`) | Empresas, sócios, natureza jurídica, atividade | competência 2026-11 |
| TSE, `consulta_cand_2022` | Deputados estaduais, distritais e governadores eleitos em 2022, com CPF | eleição 2022 |
| Câmara e Senado (via `parlamentares.json`, `cosocios.json` e `representacao.json` dos Exterminadores) | Deputados federais e senadores, com CPF, e indícios por sócio em comum e representação | nov/2026 |
| ANJ (103 jornais associados) e Aner (57 associadas) | Confirmação de jornais e revistas | nov/2026 |
| Atlas da Notícia (API, cadastro de James Görgen) | Impressos, sites e nativos de redes sociais ativos | nov/2026 |
| IBGE | Malha municipal e população do Censo 2022 | — |

Não foram usados: o Midiacad da Secom (acesso restrito; decisão de não pedir pela LAI) e as listas do IVC (não são públicas).

### Como regenerar
Os arquivos grandes não estão no repositório: `scr.csv`, `universo.json.gz`, `qsa.json.gz`, o arquivo do TSE e `atlas.json`. Baixe-os de novo das fontes. A ordem é esta:

1. `scripts/cruzamento.py <dados> <municipios.topo.json> <saida>` gera `emissoras.csv` e `grupos.csv`. **Cuidado:** rodar de novo com dados novos pode renumerar os grupos (`G00001`…), e as decisões da revisão estão guardadas por esse id. Antes de substituir `base/grupos.csv.gz`, é preciso migrar as decisões (casar grupos antigos e novos pelas empresas).
2. `scripts/politicos.py <dados> <site> <site>` gera `site/data/politicos.json` e `dados/politica.json`. Precisa de `dados/tse/consulta_cand_2022_BRASIL.csv`.
3. `scripts/preparar.py <dados> <repo exterminadores> <site> <site>` gera emissoras, empresas, grupos, holdings, municípios, pessoas e `grupos_revisao.json`.
4. `scripts/alcance.py <site>` gera o alcance do sinal, usado na aba Concentração.
5. `scripts/impressos.py <dados> <site> <site>` gera jornais, revistas e sites, `sites_emissoras.json` e `resumo.json`, e acrescenta os impressos em `pessoas.json`. **Deve rodar depois de `preparar.py`.**
6. `scripts/atlas.py <dados>/atlas.json` baixa o Atlas da Notícia. Precisa de `ATLAS_EMAIL` e `ATLAS_SENHA` no ambiente. Peça a senha a James na hora, nunca a grave e sugira trocá-la depois.

### Formatos principais (`site/data`)
- `emissoras.json`: `[ibge, serviço, entidade, rede, grupo, cnpj, básico, situação L/O/R, grupo original]`. Os serviços locais são `tvg`, `fm`, `am` e `com`; as retransmissoras são `rtv`, `rfm` e `ecr`.
- `grupos.json`: `[id, nome, n, municípios, ufs, redes, tipo, empresas, emissoras]`.
- `pessoas.json`: `[id, nome, n, grupos, vínculos com emissoras, nº de emissoras, vínculos com jornais, revistas e sites]`. Sócios menores de idade (qualificação 30) não são publicados.
- `impressos.json`: `[id, título, razão, tipo, ibge, uf, nível, fontes, site, grupo, via, sócios, capital, natureza, atividade, outros grupos, título automático, cnpj]`.
  - Tipos: `jornal`, `revista`, `jornal e revista`, `site`, `nativo`, `webradio` e `emissora_dup` (rádio ou TV a verificar).
  - Níveis: `lista`, `atlas`, `provavel` e `possivel`. Os possíveis só aparecem no público depois de confirmados.
- `politicos.json`: `{politicos: [{id, nome, casa, cargo, esfera, partido, uf, situacao, vinculos}], indicios: [...]}`.
  - Os ids começam com `C` (Câmara), `S` (Senado), `E` (Assembleia) ou `G` (governador).
  - Na versão pública, `indicios` vai vazio, e os confirmados vêm de `api.donosdamidia.tec.br/api/indicios`.

### Números atuais
| | |
|---|---|
| Veículos (soma da página inicial) | 23.138 |
| Emissoras de rádio e TV | 11.368 (1.045 geradoras de TV e 10.323 rádios) |
| Retransmissoras (fora da soma) | 18.853 |
| Jornais e revistas | 5.331 (2.857 confirmados por ANJ, Aner ou Atlas) |
| Sites | 5.602 (89 deles web rádios ou web TVs) |
| Nativos de redes sociais | 837 |
| Rádios e TVs "a verificar" (fora da soma até a revisão) | 413 |
| Sites de emissoras ligados à ficha da emissora | 93 |
| Políticos com vínculo direto | 35 (16 federais e 19 estaduais, entre eles 1 governador) |
| Fila de revisão de grupos | 316 grupos |

---

## 5. Revisão

- Coleção `publicado/<id>`: o que o sítio público mostra.
  - Para grupos: `status`, `nome`, `controladores`, `tipo_controle`, `fundir_com`, `excluir`, `indicios {chave: confirmado|descartado}`.
  - Para veículos (id `imp-<id do veículo>`): `status`, `titulo`, `grupo`.
- Coleção `revisoes/<id>`: notas, revisor e histórico. Só a equipe lê.
- O sítio público lê as decisões a cada minuto; a área da equipe, a cada 15 segundos. Se a API não responder, o sítio público usa a cópia de reserva gravada na última publicação, inclusive para os indícios confirmados.
- Decisões já tomadas (em 4/12/2026):
  - **grupos confirmados (16):** EBC, TV Câmara, TV Senado, TV Cultura, Irdeb, RBS, Mirante (indícios Sarney confirmados), Globopar, Rede Minas, CNT, TV Unitins, EPC, TVE RS, TV Assembleia MG, Funart e TV Aperipê;
  - **em revisão:** Clube do Pará (indícios Barbalho confirmados), Aratu (dois indícios descartados: Gabriel Nunes não tem ligação atual) e as rádios de Euclides da Cunha (Família Nunes, indícios confirmados);
  - **jornal confirmado:** Extra.

---

## 6. Decisões editoriais

- Retransmissoras não contam como veículos; aparecem à parte.
- Grupo é quem controla mais de um veículo: duas ou mais empresas ligadas, duas ou mais emissoras próprias, ou uma emissora e um jornal, revista ou site com os mesmos donos. Empresa com uma única emissora (com ou sem retransmissoras) é **emissora independente**: sai da lista de Grupos e aparece na aba Rádio e TV. O sítio aplica o critério no navegador, com `grupos_impressos.json` (gerado por `scripts/impressos.py`) e as decisões da revisão.
- A concentração é medida pelo alcance do sinal (população com transmissor de cada grupo ou rede), e não só pelo número de outorgas.
- Na estreia pública, indícios de ligação indireta com parlamentares **só aparecem depois de confirmados** pela equipe. Vínculo direto (nome e CPF) aparece sempre.
- Microempreendedores individuais não entram nos impressos nem são ligados a sites, para não expor pessoas físicas.
- Sites de emissoras com outorga aparecem na ficha da emissora, e não como sites independentes.
- Políticos estaduais: a lista é a dos eleitos em 2022 (não reflete suplentes que assumiram, cassações nem licenças). Os federais têm situação de mandato atual.

---

## 7. Pendências e ideias

1. **Revisão:** rádios e TVs "a verificar" (413), jornais prováveis (2.474), grupos da fila (316), indícios de parlamentares e 4.815 empresas "possíveis" de jornal ou revista.
2. **Conferir Gustavo Santana (PL-MG):** está registrado na Receita como "sócio menor assistido".
3. **Campo "Relação"** (pai, cônjuge, ex-sócio…) para os indícios confirmados: proposto, ainda não feito.
4. **TSE 2026:** quando saírem os eleitos de 2026, atualizar deputados estaduais e governadores (mandatos de 2027).
5. **Sites sem dono identificado (6.380):** testar o titular do domínio no Registro.br, com cuidado com pessoas físicas.
6. **Prefeitos e vereadores:** possível extensão, também pelo TSE.
7. **GitHub Pages:** marcar *Enforce HTTPS* em *Settings → Pages*, se ainda não estiver marcado.
8. **DNS:** conferir se não restou um TXT `v=spf1 -all` duplicado ao lado do SPF do Proton.
9. **Versão antiga no Claude:** desativar a revisão no artefato antigo ou apagá-lo.
10. **Lançamento:** ligar a indexação (variável `INDEXAR = 1`).
11. ~~Decisões de reserva~~: feito em 4/12/2026. A cópia é renovada a cada publicação e diariamente (seção 2).

---

## 8. Como trabalhar com James

- James não é programador. Mudanças técnicas ficam com o Claude; para o que exige o painel de um serviço (Cloudflare, GitHub, Proton, Registro.br), dê passo a passo curto, com o nome exato dos botões, e peça um print quando a tela estiver diferente.
- Os painéis mudam. No Cloudflare, o Zero Trust hoje se chama **Cloudflare One** (one.dash.cloudflare.com), e o Email Routing fica em *Compute → Email Service*.
- Escreva em português, com tom entre o formal e o conversacional, sem informalidade forçada.
- Nunca peça para colar chaves de API ou senhas na conversa. Chaves vão como segredos do GitHub. Credenciais pontuais (como a do Atlas) se usam na hora e não se guardam.
- Antes de publicar, teste no navegador (Playwright/Chrome com as bibliotecas d3 e topojson servidas localmente) e confira o resultado do fluxo *Publicar* pela API do GitHub.

---

## 9. Para retomar numa nova conversa

Cole na nova conversa algo como:

> Vamos continuar o projeto Donos da Mídia. Adicione o repositório jamesgorgen/donosdamidia com permissão de envio, clone e leia `docs/CONTEXTO.md` antes de qualquer coisa. Depois, [o que você quer fazer].

Os dados brutos não estão no repositório. Para refazer cálculos, a nova conversa precisa baixar de novo:
- as saídas do levantamento midia3 do repositório `exterminadores-do-futuro`;
- os arquivos do MCom e do TSE;
- o Atlas da Notícia, com a sua senha.
