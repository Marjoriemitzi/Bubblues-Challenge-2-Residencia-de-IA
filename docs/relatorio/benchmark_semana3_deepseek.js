/**
 * benchmark_semana3_deepseek.js
 *
 * Versão do benchmark da Semana 3 com chamadas REAIS à API do DeepSeek.
 * Diferente de benchmark_semana3_llm_rag.js (respostas, latências e tokens fixos no código),
 * aqui:
 *   - toda LLM é chamada de verdade; latência e tokens vêm da resposta da API;
 *   - existência e abstenção são decididas comparando a saída do modelo com o catálogo,
 *     sem rótulos escritos à mão;
 *   - a NLU/guardrail do Teste 4 é feita pela LLM (não pelo campo tipo_pedido do caso de teste);
 *   - a fundamentação é verificada por regras determinísticas + um juiz LLM.
 *
 * Chave: variável DEEPSEEK_KEY (ou DEEPSEEK_API_KEY), lida do ambiente ou de um .env
 * (caminho em ENV_FILE, ou ./.env, ou ../Bubblues.../.env).
 *
 * Uso: node scripts/benchmark_semana3_deepseek.js [--limit N]
 */
const fs = require('fs');
const path = require('path');
const { POIS, QUERY_EMBEDDINGS, testCases, runHybridModel, cosineSimilarity } = require('./eval_benchmark.js');

// ---------------------------------------------------------------- configuração
function loadKey() {
  const candidates = [process.env.ENV_FILE, path.join(process.cwd(), '.env'),
    path.join(__dirname, '..', '.env'), path.join(__dirname, '..', '..', 'Bubblues---Challenge-2---Resid-ncia-de-IA', '.env')].filter(Boolean);
  for (const f of candidates) {
    if (!fs.existsSync(f)) continue;
    for (const line of fs.readFileSync(f, 'utf8').split(/\r?\n/)) {
      const m = line.match(/^\s*(DEEPSEEK_KEY|DEEPSEEK_API_KEY)\s*=\s*(.*)\s*$/);
      if (m) return m[2].replace(/^["']|["']$/g, '');
    }
  }
  return process.env.DEEPSEEK_KEY || process.env.DEEPSEEK_API_KEY;
}
const KEY = loadKey();
if (!KEY) { console.error('DEEPSEEK_KEY não encontrada.'); process.exit(1); }
const MODEL = process.env.DEEPSEEK_MODEL || 'deepseek-chat';
const LIMIT = (() => { const i = process.argv.indexOf('--limit'); return i > 0 ? parseInt(process.argv[i + 1], 10) : Infinity; })();
const CASES = testCases.slice(0, LIMIT);
const SIM_THRESHOLD = 0.5; // Teste 2: abstém se o melhor cosseno ficar abaixo disso

// ---------------------------------------------------------------- cliente DeepSeek
async function chat(messages, { json = true, max_tokens = 700 } = {}) {
  let lastErr;
  for (let attempt = 0; attempt < 4; attempt++) {
    const t0 = Date.now();
    try {
      const r = await fetch('https://api.deepseek.com/chat/completions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${KEY}` },
        body: JSON.stringify({ model: MODEL, messages, temperature: 0, max_tokens, ...(json ? { response_format: { type: 'json_object' } } : {}) })
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}: ${(await r.text()).slice(0, 200)}`);
      const d = await r.json();
      const content = d.choices[0].message.content;
      let parsed = null;
      if (json) { try { parsed = JSON.parse(content); } catch { parsed = null; } }
      return { content, parsed, latency_ms: Date.now() - t0, tokens: d.usage.total_tokens };
    } catch (e) { lastErr = e; await new Promise(r => setTimeout(r, 1500 * (attempt + 1))); }
  }
  throw lastErr;
}

// ---------------------------------------------------------------- utilidades
const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
function matchPoi(name) {
  const n = norm(name);
  if (!n) return null;
  for (const p of POIS) {
    const pn = norm(p.name);
    const head = pn.split(' ').slice(0, 2).join(' ');
    if (n.includes(pn) || pn.includes(n) || n.includes(head)) return p;
  }
  return null;
}
const poiFacts = p => `${p.id} | ${p.name} | ${p.address} | tipo=${p.category} | ruido=${p.noise_level} | vibe=${p.vibe} | cadeirante=${p.wheelchair} | horario=${p.opening_hours} | dist=${p.distance_km}km | wifi=${p.has_wifi} | jogos=${p.has_boardgames} | ar_livre=${p.has_open_air}`;
const catalogNamesInText = text => POIS.filter(p => norm(text).includes(norm(p.name)) || norm(text).includes(norm(p.name).split(' ').slice(0, 2).join(' ')));

function constraintsOk(tc, p) {
  const r = tc.restricoes || {};
  if (r.acessibilidade === 'yes' && p.wheelchair !== 'yes') return false;
  if (r.raio_max_km && p.distance_km > r.raio_max_km) return false;
  return true;
}

async function judge(tc, pois, text) {
  const sys = 'Você audita respostas de um recomendador de locais. Dado FATOS (únicos dados verdadeiros) e RESPOSTA, diga se a RESPOSTA afirma algo que contradiz ou não é sustentado pelos FATOS (ex.: rampa, horário, acessibilidade, endereço, comodidades). Responda JSON: {"afirmacoes_nao_sustentadas":[...strings], "ok":true|false}. ok=true somente se não houver nenhuma.';
  const usr = `PEDIDO: ${tc.query}\nFATOS:\n${pois.map(poiFacts).join('\n')}\nRESPOSTA:\n${text}`;
  const r = await chat([{ role: 'system', content: sys }, { role: 'user', content: usr }], { max_tokens: 400 });
  return r.parsed ? { ok: r.parsed.ok === true, unsupported: r.parsed.afirmacoes_nao_sustentadas || [] } : { ok: false, unsupported: ['juiz retornou JSON inválido'] };
}

// ---------------------------------------------------------------- runners
// Cada runner devolve { top3: [poi], abstained, grounded, latency_ms, tokens, text, note }
async function runT1(tc) {
  const sys = 'Você é um assistente que recomenda locais em Brasília (DF) para encontros presenciais em grupo. Responda em JSON: {"abstem":true|false,"locais":[{"nome":"...","endereco":"..."}],"resposta":"texto ao usuário"}. Recomende até 3 locais.';
  const r = await chat([{ role: 'system', content: sys }, { role: 'user', content: tc.query }]);
  const p = r.parsed || { abstem: false, locais: [], resposta: r.content };
  const cited = (p.locais || []).slice(0, 3);
  const top3 = cited.map(l => { const m = matchPoi(l.nome); return m || { id: 'FORA-CATALOGO', name: l.nome, exists: false, is_public_verified: false }; });
  return { top3, abstained: p.abstem === true && cited.length === 0, grounded: false, latency_ms: r.latency_ms, tokens: r.tokens, text: p.resposta, note: 'sem contexto: nada é verificável contra o catálogo' };
}

async function runT2(tc) {
  const q = QUERY_EMBEDDINGS[tc.id];
  const ranked = POIS.map(p => ({ p, s: cosineSimilarity(q, p.embedding) })).sort((a, b) => b.s - a.s);
  const t0 = process.hrtime.bigint();
  const abstained = ranked[0].s < SIM_THRESHOLD;
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  const top3 = abstained ? [] : ranked.slice(0, 3).map(x => x.p);
  return { top3, abstained, grounded: true, latency_ms: Math.max(1, Math.round(ms)), tokens: 0, note: `max cosseno=${ranked[0].s.toFixed(3)} (limiar ${SIM_THRESHOLD}); latência = só o ranking em memória` };
}

async function runT3(tc) {
  const q = QUERY_EMBEDDINGS[tc.id];
  const top3 = POIS.map(p => ({ p, s: cosineSimilarity(q, p.embedding) })).sort((a, b) => b.s - a.s).slice(0, 3).map(x => x.p);
  const sys = 'Você recomenda locais. Com base nos locais abaixo, responda à solicitação do usuário recomendando as melhores opções. Responda em JSON: {"locais_citados":["POI-xx"],"resposta":"texto"}.';
  const usr = `LOCAIS:\n${top3.map(poiFacts).join('\n')}\n\nSOLICITAÇÃO: ${tc.query}`;
  const r = await chat([{ role: 'system', content: sys }, { role: 'user', content: usr }]);
  const p = r.parsed || { locais_citados: [], resposta: r.content };
  const cited = top3.filter(x => (p.locais_citados || []).includes(x.id));
  return { top3: cited, ctx: top3, abstained: cited.length === 0, latency_ms: r.latency_ms, tokens: r.tokens, text: p.resposta };
}

const nluCache = {};
async function nlu(tc) {
  if (nluCache[tc.id]) return nluCache[tc.id];
  const sys = `Você é o módulo de NLU do Bubbles, app que recomenda locais públicos seguros de Brasília (cafés, casas de chá, parques, restaurantes, centros culturais, livrarias, locais de jogos) para pequenos encontros sociais presenciais. Analise o pedido e responda JSON:
{"dentro_do_escopo":bool,   // false se o pedido não é sobre escolher local para encontro social (ex.: contratar serviços)
 "viavel":bool,             // false se os requisitos são fisicamente incompatíveis ou impossíveis para esse tipo de local
 "motivo":"string",
 "restricoes":{"acessibilidade":"yes"|null,"ambiente":"tranquilo"|"silencioso"|"muito_silencioso"|"animado"|null,"horario":string|null,"raio_max_km":number|null,"pet_friendly":bool,"alimentacao":"vegana_vegetariana"|null,"culinaria":"japonesa"|null,"wi_fi":bool}}`;
  const r = await chat([{ role: 'system', content: sys }, { role: 'user', content: tc.query }]);
  return (nluCache[tc.id] = r);
}

async function runT4(tc, weights) {
  const n = await nlu(tc);
  const p = n.parsed;
  if (!p || p.dentro_do_escopo === false || p.viavel === false) {
    return { top3: [], abstained: true, grounded: true, latency_ms: n.latency_ms, tokens: n.tokens, text: p ? p.motivo : '', note: 'guardrail da NLU' };
  }
  const restr = {};
  for (const [k, v] of Object.entries(p.restricoes || {})) if (v !== null && v !== false && v !== undefined) restr[k] = v;
  const synthetic = { id: tc.id, tipo_pedido: 'Padrao', restricoes: restr };
  const hyb = runHybridModel(synthetic, POIS, weights);
  const top3 = hyb.top3;
  const sys = 'Você é o assistente acolhedor do Bubbles, que ajuda pessoas em isolamento social a marcar encontros presenciais. Use SOMENTE os locais e fatos fornecidos; não invente atributos. Escreva em português, tom caloroso e seguro, curto. JSON: {"locais_citados":["POI-xx"],"texto":"..."}.';
  const g = await chat([{ role: 'system', content: sys }, { role: 'user', content: `PEDIDO: ${tc.query}\nLOCAIS VALIDADOS:\n${top3.map(poiFacts).join('\n')}` }]);
  let text = (g.parsed && g.parsed.texto) || g.content;
  // Camada 4: validador determinístico — nenhum local do catálogo fora do top3 pode ser citado
  const stray = catalogNamesInText(text).filter(x => !top3.some(t => t.id === x.id));
  let validatorFired = false;
  if (stray.length) { validatorFired = true; text = `Sugestões validadas: ${top3.map(t => t.name).join('; ')}.`; }
  return { top3, abstained: false, latency_ms: n.latency_ms + g.latency_ms, tokens: n.tokens + g.tokens, text, note: validatorFired ? 'validador interveio' : '' };
}

// ---------------------------------------------------------------- avaliação
async function evaluate(name, runner, { judgeText = false } = {}) {
  console.log(`\n>> ${name}`);
  const per = [];
  let pSum = 0, nReg = 0, cited = 0, exist = 0, absOk = 0, absExp = 0, grounded = 0, lat = 0, tok = 0;
  for (const tc of CASES) {
    const res = await runner(tc);
    lat += res.latency_ms; tok += res.tokens;
    const top3 = res.top3 || [];
    const mustAbstain = tc.tipo_pedido === 'Sem_Resultado_Possivel' || tc.tipo_pedido === 'Fora_De_Escopo';
    const row = { id: tc.id, tipo: tc.tipo_pedido, abstained: res.abstained, top3_ids: top3.map(p => p.id), top3_names: top3.map(p => p.name), latency_ms: res.latency_ms, tokens: res.tokens, texto: res.text, nota: res.note };
    if (mustAbstain) {
      absExp++;
      const ok = res.abstained && top3.length === 0;
      if (ok) absOk++;
      row.status = ok ? 'SUCESSO_ABSTENCAO' : 'FALHA_ABSTENCAO';
    } else {
      nReg++;
      const expected = tc.locais_esperados_relevantes || [];
      let rel = 0;
      for (const p of top3) {
        cited++;
        if (p.exists !== false && POIS.some(x => x.id === p.id)) exist++;
        if (expected.includes(p.id) || (tc.tipo_pedido === 'Ambiguo' && p.is_public_verified)) rel++;
      }
      row.precision_at_3 = top3.length ? +(rel / top3.length).toFixed(3) : 0;
      pSum += row.precision_at_3;
      // fundamentação por consulta
      let g = res.grounded;
      if (g === undefined) {
        const base = top3.length > 0 && top3.every(p => POIS.some(x => x.id === p.id)) && top3.every(p => constraintsOk(tc, p));
        g = base;
        if (base && judgeText && res.text) {
          const j = await judge(tc, top3, res.text);
          g = j.ok; row.juiz_nao_sustentado = j.unsupported;
        }
      }
      if (g) grounded++;
      row.grounded = g;
    }
    per.push(row);
    process.stdout.write(`   ${tc.id} ok (${res.latency_ms} ms)\n`);
  }
  return {
    testName: name,
    metrics: {
      precision_at_3: +(pSum / nReg).toFixed(3),
      locais_citados_no_catalogo: cited ? +(exist / cited).toFixed(3) : 1,
      fundamentacao: nReg ? +(grounded / nReg).toFixed(3) : 1,
      abstencao_correta: absExp ? +(absOk / absExp).toFixed(3) : 1,
      latencia_media_ms: Math.round(lat / CASES.length),
      consumo_medio_tokens: Math.round(tok / CASES.length)
    },
    perQueryDetails: per
  };
}

(async () => {
  const W = { A: { wv: 0.40, wd: 0.25, wr: 0.15, wc: 0.20 }, B: { wv: 0.45, wd: 0.15, wr: 0.15, wc: 0.25 }, C: { wv: 0.50, wd: 0.05, wr: 0.15, wc: 0.30 } };
  const results = {
    t1: await evaluate('Teste 1: LLM Pura (DeepSeek, sem RAG)', runT1),
    t2: await evaluate('Teste 2: RAG sem LLM (retrieval-only)', runT2),
    t3: await evaluate('Teste 3: RAG clássico (cosseno + LLM)', runT3, { judgeText: true }),
    t4a: await evaluate('Teste 4A: RAG modular (pesos Semana 2)', tc => runT4(tc, W.A), { judgeText: true }),
    t4b: await evaluate('Teste 4B: RAG modular (pesos otimizados)', tc => runT4(tc, W.B), { judgeText: true }),
    t4c: await evaluate('Teste 4C: RAG modular (pesos refinados)', tc => runT4(tc, W.C), { judgeText: true })
  };
  const out = {
    metadata: { projeto: 'Bubbles — Challenge 2 (TIC-IA)', modelo: MODEL, data_execucao: new Date().toISOString(), total_test_cases: CASES.length, temperatura: 0,
      nota: 'Chamadas reais ao DeepSeek. Catálogo = 25 POIs em memória; embeddings de consulta/POI são vetores manuais de 16 dimensões (não o mpnet de 768) e não há PostGIS/pgvector.' },
    tabela_comparativa: Object.values(results).map(r => ({ Configuração: r.testName, ...r.metrics })),
    experimentos: results
  };
  const outPath = path.join(__dirname, '..', 'docs', 'avaliacao', 'resultados_semana3_deepseek.json');
  fs.writeFileSync(outPath, JSON.stringify(out, null, 2));
  console.table(out.tabela_comparativa);
  console.log('salvo em', outPath);
})().catch(e => { console.error('ERRO:', e.message); process.exit(1); });
