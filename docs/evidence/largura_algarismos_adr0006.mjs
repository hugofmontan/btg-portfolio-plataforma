// Números da ADR 0006: largura dos algarismos nas tabelas de retorno, com e sem a escolha.
//
// A tela usa Inter com `font-variant-numeric: tabular-nums` nas colunas numéricas (app.css:
// `.carteira-tabela`, `.tabela`, `.sel-pct`, `.sel-diferenca`, `.grafico-rodape`, ...). Para 8
// retornos alinhados numa coluna, o que importa é cada algarismo ter a mesma largura: "1" e
// "8" com a mesma largura mantêm a vírgula decimal na mesma posição em todas as linhas.
//
// Mede, no Chrome headless (CDP), a largura em px de "1111111" e "8888888" a 14 px (o tamanho
// do corpo da tela) e a maior diferença de largura entre dois algarismos de 0 a 9, para:
//   Inter proporcional (sem a propriedade), Inter com tabular-nums (a decisão), Arial e a
//   Segoe UI (o `system-ui` do Windows, que entraria se a Inter não carregasse).
// A Inter vem do Google Fonts, como no `frontend/index.html` (precisa de rede).
//
// Uso (na pasta do artefato):  node docs/evidence/largura_algarismos_adr0006.mjs

import { spawn } from "node:child_process";
import { mkdtempSync, writeFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const CHROME = process.env.CHROME ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const PORTA = 9358;
const FONTES = [
  ["Inter, proporcional (padrão da fonte)", "Inter", "normal", "normal"],
  ["Inter com `tabular-nums` (decisão)", "Inter", "tabular-nums", "normal"],
  ["Arial", "Arial", "normal", "normal"],
  ["Arial com `font-kerning: none`", "Arial", "normal", "none"],
  ["Segoe UI (`system-ui` no Windows)", "Segoe UI", "normal", "normal"],
];

const dir = mkdtempSync(join(tmpdir(), "largura_adr0006-"));
const pagina = join(dir, "algarismos.html");
writeFileSync(pagina, `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>body{margin:0} span{position:absolute;white-space:pre;font-size:14px;line-height:1}</style></head><body><script>
window.medir = async function (familia, variante, kerning) {
  await document.fonts.load("14px " + familia);
  const w = (texto) => { const s = document.createElement("span"); s.style.fontFamily = '"' + familia + '"'; s.style.fontVariantNumeric = variante; s.style.fontKerning = kerning; s.textContent = texto; document.body.appendChild(s); const r = s.getBoundingClientRect().width; s.remove(); return r; };
  const digitos = [..."0123456789"].map((d) => w(d.repeat(10)) / 10);
  return { uns: w("1111111"), oitos: w("8888888"), minDig: Math.min(...digitos), maxDig: Math.max(...digitos), carregada: document.fonts.check("14px " + familia) };
};
</script></body></html>`);

const proc = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORTA}`, `--user-data-dir=${join(dir, "perfil")}`,
  "--window-size=800,600", "--no-first-run", "--no-default-browser-check", "about:blank"]);
const dormir = (ms) => new Promise((ok) => setTimeout(ok, ms));
let alvo;
for (let i = 0; i < 80 && !alvo; i++) {
  try { alvo = (await (await fetch(`http://127.0.0.1:${PORTA}/json/list`)).json()).find((t) => t.type === "page"); } catch {}
  if (!alvo) await dormir(250);
}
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
for (let i = 0; i < 40 && !(await js("typeof window.medir === 'function'")); i++) await dormir(250);
await js("document.fonts.ready.then(() => true)");

const px = (x) => `${x.toFixed(2).replace(".", ",")} px`;
console.log("Texto a 14 px no Chrome headless (" + (await js("navigator.userAgent.match(/Chrome\\/[\\d.]+/)[0]")) + ").\n");
console.log("| Fonte | \"1111111\" | \"8888888\" | Diferença | Maior diferença entre dois algarismos |");
console.log("|---|---:|---:|---:|---:|");
for (const [nome, familia, variante, kerning] of FONTES) {
  const m = await js(`window.medir(${JSON.stringify(familia)}, ${JSON.stringify(variante)}, ${JSON.stringify(kerning)})`);
  const carregada = m.carregada ? "" : " (fonte não carregou: medido com a reserva)";
  console.log(`| ${nome}${carregada} | ${px(m.uns)} | ${px(m.oitos)} | ${px(Math.abs(m.oitos - m.uns))} | ${px(m.maxDig - m.minDig)} |`);
}
ws.close(); proc.kill();
await dormir(300);
try { rmSync(dir, { recursive: true, force: true }); } catch {}
process.exit(0);
