"""Concentração pelo alcance do sinal de TV: municípios e população com transmissor (geradora ou retransmissora) de cada grupo e de cada rede."""
import json, collections, sys
S = sys.argv[1]
em = json.load(open(f'{S}/data/emissoras.json'))
gr = {g[0]: g for g in json.load(open(f'{S}/data/grupos.json'))}
mu = {m[0]: m for m in json.load(open(f'{S}/data/municipios.json'))}
POP = sum(m[3] for m in mu.values())
TV = {'tvg', 'rtv'}
priv = lambda g: gr.get(g, [None] * 7)[6] in ('comercial', 'sem_fins')

def medidas(chave, filtro):
    pres = collections.defaultdict(set)
    for e in em:
        if e[1] in TV and e[0] in mu and filtro(e):
            k = chave(e)
            if k: pres[k].add(e[0])
    linhas = []
    for k, ms in pres.items():
        p = sum(mu[m][3] for m in ms)
        linhas.append({'k': k, 'muns': len(ms), 'pop': p, 'pct_pop': p / POP * 100, 'pct_muns': len(ms) / len(mu) * 100})
    linhas.sort(key=lambda x: -x['pop'])
    tot = sum(x['pop'] for x in linhas)  # soma das presenças ponderadas (base das participações)
    for x in linhas: x['share'] = x['pop'] / tot * 100
    hhi = sum(x['share'] ** 2 for x in linhas)
    cr = {n: sum(x['share'] for x in linhas[:n]) for n in (1, 4, 8, 20)}
    def uniao(n):
        ms = set().union(*[pres[x['k']] for x in linhas[:n]]) if linhas else set()
        return sum(mu[m][3] for m in ms) / POP * 100
    return linhas, hhi, cr, {n: uniao(n) for n in (1, 4, 8, 20)}

out = {}
# 1. grupos societários privados
gl, ghhi, gcr, gun = medidas(lambda e: e[4] if priv(e[4]) else None, lambda e: True)
# 2. redes de TV (inclui afiliadas de donos diferentes)
rl, rhhi, rcr, run = medidas(lambda e: e[3] or None, lambda e: True)
# 3. população sem nenhum transmissor de TV privado
com_priv = {e[0] for e in em if e[1] in TV and priv(e[4]) and e[0] in mu}
sem = sum(m[3] for i, m in mu.items() if i not in com_priv) / POP * 100
out = {'pop_total': POP,
       'grupos': {'top': [dict(x, nome=gr[x['k']][1]) for x in gl[:20]], 'hhi': ghhi, 'cr': gcr, 'uniao': gun, 'n': len(gl)},
       'redes': {'top': rl[:12], 'hhi': rhhi, 'cr': rcr, 'uniao': run, 'n': len(rl)},
       'pop_sem_tv_privada_pct': sem}
json.dump(out, open(f'{S}/data/alcance.json', 'w'), ensure_ascii=False)
print('POP', POP, '| população em municípios sem transmissor de TV privado: %.1f%%' % sem)
for nome, (l, h, c, u) in {'GRUPOS PRIVADOS': (gl, ghhi, gcr, gun), 'REDES': (rl, rhhi, rcr, run)}.items():
    print(f'\n== {nome}: {len(l)} | HHI {h:.0f} | CR1 {c[1]:.1f} CR4 {c[4]:.1f} CR8 {c[8]:.1f} CR20 {c[20]:.1f} | união pop top4 {u[4]:.1f}% top8 {u[8]:.1f}% top20 {u[20]:.1f}%')
    for x in l[:15]:
        print(f"  {x['pct_pop']:5.1f}% pop  {x['muns']:5d} mun ({x['pct_muns']:4.1f}%)  part {x['share']:4.1f}%  {gr[x['k']][1][:45] if x['k'] in gr else x['k']}")
