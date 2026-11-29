import sys, json, gzip, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

S = sys.argv[1]; OUT = sys.argv[2]
em = pd.read_csv(f'{S}/emissoras.csv', dtype=str)
gr = pd.read_csv(f'{S}/grupos.csv', dtype=str)
pf = pd.read_csv(f'{S}/perfis_municipios.csv', dtype=str)
imp = pd.read_csv(f'{S}/impressos_agencias.csv', dtype=str)
u = json.load(gzip.open(f'{S}/../midia3/universo.json.gz'))
imp['natureza_juridica'] = imp.basico.map(lambda b: u[b]['natureza'])
imp = imp[imp.natureza_juridica != '2135']

em_cols = ['ibge', 'municipio', 'uf', 'servico', 'entidade', 'fantasia', 'cnpj', 'rede_nacional', 'situacao', 'grupo_id', 'socios', 'natureza_juridica', 'tem_qsa', 'fonte']
em['tem_qsa'] = em.tem_qsa == 'True'
em = em[em_cols].rename(columns={'ibge': 'cod_ibge', 'tem_qsa': 'tem_quadro_societario', 'socios': 'socios_ou_dirigentes'})
gr = gr[['grupo_id', 'emissoras', 'empresas', 'empresas_no_grupo_total', 'municipios', 'ufs', 'lista_ufs', 'redes', 'entidade_principal', 'principais_socios']]
for c in ['emissoras', 'empresas', 'empresas_no_grupo_total', 'municipios', 'ufs']: gr[c] = gr[c].astype(int)
for c in ['grupo_emissoras_no_pais', 'grupo_ufs']: pf[c] = pd.to_numeric(pf[c]).astype('Int64')
imp = imp[['ibge', 'municipio', 'uf', 'tipo', 'razao_social', 'cnpj', 'grupo_id', 'socios', 'natureza_juridica']].rename(columns={'ibge': 'cod_ibge'})

wb = Workbook()
F = 'Arial'; H = Font(name=F, bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F3864')
def tabela(ws, df, larg):
    ws.append(list(df.columns))
    for r in df.itertuples(index=False):
        ws.append([None if (isinstance(v, float) and pd.isna(v)) or v is pd.NA else v for v in r])
    for c in ws[1]: c.font = H; c.fill = HF
    for i, w in enumerate(larg, 1): ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = 'A2'; ws.auto_filter.ref = ws.dimensions
    for row in ws.iter_rows(min_row=2):
        for c in row: c.font = Font(name=F, size=10)

# Leia-me
ws = wb.active; ws.title = 'Leia-me'
txt = [
 ('Donos da Mídia: teste de cruzamento (28/11/2026)', True),
 ('', False),
 ('Fontes', True),
 ('Emissoras: Ministério das Comunicações, dados abertos. Base SCR (TV, RTV, FM, OM, RTRFM, ECRD) e RADCOM (rádios comunitárias), baixadas em 27/11/2026. https://www.gov.br/mcom/pt-br/acesso-a-informacao/dados-abertos', False),
 ('Sócios: Receita Federal, dados abertos do CNPJ, edição 2026-11, já tratados pelo levantamento de mídia do projeto Exterminadores do Futuro (ramo analises-saida-midia3): quadro societário das empresas de mídia, com holdings abertas até dois níveis.', False),
 ('Municípios: códigos e nomes do IBGE; população do Censo 2022 (tabela 4714).', False),
 ('', False),
 ('Método', True),
 ('Emissora ativa: todo canal cuja situação no MCom não é "Canal Excluído", "Canal Vago" ou "FISTEL gerado, pendente de outorga". Rádios comunitárias com licença ou outorga.', False),
 ('Cada emissora é ligada à empresa pela raiz do CNPJ (8 dígitos) e aos sócios pelo quadro societário da Receita.', False),
 ('Grupo societário (grupo_id): empresas ligadas por uma mesma pessoa (nome e CPF mascarado iguais) ou por uma holding sócia. Pessoas presentes em mais de 60 empresas não unem grupos, para evitar fusões por contadores ou procuradores.', False),
 ('Rede nacional: campo redeNacional da própria base do MCom. Existe para TV; não existe para rádio.', False),
 ('', False),
 ('Limitações', True),
 ('Fundações e associações não têm sócios: a coluna mostra dirigentes (presidente, diretores), que mudam e não são donos.', False),
 ('O agrupamento por sócio em comum é um indício, não prova de controle: pode unir famílias diferentes que têm um sócio em comum e não detecta laranjas ou parentes com sobrenomes diferentes. Os grupos precisam de revisão humana.', False),
 ('A aba de impressos usa a atividade econômica principal (CNAE) e exclui empresários individuais e MEI. Ainda mistura agências de publicidade e gráficas com jornais de fato; é só um teste e deve ser substituída pelo Atlas da Notícia.', False),
 ('Retransmissoras públicas (EBC, Câmara, Senado) aparecem em milhares de municípios e inflam a contagem: na plataforma convém separá-las.', False),
]
for t, b in txt:
    ws.append([t]); ws.cell(ws.max_row, 1).font = Font(name=F, bold=b, size=12 if b else 10)
    ws.cell(ws.max_row, 1).alignment = Alignment(wrap_text=True, vertical='top')
ws.column_dimensions['A'].width = 120

# Resumo com fórmulas
rs = wb.create_sheet('Resumo')
linhas = [
 ('Emissoras ativas', "=COUNTA(Emissoras!D2:D100000)"),
 ('  com quadro societário', '=COUNTIF(Emissoras!M2:M100000,TRUE)'),
 ('  entidades públicas (natureza jurídica 1xxx)', '=SUMPRODUCT((LEFT(Emissoras!L2:L100000,1)="1")*1)'),
 ('  privadas', '=B2-B4'),
 ('  privadas com quadro societário', '=SUMPRODUCT((LEFT(Emissoras!L2:L100000,1)<>"1")*(Emissoras!M2:M100000=TRUE))'),
 ('  % das privadas com quadro societário', '=IFERROR(B6/B5,0)'),
 ('Grupos societários identificados', "=COUNTA(Grupos!A2:A100000)"),
 ('  grupos com 10 ou mais emissoras', '=COUNTIF(Grupos!B2:B100000,">=10")'),
 ('Impressos e agências no teste (sem MEI)', "=COUNTA('Impressos (teste)'!F2:F100000)"),
]
rs.append(['Indicador', 'Valor'])
for a, f in linhas: rs.append([a, f])
for c in rs[1]: c.font = H; c.fill = HF
for row in rs.iter_rows(min_row=2):
    for c in row: c.font = Font(name=F, size=10)
    row[1].number_format = '#,##0'
rs['B7'].number_format = '0.0%'
rs.append([]); rs.append(['Emissoras por serviço', ''])
rs.cell(rs.max_row, 1).font = Font(name=F, bold=True)
for s in em.servico.value_counts().index:
    rs.append([s, f'=COUNTIF(Emissoras!D2:D100000,"{s}")'])
    rs.cell(rs.max_row, 1).font = Font(name=F, size=10); rs.cell(rs.max_row, 2).font = Font(name=F, size=10); rs.cell(rs.max_row, 2).number_format = '#,##0'
rs.column_dimensions['A'].width = 48; rs.column_dimensions['B'].width = 14

tabela(wb.create_sheet('Perfis dos 4 municípios'), pf, [20, 9, 45, 34, 22, 60, 12, 9, 38, 60])
tabela(wb.create_sheet('Grupos'), gr, [9, 10, 9, 12, 10, 6, 30, 45, 45, 80])
tabela(wb.create_sheet('Emissoras'), em, [9, 22, 5, 24, 45, 25, 16, 18, 30, 9, 60, 9, 10, 12])
tabela(wb.create_sheet('Impressos (teste)'), imp, [9, 22, 5, 22, 45, 18, 9, 50, 9])
wb.save(OUT)
