"""Monta a versão pública do sítio (GitHub Pages) a partir de site/.
Fica de fora o que é só da equipe: a revisão e os indícios ainda não verificados.

A cada publicação, baixa as decisões publicadas de api.donosdamidia.tec.br e grava uma cópia de reserva
em data/decisoes.json, junto com os indícios já confirmados em data/politicos.json. O sítio usa essa cópia
enquanto a API não responde (ou se ela ficar fora do ar). Se a API falhar aqui, fica a cópia do repositório."""
import json, shutil, sys, os, urllib.request

API = 'https://api.donosdamidia.tec.br/api/publicado'
src, dst = sys.argv[1], sys.argv[2]
shutil.rmtree(dst, ignore_errors=True)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns('revisao*.js', 'grupos_revisao.json'))

# cópia de reserva das decisões
dec_path = f'{dst}/data/decisoes.json'
try:
    req = urllib.request.Request(API, headers={'User-Agent': 'donosdamidia-publicar'})
    with urllib.request.urlopen(req, timeout=30) as r:
        dec = json.load(r)
    if not isinstance(dec, dict) or not dec:
        raise ValueError('resposta vazia')
    json.dump(dec, open(dec_path, 'w'), ensure_ascii=False)
    print(f'decisões: {len(dec)} baixadas da API')
except Exception as e:
    dec = json.load(open(dec_path))
    print(f'decisões: API indisponível ({e}); usando a cópia do repositório ({len(dec)})')

# indícios: só os confirmados pela equipe (o mesmo critério da API /api/indicios)
st = {}
for d in dec.values():
    st.update(d.get('indicios') or {})
p = f'{dst}/data/politicos.json'
d = json.load(open(p))
d['indicios'] = [x for x in ({**i, 'itens': [t for t in i['itens'] if st.get(t['k']) == 'confirmado']} for i in d['indicios']) if x['itens']]
json.dump(d, open(p, 'w'), ensure_ascii=False)
print(f'indícios confirmados: {sum(len(i["itens"]) for i in d["indicios"])} em {len(d["indicios"])} parlamentares')

open(f'{dst}/CNAME', 'w').write('donosdamidia.tec.br\n')
open(f'{dst}/.nojekyll', 'w').write('')
# Fase inicial: sem indexação em buscadores. Para liberar, crie a variável INDEXAR = 1 no repositório.
if os.environ.get('INDEXAR') != '1':
    h = f'{dst}/index.html'; t = open(h).read()
    t = t.replace('<head>', '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
    open(h, 'w').write(t)
    open(f'{dst}/robots.txt', 'w').write('User-agent: *\nAllow: /\n')  # o rastreador precisa ler a página para ver o noindex
    print('indexação bloqueada (noindex)')
else:
    open(f'{dst}/robots.txt', 'w').write('User-agent: *\nAllow: /\n')
print('versão pública em', dst, sum(len(f) for _, _, f in os.walk(dst)), 'arquivos')
