"""Monta a versão pública do sítio (GitHub Pages) a partir de site/.
Fica de fora o que é só da equipe: a revisão e os indícios ainda não verificados."""
import json, shutil, sys, os
src, dst = sys.argv[1], sys.argv[2]
shutil.rmtree(dst, ignore_errors=True)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns('revisao*.js', 'grupos_revisao.json'))
p = f'{dst}/data/politicos.json'
d = json.load(open(p)); d['indicios'] = []  # o sítio público busca só os confirmados em api.donosdamidia.tec.br
json.dump(d, open(p, 'w'), ensure_ascii=False)
open(f'{dst}/CNAME', 'w').write('donosdamidia.tec.br\n')
open(f'{dst}/.nojekyll', 'w').write('')
print('versão pública em', dst, sum(len(f) for _, _, f in os.walk(dst)), 'arquivos')
