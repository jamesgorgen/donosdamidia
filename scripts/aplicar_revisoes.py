"""Aplica as decisões da revisão aos dados do sítio.
Uso: aplicar_revisoes.py <pasta do sítio> <decisoes.json>
- nome público, controladores, tipo de controle e data da revisão entram no registro do grupo;
- empresas excluídas viram grupos próprios (id do grupo + '-' + raiz do CNPJ);
- grupos fundidos passam a usar o id do grupo de destino;
- grupos descartados voltam a ser empresas avulsas;
- contagens, municípios, estados e redes de cada grupo são recalculados."""
import sys, json, collections
S, DEC = sys.argv[1], sys.argv[2]
dec = json.load(open(DEC))
def ler(n): return json.load(open(f'{S}/data/{n}.json'))
def gravar(n, lst):
    with open(f'{S}/data/{n}.json', 'w') as f:
        f.write('[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False) for x in lst) + '\n]')
em, gl, pes, mu = ler('emissoras'), ler('grupos'), ler('pessoas'), ler('municipios')
UF = {m[0]: m[2] for m in mu}
base = {g[0]: g for g in gl}
PROP = {'tvg', 'fm', 'am', 'com'}

# 1. reatribuir emissoras
destino = {}
for gid, d in dec.items():
    if d.get('fundir_com') and d['fundir_com'] in base: destino[gid] = d['fundir_com']
mudou = collections.Counter()
for e in em:
    g, b = e[4], e[6]
    d = dec.get(g)
    if not d: continue
    if d.get('status') == 'descartar' or b in (d.get('excluir') or []):
        e[4] = f'{g}-{b}'; mudou['avulsa'] += 1
    elif g in destino:
        e[4] = destino[g]; mudou['fundida'] += 1

# 2. recalcular grupos
por = collections.defaultdict(list)
for e in em: por[e[4]].append(e)
novos = []
for gid, es in por.items():
    if not gid: continue
    b0 = base.get(gid) or base.get(gid.split('-')[0])
    if gid not in base:  # empresa separada de um grupo: nome da própria entidade
        nome = collections.Counter(x[2] for x in es).most_common(1)[0][0]
        tipo, emp = b0[6] if b0 else 'comercial', len({x[6] for x in es})
    else:
        nome, tipo, emp = b0[1], b0[6], b0[7]
    ufs = sorted({UF.get(x[0], '') for x in es} - {''})
    redes = collections.Counter(x[3] for x in es if x[3])
    d = dec.get(gid, {}) if gid in base else {}
    rev = {}
    if d.get('status') in ('confirmado', 'corrigido', 'dividir'):
        rev = {'nome': d.get('nome', ''), 'status': d['status'], 'controladores': d.get('controladores', ''),
               'tipo_controle': d.get('tipo_controle', ''), 'data': (d.get('atualizado') or '')[:10]}
    novos.append([gid, nome, len(es), len({x[0] for x in es}), ', '.join(ufs),
                  ', '.join(f'{k} ({v})' for k, v in redes.most_common(4)), tipo, emp,
                  sum(1 for x in es if x[1] in PROP), rev])
novos.sort(key=lambda x: -x[2])
gravar('grupos', novos); gravar('emissoras', em)

# 3. grupos de cada pessoa
grp_de = {}
for e in em: grp_de.setdefault(e[6], e[4])
for p in pes: p[3] = sorted({grp_de[v[0]] for v in p[4] if v[0] in grp_de})
gravar('pessoas', pes)
print('decisões', len(dec), '| emissoras reatribuídas', dict(mudou), '| grupos', len(novos),
      '| revisados', sum(1 for g in novos if g[9]))
