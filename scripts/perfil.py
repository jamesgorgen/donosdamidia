"""Perfil de mídia de municípios: emissoras por grupo societário, rede e sócios; impressos e agências."""
import sys, json, pandas as pd
S = sys.argv[1]; muns = sys.argv[2].split(',')
em = pd.read_csv(f'{S}/emissoras.csv', dtype=str)
gr = pd.read_csv(f'{S}/grupos.csv', dtype=str).set_index('grupo_id')
imp = pd.read_csv(f'{S}/impressos_agencias.csv', dtype=str)
saida = []
for m in muns:
    e = em[em.ibge == m].copy()
    nome = f"{e.municipio.iloc[0]} ({e.uf.iloc[0]})"
    linhas = []
    for (gid, ent), d in e.groupby([e.grupo_id.fillna('—'), e.entidade.fillna('?')]):
        g = gr.loc[gid] if gid in gr.index else None
        linhas.append({
            'municipio': nome, 'grupo_id': gid, 'entidade': ent,
            'servicos': ', '.join(f'{k} ({v})' if v > 1 else k for k, v in d.servico.value_counts().items()),
            'rede_nacional': ', '.join(sorted(set(d.rede_nacional.dropna()))),
            'socios_da_entidade': d.socios.dropna().iloc[0] if d.socios.notna().any() else '',
            'grupo_emissoras_no_pais': int(g.emissoras) if g is not None else None,
            'grupo_ufs': int(g.ufs) if g is not None else None,
            'grupo_entidade_principal': g.entidade_principal if g is not None else '',
            'grupo_principais_socios': g.principais_socios if g is not None and isinstance(g.principais_socios, str) else '',
        })
    t = pd.DataFrame(linhas)
    t['ordem'] = t.servicos.str.contains('TV retransmissora') & ~t.servicos.str.contains('geradora|FM|AM|comunit')
    t = t.sort_values(['ordem', 'grupo_emissoras_no_pais'], ascending=[True, False]).drop(columns='ordem')
    saida.append(t)
    i = imp[imp.ibge == m]
    print(f'\n===== {nome}: {len(e)} emissoras ativas, {e.grupo_id.nunique()} grupos; impressos/agências ativos: {len(i)}')
    print(e.servico.value_counts().to_string())
    for _, r in t[~t.servicos.str.fullmatch(r'TV retransmissora( \(\d+\))?')].iterrows():
        print(f"- {r.entidade[:55]} | {r.servicos} | rede: {r.rede_nacional or '-'} | grupo {r.grupo_id}: {r.grupo_emissoras_no_pais} emissoras/{r.grupo_ufs} UFs ({str(r.grupo_entidade_principal)[:35]}) | sócios: {str(r.socios_da_entidade)[:110]}")
    rt = t[t.servicos.str.fullmatch(r'TV retransmissora( \(\d+\))?')]
    print('  Retransmissoras de TV:', '; '.join(f"{r.rede_nacional or '?'} via {str(r.grupo_entidade_principal)[:30]}" for _, r in rt.iterrows()))
    print('  Impressos/agências (amostra):', '; '.join(f"{x.razao_social[:40]} [{x.tipo}]" for _, x in i.head(12).iterrows()))
pd.concat(saida).to_csv(f'{S}/perfis_municipios.csv', index=False)
