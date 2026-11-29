/* Área de revisão dos grupos, dentro do sítio Donos da Mídia.
   Grava duas coisas por grupo:
   - publicado/<grupo>: o que o sítio mostra (decisão, nome público, controle, exclusões, fusão, status dos indícios);
   - revisoes/<grupo>: notas, histórico e revisor, visíveis só para quem revisa. */
(() => {
const S = window.SITE;
const css = `
.rv{display:grid;grid-template-columns:290px minmax(0,1fr) 330px;gap:0;border-top:1px solid var(--rule);height:calc(100vh - 80px);min-height:520px}
.rv>section{padding:16px max(1.4vw,14px);min-width:0;overflow:auto;min-height:0}
.rv .q{border-right:1px solid var(--rule);padding-top:0!important}
.rv .qb{position:sticky;top:0;background:var(--bg);z-index:2;padding:12px 0 8px;border-bottom:1px solid var(--rule)}
.rv .qb label{font:700 14px Archivo,sans-serif;display:block;margin-bottom:6px}
.rv #rq{border:2px solid var(--red)}
.rv .case{border-right:1px solid var(--rule)}
.rv .fm{}
.rv input,.rv select,.rv textarea{font:16px Inter,sans-serif;padding:9px 10px;border:1px solid var(--mut);border-radius:4px;background:var(--bg);color:var(--ink);width:100%}
.rv textarea{min-height:110px;resize:vertical}
.rv .lst{list-style:none;margin:8px 0 0;padding:0}
.rv .lst button{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:2px 8px;align-items:center;width:100%;padding:9px 6px;border-bottom:1px solid var(--rule);min-height:44px}
.rv .lst button:hover,.rv .lst button[aria-current=true]{background:var(--soft)}
.rv .lst button[aria-current=true]{box-shadow:inset 3px 0 var(--red)}
.rv .nm{font-weight:600;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rv .ct{font:700 14px Archivo,sans-serif}
.rv .sub{grid-column:2/-1;font-size:12px;color:var(--mut)}
.rv .dot{display:inline-block;width:10px;height:10px;border-radius:50%}
.rv .alert{border-left:4px solid var(--red);background:color-mix(in srgb,var(--red) 8%,var(--bg));padding:10px 14px;margin:12px 0;font-size:14px}
.rv .emp{border:1px solid var(--rule);border-radius:4px;padding:10px 12px;margin-bottom:8px}
.rv .emp.off{opacity:.5;background:var(--soft)}.rv .emp.off h3{text-decoration:line-through}
.rv .emp label,.rv .chk{display:flex;gap:8px;align-items:center;font-size:13px;color:var(--mut);cursor:pointer;margin-top:6px}
.rv input[type=checkbox]{width:18px;height:18px;accent-color:var(--red)}
.rv .soc{font-size:14px;margin:6px 0 0;padding:0;list-style:none}.rv .soc li{padding:2px 0;border-top:1px dashed var(--rule)}
.rv .st{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:10px}
.rv .st button,.rv .tri button{font:600 14px Inter,sans-serif;padding:9px 8px;border:1.5px solid var(--rule);border-radius:4px;background:var(--bg);color:var(--ink);cursor:pointer;min-height:42px;text-align:left}
.rv .st button[aria-pressed=true],.rv .tri button[aria-pressed=true]{border-color:var(--ink);background:var(--ink);color:var(--bg)}
.rv .st small{display:block;font-weight:400;font-size:12px;opacity:.8}
.rv .tri{display:inline-flex;gap:4px;margin-top:4px}.rv .tri button{min-height:34px;padding:4px 9px;font-size:13px}
.rv .ind{border-top:1px dashed var(--rule);padding:8px 0}
.rv label.l{font-size:13px;font-weight:600;display:block;margin:10px 0 4px}
.rv .msg{font-size:13px;min-height:20px;margin-top:8px}
.rvtop{display:flex;flex-wrap:wrap;gap:8px 24px;align-items:end;justify-content:space-between}
.rvprog{display:flex;height:12px;border-radius:6px;overflow:hidden;background:var(--zero);margin-top:8px}.rvprog i{display:block;height:100%}
@media(max-width:1100px){.rv{grid-template-columns:250px minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto}.rv .fm{grid-column:2;border-top:1px solid var(--rule);max-height:45vh}.rv .case{border-right:0}.rv .q{grid-row:span 2}}
@media(max-width:700px){.rv{grid-template-columns:minmax(0,1fr);height:auto}.rv>section{overflow:visible}.rv .q{max-height:45vh;overflow:auto;grid-row:auto;border-right:0;border-bottom:1px solid var(--rule)}.rv .fm{grid-column:auto;max-height:none}}`;
const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);

const ST = {pendente:['Pendente','var(--zero)'], confirmado:['Confirmado','#5b7a22'], corrigido:['Corrigido','#c27c1e'], dividir:['A dividir','#6d46b5'], descartar:['Descartado','#777']};
const TIPOS = {comercial:'Empresa comercial', sem_fins:'Fundação ou associação', publico:'Emissora pública'};
const CTRL = ['Família', 'Grupo empresarial', 'Igreja ou entidade religiosa', 'Político ou família política', 'Poder público', 'Universidade ou fundação educativa', 'Outro'];
const nrm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
let MUNG = {}, ultimo = 0, GR = null, byId = {}, NOTAS = {}, cur = null, draft = null, dirty = false, root = null, me = null, nomes = {}, unsub = null, saving = false;
const $ = id => document.getElementById(id);
const pub = id => S.get().DEC[id] || {};
const status = id => pub(id).status || 'pendente';

async function abrir(el) {
  root = el;
  if (!GR) { GR = await fetch('data/grupos_revisao.json').then(r => r.json()); GR.forEach(g => byId[g.id] = g);
    const {EM, M} = S.get(); const b2g = {}; GR.forEach(g => g.empresas.forEach(e => b2g[e.basico] = g.id));
    EM.forEach(e => { const g = b2g[e.b]; if (g && M[e.mun]) (MUNG[g] ||= new Set()).add(M[e.mun].nome); }); }
  const U = S.user(); if (U && !me) { try { me = await U.id(); } catch (e) {} }
  const {esc} = S.get();
  root.innerHTML = `<section class="band wrap" style="padding-bottom:12px"><div class="rvtop"><div><div class="kick"><svg class="ic" aria-hidden="true"><use href="#i-revisao"/></svg>Revisão</div><h1 style="font-size:34px">Revisão dos grupos</h1>
    <div class="seg" role="group" aria-label="O que revisar" style="margin:8px 0 4px"><button aria-pressed="true">Grupos</button><button aria-pressed="false" onclick="location.hash='revisao-imp'">Jornais, revistas e sites</button></div>
    <p class="own" style="margin:4px 0 0">Cada decisão salva aparece no sítio na hora. Notas e histórico ficam visíveis só para quem revisa.</p></div><div class="own" id="rvcnt"></div></div>
    <div class="rvprog" id="rvprog"></div><div class="legend" id="rvleg"></div></section>
    <div class="rv"><section class="q"><div class="qb"><label for="rq">Buscar na fila de revisão</label><input id="rq" type="search" placeholder="Grupo, empresa, cidade ou sócio"><div class="own" id="rqn" style="margin-top:4px"></div></div>
      <div style="display:grid;gap:6px;margin-top:8px"><select id="rs" aria-label="Situação"><option value="">Todas as situações</option>${Object.entries(ST).map(([k, v]) => `<option value="${k}">${v[0]}</option>`).join('')}</select>
      <select id="rt" aria-label="Tipo"><option value="">Todos os tipos</option>${Object.entries(TIPOS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select>
      <label class="chk"><input id="ra" type="checkbox"> Só com alerta de ponte</label><label class="chk"><input id="rp" type="checkbox"> Só com ligação com parlamentares</label>
      <label class="chk"><input id="ri" type="checkbox"> Só com indícios a verificar</label></div>
      <ul class="lst" id="rl"></ul></section>
    <section class="case" id="rc"></section><section class="fm" id="rf"></section></div>`;
  ['rq', 'rs', 'rt', 'ra', 'rp', 'ri'].forEach(i => $(i).addEventListener('input', lista));
  $('rl').addEventListener('click', ev => { const b = ev.target.closest('button[data-id]'); if (b) abrirGrupo(b.dataset.id); });
  const db = S.db();
  if (db && !unsub) unsub = db.collection('revisoes').onSnapshot(snap => { NOTAS = {}; snap.docs.forEach(d => NOTAS[d.id] = d.data()); resolveNomes().then(() => { if (cur && !dirty && Date.now() - ultimo > 3000) form(); }); }, () => {});
  topo(); lista(); abrirGrupo(cur && byId[cur] ? cur : GR[0].id);
}
async function resolveNomes() {
  const U = S.user(); if (!U || !U.profiles) return;
  const ids = [...new Set(Object.values(NOTAS).flatMap(r => [r.revisor, ...(r.historico || []).map(h => h.revisor)]).filter(Boolean))];
  if (!ids.length) return; try { const ps = await U.profiles(ids); ids.forEach(i => nomes[i] = ps[i]?.name || 'Alguém'); } catch (e) {}
}
function topo() {
  if (!$('rvcnt')) return;
  const {fmt} = S.get(); const c = {}; Object.keys(ST).forEach(k => c[k] = 0); GR.forEach(g => c[status(g.id)]++);
  $('rvcnt').textContent = `${fmt(GR.length - c.pendente)} de ${fmt(GR.length)} grupos revisados`;
  $('rvprog').innerHTML = Object.keys(ST).filter(k => k !== 'pendente').map(k => `<i style="width:${c[k] / GR.length * 100}%;background:${ST[k][1]}"></i>`).join('');
  $('rvleg').innerHTML = Object.entries(ST).map(([k, v]) => `<span><i class="sw" style="background:${v[1]}"></i>${v[0]}: <b>${fmt(c[k])}</b></span>`).join('');
}
const pend = g => g.politica.indicios.filter(i => !(pub(g.id).indicios || {})[i.k] || (pub(g.id).indicios || {})[i.k] === 'pendente').length;
function lista() {
  const {esc, fmt, tc} = S.get();
  const q = nrm($('rq').value.trim()), s = $('rs').value, t = $('rt').value, a = $('ra').checked, p = $('rp').checked, ii = $('ri').checked;
  const r = GR.filter(g => (!s || status(g.id) === s) && (!t || g.tipo === t) && (!a || g.pontes.length) && (!p || g.politica.diretos.length || g.politica.indicios.length) && (!ii || pend(g)) &&
    (!q || nrm(g.sugestao + ' ' + (pub(g.id).nome || '') + ' ' + g.sobrenomes.join(' ') + ' ' + [...(MUNG[g.id] || [])].join(' ') + ' ' + g.empresas.map(e => e.razao + ' ' + e.socios.map(x => x.nome).join(' ')).join(' ')).includes(q)));
  if (q) { const nome = g => nrm(g.sugestao + ' ' + (pub(g.id).nome || '') + ' ' + g.empresas.map(e => e.razao).join(' ')).includes(q) ? 0 : 1; r.sort((a, b) => nome(a) - nome(b)); }
  $('rqn').textContent = `${fmt(r.length)} de ${fmt(GR.length)} grupos` + (q ? ' (primeiro os que têm o termo no nome)' : '');
  $('rl').innerHTML = r.map(g => `<li><button data-id="${esc(g.id)}" aria-current="${g.id === cur}"><i class="dot" style="background:${ST[status(g.id)][1]}"></i>
    <span class="nm">${esc(pub(g.id).nome || tc(g.sugestao))}</span><span class="ct">${fmt(g.emissoras)}</span>
    <span class="sub">${esc(TIPOS[g.tipo] || '')}${g.pontes.length ? ' · <b style="color:var(--red)">ponte</b>' : ''}${g.politica.diretos.length ? ' · <b>sócio parlamentar</b>' : ''}${pend(g) ? ` · ${pend(g)} indício(s) a verificar` : ''}</span></button></li>`).join('') || '<li class="own" style="padding:10px">Nenhum grupo com esses filtros.</li>';
}
let armado = false;
function abrirGrupo(id) {
  if (dirty && cur !== id) { if (!armado) { armado = true; msg('Há alterações não salvas. Clique de novo para sair sem salvar.', 'var(--red)'); setTimeout(() => armado = false, 6000); return; } armado = false; }
  cur = id; dirty = false; lista(); caso(); form();
  if (window.innerWidth < 700) $('rc').scrollIntoView({behavior: 'smooth'});
}
function caso() {
  const {esc, fmt, tc} = S.get(); const g = byId[cur];
  const pi = g.politica;
  $('rc').innerHTML = `<div class="own">${esc(g.id)} · ${esc(TIPOS[g.tipo] || '')} · <a href="#g-${esc(g.id)}">ver no sítio</a></div>
    <h2 style="margin:4px 0 6px">${esc(tc(g.sugestao))}</h2>
    <div class="figs" style="margin:6px 0"><div><div class="fig-n" style="font-size:26px">${fmt(g.emissoras)}</div><div class="fig-l">estações</div></div><div><div class="fig-n" style="font-size:26px">${fmt(g.municipios)}</div><div class="fig-l">municípios</div></div><div><div class="fig-n" style="font-size:26px">${fmt(g.empresas.length)}</div><div class="fig-l">empresas</div></div></div>
    <p class="own" style="margin:2px 0">Estados: ${esc(g.ufs)}${g.redes ? ' · Redes: ' + esc(g.redes) : ''}</p>
    ${g.sobrenomes.length ? `<p style="margin:6px 0">${g.sobrenomes.map(s => `<span class="chip">${esc(tc(s))}</span>`).join(' ')}</p>` : ''}
    ${g.pontes.length ? `<div class="alert"><b style="color:var(--red)">Possível fusão indevida.</b> ${g.pontes.length > 1 ? 'Estas pessoas são as únicas ligações' : 'Esta pessoa é a única ligação'} entre partes do grupo:<ul style="margin:6px 0 0;padding-left:18px">${g.pontes.map(p => `<li>${esc(tc(p.pessoa))}: separa ${p.partes} partes, com ${p.empresas_por_parte.join(' e ')} empresas</li>`).join('')}</ul></div>` : ''}
    ${pi.diretos.length || pi.indicios.length ? `<div class="alert" style="border-color:var(--ink);background:var(--soft)"><b>Ligação com parlamentares</b>
      ${pi.diretos.length ? `<div style="margin-top:6px">Sócio (nome e CPF conferem): ${pi.diretos.map(d => `${esc(d.parl_nome.nome)} (${esc(d.parl_nome.cargo ? d.parl_nome.cargo + ', ' : '')}${esc(d.parl_nome.partido)}-${esc(d.parl_nome.uf)}), ${esc(d.q)} em ${esc(tc(g.empresas.find(e => e.basico === d.b)?.razao || d.b))}`).join('; ')}.</div>` : ''}
      ${pi.indicios.length ? `<div style="margin-top:8px">Indícios: marque cada um. Confirmados e pendentes aparecem no sítio; descartados somem.</div><div id="inds">${pi.indicios.map(i => `<div class="ind"><div><b>${esc(i.parl_nome.nome)}</b> (${esc(i.parl_nome.cargo ? i.parl_nome.cargo + ', ' : '')}${esc(i.parl_nome.partido)}-${esc(i.parl_nome.uf)}): ${esc(tc(i.pessoa))} em ${esc(tc(g.empresas.find(e => e.basico === i.b)?.razao || i.b))}</div><div class="own">${esc(i.tipo)}</div>
        <div class="tri" data-k="${esc(i.k)}"><button type="button" data-v="pendente">A verificar</button><button type="button" data-v="confirmado">Confirmar</button><button type="button" data-v="descartado">Descartar</button></div></div>`).join('')}</div>` : ''}</div>` : ''}
    <h3 style="margin:16px 0 8px">Empresas com emissora</h3>
    <div id="emps">${g.empresas.map(e => `<div class="emp" data-b="${esc(e.basico)}"><h3>${esc(tc(e.razao))}</h3>
      <div class="own">${esc(e.natureza)} · ${fmt(e.emissoras)} estações · ${esc(e.ufs.join(', '))}</div>
      <ul class="soc">${e.socios.length ? e.socios.map(s => `<li>${esc(tc(s.nome))} <span class="own">${esc(s.qualif)}${s.entrada ? ', desde ' + esc(s.entrada) : ''}</span></li>`).join('') : '<li class="own">Sem sócios no cadastro</li>'}</ul>
      <label><input type="checkbox" data-x="${esc(e.basico)}"> Esta empresa não pertence ao grupo</label></div>`).join('')}</div>
    ${g.holdings.length ? `<h3 style="margin:16px 0 8px">Holdings e sócias</h3>${g.holdings.map(h => `<div class="emp"><h3>${esc(tc(h.razao))}</h3><div class="own">Sócios: ${esc(h.socios.map(tc).join('; ') || 'sem registro')}</div></div>`).join('')}` : ''}`;
  $('emps').addEventListener('change', ev => { const b = ev.target.dataset.x; if (!b) return; const s = new Set(draft.excluir); ev.target.checked ? s.add(b) : s.delete(b);
    draft.excluir = [...s]; ev.target.closest('.emp').classList.toggle('off', ev.target.checked); if (draft.excluir.length && draft.status === 'pendente') draft.status = 'corrigido'; sujo(); pinta(); });
  $('inds')?.addEventListener('click', ev => { const b = ev.target.closest('.tri button'); if (!b) return; draft.indicios[b.parentElement.dataset.k] = b.dataset.v; sujo(); pinta(); });
}
function form() {
  const {esc} = S.get(); const p = pub(cur), n = NOTAS[cur] || {};
  draft = {status: p.status || 'pendente', nome: p.nome || '', controladores: p.controladores || '', tipo_controle: p.tipo_controle || '', fundir_com: p.fundir_com || '',
    excluir: [...(p.excluir || [])], indicios: {...(p.indicios || {})}, notas: n.notas || ''};
  const hist = (n.historico || []).slice(-5).reverse();
  $('rf').innerHTML = `<h2>Decisão</h2>
    <div class="st" id="sts">${[['confirmado', 'Confirmar', 'O grupo está certo'], ['corrigido', 'Corrigir', 'Tirar empresas marcadas'], ['dividir', 'Dividir', 'São grupos distintos'], ['descartar', 'Descartar', 'Não é um grupo real']].map(([k, a, b]) => `<button type="button" data-s="${k}">${a}<small>${b}</small></button>`).join('')}</div>
    <label class="l" for="fn">Nome público do grupo</label><input id="fn" placeholder="Ex.: Grupo Mirante">
    <label class="l" for="fc">Controladores</label><input id="fc" placeholder="Ex.: família Sarney">
    <label class="l" for="ft2">Tipo de controle</label><select id="ft2"><option value="">Escolha…</option>${CTRL.map(c => `<option>${esc(c)}</option>`).join('')}</select>
    <label class="l" for="ff">Juntar com outro grupo</label><input id="ff" list="rgl" placeholder="Código, ex.: G00046"><datalist id="rgl">${GR.filter(g => g.id !== cur).map(g => `<option value="${esc(g.id)}">${esc(g.sugestao)}</option>`).join('')}</datalist>
    <p class="own" id="fx"></p>
    <label class="l" for="fo">Notas e fontes (só para revisores)</label><textarea id="fo" placeholder="Como verificou, links, o que falta checar"></textarea>
    <div class="btns" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px"><button class="btn" id="fs" style="background:var(--ink);color:var(--bg)">Salvar</button><button class="btn" id="fsn">Salvar e próximo</button></div>
    <div class="msg" id="fmsg"></div>
    ${n.atualizado ? `<p class="own">Última decisão: ${esc(ST[p.status]?.[0] || p.status || '')}, por ${esc(nomes[n.revisor] || 'alguém')}, em ${esc(new Date(n.atualizado).toLocaleString('pt-BR'))}.</p>` : ''}
    ${hist.length > 1 ? `<ul class="own" style="padding-left:16px">${hist.map(h => `<li>${esc(new Date(h.quando).toLocaleString('pt-BR'))}: ${esc(ST[h.status]?.[0] || h.status)} (${esc(nomes[h.revisor] || 'alguém')})</li>`).join('')}</ul>` : ''}`;
  $('fn').value = draft.nome; $('fc').value = draft.controladores; $('ft2').value = draft.tipo_controle; $('ff').value = draft.fundir_com; $('fo').value = draft.notas;
  [['fn', 'nome'], ['fc', 'controladores'], ['ft2', 'tipo_controle'], ['ff', 'fundir_com'], ['fo', 'notas']].forEach(([i, k]) => $(i).addEventListener('input', () => { draft[k] = $(i).value; sujo(); }));
  $('sts').addEventListener('click', ev => { const b = ev.target.closest('button[data-s]'); if (!b) return; draft.status = draft.status === b.dataset.s ? 'pendente' : b.dataset.s; sujo(); pinta(); });
  $('fs').onclick = () => salvar(false); $('fsn').onclick = () => salvar(true);
  document.querySelectorAll('#emps [data-x]').forEach(c => { c.checked = draft.excluir.includes(c.dataset.x); c.closest('.emp').classList.toggle('off', c.checked); });
  pinta();
}
function pinta() {
  const {tc} = S.get(); const g = byId[cur];
  document.querySelectorAll('#sts button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.s === draft.status)));
  document.querySelectorAll('#inds .tri').forEach(t => { const v = draft.indicios[t.dataset.k] || 'pendente'; t.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === v))); });
  $('fx').textContent = draft.excluir.length ? `${draft.excluir.length} empresa(s) sairão do grupo: ${draft.excluir.map(b => tc(g.empresas.find(e => e.basico === b)?.razao || b)).join('; ')}.` : '';
}
const msg = (t, c) => { const m = $('fmsg'); if (m) { m.textContent = t; m.style.color = c || 'var(--mut)'; } };
function sujo() { dirty = true; msg('Alterações não salvas.'); }
async function salvar(prox) {
  if (saving) return;
  const temInd = Object.values(draft.indicios).some(v => v !== 'pendente');
  if (draft.status === 'pendente' && (draft.nome || draft.excluir.length) && !temInd) return msg('Escolha uma decisão antes de salvar.', 'var(--red)');
  if (draft.fundir_com && !S.get().GB[draft.fundir_com.trim()]) return msg('O código do grupo para juntar não existe.', 'var(--red)');
  const db = S.db(); if (!db) return msg('Sem acesso ao banco nesta visualização.', 'var(--red)');
  const agora = new Date().toISOString(), prev = NOTAS[cur] || {};
  const pubDoc = {status: draft.status, nome: draft.nome.trim(), controladores: draft.controladores.trim(), tipo_controle: draft.tipo_controle,
    fundir_com: draft.fundir_com.trim(), excluir: draft.excluir, indicios: draft.indicios, atualizado: agora};
  const notaDoc = {notas: draft.notas.trim(), revisor: me || '', atualizado: agora, status: draft.status,
    historico: [...(prev.historico || []), {status: draft.status, revisor: me || '', quando: agora}].slice(-20)};
  ultimo = Date.now(); saving = true; $('fs').disabled = $('fsn').disabled = true; msg('Salvando…');
  try {
    await db.collection('publicado').doc(cur).set(pubDoc);
    await db.collection('revisoes').doc(cur).set(notaDoc);
    ultimo = Date.now(); dirty = false; msg('Salvo. O sítio já mostra a decisão.', '#5b7a22'); topo(); lista();
    if (prox) proximo();
  } catch (e) {
    msg(e?.code === 'invalid_argument' ? 'Sem permissão para salvar.' : e?.code === 'quota_exceeded' ? 'O banco está cheio.' : 'Não foi possível salvar agora. Tente de novo.', 'var(--red)');
  } finally { saving = false; if ($('fs')) $('fs').disabled = $('fsn').disabled = false; }
}
function proximo() {
  const ids = [...document.querySelectorAll('#rl button[data-id]')].map(b => b.dataset.id), i = ids.indexOf(cur);
  const n = ids.slice(i + 1).find(id => status(id) === 'pendente') || ids[i + 1]; if (n) abrirGrupo(n);
}
window.REVISAO = {abrir, atualizar: () => { if (!GR || !$('rl')) return; topo(); lista(); if (!dirty && Date.now() - ultimo > 3000) form(); }};
})();
