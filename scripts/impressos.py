"""Camada de jornais e revistas do Donos da Mídia.

Etapa 1: empresas ativas da Receita com atividade de edição de jornal ou revista,
         ligadas a sócios e aos grupos de rádio e TV já identificados.
Etapa 2: confirmação pelo Atlas da Notícia (se dados/atlas.json existir).
Etapa 3: confirmação pelas listas de associados da ANJ e da Aner.

Uso: python3 impressos.py <dados> <site> <revisao>
"""
import sys, json, gzip, csv, collections, re, os, hashlib, unicodedata
import pandas as pd

D, SITE, REV = sys.argv[1:4]
uni = json.load(gzip.open(f'{D}/midia3/universo.json.gz'))
qsa = json.load(gzip.open(f'{D}/midia3/qsa.json.gz'))
QUAL = {r[0]: r[1] for r in csv.reader(open(f'{D}/Qualificacoes.csv', encoding='utf8'), delimiter=';')}
NAT = {r[0]: r[1] for r in csv.reader(open(f'{D}/Naturezas.csv', encoding='utf8'), delimiter=';')}
em = pd.read_csv(f'{D}/saida/emissoras.csv', dtype=str)
mun = json.load(open(f'{SITE}/data/municipios.json'))
grupos = {g[0]: g for g in json.load(open(f'{SITE}/data/grupos.json'))}

def nrm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().upper()
    return re.sub(r'[^A-Z0-9 ]', ' ', s).split()
MINUS = {'De','Do','Da','Dos','Das','E','Em','Na','No','Nas','Nos','A','O','Para','Por','Com'}
def tcase(t):
    w = t.strip().title().split()
    return ' '.join(x if i == 0 or x not in MINUS else x.lower() for i, x in enumerate(w))
def nj(s): return ' '.join(nrm(s))

# código de município da Receita -> IBGE, pelo nome e UF
IB = {(nj(n), uf): i for i, n, uf, _ in mun}
ALIAS = {('SANTA ISABEL DO PARA', 'PA'): 'SANTA IZABEL DO PARA', ('MOJI MIRIM', 'SP'): 'MOGI MIRIM', ('EMBU', 'SP'): 'EMBU DAS ARTES'}
TOMN = {r[0]: nj(r[1]) for r in csv.reader(open(f'{D}/Municipios.csv', encoding='latin1'), delimiter=';')}
def ibge(tom, uf):
    n = TOMN.get(tom, '')
    return IB.get((ALIAS.get((n, uf), n), uf)) or IB.get((n.replace(' D ', ' D').replace('  ', ' '), uf), '')
MUNN = {i: (n, uf) for i, n, uf, _ in mun}

CN_J = {'5812301', '5812302', '5822101', '5822102', '5812300', '5822100'}
CN_R = {'5813100', '5823900'}
CN = CN_J | CN_R
KW = re.compile(r'\b(JORNAL|JORNAIS|JORNALISTIC\w*|DIARIO|GAZETA|TRIBUNA|FOLHA|CORREIO|NOTICIA|NOTICIAS|REVISTA|REVISTAS|IMPRENSA|SEMANARIO|INFORMATIVO|O ESTADO|EDITORA|EDICOES|PUBLICACOES|PERIODICOS|COMUNICACAO|COMUNICACOES|MIDIA|NEWS|HOJE|ESTADO DE|A TARDE|ZERO HORA|O POVO|O GLOBO|O TEMPO|CORREIO|LIBERAL|POPULAR|ARAUTO|MONITOR|EXPRESSO|O DIA)\b')
FORTE = re.compile(r'\b(JORNAL|JORNAIS|JORNALISTIC\w*|DIARIO|GAZETA|TRIBUNA|FOLHA|CORREIO|NOTICIA|NOTICIAS|REVISTA|REVISTAS|IMPRENSA|SEMANARIO|INFORMATIVO)\b')
GRAF = re.compile(r'\b(GRAFICA|GRAFICOS|IMPRESSOS|IMPRESSAO|EDITORACAO|PAPELARIA|LIVRARIA|SERIGRAFIA|ETIQUETAS|EMBALAGENS|COPIADORA)\b')

def ativo(v): return [e for e in v['estab'] if e['sit'] == '02']

# ---------- etapa 1: universo de empresas ----------
cand = {}
for b, v in uni.items():
    if v['natureza'] == '2135' or v['natureza'][:1] == '4': continue  # empresário individual / MEI
    at = ativo(v)
    if not at: continue
    prin = {e['cnae'] for e in at}
    sec = set(v.get('cnaes') or [])
    temp = bool(prin & CN); tems = bool(sec & CN)
    if not (temp or tems): continue
    razao = v['razao']; rz = ' '.join(nrm(razao))
    forte = bool(FORTE.search(rz)); kw = bool(KW.search(rz)); graf = bool(GRAF.search(rz))
    if not temp and not forte: continue           # atividade secundária só conta com nome claramente jornalístico
    cods = (prin if temp else sec) & CN
    tipo = 'jornal e revista' if (cods & CN_J and cods & CN_R) else ('revista' if cods & CN_R else 'jornal')
    m = next((e for e in at if e['cnpj'].endswith('0001' + e['cnpj'][-2:]) or e['cnpj'][8:12] == '0001'), at[0])
    cap = float(str(v.get('capital') or '0').replace(',', '.') or 0)
    nivel = 'provavel' if (temp and forte and not graf) or (tems and forte and not graf) else 'possivel'
    if temp and kw and not graf and not forte: nivel = 'provavel' if cap >= 50000 else 'possivel'
    cand[b] = {'b': b, 'razao': razao, 'tipo': tipo, 'ibge': ibge(m['mun'], m['uf']), 'uf': m['uf'], 'cap': cap,
               'nat': NAT.get(v['natureza'], v['natureza']), 'nivel': nivel, 'fontes': ['Receita'], 'titulo': '', 'site': '',
               'atividade': 'principal' if temp else 'secundária'}
print('etapa 1 candidatos', len(cand), collections.Counter(c['nivel'] for c in cand.values()))

# ---------- etapa 3: listas ANJ e Aner ----------
STOP = {'LTDA', 'S', 'A', 'SA', 'ME', 'EPP', 'EIRELI', 'DE', 'DO', 'DA', 'DOS', 'DAS', 'E', 'O', 'EDITORA', 'EMPRESA', 'JORNALISTICA', 'COMUNICACAO', 'COMUNICACOES', 'PARTICIPACOES', 'LIMITADA', 'CIA', 'COMPANHIA', 'GRUPO'}
porMun = collections.defaultdict(list)
for b, v in uni.items():
    at = ativo(v)
    if not at or v['natureza'] == '2135': continue
    for e in at:
        i = ibge(e['mun'], e['uf'])
        if i: porMun[i].append(b)
# casos em que a razão social não contém o título do jornal (verificados manualmente na Receita)
MANUAL = {('FOLHA DE S. PAULO', 'SP'): '60579703', ('O ESTADO DE S. PAULO', 'SP'): '61533949', ('O GLOBO', 'RJ'): '60452752',
          ('EXTRA', 'RJ'): '60452752', ('ZERO HORA', 'RS'): '92821701', ('CORREIO BRAZILIENSE', 'DF'): '00001172',
          ('CORREIO DO POVO', 'RS'): '92757798', ('DIÁRIO DO NORDESTE', 'CE'): '07209299', ('O POPULAR', 'GO'): '01536754',
          ('UOL', 'SP'): '01109184', ('O TEMPO', 'MG'): '26198515', ('O LIBERAL', 'PA'): '04929683', ('CORREIO*', 'BA'): '14583041',
          ('DIÁRIO DA REGIÃO', 'SP'): '07351093', ('JORNAL ND', 'SC'): '00481841', ('DIÁRIO DO PARÁ', 'PA'): '04218335',
          ('JORNAL MEIO NORTE', 'PI'): '00361945', ('PORTAL CORREIO', 'PB'): '09111832', ('PORTAL COSTA NORTE', 'SP'): '03869745',
          ('PORTAL EDICASE', 'SP'): '05742147', ('OLÁ JORNAL', 'RS'): '23484664', ('EM DIA ES', 'ES'): '12143927',
          ('PORTAL ARAUTO', 'RS'): '30356436', ('JORNAL DO COMMERCIO', 'PE'): '10798130'}
# casamentos automáticos rejeitados na conferência (a empresa não é a do jornal)
REJEITA = {'57857486', '19979079', '17516113', '04832721', '31581755', '53672995', '59701421', '12042826', '22172539', '94136207', '45140494', '60110467', '03069083', '03590584'}
anj = [l.rstrip('\n').split('\t') for l in open(f'{D}/listas/anj.tsv', encoding='utf8') if l.strip()]
anj_ok, anj_nao = [], []
for tit, cid, uf, site in anj:
    i = IB.get((nj(cid), uf), '')
    tt = [w for w in nrm(tit) if w not in STOP and len(w) > 1] or nrm(tit)
    best = None
    if (tit, uf) in MANUAL and MANUAL[(tit, uf)] in uni: best = MANUAL[(tit, uf)]
    else:
        sc = []
        for b in set(porMun.get(i, [])):
            if b in REJEITA: continue
            rz = ' ' + nj(uni[b]['razao']) + ' '
            if ' ' + nj(tit) + ' ' in rz or ' ' + ' '.join(tt) + ' ' in rz:
                s = 2 * (b in cand) + (uni[b]['natureza'] != '2135') + len(tt) / (1 + len(rz.split()))
                sc.append((s, b))
        if sc: best = max(sc)[1]
    if best:
        anj_ok.append((tit, cid, uf, site, best))
        c = cand.get(best)
        if not c:
            v = uni[best]; at = ativo(v)
            c = cand[best] = {'b': best, 'razao': v['razao'], 'tipo': 'jornal', 'ibge': i, 'uf': uf,
                              'cap': float(str(v.get('capital') or '0').replace(',', '.') or 0), 'nat': NAT.get(v['natureza'], v['natureza']),
                              'nivel': 'lista', 'fontes': ['Receita'], 'titulo': '', 'site': '', 'atividade': 'outra'}
        c['nivel'] = 'lista'; c['fontes'].append('ANJ')
        c['titulo'] = (c['titulo'] + ' · ' if c['titulo'] else '') + tcase(tit)
        c['site'] = c['site'] or site
        if i: c['ibge'] = i
    else:
        anj_nao.append((tit, cid, uf))
        k = 'ANJ' + hashlib.sha1((tit + uf).encode()).hexdigest()[:6]
        cand[k] = {'b': k, 'razao': '', 'tipo': 'jornal', 'ibge': i, 'uf': uf, 'cap': 0, 'nat': '', 'nivel': 'lista', 'fontes': ['ANJ'],
                   'titulo': tcase(tit), 'site': site, 'atividade': ''}
print('ANJ casados', len(anj_ok), 'sem CNPJ', len(anj_nao))

aner = [l.strip() for l in open(f'{D}/listas/aner.txt', encoding='utf8') if l.strip()]
NAO_EDITOR = {'Two Sides', 'Associação Brasileira de Anunciantes', 'Fecomércio-DF', 'Serviço Social do Comércio - SESC', 'Universidade Santa Cecília',
              'ESPM - Escola Superior de Propaganda e Marketing', 'Fundação Getúlio Vargas', 'MGID Brasil Publicidade LTDA', 'Brancaleone Distribuidora', 'Robox Soluções em Tecnologia'}
ANER_MANUAL = {'Editora Globo SA': '04067191', 'Ediouro': '01183614', 'Papo Editora': '35316905'}
idxr = collections.defaultdict(list)
for b, v in uni.items():
    if ativo(v):
        for w in set(nrm(v['razao'])) - STOP: idxr[w].append(b)
aner_ok, aner_nao = [], []
for nome in aner:
    if nome in NAO_EDITOR: continue
    tt = [w for w in nrm(nome) if w not in STOP and len(w) > 1]
    if not tt: continue
    pool = set(idxr.get(min(tt, key=lambda w: len(idxr.get(w, [])) or 1e9), []))
    sc = []
    for b in pool:
        rz = set(nrm(uni[b]['razao']))
        if all(w in rz for w in tt):
            sc.append((2 * (b in cand) + int(bool(set(uni[b].get("cnaes") or []) & CN)) - len(rz) / 50, b))
    if nome in ANER_MANUAL: sc = [(9, ANER_MANUAL[nome])]
    if sc and len(sc) <= 3:
        b = max(sc)[1]; aner_ok.append((nome, b))
        c = cand.get(b)
        if not c:
            v = uni[b]; at = ativo(v); m = at[0]
            c = cand[b] = {'b': b, 'razao': v['razao'], 'tipo': 'revista', 'ibge': ibge(m['mun'], m['uf']), 'uf': m['uf'],
                           'cap': float(str(v.get('capital') or '0').replace(',', '.') or 0), 'nat': NAT.get(v['natureza'], v['natureza']),
                           'nivel': 'lista', 'fontes': ['Receita'], 'titulo': '', 'site': '', 'atividade': 'outra'}
        c['nivel'] = 'lista'
        if 'Aner' not in c['fontes']: c['fontes'].append('Aner')
    else: aner_nao.append((nome, len(sc)))
print('Aner casados', len(aner_ok), 'sem CNPJ/ambíguos', len(aner_nao))

# ---------- etapa 2: Atlas da Notícia ----------
AT = f'{D}/atlas.json'
atlas_n = 0
if os.path.exists(AT):
    atl = [a for a in json.load(open(AT)) if a.get('segmento') == 'Impresso' and str(a.get('ativo')) == '1']
    porM = collections.defaultdict(list)
    for c in cand.values():
        if c['ibge']: porM[c['ibge']].append(c)
    ja = {(nj(c['titulo']), c['ibge']) for c in cand.values() if c['nivel'] == 'lista'}
    sem = 0
    for a in atl:
        i = str(a.get('cod_mun_ibge') or '')[:7]; nome = (a.get('nome_veiculo') or '').strip()
        tt = [w for w in nrm(nome) if w not in STOP and len(w) > 1]
        if not i or not nome: continue
        site = next((ch.get('link', '') for ch in (a.get('media_channels') or []) if ch.get('channel_id') == 1), '') or ''
        hit = [c for c in porM.get(i, []) if tt and ' ' + ' '.join(tt) + ' ' in ' ' + ' '.join(w for w in nrm(c['razao']) if w not in STOP) + ' ']
        if len(hit) == 1:
            c = hit[0]; atlas_n += 1
            if 'Atlas da Notícia' not in c['fontes']: c['fontes'].append('Atlas da Notícia')
            if c['nivel'] not in ('lista',): c['nivel'] = 'atlas'
            if not c['titulo'] or c.get('tit_auto', True) and 'ANJ' not in c['fontes']: c['titulo'] = tcase(nome)
            c['tit_atlas'] = True
            c['site'] = c['site'] or site
        elif (nj(nome), i) not in ja:
            k = 'ATL' + str(a['id'])
            cand[k] = {'b': k, 'razao': '', 'tipo': 'jornal', 'ibge': i, 'uf': a.get('estado', ''), 'cap': 0, 'nat': '', 'nivel': 'atlas',
                       'fontes': ['Atlas da Notícia'], 'titulo': tcase(nome),
                       'site': site, 'atividade': '', 'tit_atlas': True}
            sem += 1
    print('Atlas impressos ativos', len(atl), 'casados com CNPJ', atlas_n, 'sem empresa identificada', sem)
else:
    print('Atlas: sem dados (dados/atlas.json ausente)')

# ---------- sites e nativos de plataforma (Atlas da Notícia) ----------
if os.path.exists(AT):
    web = [a for a in json.load(open(AT)) if a.get('segmento') in ('Online', 'Nativo de plataforma') and str(a.get('ativo')) == '1']
    # empresas candidatas: ativas, sem MEI, no município (qualquer atividade)
    porMunR = collections.defaultdict(list)
    for i, bs in porMun.items():
        for b in set(bs):
            porMunR[i].append((b, ' ' + ' '.join(w for w in nrm(uni[b]['razao']) if w not in STOP) + ' '))
    # emissoras com outorga por município, para separar o site de uma rádio ou TV dos sites independentes
    GEN = {'RADIO', 'RADIOS', 'TV', 'TELEVISAO', 'FM', 'AM', 'OM', 'REDE', 'CANAL', 'SISTEMA', 'EMISSORA', 'EMISSORAS', 'COMUNICACAO', 'COMUNICACOES', 'DIFUSORA',
           'RADIODIFUSAO', 'ONLINE', 'NEWS', 'PORTAL', 'NOTICIAS', 'NOTICIA', 'WEB', 'SITE', 'BR', 'COM', 'LTDA', 'ME', 'EIRELI', 'SA', 'S', 'A', 'O', 'DE', 'DO', 'DA', 'DOS', 'DAS', 'E', 'COMUNITARIA', 'ASSOCIACAO', 'CULTURAL', 'FUNDACAO'}
    RTV = re.compile(r'\b(RADIO|RADIOS|FM|TV|TELEVISAO|CANAL|AM \d|\d{2,3} ?[,.]\d ?FM)\b')
    WEBRT = re.compile(r'\b(WEB ?RADIO|WEBRADIO|RADIO ?WEB|WEB ?TV|WEBTV|TV ?WEB|RADIO ONLINE|TV ONLINE|RADIO NET|NET RADIO)\b')
    emM = collections.defaultdict(list)
    for r in em.itertuples():
        if not isinstance(r.ibge, str) or r.servico not in ('TV geradora', 'Rádio FM', 'Rádio AM (OM)', 'Rádio comunitária'): continue
        nm = ' '.join(x for x in [r.entidade, r.fantasia] if isinstance(x, str))
        emM[r.ibge].append((r.basico if isinstance(r.basico, str) else '', set(nrm(nm)) - GEN, 'tv' if r.servico == 'TV geradora' else 'radio'))
    atl_rtv = {(nj(x.get('nome_veiculo')), str(x.get('cod_mun_ibge'))[:7]) for x in json.load(open(AT)) if x.get('segmento') in ('Rádio', 'Televisão')}
    site_em = collections.defaultdict(list); nwebr = nduv = 0
    ok = sem = 0
    for a in web:
        i = str(a.get('cod_mun_ibge') or '')[:7]; nome = (a.get('nome_veiculo') or '').strip()
        if not i or not nome: continue
        chs = a.get('media_channels') or []
        site = next((ch.get('link', '') for ch in chs if ch.get('channel_id') == 1), '') or (chs[0].get('link', '') if chs else '')
        tt = [w for w in nrm(nome) if w not in STOP and len(w) > 1]
        cid = set(nrm(MUNN.get(i, ('', ''))[0]))
        nn = nj(nome); tipo_w = 'site' if a['segmento'] == 'Online' else 'nativo'
        if WEBRT.search(nn) or (RTV.search(nn) and re.search(r'\bWEB\b', nn)): tipo_w = 'webradio'; nwebr += 1
        elif RTV.search(nn) or (nn, i) in atl_rtv:
            dist = set(nrm(nome)) - GEN - {w for w in nrm(nome) if w.isdigit()}
            eh_tv = bool(re.search(r'\b(TV|TELEVISAO|CANAL)\b', nn)) and not re.search(r'\b(RADIO|FM|AM)\b', nn)
            serv = 'tv' if eh_tv else 'radio'
            # o nome do veículo precisa ter algo além do nome da cidade, e o serviço tem de ser o mesmo (TV com TV, rádio com rádio)
            hits = {b for b, toks, sv in emM.get(i, []) if sv == serv and dist and dist <= toks and (dist - cid or re.search(r'\d{2,3} ?[,.] ?\d', nn))} if dist else set()
            if len(hits) == 1:
                site_em[hits.pop()].append([tcase(nome), site, a['segmento']]); continue   # site de emissora com outorga: vai para a ficha da emissora
            tipo_w = 'emissora_dup'; nduv += 1
        cb = ''
        if tt and set(tt) - cid and len(' '.join(tt)) >= 5:
            hit = [b for b, rz in porMunR.get(i, []) if ' ' + ' '.join(tt) + ' ' in rz]
            hit = [b for b in hit if b not in REJEITA]
            if len(hit) == 1: cb = hit[0]
        k = ('S' + cb) if cb else ('WEB' + str(a['id']))
        if k in cand: continue
        v = uni.get(cb, {})
        cand[k] = {'b': k, 'cnpj': cb, 'razao': v.get('razao', ''), 'tipo': tipo_w, 'ibge': i, 'uf': a.get('estado', ''),
                   'cap': float(str(v.get('capital') or '0').replace(',', '.') or 0), 'nat': NAT.get(v.get('natureza', ''), '') if cb else '',
                   'nivel': 'atlas', 'fontes': ['Atlas da Notícia'] + (['Receita'] if cb else []), 'titulo': tcase(nome), 'site': site, 'atividade': '', 'tit_atlas': True}
        ok += bool(cb); sem += not cb
    print('Atlas sites/nativos ativos', len(web), 'com empresa', ok, 'sem empresa', sem, '| sites de emissoras', sum(len(v) for v in site_em.values()), 'web rádio/TV', nwebr, 'rádio/TV sem outorga encontrada', nduv)
    json.dump(site_em, open(f'{SITE}/data/sites_emissoras.json', 'w'), ensure_ascii=False)

# ---------- ligação com sócios e grupos de rádio e TV ----------
gid_emp = {}
for b, g in zip(em.basico, em.grupo_id):
    if isinstance(b, str) and isinstance(g, str) and g: gid_emp[b] = g
chave_g = collections.defaultdict(set)  # pessoa ou PJ sócia -> grupos
for b, g in gid_emp.items():
    chave_g['E:' + b].add(g)
    for s in qsa.get(b, []):
        chave_g[('E:' + s['doc']) if s['tipo'] == '1' else ('P:' + s['nome'] + '|' + s['doc'])].add(g)
        if s['tipo'] == '1':
            for s2 in qsa.get(s['doc'], []):
                if s2['tipo'] != '1': chave_g['P:' + s2['nome'] + '|' + s2['doc']].add(g)
def chaves(b):
    ks = {'E:' + b}
    for s in qsa.get(b, []):
        ks.add(('E:' + s['doc']) if s['tipo'] == '1' else ('P:' + s['nome'] + '|' + s['doc']))
        if s['tipo'] == '1':
            for s2 in qsa.get(s['doc'], []):
                if s2['tipo'] != '1': ks.add('P:' + s2['nome'] + '|' + s2['doc'])
    return ks
def pub(s): return 'Sócio menor de idade (nome omitido)' if s['qualif'] == '30' else s['nome']
lig = collections.Counter()
for c in cand.values():
    cnt = collections.Counter(); via = collections.defaultdict(set)
    cb = c.get('cnpj', c['b'] if c['b'].isdigit() else '')
    for k in (chaves(cb) if cb else []):
        gs = chave_g.get(k, set())
        if len(gs) > 3: continue  # pessoa ligada a muitos grupos: não serve para decidir
        for g in gs:
            cnt[g] += 1
            via[g].add('mesma empresa' if k == 'E:' + cb else (k[2:].split('|')[0] if k[0] == 'P' else uni.get(k[2:], {}).get('razao', 'empresa sócia')))
    c['grupo'] = ''; c['via'] = []; c['outros'] = []
    if cnt:
        g, n = cnt.most_common(1)[0]
        c['grupo'] = g; c['via'] = sorted(via[g])[:4]; c['outros'] = [x for x, _ in cnt.most_common()[1:4]]
        lig['com grupo'] += 1
    c['socios'] = [[pub(s), QUAL.get(s['qualif'], s['qualif']), 'PJ' if s['tipo'] == '1' else 'PF', s['doc'] if s['tipo'] == '1' else ''] for s in qsa.get(cb, [])]
print('ligados a grupos de rádio/TV', lig['com grupo'], 'de', len(cand))

# título provável a partir da razão social, quando não há outro
LIMPA = re.compile(r'\b(LTDA|EIRELI|S\.?\s?/?A\.?|ME|EPP|LIMITADA|EMPRESA JORNALISTICA|EMPRESAS JORNALISTICA|EDITORA JORNALISTICA|EDITORA E GRAFICA|EDITORA|JORNALISTICA|PUBLICACOES|COMUNICACOES|COMUNICACAO|PARTICIPACOES|E SERVICOS|SERVICOS|DE COMUNICACAO)\b\.?', re.I)
def tit(r):
    t = re.sub(r'\s+', ' ', LIMPA.sub(' ', r)).strip(' -.,&')
    return t.title().replace(' De ', ' de ').replace(' Do ', ' do ').replace(' Da ', ' da ').replace(' Dos ', ' dos ').replace(' E ', ' e ') if t else r.title()
for c in cand.values():
    c['tit_auto'] = not c['titulo'] and not c.get('tit_atlas')
    if not c['titulo']: c['titulo'] = tit(c['razao'])

# ---------- saída do sítio ----------
NIV = {'lista': 0, 'atlas': 1, 'provavel': 2, 'possivel': 3}
lst = sorted(cand.values(), key=lambda c: (NIV[c['nivel']], -c['cap']))
# [b, titulo, razao, tipo, ibge, uf, nivel, fontes, site, grupo, via, socios, capital, natureza, atividade, outros_grupos, titulo_automatico]
rows = [[c['b'], c['titulo'], c['razao'], c['tipo'], c['ibge'], c['uf'], c['nivel'], c['fontes'], c['site'], c['grupo'], c['via'], c['socios'],
         round(c['cap']), c['nat'], c['atividade'], c['outros'], c['tit_auto'], c.get('cnpj', c['b'] if c['b'].isdigit() else '')] for c in lst]
with open(f'{SITE}/data/impressos.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in rows) + '\n]')
# impressos ligados a grupos, em arquivo leve: o sítio usa para o critério de grupo (uma emissora e um jornal já formam grupo)
with open(f'{SITE}/data/grupos_impressos.json', 'w') as f:
    json.dump([[c['b'], c['grupo'], c['nivel']] for c in lst if c['grupo']], f, ensure_ascii=False, separators=(',', ':'))
print('impressos.json', len(rows), os.path.getsize(f'{SITE}/data/impressos.json') // 1024, 'KB', collections.Counter(c['nivel'] for c in lst))

# pessoas: acrescenta jornais e revistas (7º campo) e cria quem só aparece em impressos
pes = json.load(open(f'{SITE}/data/pessoas.json'))
byid = {p[0]: p for p in pes}
pes = [p for p in pes if p[4]]  # refaz do zero: tira quem só aparecia por impressos numa rodada anterior
for p in pes:
    del p[6:]; p.append([])
byid = {p[0]: p for p in pes}
for c in lst:
    if c['nivel'] == 'possivel': continue
    vistos = set()
    for s in qsa.get(c.get('cnpj', c['b'] if c['b'].isdigit() else ''), []):
        if s['tipo'] == '1' or s['qualif'] == '30': continue
        k = s['nome'] + '|' + s['doc']; pid = hashlib.sha1(k.encode()).hexdigest()[:10]
        if pid in vistos: continue
        vistos.add(pid)
        if pid not in byid:
            byid[pid] = [pid, s['nome'], 0, [], [], 0, []]; pes.append(byid[pid])
        byid[pid][6].append([c['b'], QUAL.get(s['qualif'], s['qualif'])])
with open(f'{SITE}/data/pessoas.json', 'w') as f:
    f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in pes) + '\n]')
print('pessoas', len(pes), 'com impressos', sum(1 for p in pes if p[6]))

json.dump({'anj_casados': anj_ok, 'anj_sem_cnpj': anj_nao, 'aner_casados': aner_ok, 'aner_sem_cnpj': aner_nao, 'atlas_casados': atlas_n},
          open(f'{D}/impressos_relatorio.json', 'w'), ensure_ascii=False, indent=1)

# resumo para a página inicial (o sítio atualiza com as decisões da revisão quando carrega a lista completa)
vis = [c for c in lst if c['nivel'] != 'possivel']
res = {'jornal': sum(1 for c in vis if c['tipo'] in ('jornal', 'jornal e revista')), 'revista': sum(1 for c in vis if c['tipo'] == 'revista'),
       'site': sum(1 for c in vis if c['tipo'] in ('site', 'webradio')), 'a_verificar': sum(1 for c in vis if c['tipo'] == 'emissora_dup'), 'nativo': sum(1 for c in vis if c['tipo'] == 'nativo'),
       'webradio': sum(1 for c in vis if c['tipo'] == 'webradio'),
       'impressos_confirmados': sum(1 for c in vis if c['tipo'] not in ('site', 'nativo', 'webradio', 'emissora_dup') and c['nivel'] in ('lista', 'atlas')),
       'com_grupo': sum(1 for c in vis if c['grupo'])}
json.dump(res, open(f'{SITE}/data/resumo.json', 'w'))
print('resumo', res)
