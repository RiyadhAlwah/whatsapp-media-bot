'use strict';
const fs = require('fs');
const http = require('http');
const path = require('path');
const readline = require('readline');
const pino = require('pino');
const { default: makeWASocket, useMultiFileAuthState, DisconnectReason, fetchLatestBaileysVersion } = require('@whiskeysockets/baileys');

const ROOT = __dirname;
loadDotenv(path.join(ROOT, '.env'));
const TOKEN = process.env.INTERNAL_TOKEN || 'change-me-local-token';
const API_URL = process.env.PYTHON_API_URL || 'http://127.0.0.1:8000';
const BRIDGE_PORT = parseInt(process.env.BRIDGE_PORT || '3001', 10);
const AUTH_DIR = path.join(process.env.DATA_DIR || ROOT, 'sessions', 'baileys');
let sock = null;
let ready = false;
let pairingRequested = false;
const jidMap = new Map();

function loadDotenv(file) {
  if (!fs.existsSync(file)) return;
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
    if (m && !(m[1] in process.env)) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
}
async function askPhone() {
  let phone = (process.env.WHATSAPP_PHONE || '').replace(/\D/g, '');
  if (phone) return phone;
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  phone = await new Promise((resolve) => rl.question('رقم واتساب مع مفتاح الدولة بدون +: ', (a) => { rl.close(); resolve(a); }));
  return phone.replace(/\D/g, '');
}
const toJid = (id) => jidMap.get(String(id)) || String(id).replace('@c.us', '@s.whatsapp.net');
const fromJid = (id) => String(id).replace('@s.whatsapp.net', '@c.us').replace('@lid', '@c.us');
function textOf(msg) {
  const m = msg.message || {};
  return m.conversation || m.extendedTextMessage?.text || m.imageMessage?.caption || m.videoMessage?.caption || '';
}

async function connect(phone) {
  fs.mkdirSync(AUTH_DIR, { recursive: true });
  const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
  let version;
  try { ({ version } = await fetchLatestBaileysVersion()); } catch {}
  sock = makeWASocket({ version, auth: state, logger: pino({ level: 'silent' }), printQRInTerminal: false, browser: ['Ubuntu', 'Chrome', '20.0.04'], syncFullHistory: false });
  sock.ev.on('creds.update', saveCreds);
  sock.ev.on('connection.update', async (u) => {
    if (u.qr && !sock.authState.creds.registered && !pairingRequested) {
      pairingRequested = true;
      try {
        const code = await sock.requestPairingCode(phone);
        console.log('\n========================================');
        console.log('كود ربط واتساب (Pairing Code):', code);
        console.log('واتساب > الأجهزة المرتبطة > الربط باستخدام رقم الهاتف');
        console.log('========================================\n');
      } catch (e) { console.error('فشل طلب كود الاقتران:', e.message); pairingRequested = false; }
    }
    if (u.connection === 'open') { ready = true; console.log('واتساب متصل وجاهز ✅'); }
    if (u.connection === 'close') {
      ready = false;
      const code = u.lastDisconnect?.error?.output?.statusCode;
      console.error('انقطع الاتصال:', code);
      if (code !== DisconnectReason.loggedOut) setTimeout(() => connect(phone).catch((e) => console.error(e.message)), 3000);
    }
  });
  sock.ev.on('messages.upsert', async ({ messages, type }) => {
    if (type !== 'notify') return;
    for (const msg of messages) {
      if (!msg.message || msg.key.fromMe) continue;
      const rawJid = msg.key.remoteJid || '';
      const jid = msg.key.senderPn || msg.key.participantPn || msg.key.remoteJidAlt || rawJid;
      console.log('رسالة واردة:', rawJid.split('@')[1] || 'unknown');
      if (!jid.endsWith('@s.whatsapp.net') && !jid.endsWith('@lid')) continue;
      jidMap.set(fromJid(jid), jid.endsWith('@s.whatsapp.net') ? jid : rawJid); console.log('معرف الرد:', jid.split('@')[1]);
      try {
        await fetch(`${API_URL}/incoming`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Internal-Token': TOKEN }, body: JSON.stringify({ chatId: fromJid(jid), body: textOf(msg) }) });
      } catch (e) { console.error('تعذر تمرير الرسالة:', e.message); }
    }
  });
}

async function main() {
  const phone = await askPhone();
  if (!/^\d{8,15}$/.test(phone)) { console.error('رقم غير صحيح في WHATSAPP_PHONE'); process.exit(1); }
  const server = http.createServer((req, res) => {
    const send = (c, o) => { res.writeHead(c, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(o)); };
    if (req.headers['x-internal-token'] !== TOKEN) return send(401, { error: 'unauthorized' });
    if (req.method === 'GET' && req.url === '/status') return send(200, { ready });
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', async () => {
      try {
        const data = JSON.parse(raw || '{}');
        if (!sock || !ready) return send(503, { error: 'whatsapp not ready' });
        if (req.url === '/send') await sock.sendMessage(toJid(data.chatId), { text: data.text });
        else if (req.url === '/send-media') {
          const ext = path.extname(data.path).toLowerCase();
          const buf = fs.readFileSync(data.path);
          if (['.jpg', '.jpeg', '.png', '.webp'].includes(ext)) await sock.sendMessage(toJid(data.chatId), { image: buf, caption: data.caption || '' });
          else if (['.mp4', '.mov', '.mkv', '.webm'].includes(ext)) await sock.sendMessage(toJid(data.chatId), { video: buf, caption: data.caption || '', mimetype: 'video/mp4' });
          else if (['.mp3', '.m4a', '.ogg', '.wav'].includes(ext)) await sock.sendMessage(toJid(data.chatId), { audio: buf, mimetype: 'audio/mp4' });
          else await sock.sendMessage(toJid(data.chatId), { document: buf, fileName: path.basename(data.path), caption: data.caption || '' });
        } else if (req.url === '/logout') { await sock.logout(); ready = false; fs.rmSync(AUTH_DIR, { recursive: true, force: true }); }
        else return send(404, { error: 'not found' });
        send(200, { ok: true });
      } catch (e) { console.error('خطأ إرسال:', e.message); send(500, { error: e.message }); }
    });
  });
  server.listen(BRIDGE_PORT, '127.0.0.1', () => console.log(`الجسر الداخلي يعمل على 127.0.0.1:${BRIDGE_PORT}`));
  await connect(phone);
}
main().catch(async (e) => { console.error('خطأ قاتل في الجسر:', e.message); await new Promise((r) => setTimeout(r, 60000)); process.exit(1); });
