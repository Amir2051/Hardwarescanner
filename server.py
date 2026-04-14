"""
interface/server.py — Lightweight Flask dashboard to visualize scan results
"""

import json
import logging

logger = logging.getLogger(__name__)


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>hardware-scanner dashboard</title>
<style>
  :root {
    --bg: #0d0d0d; --surface: #161616; --border: #2a2a2a;
    --text: #e8e8e8; --muted: #888; --accent: #00e5c0;
    --warn: #f0a500; --danger: #e84040; --info: #4a9eff;
    --font: 'JetBrains Mono', 'Fira Mono', monospace;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: var(--font); font-size: 13px; }
  header { padding: 1.5rem 2rem; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; }
  header h1 { font-size: 16px; font-weight: 500; color: var(--accent); letter-spacing: 0.05em; }
  header span { color: var(--muted); font-size: 11px; }
  .layout { display: grid; grid-template-columns: 200px 1fr; min-height: calc(100vh - 60px); }
  nav { border-right: 1px solid var(--border); padding: 1rem 0; }
  nav a { display: block; padding: 8px 1.5rem; color: var(--muted); text-decoration: none; font-size: 12px; cursor: pointer; }
  nav a:hover, nav a.active { color: var(--accent); background: rgba(0,229,192,0.06); }
  nav .section-label { padding: 12px 1.5rem 4px; font-size: 10px; color: #555; letter-spacing: 0.1em; text-transform: uppercase; }
  main { padding: 1.5rem 2rem; overflow-y: auto; }
  .panel { display: none; }
  .panel.active { display: block; }
  .stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; margin-bottom: 1.5rem; }
  .stat { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px; }
  .stat .val { font-size: 22px; font-weight: 500; color: var(--accent); }
  .stat .lbl { font-size: 11px; color: var(--muted); margin-top: 3px; }
  table { width: 100%; border-collapse: collapse; }
  th { text-align: left; padding: 8px 12px; color: var(--muted); font-size: 11px; border-bottom: 1px solid var(--border); font-weight: 400; }
  td { padding: 8px 12px; border-bottom: 1px solid #1e1e1e; font-size: 12px; vertical-align: top; }
  tr:hover td { background: var(--surface); }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 10px; }
  .badge-ok { background: rgba(0,229,192,0.12); color: var(--accent); }
  .badge-warn { background: rgba(240,165,0,0.12); color: var(--warn); }
  .badge-off { background: rgba(255,255,255,0.06); color: var(--muted); }
  .kv { display: grid; grid-template-columns: 180px 1fr; gap: 4px 12px; }
  .kv .k { color: var(--muted); }
  .kv .v { color: var(--text); }
  pre { background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 1rem; overflow-x: auto; font-size: 11px; line-height: 1.6; white-space: pre-wrap; }
  h2 { font-size: 13px; font-weight: 500; color: var(--text); margin-bottom: 1rem; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
  .empty { color: var(--muted); font-size: 12px; padding: 1rem 0; }
</style>
</head>
<body>
<header>
  <h1>hardware-scanner</h1>
  <span id="meta-time"></span>
</header>
<div class="layout">
<nav>
  <div class="section-label">overview</div>
  <a onclick="show('overview')" class="active" id="nav-overview">dashboard</a>
  <div class="section-label">hardware</div>
  <a onclick="show('hw')" id="nav-hw">system</a>
  <a onclick="show('pci')" id="nav-pci">pci devices</a>
  <a onclick="show('storage')" id="nav-storage">storage</a>
  <div class="section-label">connected</div>
  <a onclick="show('usb')" id="nav-usb">usb</a>
  <a onclick="show('bt')" id="nav-bt">bluetooth</a>
  <div class="section-label">network</div>
  <a onclick="show('net')" id="nav-net">hosts</a>
  <a onclick="show('mdns')" id="nav-mdns">mdns services</a>
  <div class="section-label">raw</div>
  <a onclick="show('raw')" id="nav-raw">json export</a>
</nav>
<main>

<div class="panel active" id="panel-overview">
  <h2>scan overview</h2>
  <div class="stats" id="stat-cards"></div>
</div>

<div class="panel" id="panel-hw">
  <h2>system / hardware</h2>
  <div id="hw-content"></div>
</div>

<div class="panel" id="panel-pci">
  <h2>pci devices</h2>
  <table><thead><tr><th>slot</th><th>class</th><th>vendor</th><th>device</th></tr></thead>
  <tbody id="pci-body"></tbody></table>
</div>

<div class="panel" id="panel-storage">
  <h2>storage devices</h2>
  <table><thead><tr><th>name</th><th>type</th><th>size</th><th>model</th><th>transport</th><th>mount</th></tr></thead>
  <tbody id="storage-body"></tbody></table>
</div>

<div class="panel" id="panel-usb">
  <h2>usb devices</h2>
  <table><thead><tr><th>VID:PID</th><th>product</th><th>class</th><th>speed</th><th>bus:addr</th></tr></thead>
  <tbody id="usb-body"></tbody></table>
</div>

<div class="panel" id="panel-bt">
  <h2>bluetooth devices</h2>
  <table><thead><tr><th>address</th><th>name</th><th>rssi</th><th>type</th><th>connectable</th><th>uuids</th></tr></thead>
  <tbody id="bt-body"></tbody></table>
</div>

<div class="panel" id="panel-net">
  <h2>network hosts</h2>
  <table><thead><tr><th>ip</th><th>hostname</th><th>mac</th><th>open ports</th><th>services</th><th>ping ms</th></tr></thead>
  <tbody id="net-body"></tbody></table>
</div>

<div class="panel" id="panel-mdns">
  <h2>mdns / bonjour services</h2>
  <table><thead><tr><th>name</th><th>type</th><th>address</th><th>port</th><th>properties</th></tr></thead>
  <tbody id="mdns-body"></tbody></table>
</div>

<div class="panel" id="panel-raw">
  <h2>raw json</h2>
  <pre id="raw-json"></pre>
</div>

</main>
</div>

<script>
const DATA = __DATA__;

function show(id) {
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('nav a').forEach(a => a.classList.remove('active'));
  document.getElementById('panel-' + id).classList.add('active');
  document.getElementById('nav-' + id).classList.add('active');
}

function badge(text, cls) {
  return `<span class="badge badge-${cls}">${text}</span>`;
}

function init() {
  const meta = DATA.meta || {};
  document.getElementById('meta-time').textContent = meta.end_time || '';

  // Stats
  const stats = [
    { val: (DATA.usb || []).length, lbl: 'usb devices' },
    { val: (DATA.bluetooth || []).length, lbl: 'bt devices' },
    { val: (DATA.network_hosts || []).length, lbl: 'network hosts' },
    { val: (DATA.mdns_services || []).length, lbl: 'mdns services' },
    { val: (DATA.hardware?.pci_devices || []).length, lbl: 'pci devices' },
    { val: meta.elapsed_seconds ? meta.elapsed_seconds + 's' : '—', lbl: 'scan time' },
  ];
  document.getElementById('stat-cards').innerHTML = stats.map(s =>
    `<div class="stat"><div class="val">${s.val}</div><div class="lbl">${s.lbl}</div></div>`
  ).join('');

  // Hardware
  const hw = DATA.hardware || {};
  let hwHtml = '';
  ['system','cpu','memory'].forEach(key => {
    const obj = hw[key];
    if (!obj) return;
    hwHtml += `<h2 style="margin-top:1rem">${key}</h2><div class="kv">`;
    Object.entries(obj).forEach(([k,v]) => {
      hwHtml += `<div class="k">${k}</div><div class="v">${Array.isArray(v) ? v.join(', ') : v}</div>`;
    });
    hwHtml += '</div>';
  });
  document.getElementById('hw-content').innerHTML = hwHtml || '<div class="empty">No data</div>';

  // PCI
  const pci = hw.pci_devices || [];
  document.getElementById('pci-body').innerHTML = pci.map(d =>
    `<tr><td>${d.Slot||'—'}</td><td>${d.Class||'—'}</td><td>${d.Vendor||'—'}</td><td>${d.Device||'—'}</td></tr>`
  ).join('') || '<tr><td colspan="4" class="empty">No PCI data</td></tr>';

  // Storage
  const storage = hw.storage || [];
  document.getElementById('storage-body').innerHTML = storage.map(d =>
    `<tr><td>${d.name||'—'}</td><td>${d.type||'—'}</td><td>${d.size||'—'}</td><td>${d.model||'—'}</td><td>${d.tran||'—'}</td><td>${d.mountpoint||'—'}</td></tr>`
  ).join('') || '<tr><td colspan="6" class="empty">No storage data</td></tr>';

  // USB
  const usb = DATA.usb || [];
  document.getElementById('usb-body').innerHTML = usb.map(d =>
    `<tr><td>${d.vendor_id}:${d.product_id}</td><td>${d.product_name||d.manufacturer||'—'}</td><td>${d.device_class||'—'}</td><td>${d.speed||'—'}</td><td>${d.bus}:${d.address}</td></tr>`
  ).join('') || '<tr><td colspan="5" class="empty">No USB devices</td></tr>';

  // BT
  const bt = DATA.bluetooth || [];
  document.getElementById('bt-body').innerHTML = bt.map(d =>
    `<tr><td>${d.address}</td><td>${d.name||'—'}</td><td>${d.rssi != null ? d.rssi + ' dBm' : '—'}</td><td>${d.type||'BLE'}</td><td>${d.connectable ? badge('yes','ok') : badge('no','off')}</td><td style="font-size:10px;color:#888">${(d.uuids||[]).slice(0,2).join('<br>')}</td></tr>`
  ).join('') || '<tr><td colspan="6" class="empty">No BT devices</td></tr>';

  // Network
  const net = DATA.network_hosts || [];
  document.getElementById('net-body').innerHTML = net.map(d =>
    `<tr><td>${d.ip}</td><td>${d.hostname||'—'}</td><td>${d.mac||'—'}</td><td>${(d.open_ports||[]).join(', ')||'—'}</td><td>${(d.services||[]).join(', ')||'—'}</td><td>${d.ping_ms != null ? d.ping_ms + ' ms' : '—'}</td></tr>`
  ).join('') || '<tr><td colspan="6" class="empty">No hosts found</td></tr>';

  // mDNS
  const mdns = DATA.mdns_services || [];
  document.getElementById('mdns-body').innerHTML = mdns.map(d =>
    `<tr><td>${d.name}</td><td style="color:#888;font-size:11px">${d.service_type}</td><td>${d.address||'—'}</td><td>${d.port||'—'}</td><td style="font-size:11px;color:#888">${JSON.stringify(d.properties||{}).slice(0,60)}</td></tr>`
  ).join('') || '<tr><td colspan="5" class="empty">No mDNS services</td></tr>';

  // Raw
  document.getElementById('raw-json').textContent = JSON.stringify(DATA, null, 2);
}

init();
</script>
</body>
</html>"""


def run_server(results: dict, port: int = 5000, host: str = "127.0.0.1"):
    try:
        from flask import Flask, Response
    except ImportError:
        logger.error("Flask not installed — run: pip install flask")
        return

    import json
    app = Flask(__name__)

    html = DASHBOARD_HTML.replace("__DATA__", json.dumps(results, default=str))

    @app.route("/")
    def index():
        return Response(html, mimetype="text/html")

    @app.route("/api/results")
    def api():
        return Response(json.dumps(results, default=str), mimetype="application/json")

    print(f"\n  Dashboard → http://{host}:{port}\n  Press Ctrl+C to stop.\n")
    app.run(host=host, port=port, debug=False)
