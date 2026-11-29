"""Vínculos entre parlamentares (Câmara e Senado, CPF do TSE) e empresas com outorga de radiodifusão.
Diretos: nome completo + 6 dígitos visíveis do CPF iguais aos de um sócio (direto ou de holding sócia).
Indícios, só para revisão: sobrenome raro do parlamentar entre sócios na mesma UF; pessoas que são sócias
do parlamentar em outras empresas; parlamentar como representante legal de sócio.
Uso: politicos.py <pasta dados> <pasta do sítio> <pasta da revisão>"""
import sys, json, gzip, re, unicodedata, hashlib, collections, os
import pandas as pd
D, SITE, REV = sys.argv[1:4]
def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z ]', ' ', s)).strip()
def pid(nome, doc): return hashlib.sha1((nome + '|' + doc).encode()).hexdigest()[:10]
QUAL = {r[0]: r[1] for r in (l.strip().replace('"', '').split(';') for l in open(f'{D}/Qualificacoes.csv', encoding='utf8')) if len(r) > 1}
PARL = json.load(open(f'{D}/midia3/parlamentares.json'))
qsa = json.load(gzip.open(f'{D}/midia3/qsa.json.gz'))
uni = json.load(gzip.open(f'{D}/midia3/universo.json.gz'))
em = pd.read_csv(f'{D}/saida/emissoras.csv', dtype=str)
bas = set(em.basico.dropna())
grupo_de = dict(zip(em.basico, em.grupo_id))
ufs_de = em.groupby('basico').uf.agg(lambda s: set(s.dropna())).to_dict()
SIT = {'Exercício': 'em exercício', 'Licença': 'licenciado do mandato', 'Suplência': 'suplente', 'Vacância': 'mandato vago', None: 'em exercício', 'eleito2022': ''}
MIN = {'De', 'Da', 'Do', 'Dos', 'Das', 'E'}
def tcase(n): return ' '.join(w.upper() if not set(w.lower()) & set('aeiouáéíóúâêôãõ') else w if i == 0 or w not in MIN else w.lower() for i, w in enumerate(str(n).title().split()))
# deputados estaduais e distritais e governadores eleitos em 2022 (TSE, com CPF)
TSE = f'{D}/tse/consulta_cand_2022_BRASIL.csv'
CARGO_TSE = {'DEPUTADO ESTADUAL': 'Deputado(a) estadual', 'DEPUTADO DISTRITAL': 'Deputado(a) distrital', 'GOVERNADOR': 'Governador(a)'}
if os.path.exists(TSE):
    t = pd.read_csv(TSE, sep=';', encoding='latin1', dtype=str)
    t = t[t.DS_CARGO.isin(list(CARGO_TSE)) & t.DS_SIT_TOT_TURNO.isin(['ELEITO', 'ELEITO POR QP', 'ELEITO POR MÉDIA'])].drop_duplicates('SQ_CANDIDATO')
    for r in t.itertuples():
        k = ('G' if r.DS_CARGO == 'GOVERNADOR' else 'E') + r.SQ_CANDIDATO
        PARL[k] = {'nome': tcase(r.NM_URNA_CANDIDATO), 'nomeCompleto': r.NM_CANDIDATO, 'uf': r.SG_UF, 'partido': r.SG_PARTIDO,
                   'cpfs': [str(r.NR_CPF_CANDIDATO).zfill(11)], 'sqs': [r.SQ_CANDIDATO], 'ex': 'eleito2022', 'cargo': CARGO_TSE[r.DS_CARGO]}
    print('TSE 2022:', collections.Counter(v.get('cargo') for v in PARL.values() if v.get('cargo')))
def casa(k): return {'S': 'Senado', 'E': 'Assembleia', 'G': 'Governo'}.get(k[0], 'Câmara')
def cargo(k): return PARL[k].get('cargo') or ('Senador(a)' if k[0] == 'S' else 'Deputado(a) federal')
def esfera(k): return 'estadual' if k[0] in 'EG' else 'federal'

CH = {}
for k, p in PARL.items():
    for c in p['cpfs']: CH[(norm(p['nomeCompleto']), c[3:9])] = k

# ---------- vínculos diretos ----------
diretos = collections.defaultdict(list)
for b in bas:
    for s in qsa.get(b, []):
        if s['tipo'] == '2':
            k = CH.get((norm(s['nome']), s['doc'].strip('*')[:6]))
            if k: diretos[k].append({'b': b, 'q': QUAL.get(s['qualif'], s['qualif']), 'via': '', 'desde': s['entrada'][:4], 'pessoa': pid(s['nome'], s['doc'])})
        if s['tipo'] == '1' and s['doc'] in qsa:
            for s2 in qsa[s['doc']]:
                if s2['tipo'] == '2':
                    k = CH.get((norm(s2['nome']), s2['doc'].strip('*')[:6]))
                    if k: diretos[k].append({'b': b, 'q': QUAL.get(s2['qualif'], s2['qualif']), 'via': uni.get(s['doc'], {}).get('razao', s['nome']),
                                             'desde': s2['entrada'][:4], 'pessoa': pid(s2['nome'], s2['doc'])})
pol = []
for k, vs in diretos.items():
    p = PARL[k]
    pol.append({'id': k, 'nome': p['nome'], 'completo': p['nomeCompleto'], 'casa': casa(k), 'cargo': cargo(k), 'esfera': esfera(k),
                'partido': p['partido'] or '', 'uf': p['uf'], 'situacao': SIT.get(p.get('ex'), p.get('ex') or ''), 'vinculos': vs})
pol.sort(key=lambda x: (x['casa'], x['nome']))
json.dump({'fonte': 'Receita Federal (CNPJ, nov/2026) e TSE (CPF dos candidatos eleitos em 2022); parlamentares federais via levantamento Exterminadores do Futuro',
           'politicos': pol}, open(f'{SITE}/data/politicos.json', 'w'), ensure_ascii=False)

# ---------- indícios para revisão ----------
SUF = {'FILHO', 'JUNIOR', 'NETO', 'SOBRINHO', 'SEGUNDO', 'JR', 'DE', 'DA', 'DO', 'DOS', 'DAS', 'E'}
def sobrenome(n):
    t = [x for x in norm(n).split() if x not in SUF]
    return t[-1] if len(t) > 1 else ''
freq = collections.Counter(sobrenome(s['nome']) for l in qsa.values() for s in l if s['tipo'] == '2')
RARO = 25   # sobrenomes que aparecem em menos de 25 sócios no universo de mídia
ind = collections.defaultdict(list)
por_sn = collections.defaultdict(list)      # (sobrenome, uf) -> [(basico, nome)]
por_chave = collections.defaultdict(list)   # (nome, cpf6) -> [basico]
for b in bas:
    for s in qsa.get(b, []):
        if s['tipo'] != '2': continue
        sn = sobrenome(s['nome'])
        for uf in ufs_de.get(b, set()): por_sn[(sn, uf)].append((b, s['nome']))
        por_chave[(norm(s['nome']), s['doc'].strip('*')[:6])].append(b)
for k, p in PARL.items():
    sn = sobrenome(p['nomeCompleto'])
    if not sn or freq[sn] >= RARO: continue
    for b, nome in por_sn.get((sn, p['uf']), []):
        if k in diretos and any(v['b'] == b for v in diretos[k]): continue
        ind[grupo_de[b]].append({'tipo': 'Mesmo sobrenome, mesmo estado', 'parl': k, 'pessoa': nome, 'b': b})
for c in json.load(open(f'{D}/midia3/cosocios.json')):
    for b in por_chave.get((norm(c['nome']), c['cpf6']), []):
        for k in c['parl']:
            ind[grupo_de[b]].append({'tipo': 'Sócio do parlamentar em outra empresa', 'parl': k, 'pessoa': c['nome'], 'b': b})
for r in json.load(open(f'{D}/midia3/representacao.json')):
    if r['cnpj'] in bas:
        ind[grupo_de[r['cnpj']]].append({'tipo': 'Parlamentar é representante legal de um sócio', 'parl': r['parl'], 'pessoa': r['nome'], 'b': r['cnpj']})
# chave estável de cada indício
for g in ind:
    for x in ind[g]: x['k'] = hashlib.sha1(f"{x['tipo']}|{x['parl']}|{norm(x['pessoa'])}|{x['b']}".encode()).hexdigest()[:10]
# sem duplicatas
for g in ind:
    vist, out = set(), []
    for x in ind[g]:
        key = (x['tipo'], x['parl'], x['pessoa'], x['b'])
        if key not in vist: vist.add(key); out.append(x)
    ind[g] = out
politica = {}
for k, vs in diretos.items():
    for v in vs: politica.setdefault(grupo_de[v['b']], {'diretos': [], 'indicios': []})['diretos'].append({'parl': k, 'b': v['b'], 'q': v['q'], 'via': v['via']})
for g, xs in ind.items(): politica.setdefault(g, {'diretos': [], 'indicios': []})['indicios'] = xs
parl_resumo = {k: {'nome': p['nome'], 'casa': casa(k), 'cargo': cargo(k), 'esfera': esfera(k), 'partido': p['partido'] or '', 'uf': p['uf'],
                   'situacao': SIT.get(p.get('ex'), p.get('ex') or '')} for k, p in PARL.items()}
json.dump({'grupos': politica, 'parlamentares': parl_resumo}, open(f'{D}/politica.json', 'w'), ensure_ascii=False)
# indícios também no sítio (marcados como não verificados)
ind_site = collections.defaultdict(list)
for g, xs in ind.items():
    for x in xs: ind_site[x['parl']].append({'tipo': x['tipo'], 'pessoa': x['pessoa'], 'b': x['b'], 'k': x['k']})
ip = [dict(parl_resumo[k], id=k, itens=v) for k, v in ind_site.items()]
ip.sort(key=lambda x: -len({i['b'] for i in x['itens']}))
site = json.load(open(f'{SITE}/data/politicos.json')); site['indicios'] = ip
json.dump(site, open(f'{SITE}/data/politicos.json', 'w'), ensure_ascii=False)
print('diretos', len(pol), 'parlamentares |', sum(len(p['vinculos']) for p in pol), 'vínculos')
print('grupos com vínculo direto', sum(1 for g in politica.values() if g['diretos']), '| com indícios', sum(1 for g in politica.values() if g['indicios']))
print(collections.Counter(x['tipo'] for g in ind.values() for x in g))
