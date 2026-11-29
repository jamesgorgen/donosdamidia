/* Revisão de jornais e revistas, dentro do sítio Donos da Mídia.
   Usa o leiaute da revisão de grupos (revisao.js precisa estar carregado antes).
   Grava publicado/imp-<cnpj básico> (o que o sítio mostra: situação, título, grupo)
   e revisoes/imp-<cnpj básico> (notas e histórico, só para quem revisa). */
(() => {
const S = window.SITE;
const ST = {pendente:['Pendente','var(--zero)'], confirmado:['Confirmado','#5b7a22'], descartado:['Descartado','#777']};
const nrm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
let L = null, byB = {}, PJB = {}, NOTAS = {}, cur = null, draft = null, dirty = false, root = null, me = null, nomes = {}, unsub = null, saving = false, ultimo = 0, armado = false;
const $ = id => document.getElementById(id);
const pub = b => S.get().DEC['imp-' + b] || {};
const status = b => pub(b).status || 'pendente';
/* prioridade: veículos de lista sem empresa, ligados a grupos, de lista, prováveis por capital, possíveis */
const semEmp = i => !i.razao;
const prio = i => (i.tipo === 'emissora_dup' ? 0 : i.b.startsWith('ANJ') ? 0 : i.g0 ? 1 : i.niv0 === 'lista' ? 2 : i.niv0 === 'atlas' && i.razao ? 3 : i.niv0 === 'provavel' ? 4 : semEmp(i) ? 5 : 6);

async function abrir(el) {
  root = el;
  if (!L) { L = (await S.imp()).slice().sort((a, b) => prio(a) - prio(b) || b.cap - a.cap); L.forEach(i => byB[i.b] = i); PJB = await S.pes(); }
  const U = S.user(); if (U && !me) { try { me = await U.id(); } catch (e) {} }
  const {esc, NIVL, UFN} = S.get();
  root.innerHTML = `<section class="band wrap" style="padding-bottom:12px"><div class="rvtop"><div><div class="kick"><svg class="ic" aria-hidden="true"><use href="#i-revisao"/></svg>Revisão</div><h1 style="font-size:34px">Revisão de jornais, revistas e sites</h1>
    <div class="seg" role="group" aria-label="O que revisar" style="margin:8px 0 4px"><button aria-pressed="false" onclick="location.hash='revisao'">Grupos</button><button aria-pressed="true">Jornais, revistas e sites</button></div>
    <p class="own" style="margin:4px 0 0">Confirme se o veículo existe e se a empresa é mesmo a responsável, dê o título público e ajuste a ligação com grupos de rádio e TV. Cada decisão aparece no sítio na hora.</p></div><div class="own" id="rvcnt"></div></div>
    <div class="rvprog" id="rvprog"></div><div class="legend" id="rvleg"></div></section>
    <div class="rv"><section class="q"><div class="qb"><label for="rq">Buscar na fila de revisão</label><input id="rq" type="search" placeholder="Título, empresa, cidade ou sócio"><div class="own" id="rqn" style="margin-top:4px"></div></div>
      <div style="display:grid;gap:6px;margin-top:8px"><select id="rs" aria-label="Situação"><option value="">Todas as situações</option>${Object.entries(ST).map(([k, v]) => `<option value="${k}">${v[0]}</option>`).join('')}</select>
      <select id="rn" aria-label="Origem"><option value="">Todas as origens</option>${['lista', 'atlas', 'provavel', 'possivel'].map(k => `<option value="${k}">${esc(NIVL[k])}</option>`).join('')}<option value="sem">Sem empresa identificada (ANJ ou Atlas)</option></select>
      <select id="rk" aria-label="Meio"><option value="">Impressos e digitais</option><option value="i">Só jornais e revistas</option><option value="w">Só sites e nativos de plataforma</option><option value="d">Só rádios e TVs a verificar</option></select>
      <select id="ru" aria-label="Estado"><option value="">Todos os estados</option>${Object.keys(UFN).map(u => `<option>${u}</option>`).join('')}</select>
      <label class="chk"><input id="rg" type="checkbox"> Só ligados a grupos de rádio e TV</label></div>
      <ul class="lst" id="rl"></ul></section>
    <section class="case" id="rc"></section><section class="fm" id="rf"></section></div>`;
  ['rq', 'rs', 'rn', 'rk', 'ru', 'rg'].forEach(i => $(i).addEventListener('input', lista));
  $('rl').addEventListener('click', ev => { const b = ev.target.closest('button[data-id]'); if (b) abrirItem(b.dataset.id); });
  const db = S.db();
  if (db && !unsub) unsub = db.collection('revisoes').onSnapshot(snap => { NOTAS = {}; snap.docs.forEach(d => { if (d.id.startsWith('imp-')) NOTAS[d.id.slice(4)] = d.data(); }); resolveNomes().then(() => { if (cur && !dirty && Date.now() - ultimo > 3000) form(); }); }, () => {});
  topo(); lista(); abrirItem(cur && byB[cur] ? cur : L[0].b);
}
async function resolveNomes() {
  const U = S.user(); if (!U || !U.profiles) return;
  const ids = [...new Set(Object.values(NOTAS).flatMap(r => [r.revisor, ...(r.historico || []).map(h => h.revisor)]).filter(Boolean))];
  if (!ids.length) return; try { const ps = await U.profiles(ids); ids.forEach(i => nomes[i] = ps[i]?.name || 'Alguém'); } catch (e) {}
}
function topo() {
  if (!$('rvcnt')) return;
  const {fmt} = S.get(); const alvo = L.filter(i => i.niv0 !== 'possivel'), c = {pendente: 0, confirmado: 0, descartado: 0};
  alvo.forEach(i => c[status(i.b)]++);
  const extra = L.filter(i => i.niv0 === 'possivel' && status(i.b) !== 'pendente').length;
  $('rvcnt').textContent = `${fmt(alvo.length - c.pendente)} de ${fmt(alvo.length)} veículos publicados revisados${extra ? `; mais ${fmt(extra)} possíveis` : ''}`;
  $('rvprog').innerHTML = ['confirmado', 'descartado'].map(k => `<i style="width:${c[k] / alvo.length * 100}%;background:${ST[k][1]}"></i>`).join('');
  $('rvleg').innerHTML = Object.entries(ST).map(([k, v]) => `<span><i class="sw" style="background:${v[1]}"></i>${v[0]}: <b>${fmt(c[k])}</b></span>`).join('');
}
function lista() {
  const {esc, fmt, M, tc, NIVL} = S.get();
  const q = nrm($('rq').value.trim()), s = $('rs').value, n = $('rn').value, u = $('ru').value, g = $('rg').checked, kk = $('rk').value, web = i => ['site', 'nativo', 'webradio', 'emissora_dup'].includes(i.tipo);
  let r = L.filter(i => (!kk || (kk === 'd' ? i.tipo === 'emissora_dup' : (kk === 'w') === web(i))) && (!s || status(i.b) === s) && (!n || (n === 'sem' ? semEmp(i) : i.niv0 === n)) && (!u || (M[i.mun]?.uf || i.uf) === u) && (!g || i.g0 || pub(i.b).grupo) &&
    (!q || nrm(i.tit + ' ' + i.razao + ' ' + (pub(i.b).titulo || '') + ' ' + (M[i.mun]?.nome || '') + ' ' + i.socios.map(x => x[0]).join(' ')).includes(q)));
  if (q) { const nome = i => nrm(i.tit + ' ' + i.razao + ' ' + (pub(i.b).titulo || '')).includes(q) ? 0 : 1; r.sort((a, b) => nome(a) - nome(b)); }
  const tot = r.length; r = r.slice(0, 300);
  $('rqn').textContent = `${fmt(tot)} de ${fmt(L.length)}${tot > 300 ? ', mostrando 300' : ''}` + (q ? ' (primeiro os que têm o termo no nome)' : '');
  $('rl').innerHTML = r.map(i => `<li><button data-id="${esc(i.b)}" aria-current="${i.b === cur}"><i class="dot" style="background:${ST[status(i.b)][1]}"></i>
    <span class="nm">${esc(pub(i.b).titulo || (i.auto ? tc(i.razao) : i.tit))}</span><span class="ct">${esc(i.uf || '')}</span>
    <span class="sub">${esc(semEmp(i) ? (i.b.startsWith('ANJ') ? 'ANJ' : 'Atlas') + ', sem empresa' : NIVL[i.niv0])}${i.tipo === 'emissora_dup' ? ' · <b>rádio/TV a verificar</b>' : ''}${i.g0 ? ' · <b>ligado a grupo</b>' : ''}${M[i.mun] ? ' · ' + esc(M[i.mun].nome) : ''}</span></button></li>`).join('') || '<li class="own" style="padding:10px">Nada com esses filtros.</li>';
}
function abrirItem(b) {
  if (dirty && cur !== b) { if (!armado) { armado = true; msg('Há alterações não salvas. Clique de novo para sair sem salvar.', 'var(--red)'); setTimeout(() => armado = false, 6000); return; } armado = false; }
  cur = b; dirty = false; lista(); caso(); form();
  if (window.innerWidth < 700) $('rc').scrollIntoView({behavior: 'smooth'});
}
function caso() {
  const {esc, fmt, tc, M, G, GB, gname, NIVL, TIPI} = S.get(); const i = byB[cur], m = M[i.mun], pid = PJB[i.b] || {};
  const cnpj = /^\d{8}$/.test(i.cnpj) ? i.cnpj.replace(/^(\d{2})(\d{3})(\d{3})$/, '$1.$2.$3') : '';
  const gl = x => G[x] ? `<a href="#g-${esc(x)}">${esc(gname(G[x]))}</a> <span class="own">${esc(x)}</span>` : esc(GB[x]?.nome || x);
  const busca = encodeURIComponent(`${i.tit || i.razao} ${m ? m.nome : ''}`);
  $('rc').innerHTML = `<div class="own">${esc(NIVL[i.niv0])} · fontes: ${esc(i.fontes.join(', '))} · <a href="#j-${esc(i.b)}">ver no sítio</a></div>
    <h2 style="margin:4px 0 6px">${esc(i.auto ? tc(i.razao) : i.tit)}</h2>
    <p style="margin:2px 0">${i.razao ? `${esc(tc(i.razao))}${cnpj ? ` · CNPJ ${esc(cnpj)}` : ''}` : `<b style="color:var(--red)">Empresa não identificada.</b> Veículo da ${i.b.startsWith('ANJ') ? 'ANJ' : 'base do Atlas da Notícia'} cujo CNPJ não foi encontrado; registre nas notas o CNPJ, se achar.`}</p>
    <p class="own" style="margin:2px 0">${esc(TIPI[i.tipo])} · ${m ? esc(m.nome + ' (' + m.uf + ')') : esc(i.uf || 'sem município')}${i.nat ? ' · ' + esc(i.nat) : ''}${i.cap ? ' · capital social R$ ' + fmt(i.cap) : ''}${i.ativ ? ' · atividade ' + esc(i.ativ) : ''}</p>
    <p style="margin:8px 0">${i.site ? `<a href="${esc(i.site.startsWith('http') ? i.site : 'https://' + i.site)}" target="_blank" rel="noopener">Site do veículo</a> · ` : ''}<a href="https://www.google.com/search?q=${busca}" target="_blank" rel="noopener">Procurar na web</a>${cnpj ? ` · <a href="https://cnpj.biz/${esc(i.cnpj)}" target="_blank" rel="noopener">Ficha do CNPJ</a>` : ''}</p>
    ${i.g0 ? `<div class="alert" style="border-color:var(--ink);background:var(--soft)"><b>Ligação automática com grupo de rádio e TV:</b> ${gl(i.g0)}<div class="own" style="margin-top:4px">Por: ${esc(i.via.map(v => v === 'mesma empresa' ? 'a própria empresa tem emissora' : tc(v)).join('; '))}</div>${i.outros.length ? `<div class="own">Também tem sócio em comum com: ${i.outros.map(gl).join(', ')}</div>` : ''}</div>` : ''}
    <h3 style="margin:16px 0 8px">Sócios e dirigentes</h3>
    <ul class="soc">${i.socios.length ? i.socios.map(s => `<li>${pid[s[0]] ? `<a href="#p-${esc(pid[s[0]])}">${esc(tc(s[0]))}</a>` : esc(tc(s[0]))} <span class="own">${esc(s[1])}</span></li>`).join('') : '<li class="own">Sem sócios no cadastro</li>'}</ul>`;
}
function form() {
  const {esc, GB} = S.get(); const p = pub(cur), n = NOTAS[cur] || {}, i = byB[cur];
  draft = {status: p.status || 'pendente', titulo: p.titulo || '', grupo: p.grupo || '', notas: n.notas || ''};
  const hist = (n.historico || []).slice(-5).reverse();
  $('rf').innerHTML = `<h2>Decisão</h2>
    <div class="st" id="sts">${[['confirmado', 'Confirmar', 'O veículo e a empresa conferem'], ['descartado', 'Descartar', 'Não é veículo jornalístico ou a empresa está errada']].map(([k, a, b]) => `<button type="button" data-s="${k}">${a}<small>${b}</small></button>`).join('')}</div>
    <label class="l" for="ft">Título público</label><input id="ft" placeholder="${esc(i.tit || 'Ex.: Folha de Londrina')}">
    <label class="l" for="fg">Grupo de rádio e TV</label><input id="fg" list="rgl" placeholder="${i.g0 ? 'Automático: ' + esc(i.g0) : 'Código, ex.: G00046, ou nenhum'}"><datalist id="rgl"><option value="nenhum">Sem ligação com rádio ou TV</option>${Object.entries(GB).filter(([, g]) => g.emp > 1).slice(0, 3000).map(([id, g]) => `<option value="${esc(id)}">${esc(g.nome)}</option>`).join('')}</datalist>
    <p class="own" style="margin:4px 0 0">Deixe em branco para manter a ligação automática. Escreva <b>nenhum</b> para tirar a ligação.</p>
    <label class="l" for="fo">Notas e fontes (só para revisores)</label><textarea id="fo" placeholder="Como verificou, links, CNPJ encontrado"></textarea>
    <div class="btns" style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px"><button class="btn" id="fs" style="background:var(--ink);color:var(--bg)">Salvar</button><button class="btn" id="fsn">Salvar e próximo</button></div>
    <div class="msg" id="fmsg"></div>
    ${n.atualizado ? `<p class="own">Última decisão: ${esc(ST[p.status]?.[0] || p.status || '')}, por ${esc(nomes[n.revisor] || 'alguém')}, em ${esc(new Date(n.atualizado).toLocaleString('pt-BR'))}.</p>` : ''}
    ${hist.length > 1 ? `<ul class="own" style="padding-left:16px">${hist.map(h => `<li>${esc(new Date(h.quando).toLocaleString('pt-BR'))}: ${esc(ST[h.status]?.[0] || h.status)} (${esc(nomes[h.revisor] || 'alguém')})</li>`).join('')}</ul>` : ''}`;
  $('ft').value = draft.titulo; $('fg').value = draft.grupo; $('fo').value = draft.notas;
  [['ft', 'titulo'], ['fg', 'grupo'], ['fo', 'notas']].forEach(([id, k]) => $(id).addEventListener('input', () => { draft[k] = $(id).value; sujo(); }));
  $('sts').addEventListener('click', ev => { const b = ev.target.closest('button[data-s]'); if (!b) return; draft.status = draft.status === b.dataset.s ? 'pendente' : b.dataset.s; sujo(); pinta(); });
  $('fs').onclick = () => salvar(false); $('fsn').onclick = () => salvar(true);
  pinta();
}
function pinta() { document.querySelectorAll('#sts button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.s === draft.status))); }
const msg = (t, c) => { const m = $('fmsg'); if (m) { m.textContent = t; m.style.color = c || 'var(--mut)'; } };
function sujo() { dirty = true; msg('Alterações não salvas.'); }
async function salvar(prox) {
  if (saving) return;
  const gr = draft.grupo.trim();
  if (draft.status === 'pendente' && (draft.titulo.trim() || gr)) return msg('Escolha confirmar ou descartar antes de salvar.', 'var(--red)');
  if (gr && gr !== 'nenhum' && !S.get().GB[gr]) return msg('O código do grupo não existe.', 'var(--red)');
  const db = S.db(); if (!db) return msg('Sem acesso ao banco nesta visualização.', 'var(--red)');
  const agora = new Date().toISOString(), prev = NOTAS[cur] || {};
  const pubDoc = {status: draft.status, titulo: draft.titulo.trim(), grupo: gr, atualizado: agora};
  const notaDoc = {notas: draft.notas.trim(), revisor: me || '', atualizado: agora, status: draft.status,
    historico: [...(prev.historico || []), {status: draft.status, revisor: me || '', quando: agora}].slice(-20)};
  ultimo = Date.now(); saving = true; $('fs').disabled = $('fsn').disabled = true; msg('Salvando…');
  try {
    await db.collection('publicado').doc('imp-' + cur).set(pubDoc);
    await db.collection('revisoes').doc('imp-' + cur).set(notaDoc);
    ultimo = Date.now(); dirty = false; msg('Salvo. O sítio já mostra a decisão.', '#5b7a22'); topo(); lista();
    if (prox) proximo();
  } catch (e) {
    msg(e?.code === 'invalid_argument' ? 'Sem permissão para salvar.' : e?.code === 'quota_exceeded' ? 'O banco está cheio.' : 'Não foi possível salvar agora. Tente de novo.', 'var(--red)');
  } finally { saving = false; if ($('fs')) $('fs').disabled = $('fsn').disabled = false; }
}
function proximo() {
  const ids = [...document.querySelectorAll('#rl button[data-id]')].map(b => b.dataset.id), k = ids.indexOf(cur);
  const n = ids.slice(k + 1).find(id => status(id) === 'pendente') || ids[k + 1]; if (n) abrirItem(n);
}
window.REVIMP = {abrir, atualizar: () => { if (!L || !$('rl') || !$('rc') || !document.querySelector('[aria-label="O que revisar"]')) return; topo(); lista(); if (!dirty && Date.now() - ultimo > 3000) form(); }};
})();
