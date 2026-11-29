"""Donos da Mídia - teste de cruzamento.
Emissoras ativas (MCom SCR + RADCOM) x quadro societário (Receita, via levantamento midia3 dos Exterminadores).
Agrupa empresas que compartilham sócio (nome + CPF mascarado) ou holding em 'grupos societários'."""
import sys, json, gzip, re, unicodedata, collections
import pandas as pd

D = sys.argv[1]  # pasta de dados
TOPO = sys.argv[2]  # municipios.topo.json
OUT = sys.argv[3]

def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z ]', ' ', s)).strip()
def dig(s): return re.sub(r'\D', '', str(s or ''))

UFCOD = {'11':'RO','12':'AC','13':'AM','14':'RR','15':'PA','16':'AP','17':'TO','21':'MA','22':'PI','23':'CE','24':'RN','25':'PB',
         '26':'PE','27':'AL','28':'SE','29':'BA','31':'MG','32':'ES','33':'RJ','35':'SP','41':'PR','42':'SC','43':'RS','50':'MS',
         '51':'MT','52':'GO','53':'DF'}
topo = json.load(open(TOPO))
geoms = list(topo['objects'].values())[0]['geometries']
IBGE = {g['properties']['id']: (g['properties']['name'], UFCOD[g['properties']['id'][:2]]) for g in geoms}
POP = json.load(open(TOPO.replace('municipios.topo.json', 'populacao-municipios.json')))['pop']

# ---------- Emissoras ----------
scr = pd.read_csv(f'{D}/scr8.csv', sep=';', dtype=str, low_memory=False)
inativos = {'Canal Excluído', 'Canal Vago', 'FISTEL Gerado Canal pendente de outorga'}
scr = scr[scr.Status_descricao.notna() & ~scr.Status_descricao.isin(inativos)].copy()
scr['ibge'] = scr.municipio_CodMunicipio.fillna(scr.srd_planobasico_CodMunicipio)
SERV = {'FM': 'Rádio FM', 'OM': 'Rádio AM (OM)', 'RTRFM': 'Retransmissora de rádio (Amazônia)', 'GTVD': 'TV geradora',
        'TV': 'TV geradora', 'RTVD': 'TV retransmissora', 'RTV': 'TV retransmissora', 'ECRD': 'Estação complementar',
        'PBTVD': 'TV (plano básico)'}
em = pd.DataFrame({
    'ibge': scr.ibge, 'servico': scr.SiglaServico.map(SERV).fillna(scr.SiglaServico), 'sigla': scr.SiglaServico,
    'entidade': scr.licensee.fillna(scr.licenca_entidade_NomeEntidade), 'fantasia': scr.licenca_entidade_NomeFantasia,
    'cnpj': scr.cnpj.map(dig), 'rede_nacional': scr.redeNacional, 'situacao': scr.Status_descricao,
    'educativa': scr.srd_planobasico_IndEducativo, 'fonte': 'MCom SCR'})
rc = pd.read_csv(f'{D}/radcom.csv', sep=';', dtype=str, encoding='latin1')
rc = rc[rc['Nome do Status'].fillna('').str.contains('LICEN|OUTORG|AUTORIZ', case=False)]
em = pd.concat([em, pd.DataFrame({'ibge': rc['Cod. Município IBGE'], 'servico': 'Rádio comunitária', 'sigla': 'RADCOM',
    'entidade': rc.Entidade, 'fantasia': None, 'cnpj': rc.CNPJ.map(dig), 'rede_nacional': None,
    'situacao': rc['Nome do Status'], 'educativa': None, 'fonte': 'MCom RADCOM'})], ignore_index=True)
em['cnpj'] = em.cnpj.where(em.cnpj.str.len() == 14)
em['basico'] = em.cnpj.str[:8]
em['municipio'] = em.ibge.map(lambda x: IBGE.get(x, (None, None))[0])
em['uf'] = em.ibge.map(lambda x: IBGE.get(x, (None, None))[1])

# ---------- Quadro societário ----------
qsa = json.load(gzip.open(f'{D}/midia3/qsa.json.gz'))
uni = json.load(gzip.open(f'{D}/midia3/universo.json.gz'))
razao = {k: v['razao'] for k, v in uni.items()}
natureza = {k: v['natureza'] for k, v in uni.items()}

def pessoa(s): return ('PJ:' + s['doc']) if s['tipo'] == '1' else ('PF:' + s['nome'] + '|' + s['doc'])

# União-busca entre empresas: ligadas por pessoa em comum ou por holding
pai = {}
def acha(x):
    pai.setdefault(x, x)
    while pai[x] != x:
        pai[x] = pai[pai[x]]; x = pai[x]
    return x
def une(a, b): pai[acha(a)] = acha(b)

empresas = set(em.basico.dropna())
# Inclui holdings sócias (até dois níveis já vieram no qsa)
fila = list(empresas); vistos = set()
while fila:
    e = fila.pop()
    if e in vistos: continue
    vistos.add(e)
    for s in qsa.get(e, []):
        if s['tipo'] == '1' and s['doc'] in qsa: fila.append(s['doc'])
dono_de = collections.defaultdict(set)
for e in vistos:
    acha(e)
    for s in qsa.get(e, []):
        p = pessoa(s)
        if s['tipo'] == '1': une(e, s['doc'])
        dono_de[p].add(e)
# pessoa ligada a muitas empresas sem relação (ex.: contador, procurador) pode fundir grupos: limite de segurança
FUSAO_MAX = 60
for p, es in dono_de.items():
    if len(es) > FUSAO_MAX: continue
    es = list(es)
    for x in es[1:]: une(es[0], x)

em['tem_qsa'] = em.basico.map(lambda b: bool(qsa.get(b)) if isinstance(b, str) else False)
em['grupo'] = em.basico.map(lambda b: acha(b) if isinstance(b, str) and b in pai else None)
def socios_txt(b):
    if not isinstance(b, str): return ''
    return '; '.join(sorted({s['nome'] for s in qsa.get(b, [])}))
em['socios'] = em.basico.map(socios_txt)
em['natureza_juridica'] = em.basico.map(natureza)

# ---------- Grupos ----------
g = em[em.grupo.notna()].groupby('grupo')
def rotulo(df):
    nomes = collections.Counter(df.entidade.fillna(''))
    return nomes.most_common(1)[0][0]
grupos = pd.DataFrame({
    'emissoras': g.size(), 'empresas': g.basico.nunique(), 'municipios': g.ibge.nunique(), 'ufs': g.uf.nunique(),
    'lista_ufs': g.uf.agg(lambda s: ', '.join(sorted(set(s.dropna())))),
    'redes': g.rede_nacional.agg(lambda s: ', '.join(f'{k} ({v})' for k, v in collections.Counter(s.dropna()).most_common(4))),
    'entidade_principal': g.apply(rotulo),
}).sort_values('emissoras', ascending=False)
membros = collections.defaultdict(set)
for e in vistos: membros[acha(e)].add(e)
def pessoas_do_grupo(gid):
    c = collections.Counter()
    for e in membros[gid]:
        for s in qsa.get(e, []):
            if s['tipo'] != '1': c[s['nome']] += 1
    return '; '.join(n for n, _ in c.most_common(8))
grupos['principais_socios'] = [pessoas_do_grupo(i) for i in grupos.index]
grupos['empresas_no_grupo_total'] = [len(membros[i]) for i in grupos.index]
grupos.insert(0, 'grupo_id', ['G%05d' % (i + 1) for i in range(len(grupos))])
gid = dict(zip(grupos.index, grupos.grupo_id))
em['grupo_id'] = em.grupo.map(gid)

# ---------- Impressos e digitais (CNAE principal ativo) ----------
CN = {'5812301': 'Jornal diário', '5812302': 'Jornal não diário', '5822101': 'Jornal diário (edição e impressão)',
      '5822102': 'Jornal não diário (edição e impressão)', '5813100': 'Revista', '5823900': 'Revista (edição e impressão)',
      '6391700': 'Agência de notícias'}
mun_rfb = {}
for linha in open(f'{D}/Municipios.csv', encoding='latin1'):
    c, n = [x.strip().strip('"') for x in linha.split(';')[:2]]
    mun_rfb[c] = norm(n)
chave_ibge = {(norm(n), uf): i for i, (n, uf) in IBGE.items()}
imp = []
for b, v in uni.items():
    for e in v['estab']:
        if e['sit'] == '02' and e['cnae'] in CN:
            imp.append({'ibge': chave_ibge.get((mun_rfb.get(e['mun']), e['uf'])), 'uf': e['uf'], 'tipo': CN[e['cnae']],
                        'razao_social': v['razao'], 'cnpj': e['cnpj'], 'basico': b,
                        'grupo_id': gid.get(acha(b)) if b in pai else None, 'socios': socios_txt(b)})
imp = pd.DataFrame(imp)
imp['municipio'] = imp.ibge.map(lambda x: IBGE.get(x, (None, None))[0])

em.drop(columns=['grupo']).to_csv(f'{OUT}/emissoras.csv', index=False)
grupos.to_csv(f'{OUT}/grupos.csv')
imp.to_csv(f'{OUT}/impressos_agencias.csv', index=False)

# ---------- Diagnóstico ----------
r = {}
r['emissoras_ativas'] = len(em)
r['por_servico'] = em.servico.value_counts().to_dict()
r['com_cnpj'] = int(em.cnpj.notna().sum())
r['com_qsa'] = int(em.tem_qsa.sum())
r['sem_qsa_por_natureza'] = em[~em.tem_qsa].natureza_juridica.value_counts().head(8).to_dict()
r['sem_qsa_por_servico'] = em[~em.tem_qsa].servico.value_counts().to_dict()
r['municipios_com_emissora'] = int(em.ibge.nunique())
r['ibge_nao_mapeado'] = int(em.municipio.isna().sum())
r['grupos'] = len(grupos)
r['grupos_tamanho'] = grupos.emissoras.describe().round(1).to_dict()
r['top_grupos'] = grupos.head(25)[['grupo_id', 'emissoras', 'empresas', 'municipios', 'ufs', 'redes', 'entidade_principal', 'principais_socios', 'empresas_no_grupo_total']].to_dict('records')
r['impressos_ativos'] = len(imp)
r['impressos_por_tipo'] = imp.tipo.value_counts().to_dict()
r['impressos_mun_nao_mapeado'] = int(imp.ibge.isna().sum())
r['impressos_com_qsa'] = int(imp.basico.map(lambda b: bool(qsa.get(b))).sum())
r['municipios_com_impresso'] = int(imp.ibge.nunique())
json.dump(r, open(f'{OUT}/diagnostico.json', 'w'), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: v for k, v in r.items() if k != 'top_grupos'}, ensure_ascii=False, indent=1, default=str))
for x in r['top_grupos']:
    print(x['grupo_id'], x['emissoras'], x['empresas'], x['municipios'], x['ufs'], '|', x['entidade_principal'][:45], '|', x['redes'][:60], '|', x['principais_socios'][:90], '| tot', x['empresas_no_grupo_total'])
