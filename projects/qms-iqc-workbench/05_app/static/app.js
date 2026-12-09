/* Live full-stack frontend talking to /api/v1/* backed by SQLite */

const STATUS_META = {
  PENDING_INSPECTION: { label: "待检验（冻结）", cls: "chip-pending" },
  INSPECTING: { label: "检验中（冻结）", cls: "chip-inspecting" },
  URGENT_RELEASED: { label: "紧急放行（锁成品出货）", cls: "chip-urgent" },
  PASSED: { label: "合格放行", cls: "chip-passed" },
  HOLD_REJECTED: { label: "不合格冻结", cls: "chip-rejected" },
  MRB_REVIEWING: { label: "MRB 会签中", cls: "chip-mrb" },
  MRB_CONCESSION: { label: "MRB 特采放行", cls: "chip-concession" },
  SORTING_REWORK: { label: "挑拣返工中", cls: "chip-pending" },
  RETURNED: { label: "判定退货", cls: "chip-rejected" },
  SCRAPPED: { label: "判定报废", cls: "chip-rejected" },
  CLOSED: { label: "已闭环归档", cls: "chip-closed" }
};

const APP = {
  view: "orders",
  mode: "pc",
  userId: "qm_li",
  users: [],
  orders: [],
  sips: [],
  mrbs: [],
  audits: [],
  dashboard: null,
  activeInspectDocNo: null,
  lastStockRes: null,
  traceQuery: "",
  traceData: null
};

async function api(method, path, body = null, extraHeaders = {}) {
  const headers = {
    "X-User-Id": APP.userId,
    "X-Terminal-Id": APP.mode === "pda" ? "PAD-IQC-LIVE" : "PC-WEB-01",
    ...extraHeaders
  };
  const opts = { method, headers };
  if (body !== null) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(path, opts);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const err = new Error(data.message || `HTTP ${resp.status}`);
    err.status = resp.status;
    err.data = data;
    throw err;
  }
  return data;
}

function toast(msg, type = "info") {
  const box = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

function chip(st) {
  const m = STATUS_META[st] || { label: st, cls: "chip-closed" };
  return `<span class="chip ${m.cls}">${m.label}</span>`;
}

function openModal(html) {
  document.getElementById("modal-box").innerHTML = html;
  document.getElementById("modal-backdrop").classList.add("open");
}
function closeModal() {
  document.getElementById("modal-backdrop").classList.remove("open");
}

async function init() {
  const uRes = await api("GET", "/api/v1/users");
  APP.users = uRes.users;
  const sel = document.getElementById("user-select");
  sel.innerHTML = APP.users.map(u => `<option value="${u.user_id}" ${u.user_id === APP.userId ? "selected" : ""}>${u.display_name} (${u.role} · ${u.plant_code})</option>`).join("");
  await refreshAll();
}

async function switchUser(uid) {
  APP.userId = uid;
  APP.lastStockRes = null;
  await refreshAll();
  const u = APP.users.find(x => x.user_id === uid);
  toast(`已切换真实请求身份 X-User-Id=${uid} (${u?.plant_code})`, "info");
}

function setTerminalMode(mode) {
  APP.mode = mode;
  document.body.classList.toggle("pda-mode", mode === "pda");
  document.getElementById("btn-mode-pc").classList.toggle("active", mode === "pc");
  document.getElementById("btn-mode-pda").classList.toggle("active", mode === "pda");
  render();
}

async function navigate(v) {
  APP.view = v;
  if (v === "trace") {
    APP.traceData = await api("GET", `/api/v1/trace/lots?q=${encodeURIComponent(APP.traceQuery)}`);
  }
  render();
}

async function refreshAll() {
  try {
    const [o, s, m, a, d] = await Promise.all([
      api("GET", "/api/v1/iqc/orders"),
      api("GET", "/api/v1/sips"),
      api("GET", "/api/v1/mrbs"),
      api("GET", "/api/v1/audit-logs"),
      api("GET", "/api/v1/analytics/suppliers/dashboard")
    ]);
    APP.orders = o.orders;
    APP.sips = s.sips;
    APP.mrbs = m.mrbs;
    APP.audits = a.audit_logs;
    APP.dashboard = d;
    if (APP.view === "trace") {
      APP.traceData = await api("GET", `/api/v1/trace/lots?q=${encodeURIComponent(APP.traceQuery)}`);
    }
    updateBadges();
    render();
  } catch (e) {
    toast(e.message, "danger");
  }
}

function updateBadges() {
  document.getElementById("badge-pending").textContent = APP.orders.filter(o => ["PENDING_INSPECTION", "URGENT_RELEASED"].includes(o.status)).length;
  document.getElementById("badge-inspect").textContent = APP.orders.filter(o => ["PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"].includes(o.status)).length;
  document.getElementById("badge-mrb").textContent = APP.mrbs.filter(m => m.status === "OPEN").length;
  document.getElementById("badge-alerts").textContent = (APP.dashboard?.tightening_alerts || []).filter(a => !a.applied).length;
}

function renderOrders() {
  return `
    <div class="view-header">
      <div><h1>来料待检任务与收料报检台</h1><div class="view-desc">实时连接 SQLite 后端：按当前账号工厂自动隔离，按 RBAC 角色服务端脱敏采购单价。</div></div>
      <button class="btn btn-primary" onclick="openNewReceiptModal()">+ 模拟 ERP 扫码收料建单 (API-101)</button>
    </div>
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>批次 / 检验单</th><th>ERP 收料单</th><th>物料 / SIP</th><th>供应商</th><th>数量</th><th>单价</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            ${APP.orders.map(o => `
              <tr>
                <td class="mono"><strong>${o.lot_no}</strong><div class="small muted">${o.doc_no}</div></td>
                <td class="mono">${o.erp_receipt_no}#${o.erp_line_no}</td>
                <td><strong>${o.material_name}</strong><div class="mono small muted">${o.material_code} · ${o.sip_version}</div></td>
                <td>${o.supplier_name}<div class="mono small muted">${o.supplier_lot_no}</div></td>
                <td class="mono">${o.received_qty} ${o.unit}</td>
                <td class="mono">${o.unit_price !== null ? "¥" + Number(o.unit_price).toFixed(2) : '<span class="muted">🔒 已脱敏</span>'}</td>
                <td>${chip(o.status)} ${o.erp_stockin_posted ? '<div class="small muted">已过账ERP</div>' : ""}</td>
                <td>
                  ${["PENDING_INSPECTION","INSPECTING","URGENT_RELEASED"].includes(o.status) ? `<button class="btn btn-sm btn-primary" onclick="APP.activeInspectDocNo='${o.doc_no}';navigate('inspect')">去检验</button>` : ""}
                  <button class="btn btn-sm" onclick="APP.traceQuery='${o.lot_no}';navigate('trace')">追溯</button>
                </td>
              </tr>
            `).join("") || '<tr><td colspan="8" style="text-align:center;" class="muted">当前工厂暂无数据（如切换到 PLT-HN02 可验证多工厂数据隔离）</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function openNewReceiptModal() {
  const ts = Date.now().toString().slice(-4);
  openModal(`
    <h3 style="margin-top:0;">ERP 采购收料扫码建单（POST /api/v1/iqc/receipts/scan）</h3>
    <div class="form-grid">
      <div class="field"><label>ERP 收料单号</label><input id="f-rec" class="input mono" value="REC-20261209-${ts}" /></div>
      <div class="field"><label>物料编码</label>
        <select id="f-mat" class="input">
          <option value="MAT-ST-235B">MAT-ST-235B (冷轧钢板)</option>
          <option value="MAT-AL-380C">MAT-AL-380C (压铸铝壳)</option>
          <option value="MAT-EL-M825">MAT-EL-M825 (镀锌螺栓)</option>
        </select>
      </div>
      <div class="field"><label>来料数量</label><input id="f-qty" type="number" class="input mono" value="500" /></div>
      <div class="field"><label>供应商批号</label><input id="f-slot" class="input mono" value="SUP-LOT-${ts}" /></div>
    </div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;">
      <button class="btn" onclick="closeModal()">取消</button>
      <button class="btn btn-primary" onclick="createReceipt()">提交建单</button>
    </div>
  `);
}

async function createReceipt() {
  try {
    const res = await api("POST", "/api/v1/iqc/receipts/scan", {
      erp_receipt_no: document.getElementById("f-rec").value,
      material_code: document.getElementById("f-mat").value,
      received_qty: Number(document.getElementById("f-qty").value),
      supplier_lot_no: document.getElementById("f-slot").value
    });
    closeModal();
    toast(`建单成功：${res.order.lot_no}（默认冻结锁定）`, "ok");
    await refreshAll();
  } catch (e) {
    toast(e.message, "danger");
  }
}

function renderStockIn() {
  const b = APP.lastStockRes;
  return `
    <div class="view-header"><div><h1>仓管 PDA 入库前批次状态防错校验</h1><div class="view-desc">调用 POST /api/v1/iqc/lots/{lot_no}/stockin-check 执行服务端 RULE-003 强拦截。</div></div></div>
    <div class="card">
      <div class="scan-box">
        <input id="scan-lot" placeholder="扫码或输入批次号按 Enter 校验..." onkeydown="if(event.key==='Enter') doStockCheck(this.value, false)" />
        <button class="btn btn-primary btn-lg" onclick="doStockCheck(document.getElementById('scan-lot').value, false)">校验状态</button>
      </div>
      <div class="toolbar">
        ${APP.orders.slice(0, 5).map(o => `<button class="btn btn-sm" onclick="doStockCheck('${o.lot_no}', false)">扫 ${o.lot_no}</button>`).join("")}
      </div>
      ${b ? `
        <div class="result-banner ${b.level}">
          <h2>${b.message}</h2>
          <div class="mono">批次: ${b.lot_no}</div>
          ${b.allowed && !b.posted ? `<button class="btn btn-ok btn-lg" style="margin-top:10px;" onclick="doStockCheck('${b.lot_no}', true)">确认上架过账至 ERP</button>` : ""}
        </div>
      ` : ""}
    </div>
  `;
}

async function doStockCheck(lotNo, confirmPost) {
  try {
    const res = await api("POST", `/api/v1/iqc/lots/${encodeURIComponent(lotNo)}/stockin-check`, { confirm_post: confirmPost, bin_code: "A-02-01" });
    APP.lastStockRes = { level: res.level, message: res.message, lot_no: res.order.lot_no, allowed: true, posted: res.order.erp_stockin_posted };
    toast(confirmPost ? `批次 ${lotNo} 已确认入良品仓并过账` : res.message, "ok");
    await refreshAll();
  } catch (e) {
    APP.lastStockRes = { level: "block", message: e.message, lot_no: lotNo, allowed: false, posted: false };
    toast(e.message, "danger");
    await refreshAll();
  }
}

function renderSips() {
  return `
    <div class="view-header"><div><h1>SIP 检验规范版本管理</h1><div class="view-desc">调用 POST /api/v1/sips/publish 升版并自动归档旧版本，不污染已领单快照（RULE-004）。</div></div></div>
    ${APP.sips.map(s => `
      <div class="card">
        <div class="card-title">
          <span>${s.material_name} <span class="mono small muted">(${s.material_code} · ${s.version})</span></span>
          <div>
            <span class="chip ${s.inspection_level === "TIGHTENED" ? "chip-rejected" : "chip-passed"}">${s.inspection_level}</span>
            <button class="btn btn-sm btn-primary" onclick="bumpSip('${s.material_code}')">发布新版本</button>
          </div>
        </div>
        <div class="small muted mono">抽样示例(500件): n=${s.sample_500.sample_qty}, MA Ac=${s.sample_500.ma_ac}/Re=${s.sample_500.ma_re}</div>
      </div>
    `).join("")}
  `;
}

async function bumpSip(code) {
  try {
    const res = await api("POST", "/api/v1/sips/publish", { material_code: code });
    toast(`已发布 ${code} 新版 SIP ${res.sip.version}`, "ok");
    await refreshAll();
  } catch (e) {
    toast(e.message, "danger");
  }
}

function renderInspect() {
  const list = APP.orders.filter(o => ["PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"].includes(o.status));
  let cur = list.find(o => o.doc_no === APP.activeInspectDocNo) || list[0];
  if (!cur) return `<div class="card">当前无待检验批次，请先在「来料待检任务台」创建新收料单。</div>`;
  APP.activeInspectDocNo = cur.doc_no;

  return `
    <div class="view-header"><div><h1>IQC 扫码抽检执行端</h1><div class="view-desc">提交至 POST /api/v1/iqc/orders/{doc_no}/submit，服务端强制执行 RULE-005 与 Idempotency-Key 防重。</div></div></div>
    <div class="card">
      <div class="toolbar">
        ${list.map(o => `<button class="btn btn-sm ${o.doc_no === cur.doc_no ? "btn-primary" : ""}" onclick="APP.activeInspectDocNo='${o.doc_no}';render();">${o.lot_no}</button>`).join("")}
      </div>
      <div class="card-title"><span>${cur.doc_no} / ${cur.lot_no} (${cur.material_name})</span>${chip(cur.status)}</div>
      <div class="small muted mono" style="margin-bottom:10px;">固化 SIP: ${cur.sip_version} ｜ 应抽样 n=${cur.aql_plan.sample_qty} ｜ MA Ac=${cur.aql_plan.ma_ac} / Re=${cur.aql_plan.ma_re}</div>
      <table>
        <thead><tr><th>编码</th><th>检验项</th><th>缺陷级</th><th>标准范围</th><th>实测值 / 不良数</th></tr></thead>
        <tbody>
          ${cur.sip_items.map(it => it.type === "QUANTITATIVE"
            ? `<tr><td class="mono">${it.code}</td><td>${it.name}</td><td>${it.defect_class}</td><td class="mono">${it.lsl} ~ ${it.usl}</td><td><input type="number" step="0.01" class="input mono live-quant" data-code="${it.code}" value="${((it.lsl+it.usl)/2).toFixed(2)}" /></td></tr>`
            : `<tr><td class="mono">${it.code}</td><td>${it.name}</td><td>${it.defect_class}</td><td>不良数</td><td><input type="number" min="0" class="input mono live-attr" data-code="${it.code}" value="0" /></td></tr>`
          ).join("")}
        </tbody>
      </table>
      <div class="form-grid" style="margin-top:12px;">
        <div class="field"><label>不良照片附件</label><select id="live-photo" class="input"><option value="">无照片</option><option value="IMG_LIVE_01.jpg">已拍：IMG_LIVE_01.jpg</option></select></div>
        <div class="field"><label>检验备注</label><input id="live-note" class="input" placeholder="输入检验说明..." /></div>
      </div>
      <div style="display:flex;gap:10px;margin-top:14px;flex-wrap:wrap;">
        <button class="btn btn-ok btn-lg" onclick="submitLiveInspect('${cur.doc_no}','PASSED')">提交合格放行</button>
        <button class="btn btn-danger btn-lg" onclick="submitLiveInspect('${cur.doc_no}','HOLD_REJECTED')">提交不合格冻结（触发 MRB）</button>
      </div>
    </div>
  `;
}

async function submitLiveInspect(docNo, intended) {
  const items = [];
  document.querySelectorAll(".live-quant").forEach(el => items.push({ code: el.dataset.code, measured: Number(el.value) }));
  document.querySelectorAll(".live-attr").forEach(el => items.push({ code: el.dataset.code, defect_qty: Number(el.value) }));
  const photo = document.getElementById("live-photo").value;
  try {
    const res = await api("POST", `/api/v1/iqc/orders/${encodeURIComponent(docNo)}/submit`, {
      items,
      photos: photo ? [photo] : [],
      intended_status: intended,
      note: document.getElementById("live-note").value
    }, { "Idempotency-Key": `UI-${docNo}-${Date.now()}` });
    toast(res.mrb_no ? `已判定不合格并自动生成 ${res.mrb_no}` : `检验单 ${docNo} 已合格放行！`, res.mrb_no ? "warn" : "ok");
    await refreshAll();
  } catch (e) {
    toast(e.message, "danger");
  }
}

function renderMrb() {
  const revList = APP.orders.filter(o => ["PASSED", "MRB_CONCESSION"].includes(o.status));
  return `
    <div class="view-header"><div><h1>MRB 会签、急放与反审核红冲</h1><div class="view-desc">服务端强制执行 SoD 职责分离（RULE-007）、拆批守恒（EX-01）与下游过账拦截（RULE-008）。</div></div></div>
    ${APP.mrbs.map(m => `
      <div class="card">
        <div class="card-title"><span>${m.mrb_no} · 批次 ${m.lot_no}</span><span class="chip ${m.status === "OPEN" ? "chip-mrb" : "chip-passed"}">${m.status} ${m.decision || ""}</span></div>
        <div class="small" style="margin-bottom:8px;">原检验员: <strong>${m.inspector_name}</strong> ｜ 缺陷: ${m.defect_desc}</div>
        <div class="small muted" style="margin-bottom:10px;">工艺会签: ${m.eng_signed ? "✅ " + m.eng_signer : "⏳ 待签"} ｜ 生产会签: ${m.prod_signed ? "✅ " + m.prod_signer : "⏳ 待签"}</div>
        ${m.status === "OPEN" ? `
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            ${!m.eng_signed ? `<button class="btn btn-sm btn-primary" onclick="doMrbSign('${m.mrb_no}','eng')">工艺会签</button>` : ""}
            ${!m.prod_signed ? `<button class="btn btn-sm btn-primary" onclick="doMrbSign('${m.mrb_no}','prod')">生产会签</button>` : ""}
            <button class="btn btn-sm btn-warn" onclick="doMrbDecide('${m.mrb_no}','MRB_CONCESSION')">终审：让步特采</button>
            <button class="btn btn-sm btn-danger" onclick="doMrbDecide('${m.mrb_no}','RETURNED')">终审：退货</button>
          </div>
        ` : ""}
      </div>
    `).join("")}

    <div class="card">
      <div class="card-title"><span>特权反审核红冲（RULE-008）</span></div>
      ${revList.map(o => `
        <div class="prd-card" style="display:flex;justify-content:space-between;align-items:center;">
          <div><strong class="mono">${o.lot_no}</strong> ${chip(o.status)} <span class="small muted">ERP过账: ${o.erp_stockin_posted ? "已过账" : "未过账"}</span></div>
          <button class="btn btn-sm btn-danger" onclick="doReverse('${o.doc_no}')">反审核红冲</button>
        </div>
      `).join("")}
    </div>
  `;
}

async function doMrbSign(mrbNo, dept) {
  try {
    await api("POST", `/api/v1/mrb/${encodeURIComponent(mrbNo)}/sign`, { dept, opinion: "线上会签确认同意评审处置" });
    toast(`${mrbNo} ${dept} 会签完成`, "ok");
    await refreshAll();
  } catch (e) { toast(e.message, "danger"); }
}

async function doMrbDecide(mrbNo, decision) {
  try {
    await api("POST", `/api/v1/mrb/${encodeURIComponent(mrbNo)}/decide`, { decision, comment: "品质经理终审" });
    toast(`${mrbNo} 终审完成：${decision}`, "ok");
    await refreshAll();
  } catch (e) { toast(e.message, "danger"); }
}

async function doReverse(docNo) {
  try {
    await api("POST", `/api/v1/iqc/orders/${encodeURIComponent(docNo)}/reverse`, { reason: "发现检验数据录错，执行反审核重检" });
    toast(`单据 ${docNo} 反审核红冲成功！`, "warn");
    await refreshAll();
  } catch (e) { toast(e.message, "danger"); }
}

function renderTrace() {
  const data = APP.traceData || { orders: APP.orders, audit_logs: APP.audits };
  return `
    <div class="view-header"><div><h1>批次全链路追溯与只增不改审计日志</h1><div class="view-desc">SQLite 触发器层物理禁止 UPDATE/DELETE audit_logs（RULE-009）。</div></div></div>
    <div class="card">
      <div class="toolbar">
        <input id="q-trace" class="input mono" style="width:300px;" value="${APP.traceQuery}" placeholder="输入批次号/供方批号/采购单号..." />
        <button class="btn btn-primary" onclick="APP.traceQuery=document.getElementById('q-trace').value;navigate('trace')">检索追溯</button>
      </div>
      <table>
        <thead><tr><th>时间</th><th>单据/批次</th><th>动作</th><th>操作人</th><th>终端</th><th>原因与快照</th></tr></thead>
        <tbody>
          ${data.audit_logs.map(l => `<tr><td class="mono small">${l.created_at}</td><td class="mono">${l.entity_id}</td><td><span class="chip chip-code">${l.action}</span></td><td>${l.operator_name} (${l.operator_role})</td><td class="mono small">${l.terminal_id}</td><td class="small">${l.reason}</td></tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function renderDashboard() {
  const d = APP.dashboard;
  if (!d) return "";
  return `
    <div class="view-header"><div><h1>供应商来料质量看板与加严预警</h1><div class="view-desc">实时聚合 SQLite 数据，自动监测 RULE-010 连续不合格加严转移条件。</div></div></div>
    <div class="kpi-grid">
      <div class="kpi-box"><div class="kpi-label">总来料批次</div><div class="kpi-val">${d.kpis.total_lots}</div></div>
      <div class="kpi-box warn"><div class="kpi-label">待检验批次</div><div class="kpi-val">${d.kpis.pending_lots}</div></div>
      <div class="kpi-box ok"><div class="kpi-label">批合格率 (LRR)</div><div class="kpi-val">${d.kpis.lrr_pct}%</div></div>
      <div class="kpi-box danger"><div class="kpi-label">入库强拦截次数</div><div class="kpi-val">${d.kpis.stockin_blocks}</div></div>
    </div>
    <div class="card">
      <div class="card-title"><span>动态加严抽检预警（RULE-010）</span></div>
      ${d.tightening_alerts.length ? d.tightening_alerts.map(a => `
        <div class="prd-card" style="display:flex;justify-content:space-between;align-items:center;">
          <div><strong>${a.supplier_name} · ${a.material_name}</strong><div class="small muted">${a.reason}</div></div>
          ${a.applied ? '<span class="chip chip-passed">已生效加严</span>' : `<button class="btn btn-sm btn-danger" onclick="applyTight('${a.material_code}')">一键切换加严</button>`}
        </div>
      `).join("") : '<div class="small muted">当前无触发 RULE-010 加严转移条件的供应商物料组合。</div>'}
    </div>
  `;
}

async function applyTight(matCode) {
  try {
    await api("POST", "/api/v1/analytics/tightening/apply", { material_code: matCode });
    toast(`物料 ${matCode} 已切换为加严抽检 (TIGHTENED)`, "ok");
    await refreshAll();
  } catch (e) { toast(e.message, "danger"); }
}

function render() {
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === APP.view));
  document.querySelectorAll(".pda-tab").forEach(b => b.classList.toggle("active", b.dataset.pda === APP.view));
  const root = document.getElementById("view-root");
  if (APP.view === "orders") root.innerHTML = renderOrders();
  else if (APP.view === "stockin") root.innerHTML = renderStockIn();
  else if (APP.view === "sips") root.innerHTML = renderSips();
  else if (APP.view === "inspect") root.innerHTML = renderInspect();
  else if (APP.view === "mrb") root.innerHTML = renderMrb();
  else if (APP.view === "trace") root.innerHTML = renderTrace();
  else if (APP.view === "dashboard") root.innerHTML = renderDashboard();
}

document.addEventListener("DOMContentLoaded", init);
