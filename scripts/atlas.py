"""Baixa os veículos do Atlas da Notícia pela API oficial.

Uso: ATLAS_EMAIL=... ATLAS_SENHA=... python3 atlas.py <saida.json>
Requer cadastro próprio em https://api.atlas.jor.br/register.
Respeita as regras de uso: poucas chamadas, pausa entre elas, cache local.
E-mails retornados pela API são descartados (não podem ser exibidos publicamente).
"""
import os, sys, json, time, requests

out = sys.argv[1]
if os.path.exists(out):
    print('cache já existe:', out); sys.exit(0)
r = requests.post('https://api.atlas.jor.br/api/v1/auth/login',
                  data={'email': os.environ['ATLAS_EMAIL'], 'password': os.environ['ATLAS_SENHA']}, timeout=60)
r.raise_for_status()
tok = list(r.json().values())[0]
H = {'Authorization': 'Bearer ' + tok}
dados = []
for reg in ['Norte', 'Nordeste', 'Centro-Oeste', 'Sudeste', 'Sul']:
    x = requests.get('https://api.atlas.jor.br/api/v1/data/analytic', params={'regiao': reg}, headers=H, timeout=180)
    x.raise_for_status()
    j = x.json()
    j = j.get('data', j) if isinstance(j, dict) else j
    for v in j:
        for k in list(v):
            if 'mail' in k.lower(): v.pop(k)
    dados += j
    print(reg, len(j)); time.sleep(2)
json.dump(dados, open(out, 'w'), ensure_ascii=False)
print('total', len(dados), 'campos', sorted(dados[0]) if dados else [])
