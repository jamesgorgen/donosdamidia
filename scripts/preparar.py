"""Prepara os dados do sítio Donos da Mídia e do sistema de revisão de grupos."""
import sys, json, gzip, csv, collections, re, os
import pandas as pd, networkx as nx

D = sys.argv[1]; REPO = sys.argv[2]; SITE = sys.argv[3]; REV = sys.argv[4]
os.makedirs(f'{SITE}/data', exist_ok=True); os.makedirs(f'{REV}/data', exist_ok=True)

def tab(f): return {r[0]: r[1] for r in csv.reader(open(f, encoding='utf8'), delimiter=';')}
QUAL = tab(f'{D}/Qualificacoes.csv'); NAT = tab(f'{D}/Naturezas.csv')
qsa = json.load(gzip.open(f'{D}/midia3/qsa.json.gz'))
uni = json.load(gzip.open(f'{D}/midia3/universo.json.gz'))
em = pd.read_csv(f'{D}/saida/emissoras.csv', dtype=str)
gr = pd.read_csv(f'{D}/saida/grupos.csv', dtype=str)
topo = json.load(open(f'{REPO}/dados/municipios.topo.json'))
pop = json.load(open(f'{REPO}/dados/populacao-municipios.json'))['pop']
UFCOD = {'11':'RO','12':'AC','13':'AM','14':'RR','15':'PA','16':'AP','17':'TO','21':'MA','22':'PI','23':'CE','24':'RN','25':'PB','26':'PE','27':'AL','28':'SE','29':'BA','31':'MG','32':'ES','33':'RJ','35':'SP','41':'PR','42':'SC','43':'RS','50':'MS','51':'MT','52':'GO','53':'DF'}
geoms = list(topo['objects'].values())[0]['geometries']
MUN = {g['properties']['id']: g['properties']['name'] for g in geoms}

SERV = {'TV geradora': 'tvg', 'TV retransmissora': 'rtv', 'Rádio FM': 'fm', 'Rádio AM (OM)': 'am', 'Rádio comunitária': 'com',
        'Retransmissora de rádio (Amazônia)': 'rfm', 'Estação complementar': 'ecr'}
REDE_OK = lambda r: r if isinstance(r, str) and r.isupper() and r not in ('VAGO', 'FORA DO AR') else ''
PUB = lambda nat: isinstance(nat, str) and (nat[:1] == '1' or nat in ('2011', '2038'))

def pessoa_publica(s):
    """Nome a exibir. Sócios menores de idade (qualificação 30) não têm o nome publicado."""
    if s['qualif'] == '30': return 'Sócio menor de idade (nome omitido)'
    return s['nome']

# ---------- grupos: nome, tipo, membros ----------
gr['emissoras'] = gr.emissoras.astype(int)
em['grupo_id'] = em.grupo_id.fillna('')
empresas_do_grupo = collections.defaultdict(set)
for b, g in zip(em.basico, em.grupo_id):
    if isinstance(b, str) and g: empresas_do_grupo[g].add(b)

def tipo_grupo(d):
    if d.natureza_juridica.map(PUB).all(): return 'publico'
    if (d.servico == 'Rádio comunitária').all(): return 'comunitaria'
    if d.natureza_juridica.fillna('').str.startswith('3').all(): return 'sem_fins'
    return 'comercial'
tipos = em[em.grupo_id != ''].groupby('grupo_id').apply(tipo_grupo).to_dict()

# ---------- arquivos do sítio ----------
regs = []
for r in em.itertuples():
    sit = r.situacao if isinstance(r.situacao, str) else ''
    sc = 'L' if ('Licenciado' in sit or 'LICEN' in sit) else ('R' if 'RF vencida' in sit else ('O' if sit else ''))
    regs.append([r.ibge if isinstance(r.ibge, str) else '', SERV.get(r.servico, 'out'), r.entidade if isinstance(r.entidade, str) else '', REDE_OK(r.rede_nacional),
                 r.grupo_id, r.cnpj if isinstance(r.cnpj, str) else '', r.basico if isinstance(r.basico, str) else '', sc, r.grupo_id])
with open(f'{SITE}/data/emissoras.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in regs) + '\n]')

basicos = sorted(set(em.basico.dropna()))
emp = []
for b in basicos:
    u = uni.get(b, {})
    socios = [[pessoa_publica(s), QUAL.get(s['qualif'], s['qualif']), 'PJ' if s['tipo'] == '1' else 'PF', s['doc'] if s['tipo'] == '1' else ''] for s in qsa.get(b, [])]
    emp.append([b, u.get('razao', ''), NAT.get(u.get('natureza', ''), ''), socios])
with open(f'{SITE}/data/empresas.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in emp) + '\n]')
# holdings citadas como sócias, para mostrar seus sócios também
hold = {}
for b in basicos:
    for s in qsa.get(b, []):
        if s['tipo'] == '1' and s['doc'] in qsa and s['doc'] not in hold:
            hold[s['doc']] = [uni.get(s['doc'], {}).get('razao', s['nome']), [[pessoa_publica(x), QUAL.get(x['qualif'], x['qualif'])] for x in qsa[s['doc']]]]
json.dump(hold, open(f'{SITE}/data/holdings.json', 'w'), ensure_ascii=False)

redes_g = {gid: ', '.join(f'{k} ({v})' for k, v in collections.Counter(REDE_OK(x) for x in d.rede_nacional if REDE_OK(x)).most_common(4)) for gid, d in em[em.grupo_id != ''].groupby('grupo_id')}
gr['redes'] = gr.grupo_id.map(redes_g).fillna('')
PROPRIA = {'TV geradora', 'Rádio FM', 'Rádio AM (OM)', 'Rádio comunitária'}
em['propria'] = em.servico.isin(PROPRIA)
ne_g = em[em.propria].groupby('grupo_id').size().to_dict()
gl = []
for g in gr.itertuples():
    gl.append([g.grupo_id, g.entidade_principal, int(g.emissoras), int(g.municipios), g.lista_ufs if isinstance(g.lista_ufs, str) else '',
               g.redes if isinstance(g.redes, str) else '', tipos.get(g.grupo_id, 'comercial'), int(g.empresas_no_grupo_total), int(ne_g.get(g.grupo_id, 0))])
with open(f'{SITE}/data/grupos.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in gl) + '\n]')

extra = {i: n for i, n in zip(scr_ibge, scr_nome) if isinstance(i, str) and i not in MUN and isinstance(n, str)} if False else {}
for i in set(em.ibge.dropna()) - set(MUN):
    extra[i] = {'1504752': 'Mojuí dos Campos'}.get(i, i)
mu = [[i, n, UFCOD[i[:2]], pop.get(i, 0)] for i, n in sorted({**MUN, **extra}.items())]
with open(f'{SITE}/data/municipios.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in mu) + '\n]')
json.dump(topo, open(f'{SITE}/data/municipios.topo.json', 'w'), separators=(',', ':'))

# ---------- arquivo da revisão: grupos com 10+ emissoras ----------
POLF = f'{D}/politica.json'
POLD = json.load(open(POLF)) if os.path.exists(POLF) else {'grupos': {}, 'parlamentares': {}}
alvo = gr[(gr.emissoras >= 10) | gr.grupo_id.isin(list(POLD['grupos']))]
rev = []
for g in alvo.itertuples():
    gid = g.grupo_id
    d = em[em.grupo_id == gid]
    membros = sorted(empresas_do_grupo[gid])
    # todas as empresas do componente (inclui holdings sem emissora)
    comp = set(membros)
    for b in list(membros):
        for s in qsa.get(b, []):
            if s['tipo'] == '1' and s['doc'] in qsa: comp.add(s['doc'])
    G = nx.Graph()
    for b in comp:
        G.add_node('E:' + b)
        for s in qsa.get(b, []):
            p = ('E:' + s['doc']) if s['tipo'] == '1' else ('P:' + s['nome'] + '|' + s['doc'])
            G.add_edge('E:' + b, p)
    # pessoas que, se retiradas, separam empresas com emissoras
    pontes = []
    for p in nx.articulation_points(G):
        if not p.startswith('P:'): continue
        H = G.copy(); H.remove_node(p)
        partes = [c for c in nx.connected_components(H) if any(x[2:] in membros for x in c if x.startswith('E:'))]
        if len(partes) > 1:
            tam = [sum(1 for x in c if x.startswith('E:') and x[2:] in membros) for c in partes]
            pontes.append({'pessoa': p[2:].split('|')[0], 'partes': len(partes), 'empresas_por_parte': sorted(tam, reverse=True)})
    pontes.sort(key=lambda x: -x['empresas_por_parte'][1] if len(x['empresas_por_parte']) > 1 else 0)
    emps = []
    for b in membros:
        de = d[d.basico == b]
        u = uni.get(b, {})
        emps.append({'basico': b, 'razao': u.get('razao', de.entidade.iloc[0] if len(de) else ''),
                     'natureza': NAT.get(u.get('natureza', ''), ''), 'emissoras': int(len(de)),
                     'servicos': dict(collections.Counter(de.servico)), 'ufs': sorted(set(de.uf.dropna())),
                     'redes': dict(collections.Counter(REDE_OK(x) for x in de.rede_nacional if REDE_OK(x))),
                     'socios': [{'nome': pessoa_publica(s), 'qualif': QUAL.get(s['qualif'], s['qualif']), 'pj': s['tipo'] == '1',
                                 'entrada': s['entrada'][:4] if s.get('entrada') else ''} for s in qsa.get(b, [])]})
    emps.sort(key=lambda x: -x['emissoras'])
    hs = [{'basico': h, 'razao': uni.get(h, {}).get('razao', ''), 'socios': [pessoa_publica(s) for s in qsa.get(h, [])]} for h in sorted(comp - set(membros))]
    SUF = {'FILHO', 'JUNIOR', 'NETO', 'SOBRINHO', 'SEGUNDO', 'JR'}
    def sobrenome(n):
        p = [x for x in n.split() if x not in SUF]
        return p[-1] if len(p) > 1 else ''
    sobren = collections.Counter(sobrenome(s['nome']) for e in emps for s in e['socios'] if not s['pj'] and 'omitido' not in s['nome'])
    sobren.pop('', None)
    rev.append({'id': gid, 'sugestao': g.entidade_principal, 'emissoras': int(g.emissoras), 'municipios': int(g.municipios),
                'ufs': g.lista_ufs if isinstance(g.lista_ufs, str) else '', 'redes': g.redes if isinstance(g.redes, str) else '',
                'tipo': tipos.get(gid, 'comercial'), 'empresas': emps, 'holdings': hs, 'pontes': pontes[:8],
                'sobrenomes': [n for n, _ in sobren.most_common(6)],
                'politica': {'diretos': [dict(x, parl_nome=POLD['parlamentares'][x['parl']]) for x in POLD['grupos'].get(gid, {}).get('diretos', [])],
                             'indicios': [dict(x, parl_nome=POLD['parlamentares'][x['parl']]) for x in POLD['grupos'].get(gid, {}).get('indicios', [])]}})
with open(f'{REV}/data/grupos_revisao.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in rev) + '\n]')
print('grupos revisão', len(rev), 'com pontes', sum(1 for r in rev if r['pontes']))
print('tipos', collections.Counter(r['tipo'] for r in rev))
for f in os.listdir(f'{SITE}/data'): print(f, os.path.getsize(f'{SITE}/data/{f}') // 1024, 'KB')
print('revisao', os.path.getsize(f'{REV}/data/grupos_revisao.json') // 1024, 'KB')

# ---------- pessoas (sócios e dirigentes pessoa física) ----------
import hashlib
n_emis = em.groupby('basico').size().to_dict()
n_prop = em[em.propria].groupby('basico').size().to_dict()
grp_de = dict(zip(em.basico, em.grupo_id))
pes = {}
def add(s, b, via=''):
    if s['tipo'] == '1' or s['qualif'] == '30': return
    k = s['nome'] + '|' + s['doc']
    p = pes.setdefault(k, {'id': hashlib.sha1(k.encode()).hexdigest()[:10], 'nome': s['nome'], 'v': {}})
    p['v'].setdefault(b, [QUAL.get(s['qualif'], s['qualif']), via])
for b in basicos:
    for s in qsa.get(b, []):
        add(s, b)
        if s['tipo'] == '1' and s['doc'] in qsa:
            for s2 in qsa[s['doc']]: add(s2, b, uni.get(s['doc'], {}).get('razao', s['nome']))
lp = []
for p in pes.values():
    vs = [[b, q, via] for b, (q, via) in p['v'].items()]
    ne = sum(n_emis.get(b, 0) for b, _, _ in vs)
    gs = sorted({grp_de.get(b) for b, _, _ in vs if grp_de.get(b)})
    npr = sum(n_prop.get(b, 0) for b, _, _ in vs)
    lp.append([p['id'], p['nome'], ne, gs, vs, npr])
lp.sort(key=lambda x: (-x[5], -x[2]))
with open(f'{SITE}/data/pessoas.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in lp) + '\n]')
print('pessoas', len(lp), os.path.getsize(f'{SITE}/data/pessoas.json') // 1024, 'KB', 'ids unicos', len({x[0] for x in lp}))
print(lp[:3])
