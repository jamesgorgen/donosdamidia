/* Servidor do Donos da Mídia no Cloudflare.
   revisao.donosdamidia.tec.br  → área da equipe (protegida pelo Cloudflare Access): sítio completo + leitura e gravação das decisões.
   api.donosdamidia.tec.br      → aberto: só leitura das decisões publicadas e dos indícios já confirmados, para o sítio público. */

const COLECOES = new Set(['publicado', 'revisoes']);
const LIMITE = 64 * 1024; // tamanho máximo de um documento

const json = (d, status = 200, extra = {}) => new Response(JSON.stringify(d), {status, headers: {'Content-Type': 'application/json; charset=utf-8', ...extra}});
const CORS = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, OPTIONS', 'Cache-Control': 'public, max-age=30'};

/* ---------- identidade: token do Cloudflare Access ---------- */
let certs = null, certsEm = 0;
const b64u = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(s.length / 4) * 4, '=')), c => c.charCodeAt(0));
async function quem(req, env) {
  if (env.TESTE === '1' && req.headers.get('x-email')) return req.headers.get('x-email'); // só no teste local
  const tok = req.headers.get('Cf-Access-Jwt-Assertion');
  if (!tok || !env.ACCESS_TEAM || !env.ACCESS_AUD) return null;
  const [h, p, s] = tok.split('.'); if (!s) return null;
  const head = JSON.parse(new TextDecoder().decode(b64u(h))), pay = JSON.parse(new TextDecoder().decode(b64u(p)));
  if (!certs || Date.now() - certsEm > 3600e3) {
    certs = (await (await fetch(`https://${env.ACCESS_TEAM}/cdn-cgi/access/certs`)).json()).keys; certsEm = Date.now();
  }
  const jwk = certs.find(k => k.kid === head.kid); if (!jwk) return null;
  const key = await crypto.subtle.importKey('jwk', jwk, {name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256'}, false, ['verify']);
  const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64u(s), new TextEncoder().encode(h + '.' + p));
  const aud = Array.isArray(pay.aud) ? pay.aud : [pay.aud];
  if (!ok || !aud.includes(env.ACCESS_AUD) || pay.exp * 1000 < Date.now()) return null;
  return pay.email || null;
}

/* ---------- banco ---------- */
async function lista(env, col) {
  const {results} = await env.DB.prepare('SELECT id, data FROM docs WHERE col = ?').bind(col).all();
  const o = {}; results.forEach(r => o[r.id] = JSON.parse(r.data)); return o;
}
async function indiciosConfirmados(env, req) {
  const pol = await (await env.ASSETS.fetch(new URL('/data/politicos.json', req.url))).json();
  const pub = await lista(env, 'publicado');
  const st = {}; Object.values(pub).forEach(d => Object.entries(d.indicios || {}).forEach(([k, v]) => st[k] = v));
  return pol.indicios.map(p => ({...p, itens: p.itens.filter(i => st[i.k] === 'confirmado')})).filter(p => p.itens.length);
}

export default {
  async fetch(req, env) {
    const r = await atender(req, env);
    const h = new Headers(r.headers); h.set('X-Robots-Tag', 'noindex, nofollow'); // área da equipe e API nunca entram em buscadores
    return new Response(r.body, {status: r.status, statusText: r.statusText, headers: h});
  }
};

async function atender(req, env) {
    const url = new URL(req.url), publico = url.hostname.startsWith('api.') || (env.TESTE === '1' && req.headers.get('x-host') === 'api');
    const partes = url.pathname.split('/').filter(Boolean);

    if (publico) {
      if (req.method === 'OPTIONS') return new Response(null, {headers: CORS});
      if (req.method !== 'GET') return json({erro: 'somente leitura'}, 405, CORS);
      if (url.pathname === '/api/publicado') return json(await lista(env, 'publicado'), 200, CORS);
      if (url.pathname === '/api/indicios') return json(await indiciosConfirmados(env, req), 200, CORS);
      return json({erro: 'não encontrado'}, 404, CORS);
    }

    // área da equipe: o Cloudflare Access já barrou quem não está na lista; aqui confirmamos o token.
    if (partes[0] === 'api') {
      const email = await quem(req, env);
      if (!email) return json({erro: 'não autorizado'}, 401);
      if (partes[1] === 'eu') return json({email});
      const col = partes[1];
      if (!COLECOES.has(col)) return json({erro: 'coleção inválida'}, 404);
      if (req.method === 'GET' && partes.length === 2) return json(await lista(env, col));
      if (req.method === 'PUT' && partes.length === 3) {
        const corpo = await req.text();
        if (corpo.length > LIMITE) return json({erro: 'documento grande demais'}, 413);
        let d; try { d = JSON.parse(corpo); } catch (e) { return json({erro: 'JSON inválido'}, 400); }
        if (col === 'revisoes') { d.revisor = email; (d.historico || []).forEach(h => { if (!h.revisor || h.revisor === '') h.revisor = email; }); }
        const id = decodeURIComponent(partes[2]);
        await env.DB.prepare('INSERT OR REPLACE INTO docs (col, id, data, atualizado, autor) VALUES (?, ?, ?, ?, ?)').bind(col, id, JSON.stringify(d), new Date().toISOString(), email).run();
        return json({ok: true});
      }
      return json({erro: 'método não permitido'}, 405);
    }
    return env.ASSETS.fetch(req);
}
