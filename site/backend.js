/* Ligação do sítio com o banco de decisões no Cloudflare, usada quando o sítio roda fora do Claude.
   - Na versão pública (donosdamidia.tec.br): só lê as decisões publicadas, de api.donosdamidia.tec.br.
   - Na área da equipe (revisao.donosdamidia.tec.br, protegida pelo Cloudflare Access): lê e grava.
   Imita a interface window.claude.use('db' | 'user') que o sítio já usa. */
(() => {
  const host = location.hostname;
  if (window.claude || !/donosdamidia\.tec\.br$/.test(host)) return; // dentro do Claude, o próprio Claude fornece o banco
  const equipe = host.startsWith('revisao.');
  const API = equipe ? '' : (/donosdamidia\.tec\.br$/.test(host) ? 'https://api.donosdamidia.tec.br' : '');
  window.DM_PUBLICO = !equipe && /donosdamidia\.tec\.br$/.test(host);
  window.DM_API = API;
  const INTERVALO = equipe ? 15000 : 60000;
  const erro = (code) => Object.assign(new Error(code), {code});
  const ler = async c => { const r = await fetch(`${API}/api/${c}`, {credentials: equipe ? 'same-origin' : 'omit', cache: 'no-store'}); if (!r.ok) throw erro(r.status === 401 || r.status === 403 ? 'invalid_argument' : 'unavailable'); return r.json(); };
  const snap = docs => ({docs: Object.entries(docs).map(([id, d]) => ({id, data: () => d})), size: Object.keys(docs).length, metadata: {fromCache: false}});
  const ouvintes = {};
  const avisar = async c => { try { const d = await ler(c); (ouvintes[c] || []).forEach(o => o.ok(snap(d))); } catch (e) { (ouvintes[c] || []).forEach(o => o.err && o.err(e)); } };
  const db = {
    collection: c => ({
      onSnapshot(ok, err) {
        const o = {ok, err}; (ouvintes[c] ||= []).push(o);
        if (!o.t) { avisar(c); o.t = setInterval(() => { if (!document.hidden) avisar(c); }, INTERVALO); }
        return () => { clearInterval(o.t); ouvintes[c] = (ouvintes[c] || []).filter(x => x !== o); };
      },
      doc: id => ({
        async set(data) {
          if (!equipe) throw erro('invalid_argument');
          const r = await fetch(`/api/${c}/${encodeURIComponent(id)}`, {method: 'PUT', headers: {'Content-Type': 'application/json'}, credentials: 'same-origin', body: JSON.stringify(data)});
          if (!r.ok) throw erro(r.status === 401 || r.status === 403 ? 'invalid_argument' : r.status === 413 ? 'quota_exceeded' : 'unavailable');
          avisar(c);
        }
      })
    })
  };
  let eu = null;
  const quem = async () => { if (!equipe) return null; if (eu !== null) return eu; try { const r = await fetch('/api/eu', {credentials: 'same-origin'}); eu = r.ok ? (await r.json()).email || '' : ''; } catch (e) { eu = ''; } return eu; };
  const user = {
    can: async () => !!(await quem()),
    canEdit: async () => !!(await quem()),
    id: async () => (await quem()) || '',
    profiles: async ids => Object.fromEntries(ids.map(i => [i, {name: String(i).split('@')[0]}]))
  };
  window.claude = {use: async n => n === 'db' ? db : n === 'user' ? user : null};
})();
