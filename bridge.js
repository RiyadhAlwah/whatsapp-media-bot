/**
 * جسر WhatsApp Web (whatsapp-web.js) — ربط بـ Pairing Code فقط، بدون عرض QR إطلاقًا.
 * ملاحظة: requestPairingCode تُستدعى عند حدث qr الداخلي للمكتبة، لكن لا نطبع QR ولا نعرضه.
 */
'use strict';
const fs = require('fs');
const http = require('http');
const path = require('path');
const readline = require('readline');
const { Client, LocalAuth, MessageMedia } = require('whatsapp-web.js');

const ROOT = __dirname;
loadDotenv(path.join(ROOT, '.env'));
const TOKEN = process.env.INTERNAL_TOKEN || 'change-me-local-token';
const API_URL = process.env.PYTHON_API_URL || 'http://127.0.0.1:8000';
const BRIDGE_PORT = parseInt(process.env.BRIDGE_PORT || '3001', 10);
let ready = false;
let pairingRequestedAt = 0;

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
  phone = await new Promise((resolve) =>
    rl.question('أدخل رقم واتساب مع مفتاح الدولة بدون + (مثال 9665xxxxxxxx): ', (a) => { rl.close(); resolve(a); }));
  return phone.replace(/\D/g, '');
}

async function main() {
  const phone = await askPhone();
  if (!/^\d{8,15}$/.test(phone)) {
    console.error('رقم هاتف غير صحيح. عدّل WHATSAPP_PHONE في .env ثم أعد التشغيل.');
    process.exit(1);
  }
  const puppeteer = {
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
  };
  if (process.env.CHROMIUM_PATH) puppeteer.executablePath = process.env.CHROMIUM_PATH;

  const client = new Client({
    authStrategy: new LocalAuth({ dataPath: path.join(process.env.DATA_DIR || ROOT, 'sessions') }),
    puppeteer,
  });

  client.on('qr', async () => {
    // لا نعرض QR. نطلب كود اقتران حقيقيًا من المكتبة، مع منع التكرار السريع.
    if (ready || Date.now() - pairingRequestedAt < 180000) return;
    pairingRequestedAt = Date.now();
    try {
      const code = await client.requestPairingCode(phone);
      console.log('\n========================================');
      console.log('كود ربط واتساب (Pairing Code):', code);
      console.log('افتح واتساب > الأجهزة المرتبطة > الربط باستخدام رقم الهاتف، وأدخل الكود.');
      console.log('الكود صالح لفترة قصيرة؛ إن انتهى سيظهر كود جديد تلقائيًا.');
      console.log('========================================\n');
    } catch (err) {
      console.error('فشل طلب كود الاقتران:', err.message);
    }
  });
  client.on('authenticated', () => console.log('تمت المصادقة، الجلسة محفوظة محليًا.'));
  client.on('auth_failure', (msg) => console.error('فشل المصادقة:', msg));
  client.on('ready', () => { ready = true; console.log('واتساب متصل وجاهز ✅'); });
  client.on('disconnected', (reason) => {
    ready = false;
    console.error('انقطع الاتصال:', reason, '— إعادة التهيئة بعد 10 ثوانٍ...');
    setTimeout(() => client.initialize().catch((e) => console.error(e.message)), 10000);
  });
  client.on('message', async (msg) => {
    if (msg.fromMe || msg.from === 'status@broadcast') return;
    if (!msg.from.endsWith('@c.us')) return; // محادثات خاصة فقط
    try {
      await fetch(`${API_URL}/incoming`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Internal-Token': TOKEN },
        body: JSON.stringify({ chatId: msg.from, body: msg.body || '' }),
      });
    } catch (err) {
      console.error('تعذر تمرير الرسالة لمحرك Python:', err.message);
    }
  });

  // خادم داخلي محلي لإرسال النصوص والوسائط من Python
  const server = http.createServer(async (req, res) => {
    const send = (code, obj) => { res.writeHead(code, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(obj)); };
    if (req.headers['x-internal-token'] !== TOKEN) return send(401, { error: 'unauthorized' });
    if (req.method === 'GET' && req.url === '/status') return send(200, { ready });
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', async () => {
      try {
        const data = JSON.parse(raw || '{}');
        if (req.url === '/send') {
          await client.sendMessage(data.chatId, data.text);
        } else if (req.url === '/send-media') {
          const media = MessageMedia.fromFilePath(data.path);
          await client.sendMessage(data.chatId, media, { caption: data.caption || '' });
        } else if (req.url === '/logout') {
          await client.logout();
          ready = false;
          fs.rmSync(path.join(process.env.DATA_DIR || ROOT, 'sessions'), { recursive: true, force: true });
        } else {
          return send(404, { error: 'not found' });
        }
        send(200, { ok: true });
      } catch (err) {
        console.error('خطأ إرسال:', err.message);
        send(500, { error: err.message });
      }
    });
  });
  server.listen(BRIDGE_PORT, '127.0.0.1', () => console.log(`الجسر الداخلي يعمل على 127.0.0.1:${BRIDGE_PORT}`));

  await client.initialize();
}

main().catch(async (err) => { console.error('خطأ قاتل في الجسر:', err.message); await new Promise((r) => setTimeout(r, 60000)); process.exit(1); });
