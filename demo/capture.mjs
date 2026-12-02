// Drive the Colibri app in headless Chromium over CDP and save screenshots of each step.
// Usage: node demo/capture.mjs <out_dir>   (server running on :8000, chromium on PATH)
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
const OUT = process.argv[2]; mkdirSync(OUT, { recursive: true });
const BASE = 'http://localhost:8000';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const chrome = spawn('chromium', ['--headless=new', '--no-sandbox', '--remote-debugging-port=9333', '--window-size=1440,900',
  '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required', 'about:blank'], { stdio: 'ignore' });
let ws, id = 0; const pending = new Map();
const send = (method, params = {}) => new Promise(res => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async expr => (await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })).result?.value;
const shot = async name => { const r = await send('Page.captureScreenshot', { format: 'png' }); writeFileSync(`${OUT}/${name}.png`, Buffer.from(r.data, 'base64')); console.log('shot', name); };
const click = sel => js(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) return 'missing'; e.click(); return 'ok'})()`);
const waitFor = async (expr, ms = 60000) => { const t = Date.now(); while (Date.now() - t < ms) { if (await js(expr)) return true; await sleep(500); } return false; };
try {
  let target; for (let i = 0; i < 40 && !target; i++) { try { target = (await (await fetch('http://127.0.0.1:9333/json')).json()).find(t => t.type === 'page'); } catch { await sleep(250); } }
  ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } };
  await send('Page.enable'); await send('Runtime.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: BASE + '/' }); await sleep(2500); await shot('01-landing');
  await send('Page.navigate', { url: BASE + '/app' }); await waitFor(`!!document.querySelector('[data-b]')`); await sleep(800);
  console.log(await click('[data-b="BER-2"]')); await sleep(400); await shot('02-robot');
  console.log(await click('#next')); await sleep(600); await shot('03-mode');
  console.log(await click('[data-m="managed"]')); await sleep(300); console.log(await click('#next')); await sleep(600);
  await js(`(()=>{const t=document.querySelector('#tt'); t.value='Put the red cube in the bowl, vary the start a little'; t.dispatchEvent(new Event('input')); return 1})()`);
  console.log(await click('#parse'));
  await waitFor(`!!document.querySelector('#scene3d canvas')`, 60000); await sleep(2500); await shot('04-task'); await js(`document.querySelector('#scene3d').scrollIntoView({block:'center'});1`); await sleep(1500); await shot('04-task-3d');
  console.log(await click('#next')); await sleep(500);
  await js(`(()=>{const n=document.querySelector('#nt'); if(n){n.value=6;} return 1})()`);
  console.log(await click('#next')); await sleep(500); await shot('05-review');
  console.log(await click('#start'));
  await waitFor(`document.querySelectorAll('#trials li').length>=2`, 120000); await sleep(4000); await shot('06-live-run');
  await waitFor(`!!document.querySelector('.sop')`, 120000); await sleep(1500); await shot('07-live-sop');
  await waitFor(`!!document.querySelector('.thumbs')`, 400000); await sleep(3000); await shot('08-report');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 2000, deviceScaleFactor: 1, mobile: false }); await sleep(1500); await shot('09-report-full');
} catch (e) { console.error('ERR', e); }
chrome.kill(); process.exit(0);
