// Tempos da ADR 0005: a nuvem de 10.000 pontos da tela de Monte Carlo (cor pelo Sharpe, tooltip por
// ponto) desenhada de três jeitos:
//   - ECharts com `renderer: "canvas"` (a decisão; `frontend/src/hooks/useECharts.ts`), e a mesma
//     coisa com `visualMap.hoverLink = false` (a barra do Sharpe deixa de marcar o valor do ponto
//     sob o mouse), para separar o custo do hover que vem dessa opção;
//   - ECharts com `renderer: "svg"` (mesma biblioteca, um nó do DOM por ponto);
//   - Recharts 2.15 com React 18 (Opção B: a biblioteca do frontend do Coletor da Sprint 1), com um
//     `<Cell fill>` por ponto, que é o jeito do Recharts colorir por valor.
//
// Dados: a nuvem real do `POST /monte-carlo` (carteira oficial, pesos iguais nas 8 séries simuláveis,
// n = 10.000, ±5 p.p., piso de 10%, semente 42). Mede no Chrome headless, por CDP:
//   1. primeiro desenho: de `setOption` (ECharts, até o evento `finished`) ou de `flushSync(render)`
//      (Recharts) até o frame seguinte pintado;
//   2. hover: tempo médio de um movimento real do mouse (`Input.dispatchMouseEvent`) sobre um ponto da
//      nuvem, um de cada vez, com o tooltip ligado. A linha "página vazia" é o custo do próprio CDP:
//      o que passa dela é a biblioteca. Também conta as tarefas longas (> 50 ms) da thread principal;
//   3. recolorir: no ECharts, arrastar a alça da escala do Sharpe (`selectDataRange`, o `visualMap` com
//      `calculable`); no Recharts, renderizar de novo com outras cores por ponto.
// Cada medida é a mediana de RODADAS instâncias novas.
//
// Uso (na pasta do artefato, com a API no ar em :8000):
//   node docs/evidence/render_adr0005.mjs [--api http://127.0.0.1:8000] [--rodadas 3] [--recharts-dir DIR]
// `--recharts-dir` é um `node_modules` com react@18, react-dom@18, prop-types e recharts@2 (por padrão,
// o do frontend do Coletor da Sprint 1, depois de `npm install` lá; ou uma pasta com
// `npm i react@18.3.1 react-dom@18.3.1 recharts@2.15.0`). Sem ele, as linhas do Recharts não rodam.
// Os tempos dependem da máquina; os da ADR são os desta saída na máquina de desenvolvimento.

import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const AQUI = dirname(fileURLToPath(import.meta.url));
const ARTEFATO = resolve(AQUI, "..", "..");
const ECHARTS = join(ARTEFATO, "frontend", "node_modules", "echarts", "dist", "echarts.min.js");
const COLETOR = resolve(ARTEFATO, "..", "..", "..", "Sprint 01", "Artefatos", "Coletor e Processador de Dados de Mercado", "frontend", "node_modules");
const CHROME = process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const arg = (nome, padrao) => { const i = process.argv.indexOf(nome); return i > 0 ? process.argv[i + 1] : padrao; };
const API = arg("--api", "http://127.0.0.1:8000");
const RODADAS = Number(arg("--rodadas", 3));
const RECHARTS_DIR = arg("--recharts-dir", COLETOR);
const HOVERS = 60;
const PORTA = 9357;
const SERIES = ["CDI", "IMA-B5", "IMA-B", "IMA-B5+", "IBOV", "S&P BRL", "BTG ALPHA", "BRL"];

const UMD = {
  react: join(RECHARTS_DIR, "react", "umd", "react.production.min.js"),
  propTypes: join(RECHARTS_DIR, "prop-types", "prop-types.min.js"), // o UMD do Recharts pede o global PropTypes
  reactDom: join(RECHARTS_DIR, "react-dom", "umd", "react-dom.production.min.js"),
  recharts: join(RECHARTS_DIR, "recharts", "umd", "Recharts.js"),
};
const TEM_RECHARTS = Object.values(UMD).every((p) => existsSync(p));
if (!existsSync(ECHARTS)) throw new Error(`echarts.min.js não encontrado em ${ECHARTS} (rode npm install em frontend/)`);

// ---- nuvem real da API
const resposta = await fetch(`${API}/monte-carlo`, {
  method: "POST", headers: { "content-type": "application/json" },
  body: JSON.stringify({ pesos: Object.fromEntries(SERIES.map((s) => [s, 1 / SERIES.length])) }),
});
if (!resposta.ok) throw new Error(`API ${API} respondeu ${resposta.status}`);
const r = await resposta.json();
const nuvem = r.nuvem.retorno.map((ret, i) => [r.nuvem.volatilidade[i], ret, r.nuvem.sharpe[i]]);
console.log(`nuvem da API: ${nuvem.length} pontos (tempo_ms do motor ${r.tempo_ms.toFixed(1)} ms)`);

// ---- página mínima: a série, o visualMap e o tooltip do NuvemChart.tsx; o equivalente em Recharts
const dir = mkdtempSync(join(tmpdir(), "render_adr0005-"));
const script = (p) => `<script src="${pathToFileURL(p).href}"></script>`;
const html = `<!doctype html><html><head><meta charset="utf-8">
${script(ECHARTS)}
${TEM_RECHARTS ? script(UMD.react) + script(UMD.propTypes) + script(UMD.reactDom) + script(UMD.recharts) : ""}
<style>body{margin:0;font-family:Inter,system-ui,sans-serif} #g{width:960px;height:560px}</style></head>
<body><div id="g"></div><script>
window.NUVEM = ${JSON.stringify(nuvem)};
window.ESCALA = ["#A9C7E8", "#6BAAFF", "#2B74DF", "#10408D", "#001E61"];
const frame = () => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
const finished = (chart) => new Promise((ok) => chart.on("finished", function f() { chart.off("finished", f); ok(); }));
function faixaSharpe(dados) {
  let sMin = Infinity, sMax = -Infinity;
  for (const p of dados) { if (p[2] < sMin) sMin = p[2]; if (p[2] > sMax) sMax = p[2]; }
  return [sMin, sMax];
}
// tarefas longas (> 50 ms) da thread principal durante o hover
window.longas = { n: 0, ms: 0 };
new PerformanceObserver((lista) => { for (const e of lista.getEntries()) { window.longas.n++; window.longas.ms += e.duration; } }).observe({ entryTypes: ["longtask"] });
window.zerarLongas = () => { window.longas = { n: 0, ms: 0 }; return true; };

function opcao(dados) {
  const [sMin, sMax] = faixaSharpe(dados);
  return {
    animation: false,
    grid: { left: 64, right: 96, top: 56, bottom: 52 },
    tooltip: { trigger: "item", confine: true, formatter: (p) => "Variação nº " + (p.dataIndex + 1) + "<br/>Sharpe " + p.value[2].toFixed(2) },
    xAxis: { type: "value", min: 0, boundaryGap: [0, "3%"] },
    yAxis: { type: "value", scale: true, boundaryGap: ["3%", "3%"] },
    visualMap: [{ type: "continuous", seriesIndex: 0, dimension: 2, min: sMin, max: sMax, calculable: true, realtime: true,
      inRange: { color: window.ESCALA }, outOfRange: { color: "#E6E7EA" }, orient: "vertical", right: 8, top: 60, itemWidth: 12, itemHeight: 200 }],
    series: [{ id: "nuvem", type: "scatter", data: dados, symbolSize: 4, large: true, largeThreshold: 20000, progressive: 0,
      itemStyle: { opacity: 0.65, color: "#2B74DF" }, emphasis: { scale: 2.2, itemStyle: { opacity: 1, borderColor: "#05132A", borderWidth: 1 } }, z: 2 }],
  };
}
window.alvos = [];
window.prepararECharts = async function (renderer, n, hovers, semHoverLink) {
  const el = document.getElementById("g");
  const dados = window.NUVEM.slice(0, n);
  const chart = echarts.init(el, undefined, { renderer });
  window.atual = { tipo: "echarts", chart };
  const o = opcao(dados);
  // a barra do Sharpe deixa de reagir ao hover (padrão do ECharts: hoverLink = true, que a cada
  // movimento redesenha a série para marcar o valor do ponto na barra)
  if (semHoverLink) o.visualMap[0].hoverLink = false;
  const t0 = performance.now();
  const p = finished(chart);
  chart.setOption(o);
  await p; await frame();
  const render = performance.now() - t0;
  window.alvos = [];
  for (let i = 0; i < hovers; i++) {
    const k = Math.floor((i / hovers) * dados.length);
    const [x, y] = chart.convertToPixel({ seriesIndex: 0 }, [dados[k][0], dados[k][1]]);
    window.alvos.push([x, y]);
  }
  return { render, nos: renderer === "svg" ? el.querySelectorAll("svg *").length : el.querySelectorAll("canvas").length };
};
window.recolorirECharts = async function () {
  const { chart } = window.atual;
  const t1 = performance.now();
  const p = finished(chart);
  const o = chart.getOption().visualMap[0];
  chart.dispatchAction({ type: "selectDataRange", visualMapIndex: 0, selected: [o.min + (o.max - o.min) * 0.5, o.max] });
  await p; await frame();
  return performance.now() - t1;
};
window.descartar = function () {
  const a = window.atual;
  if (a?.tipo === "echarts") a.chart.dispose();
  if (a?.tipo === "recharts") a.root.unmount();
  window.atual = null;
  document.getElementById("g").innerHTML = "";
  return true;
};
${TEM_RECHARTS ? `
const { ScatterChart, Scatter, XAxis, YAxis, Tooltip, Cell } = Recharts;
const h = React.createElement;
function corDoSharpe(s, sMin, sMax, desloc) {
  const t = Math.min(1, Math.max(0, (s - sMin) / (sMax - sMin) + desloc));
  const i = Math.min(window.ESCALA.length - 2, Math.floor(t * (window.ESCALA.length - 1)));
  const f = t * (window.ESCALA.length - 1) - i;
  const c = (hex) => [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16));
  const [a, b] = [c(window.ESCALA[i]), c(window.ESCALA[i + 1])];
  return "rgb(" + a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",") + ")";
}
function grafico(dados, sMin, sMax, desloc) {
  return h(ScatterChart, { width: 960, height: 560, margin: { top: 56, right: 96, bottom: 52, left: 64 } },
    h(XAxis, { type: "number", dataKey: "x", domain: [0, "auto"] }),
    h(YAxis, { type: "number", dataKey: "y", domain: ["auto", "auto"] }),
    h(Tooltip, { isAnimationActive: false, cursor: false, formatter: (v) => v.toFixed(4) }),
    h(Scatter, { data: dados, isAnimationActive: false, fill: "#2B74DF", fillOpacity: 0.65 },
      dados.map((d, i) => h(Cell, { key: i, fill: corDoSharpe(d.s, sMin, sMax, desloc) }))));
}
window.prepararRecharts = async function (n, hovers) {
  const el = document.getElementById("g");
  const bruto = window.NUVEM.slice(0, n);
  const [sMin, sMax] = faixaSharpe(bruto);
  const dados = bruto.map((p) => ({ x: p[0], y: p[1], s: p[2] }));
  const root = ReactDOM.createRoot(el);
  window.atual = { tipo: "recharts", root, dados, sMin, sMax };
  const t0 = performance.now();
  ReactDOM.flushSync(() => root.render(grafico(dados, sMin, sMax, 0)));
  await frame();
  const render = performance.now() - t0;
  const simbolos = el.querySelectorAll(".recharts-scatter-symbol, .recharts-symbols");
  window.alvos = [];
  for (let i = 0; i < hovers; i++) {
    const k = Math.floor((i / hovers) * simbolos.length);
    const b = simbolos[k].getBoundingClientRect();
    window.alvos.push([b.left + b.width / 2, b.top + b.height / 2]);
  }
  return { render, nos: el.querySelectorAll("svg *").length };
};
window.recolorirRecharts = async function () {
  const { root, dados, sMin, sMax } = window.atual;
  const t1 = performance.now();
  ReactDOM.flushSync(() => root.render(grafico(dados, sMin, sMax, 0.5)));
  await frame();
  return performance.now() - t1;
};` : ""}
</script></body></html>`;
const pagina = join(dir, "nuvem.html");
writeFileSync(pagina, html);

// ---- Chrome headless por CDP
// CHROME_FLAGS acrescenta flags (ex.: "--enable-gpu --ignore-gpu-blocklist"); --headed abre a janela de verdade
const FLAGS_EXTRA = (process.env.CHROME_FLAGS ?? "").split(" ").filter(Boolean);
const HEADED = process.argv.includes("--headed");
const proc = spawn(CHROME, [...(HEADED ? [] : ["--headless=new"]), `--remote-debugging-port=${PORTA}`, `--user-data-dir=${join(dir, "perfil")}`,
  "--window-size=1200,800", "--no-first-run", "--no-default-browser-check", "--allow-file-access-from-files", ...FLAGS_EXTRA, "about:blank"]);
const dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));
let alvo;
for (let i = 0; i < 80 && !alvo; i++) {
  try { alvo = (await (await fetch(`http://127.0.0.1:${PORTA}/json/list`)).json()).find((t) => t.type === "page"); } catch {}
  if (!alvo) await dormir(250);
}
if (!alvo) throw new Error("Chrome não abriu a porta de depuração");
const ws = new WebSocket(alvo.webSocketDebuggerUrl);
await new Promise((ok) => ws.addEventListener("open", ok));
let id = 0; const pend = new Map();
ws.addEventListener("message", (ev) => { const m = JSON.parse(ev.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } });
const cmd = (method, params = {}) => new Promise((ok) => { const i = ++id; pend.set(i, ok); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async (expression) => {
  const m = await cmd("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (m.result?.exceptionDetails) throw new Error(JSON.stringify(m.result.exceptionDetails));
  return m.result?.result?.value;
};
await cmd("Page.enable"); await cmd("Runtime.enable");
await cmd("Page.navigate", { url: pathToFileURL(pagina).href });
for (let i = 0; i < 80 && !(await js("typeof echarts !== 'undefined' && Array.isArray(window.NUVEM)")); i++) await dormir(250);
console.log("echarts", await js("echarts.version"), TEM_RECHARTS ? `· react ${await js("React.version")} · recharts (umd de ${RECHARTS_DIR})` : "· sem Recharts (passe --recharts-dir)", "·", await js("navigator.userAgent.match(/Chrome\\/[\\d.]+/)[0]"), HEADED ? "(janela)" : "(headless)");
console.log("GPU (renderer WebGL):", await js("(() => { const gl = document.createElement('canvas').getContext('webgl'); const d = gl && gl.getExtension('WEBGL_debug_renderer_info'); return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'sem WebGL'; })()"));

/** Movimentos reais do mouse, um de cada vez (sem coalescer), sobre `window.alvos`; ms por movimento. */
async function hover() {
  const alvos = await js("window.alvos");
  await js("window.zerarLongas()");
  const t0 = performance.now();
  for (const [x, y] of alvos) await cmd("Input.dispatchMouseEvent", { type: "mouseMoved", x: Math.round(x), y: Math.round(y) });
  await js("new Promise((ok) => setTimeout(ok, 0))"); // deixa a thread principal esvaziar o que ficou agendado
  const total = performance.now() - t0;
  await cmd("Input.dispatchMouseEvent", { type: "mouseMoved", x: 1100, y: 700 });
  const longas = await js("window.longas");
  return { porMovimento: total / alvos.length, longas };
}

const mediana = (v) => { const s = [...v].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; };
const ms = (x, casas = 0) => `${x.toFixed(casas).replace(".", ",")} ms`;

// linha-base: o custo do CDP numa página sem gráfico
await js(`window.alvos = Array.from({ length: ${HOVERS} }, (_, i) => [100 + i * 10, 300])`);
const base = [];
for (let k = 0; k < RODADAS; k++) base.push((await hover()).porMovimento);
const baseMs = mediana(base);

// aquecimento: a primeira instância da página paga o JIT; não entra na conta
await js(`window.prepararECharts("canvas", 10000, 1, false)`); await js("window.descartar()");
if (TEM_RECHARTS) { await js(`window.prepararRecharts(10000, 1)`); await js("window.descartar()"); }

const linhas = [];
for (const n of [1000, 10000]) {
  const variantes = [["ECharts canvas (decisão)", `window.prepararECharts("canvas", ${n}, ${HOVERS}, false)`, "window.recolorirECharts()"],
    ["ECharts canvas, barra do Sharpe sem hoverLink", `window.prepararECharts("canvas", ${n}, ${HOVERS}, true)`, "window.recolorirECharts()"],
    ["ECharts svg", `window.prepararECharts("svg", ${n}, ${HOVERS}, false)`, "window.recolorirECharts()"]];
  if (TEM_RECHARTS) variantes.push(["Recharts 2.15 (Opção B)", `window.prepararRecharts(${n}, ${HOVERS})`, "window.recolorirRecharts()"]);
  for (const [nome, preparar, recolorir] of variantes) {
    const res = [];
    for (let k = 0; k < RODADAS; k++) {
      const p = await js(preparar);
      const hv = await hover();
      const rc = await js(recolorir);
      await js("window.descartar()");
      res.push({ render: p.render, nos: p.nos, hover: hv.porMovimento, longas: hv.longas.n, longasMs: hv.longas.ms, recolorir: rc });
    }
    const m = (c) => mediana(res.map((x) => x[c]));
    linhas.push({ n, nome, render: m("render"), hover: m("hover"), longas: m("longas"), longasMs: m("longasMs"), recolorir: m("recolorir"), nos: res[0].nos });
  }
}
console.log(`\nMedianas de ${RODADAS} instâncias; hover = média de ${HOVERS} movimentos reais do mouse sobre pontos da nuvem (linha-base, página vazia: ${ms(baseMs, 2)} por movimento, custo do CDP).\n`);
console.log("| Pontos | Biblioteca | Primeiro desenho | Um hover (média, já sem a linha-base) | Tarefas > 50 ms no hover | Recolorir todos os pontos |");
console.log("|---:|---|---:|---:|---:|---:|");
for (const l of linhas) {
  console.log(`| ${l.n.toLocaleString("pt-BR")} | ${l.nome} | ${ms(l.render)} | ${ms(Math.max(0, l.hover - baseMs), 2)} | ${l.longas} (${ms(l.longasMs)}) | ${ms(l.recolorir)} |`);
}
const c10 = linhas.find((l) => l.n === 10000 && l.nome.startsWith("ECharts canvas"));
const s10 = linhas.find((l) => l.n === 10000 && l.nome.startsWith("ECharts svg"));
const r10 = linhas.find((l) => l.n === 10000 && l.nome.startsWith("Recharts"));
const vezes = (a, b) => (a / b).toFixed(1).replace(".", ",") + "×";
console.log(`\nCom 10.000 pontos: ECharts svg leva ${vezes(s10.render, c10.render)} o tempo do canvas no primeiro desenho e ${vezes(s10.recolorir, c10.recolorir)} para recolorir (${c10.nos} elemento <canvas> contra ${s10.nos} nós no <svg>).`);
if (r10) console.log(`Recharts leva ${vezes(r10.render, c10.render)} o tempo do ECharts canvas no primeiro desenho, ${vezes(Math.max(0.01, r10.hover - baseMs), Math.max(0.01, c10.hover - baseMs))} por hover e ${vezes(r10.recolorir, c10.recolorir)} para recolorir (${r10.nos} nós no <svg>).`);

ws.close(); proc.kill();
await dormir(300);
try { rmSync(dir, { recursive: true, force: true }); } catch {}
process.exit(0);
