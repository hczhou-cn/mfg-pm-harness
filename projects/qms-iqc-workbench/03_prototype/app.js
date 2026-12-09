/* mfg-pm-harness High-Fidelity Interactive Prototype
 * Project: qms-iqc-workbench (来料质检 IQC 数字化工作台)
 * Views: UI-001 ~ UI-007 | Zero external dependencies
 */

const ROLES = {
  warehouse: { name: "王五", title: "仓库收货员", canSeePrice: false, canScanReceipt: true, canStockInCheck: true, canInspect: false, canEditSip: false, canMrbSign: false, canMrbDecide: false, canReverse: false, canUrgent: false },
  inspector: { name: "张三", title: "IQC 检验员", canSeePrice: false, canScanReceipt: false, canStockInCheck: false, canInspect: true, canEditSip: false, canMrbSign: false, canMrbDecide: false, canReverse: false, canUrgent: false },
  sqe: { name: "赵敏", title: "SQE / 品质主管", canSeePrice: false, canScanReceipt: true, canStockInCheck: true, canInspect: true, canEditSip: true, canMrbSign: true, canMrbDecide: false, canReverse: false, canUrgent: false },
  mrb_member: { name: "周工", title: "MRB 会签委员（工艺/生产）", canSeePrice: false, canScanReceipt: false, canStockInCheck: false, canInspect: false, canEditSip: false, canMrbSign: true, canMrbDecide: false, canReverse: false, canUrgent: true },
  qm: { name: "李四", title: "品质经理", canSeePrice: true, canScanReceipt: true, canStockInCheck: true, canInspect: false, canEditSip: true, canMrbSign: true, canMrbDecide: true, canReverse: true, canUrgent: true },
  it: { name: "陈工", title: "IT 系统管理员", canSeePrice: true, canScanReceipt: true, canStockInCheck: true, canInspect: false, canEditSip: true, canMrbSign: false, canMrbDecide: false, canReverse: true, canUrgent: false }
};

const STATUS_META = {
  PENDING_INSPECTION: { label: "待检验（冻结）", cls: "chip-pending" },
  INSPECTING: { label: "检验中（冻结）", cls: "chip-inspecting" },
  URGENT_RELEASED: { label: "紧急放行（锁成品出货）", cls: "chip-urgent" },
  PASSED: { label: "合格放行", cls: "chip-passed" },
  HOLD_REJECTED: { label: "不合格冻结", cls: "chip-rejected" },
  MRB_REVIEWING: { label: "MRB 会签中", cls: "chip-mrb" },
  MRB_CONCESSION: { label: "MRB 特采放行", cls: "chip-concession" },
  SORTING_REWORK: { label: "挑拣返工中", cls: "chip-warn chip-pending" },
  RETURNED: { label: "判定退货", cls: "chip-rejected" },
  SCRAPPED: { label: "判定报废", cls: "chip-rejected" },
  CLOSED: { label: "已闭环归档", cls: "chip-closed" }
};

const PRD_ANNOTATIONS = {
  "ui-001": [
    { ui: "UI-001", fr: "FR-001 (P0)", rule: "RULE-001, RULE-002", desc: "对接金蝶 ERP 收料通知单生成唯一批次号，默认 is_stock_locked=true；同一收料行重复推送触发幂等拦截（EX-04）；支持预览 70x50mm 热敏条码标签；采购单价对检验员/仓管自动脱敏。" }
  ],
  "ui-002": [
    { ui: "UI-002", fr: "FR-002 (P0)", rule: "RULE-003", desc: "仓管 PDA 入库前强校验：仅 PASSED（绿灯）与 MRB_CONCESSION（黄灯专区提示）允许入良品仓；待检或不合格批次红屏强拦截并记入违规入库尝试审计日志。" }
  ],
  "ui-003": [
    { ui: "UI-003", fr: "FR-003 (P0)", rule: "RULE-004", desc: "按物料维护 SIP 检验规范与 GB/T 2828.1 一般检验水平 II AQL 抽样规则。发布新版本时自动归档旧版本，已领单检验任务保持原快照版本不受污染。" }
  ],
  "ui-004": [
    { ui: "UI-004", fr: "FR-004 (P0)", rule: "RULE-005, RULE-006", desc: "支持 PC 与 PDA/平板现场模式切换（按钮>=48px、扫码枪回车触发）；输入实测值自动标红超差项并按 AQL 自动判定，禁止检验员强行改判超差为合格；支持断网暂存本地草稿（EX-05）。" }
  ],
  "ui-005": [
    { ui: "UI-005", fr: "FR-005, FR-006 (P0)", rule: "RULE-007, RULE-008", desc: "不合格批次自动触发 MRB 在线会签（需工艺+生产意见齐备且满足 SoD 终审人!=检验员）；支持挑拣拆批（EX-01）、双签受控紧急放行（锁成品出货）及下游 ERP 已过账阻断的反审核红冲。" }
  ],
  "ui-006": [
    { ui: "UI-006", fr: "FR-007 (P0)", rule: "RULE-009", desc: "按工厂批次号/供应商批号/采购单号秒查全生命周期时间轴与父子拆批血缘；只增不改审计日志实时记录本原型中的每一次操作快照。" }
  ],
  "ui-007": [
    { ui: "UI-007", fr: "FR-008 (P1)", rule: "RULE-010", desc: "展示今日待检、来料批合格率（LRR）、供应商排行、不良缺陷帕累托及连续 5 批出现 2 批不合格时的 GB/T 2828.1 动态加严抽检预警。" }
  ]
};

const STATE = {
  currentView: "ui-001",
  terminalMode: "pc",
  currentRole: "qm",
  isOffline: false,
  offlineDrafts: [],
  activeInspectDocNo: "IQC-20261209-0001",
  lastStockCheck: null,
  traceQuery: "LOT-20261209-0002",

  sips: [
    {
      materialCode: "MAT-ST-235B",
      materialName: "冷轧钢板 Q235B (1.5mm)",
      drawingNo: "DWG-HD-1028",
      version: "V1.2",
      level: "NORMAL",
      aqlCr: 0,
      aqlMa: 0.65,
      aqlMi: 1.5,
      items: [
        { code: "DIM-01", name: "板材厚度 (mm)", type: "QUANTITATIVE", defectClass: "MA", lsl: 1.45, usl: 1.55, tool: "数显千分尺" },
        { code: "DIM-02", name: "板宽公差 (mm)", type: "QUANTITATIVE", defectClass: "MA", lsl: 1198.0, usl: 1202.0, tool: "钢卷尺" },
        { code: "APP-01", name: "表面划伤/锈蚀/压痕", type: "ATTRIBUTE", defectClass: "MA", lsl: null, usl: null, tool: "目视/标准样件" },
        { code: "DOC-01", name: "材质报告 (MTC) 核对", type: "ATTRIBUTE", defectClass: "CR", lsl: null, usl: null, tool: "随货单据" }
      ]
    },
    {
      materialCode: "MAT-AL-380C",
      materialName: "高压压铸铝壳体毛坯 ADC12",
      drawingNo: "DWG-HD-2091",
      version: "V2.0",
      level: "TIGHTENED",
      aqlCr: 0,
      aqlMa: 0.4,
      aqlMi: 1.0,
      items: [
        { code: "DIM-11", name: "轴承孔内径 (mm)", type: "QUANTITATIVE", defectClass: "CR", lsl: 42.00, usl: 42.05, tool: "三点内径千分尺" },
        { code: "DIM-12", name: "安装面平面度 (mm)", type: "QUANTITATIVE", defectClass: "MA", lsl: 0.00, usl: 0.08, tool: "塞尺/大理石平台" },
        { code: "APP-11", name: "气孔/冷隔/裂纹缺陷", type: "ATTRIBUTE", defectClass: "CR", lsl: null, usl: null, tool: "10倍放大镜" }
      ]
    },
    {
      materialCode: "MAT-EL-M825",
      materialName: "镀锌法兰螺栓 M8×25 (10.9级)",
      drawingNo: "DWG-HD-3014",
      version: "V1.0",
      level: "NORMAL",
      aqlCr: 0,
      aqlMa: 0.65,
      aqlMi: 1.5,
      items: [
        { code: "DIM-21", name: "螺纹通止规检查", type: "ATTRIBUTE", defectClass: "MA", lsl: null, usl: null, tool: "M8 6g 环规" },
        { code: "DIM-22", name: "镀层膜厚 (μm)", type: "QUANTITATIVE", defectClass: "MA", lsl: 8.0, usl: 15.0, tool: "膜厚仪" },
        { code: "APP-21", name: "混料/漏镀/毛刺", type: "ATTRIBUTE", defectClass: "CR", lsl: null, usl: null, tool: "目视" }
      ]
    }
  ],

  orders: [
    {
      docNo: "IQC-20261209-0001",
      lotNo: "LOT-20261209-0001",
      parentLotNo: null,
      erpReceiptNo: "REC-20261209-018",
      erpLineNo: 1,
      poNo: "PO-202612-0412",
      supplierCode: "SUP-0102",
      supplierName: "宝华精密钢材有限公司",
      supplierLotNo: "BH-261205-A1",
      materialCode: "MAT-ST-235B",
      materialName: "冷轧钢板 Q235B (1.5mm)",
      receivedQty: 500,
      unit: "张",
      unitPrice: 48.50,
      sipVersion: "V1.2",
      inspectionLevel: "NORMAL",
      status: "PENDING_INSPECTION",
      isStockLocked: true,
      fgShipmentLock: false,
      erpStockinPosted: false,
      inspectorName: null,
      inspectedAt: null,
      isOfflineEntry: false,
      measuredSummary: null,
      timeline: [
        { time: "2026-12-09 08:15", actor: "金蝶ERP同步", event: "推送采购收料单 REC-20261209-018（500 张）" },
        { time: "2026-12-09 08:22", actor: "王五（仓库收货员）", event: "PDA 扫码收料并打印待检批次码 LOT-20261209-0001，批次自动冻结" }
      ]
    },
    {
      docNo: "IQC-20261209-0002",
      lotNo: "LOT-20261209-0002",
      parentLotNo: null,
      erpReceiptNo: "REC-20261209-019",
      erpLineNo: 1,
      poNo: "PO-202612-0415",
      supplierCode: "SUP-0209",
      supplierName: "宏达铝合金压铸厂",
      supplierLotNo: "HD-261207-09",
      materialCode: "MAT-AL-380C",
      materialName: "高压压铸铝壳体毛坯 ADC12",
      receivedQty: 300,
      unit: "件",
      unitPrice: 126.00,
      sipVersion: "V2.0",
      inspectionLevel: "TIGHTENED",
      status: "MRB_REVIEWING",
      isStockLocked: true,
      fgShipmentLock: false,
      erpStockinPosted: false,
      inspectorName: "张三",
      inspectedAt: "2026-12-09 09:40",
      isOfflineEntry: false,
      measuredSummary: "轴承孔内径实测 42.07mm（超 USL 42.05mm），主要缺陷 3 件 >= Re(2)，系统自动判定不合格冻结",
      timeline: [
        { time: "2026-12-09 08:40", actor: "王五（仓库收货员）", event: "收料生成待检批次 LOT-20261209-0002（300 件）" },
        { time: "2026-12-09 09:40", actor: "张三（IQC 检验员）", event: "按 SIP V2.0 加严抽检判定不合格（HOLD_REJECTED），自动触发 MRB-20261209-001" }
      ]
    },
    {
      docNo: "IQC-20261209-0003",
      lotNo: "LOT-20261209-0003",
      parentLotNo: null,
      erpReceiptNo: "REC-20261209-012",
      erpLineNo: 1,
      poNo: "PO-202612-0398",
      supplierCode: "SUP-0315",
      supplierName: "精工紧固件科技",
      supplierLotNo: "JG-261204-88",
      materialCode: "MAT-EL-M825",
      materialName: "镀锌法兰螺栓 M8×25 (10.9级)",
      receivedQty: 2000,
      unit: "颗",
      unitPrice: 0.68,
      sipVersion: "V1.0",
      inspectionLevel: "NORMAL",
      status: "PASSED",
      isStockLocked: false,
      fgShipmentLock: false,
      erpStockinPosted: false,
      inspectorName: "张三",
      inspectedAt: "2026-12-09 09:10",
      isOfflineEntry: false,
      measuredSummary: "抽样 125 颗，镀层膜厚均值 11.4μm，致命 0 / 主要 0 / 次要 1，符合 AQL 判定合格",
      timeline: [
        { time: "2026-12-09 08:05", actor: "王五（仓库收货员）", event: "收料贴标 LOT-20261209-0003（2000 颗）" },
        { time: "2026-12-09 09:10", actor: "张三（IQC 检验员）", event: "抽检合格放行（PASSED），已解除入库锁，等待仓管入库过账" }
      ]
    },
    {
      docNo: "IQC-20261208-0041",
      lotNo: "LOT-20261208-0041",
      parentLotNo: null,
      erpReceiptNo: "REC-20261208-092",
      erpLineNo: 2,
      poNo: "PO-202612-0370",
      supplierCode: "SUP-0102",
      supplierName: "宝华精密钢材有限公司",
      supplierLotNo: "BH-261203-C4",
      materialCode: "MAT-ST-235B",
      materialName: "冷轧钢板 Q235B (1.5mm)",
      receivedQty: 400,
      unit: "张",
      unitPrice: 48.50,
      sipVersion: "V1.2",
      inspectionLevel: "NORMAL",
      status: "PASSED",
      isStockLocked: false,
      fgShipmentLock: false,
      erpStockinPosted: true,
      inspectorName: "张三",
      inspectedAt: "2026-12-08 16:25",
      isOfflineEntry: false,
      measuredSummary: "抽样 50 张全部合格；ERP 入库单已过账（可用于演示反审核下游拦截 EX-02）",
      timeline: [
        { time: "2026-12-08 15:10", actor: "王五（仓库收货员）", event: "收料贴标 LOT-20261208-0041" },
        { time: "2026-12-08 16:25", actor: "张三（IQC 检验员）", event: "抽检合格放行（PASSED）" },
        { time: "2026-12-08 17:02", actor: "王五（仓库收货员）", event: "PDA 扫码校验通过，金蝶 ERP 入库单已过账入良品仓 A-03-02" }
      ]
    }
  ],

  mrbs: [
    {
      mrbNo: "MRB-20261209-001",
      docNo: "IQC-20261209-0002",
      lotNo: "LOT-20261209-0002",
      materialCode: "MAT-AL-380C",
      materialName: "高压压铸铝壳体毛坯 ADC12",
      supplierName: "宏达铝合金压铸厂",
      qty: 300,
      inspectorName: "张三",
      defectDesc: "轴承孔内径实测 42.07mm 超上限 0.02mm，抽检 50 件发现 3 件超差",
      engSign: { signed: true, by: "工艺-林工", opinion: "精加工余量充足，+0.02mm 经 CNC 精镗后不影响最终装配尺寸，可考虑挑拣或限用特采。" },
      prodSign: { signed: false, by: null, opinion: "" },
      decision: null,
      approver: null,
      status: "OPEN"
    }
  ],

  tighteningAlerts: [
    {
      id: "ALT-01",
      supplierCode: "SUP-0209",
      supplierName: "宏达铝合金压铸厂",
      materialCode: "MAT-AL-380C",
      materialName: "高压压铸铝壳体毛坯 ADC12",
      reason: "近 5 批来料中出现 2 批初检不合格（RULE-010），符合 GB/T 2828.1 加严转移条件",
      applied: false
    }
  ],

  auditLogs: [
    { time: "2026-12-09 09:40:12", entity: "IQC-20261209-0002", action: "SUBMIT_REJECTED", operator: "张三", role: "IQC 检验员", terminal: "PAD-IQC-02", reason: "AQL 自动判定不合格，触发 MRB-20261209-001", snapshot: "PENDING -> HOLD_REJECTED (is_stock_locked=true)" },
    { time: "2026-12-09 09:10:05", entity: "IQC-20261209-0003", action: "SUBMIT_PASSED", operator: "张三", role: "IQC 检验员", terminal: "PAD-IQC-01", reason: "全部检验项符合 SIP V1.0", snapshot: "INSPECTING -> PASSED (is_stock_locked=false)" },
    { time: "2026-12-09 08:22:31", entity: "LOT-20261209-0001", action: "RECEIPT_LOCKED", operator: "王五", role: "仓库收货员", terminal: "PDA-WH-01", reason: "ERP 收料同步生成待检批次", snapshot: "INIT -> PENDING_INSPECTION (is_stock_locked=true)" }
  ]
};

function nowStr() {
  const d = new Date();
  const pad = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function getRole() {
  return ROLES[STATE.currentRole];
}

function toast(msg, type = "info") {
  const box = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

function addAudit(entity, action, reason, snapshot) {
  const r = getRole();
  STATE.auditLogs.unshift({
    time: nowStr(),
    entity,
    action,
    operator: r.name,
    role: r.title,
    terminal: STATE.terminalMode === "pda" ? "PAD-IQC-LIVE" : "PC-WEB-01",
    reason,
    snapshot
  });
}

function calcAql(qty, level) {
  let n = qty <= 90 ? 13 : qty <= 150 ? 20 : qty <= 280 ? 32 : qty <= 500 ? 50 : qty <= 1200 ? 80 : 125;
  let acMa = n <= 20 ? 0 : n <= 50 ? 1 : n <= 80 ? 2 : 3;
  if (level === "TIGHTENED") {
    n = Math.min(qty, Math.round(n * 1.25));
    acMa = Math.max(0, acMa - 1);
  }
  return { n: Math.min(qty, n), crAc: 0, crRe: 1, maAc: acMa, maRe: acMa + 1, miAc: acMa + 2, miRe: acMa + 3 };
}

function statusChip(st) {
  const m = STATUS_META[st] || { label: st, cls: "chip-closed" };
  return `<span class="chip ${m.cls}">${m.label}</span>`;
}

function updateBadges() {
  const pending = STATE.orders.filter(o => o.status === "PENDING_INSPECTION" || o.status === "URGENT_RELEASED").length;
  const inspecting = STATE.orders.filter(o => o.status === "PENDING_INSPECTION" || o.status === "INSPECTING" || o.status === "URGENT_RELEASED").length;
  const openMrb = STATE.mrbs.filter(m => m.status === "OPEN").length;
  const alerts = STATE.tighteningAlerts.filter(a => !a.applied).length;
  document.getElementById("badge-pending").textContent = pending;
  document.getElementById("badge-inspecting").textContent = inspecting;
  document.getElementById("badge-mrb").textContent = openMrb;
  document.getElementById("badge-alerts").textContent = alerts;
  document.getElementById("draft-count").textContent = STATE.offlineDrafts.length;
}

function setTerminalMode(mode) {
  STATE.terminalMode = mode;
  document.body.classList.toggle("pda-mode", mode === "pda");
  document.getElementById("btn-mode-pc").classList.toggle("active", mode === "pc");
  document.getElementById("btn-mode-pda").classList.toggle("active", mode === "pda");
  if (mode === "pda" && !["ui-001", "ui-002", "ui-004"].includes(STATE.currentView)) {
    STATE.currentView = "ui-004";
  }
  render();
  toast(mode === "pda" ? "已切换至 PDA / 工业平板现场模式（按钮>=48px，支持扫码回车）" : "已切换至 PC 管理后台模式", "ok");
}

function switchRole(roleKey) {
  STATE.currentRole = roleKey;
  render();
  const r = getRole();
  toast(`已切换身份：${r.name}（${r.title}）${r.canSeePrice ? " · 可见采购单价" : " · 采购单价已脱敏"}`, "info");
}

function togglePrdDrawer() {
  const d = document.getElementById("prd-drawer");
  const btn = document.getElementById("btn-prd-drawer");
  d.classList.toggle("hidden");
  btn.classList.toggle("active", !d.classList.contains("hidden"));
  renderPrdDrawer();
}

function renderPrdDrawer() {
  const list = PRD_ANNOTATIONS[STATE.currentView] || [];
  document.getElementById("prd-drawer-content").innerHTML = list.map(item => `
    <div class="prd-card">
      <div class="tag-row">
        <span class="chip chip-code">${item.ui}</span>
        <span class="chip chip-inspecting">${item.fr}</span>
        <span class="chip chip-pending">${item.rule}</span>
      </div>
      <div>${item.desc}</div>
    </div>
  `).join("") + `
    <div class="prd-card">
      <strong>当前角色权限摘要（${getRole().title}）</strong>
      <div class="small muted" style="margin-top:6px;">
        · 查看采购单价：${getRole().canSeePrice ? "✅ 可见" : "🔒 已脱敏"}<br/>
        · IQC 检验提交：${getRole().canInspect ? "✅ 允许" : "❌ 禁止"}<br/>
        · MRB 终审放行：${getRole().canMrbDecide ? "✅ 允许 (校验 SoD)" : "❌ 禁止"}<br/>
        · 反审核红冲：${getRole().canReverse ? "✅ 允许 (校验下游过账)" : "❌ 禁止"}
      </div>
    </div>
  `;
}

function toggleOffline() {
  STATE.isOffline = !STATE.isOffline;
  document.getElementById("offline-banner").style.display = STATE.isOffline ? "flex" : "none";
  document.getElementById("net-status-label").textContent = STATE.isOffline ? "断网（弱网暂存中）" : "在线（ERP 连通）";
  toast(STATE.isOffline ? "已模拟原料仓月台弱网断线，现场录入将转入本地草稿" : "已恢复工厂内网连接", STATE.isOffline ? "warn" : "ok");
}

function syncOfflineDrafts() {
  STATE.isOffline = false;
  document.getElementById("offline-banner").style.display = "none";
  document.getElementById("net-status-label").textContent = "在线（ERP 连通）";
  if (!STATE.offlineDrafts.length) {
    toast("已恢复联网，当前无待补传草稿", "ok");
    return;
  }
  const count = STATE.offlineDrafts.length;
  STATE.offlineDrafts.forEach(d => {
    const o = STATE.orders.find(x => x.docNo === d.docNo);
    if (o) {
      o.isOfflineEntry = true;
      completeInspectionSubmission(o, d.resultStatus, d.summary, true);
    }
  });
  STATE.offlineDrafts = [];
  render();
  toast(`联网成功！已按幂等键补传 ${count} 条离线检验草稿并标注离线补录标记`, "ok");
}

function navigate(viewId) {
  STATE.currentView = viewId;
  render();
}

function openModal(html) {
  document.getElementById("modal-box").innerHTML = html;
  document.getElementById("modal-backdrop").classList.add("open");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.remove("open");
}

/* ==================== UI-001: 来料待检任务台 ==================== */
function renderUI001() {
  const r = getRole();
  const rows = STATE.orders.map(o => `
    <tr>
      <td class="mono"><strong>${o.lotNo}</strong><div class="small muted">${o.docNo}</div></td>
      <td class="mono">${o.erpReceiptNo}<div class="small muted">${o.poNo}</div></td>
      <td><strong>${o.materialName}</strong><div class="mono small muted">${o.materialCode} · SIP ${o.sipVersion}</div></td>
      <td>${o.supplierName}<div class="mono small muted">供批: ${o.supplierLotNo}</div></td>
      <td class="mono">${o.receivedQty} ${o.unit}</td>
      <td class="mono">${r.canSeePrice ? "¥" + o.unitPrice.toFixed(2) : '<span class="muted">🔒 已脱敏</span>'}</td>
      <td>${statusChip(o.status)} ${o.isStockLocked ? '<div class="small muted">🔒 入库锁定</div>' : '<div class="small" style="color:#15803d;">🔓 允许入库</div>'}</td>
      <td>
        <div style="display:flex;gap:5px;flex-wrap:wrap;">
          ${(o.status === "PENDING_INSPECTION" || o.status === "INSPECTING" || o.status === "URGENT_RELEASED") ? `<button class="btn btn-sm btn-primary" onclick="startInspect('${o.docNo}')">去检验</button>` : ""}
          <button class="btn btn-sm" onclick="showLabelModal('${o.lotNo}')">打印标签</button>
          <button class="btn btn-sm" onclick="jumpTrace('${o.lotNo}')">追溯</button>
        </div>
      </td>
    </tr>
  `).join("");

  return `
    <div class="view-header">
      <div>
        <h1>来料待检任务与收料报检台 <span class="chip chip-code">UI-001</span></h1>
        <div class="view-desc">承接 FR-001：金蝶 ERP 采购收料单幂等同步，收料即打印待检条码并默认冻结库存状态锁。</div>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-primary" onclick="simulateErpReceipt(false)">+ 模拟 ERP 推送新收料单</button>
        <button class="btn btn-warn" onclick="simulateErpReceipt(true)">演示重复收料幂等拦截 (RULE-001)</button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-box warn"><div class="kpi-label">待检验 / 急放补检</div><div class="kpi-val">${STATE.orders.filter(o => ["PENDING_INSPECTION","URGENT_RELEASED"].includes(o.status)).length}</div><div class="kpi-sub">默认 is_stock_locked=true</div></div>
      <div class="kpi-box ok"><div class="kpi-label">合格 / 特采放行</div><div class="kpi-val">${STATE.orders.filter(o => ["PASSED","MRB_CONCESSION"].includes(o.status)).length}</div><div class="kpi-sub">可扫码入良品仓</div></div>
      <div class="kpi-box danger"><div class="kpi-label">不合格冻结 / MRB中</div><div class="kpi-val">${STATE.orders.filter(o => ["HOLD_REJECTED","MRB_REVIEWING"].includes(o.status)).length}</div><div class="kpi-sub">仓库红屏强拦截</div></div>
      <div class="kpi-box"><div class="kpi-label">当前单价可见性 (RBAC)</div><div class="kpi-val" style="font-size:17px;">${r.canSeePrice ? "明文可见" : "已脱敏隐藏"}</div><div class="kpi-sub">当前身份：${r.title}</div></div>
    </div>

    <div class="card">
      <div class="card-title"><span>华东一厂原料仓 · 来料批次队列（共 ${STATE.orders.length} 批）</span><span class="small muted mono">SSOT: ERP 收料单 -> IQC 批次锁</span></div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr><th>批次号 / 检验单号</th><th>ERP 收料 / 采购单</th><th>物料信息 / SIP</th><th>供应商 / 供方批号</th><th>数量</th><th>采购单价</th><th>批次质量状态</th><th>操作</th></tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
    </div>
  `;
}

function simulateErpReceipt(isDuplicate) {
  if (!getRole().canScanReceipt) {
    toast(`权限拦截（RBAC）：${getRole().title} 无收料建单权限，请切换为“仓库收货员”或“品质经理”`, "danger");
    return;
  }
  if (isDuplicate) {
    addAudit("REC-20261209-018", "IDEMPOTENT_BLOCK", "重复推送已存在收料行 REC-20261209-018#1", "HTTP 409 Conflict: 返回已有批次 LOT-20261209-0001");
    toast("幂等拦截成功（RULE-001 / 409）：收料单 REC-20261209-018 第 1 行已存在批次 LOT-20261209-0001，禁止重复建单！", "warn");
    render();
    return;
  }
  const seq = String(STATE.orders.length + 1).padStart(4, "0");
  const newOrder = {
    docNo: `IQC-20261209-${seq}`,
    lotNo: `LOT-20261209-${seq}`,
    parentLotNo: null,
    erpReceiptNo: `REC-20261209-0${20 + STATE.orders.length}`,
    erpLineNo: 1,
    poNo: `PO-202612-04${20 + STATE.orders.length}`,
    supplierCode: "SUP-0315",
    supplierName: "精工紧固件科技",
    supplierLotNo: `JG-261209-B${seq}`,
    materialCode: "MAT-EL-M825",
    materialName: "镀锌法兰螺栓 M8×25 (10.9级)",
    receivedQty: 1000,
    unit: "颗",
    unitPrice: 0.68,
    sipVersion: STATE.sips.find(s => s.materialCode === "MAT-EL-M825").version,
    inspectionLevel: "NORMAL",
    status: "PENDING_INSPECTION",
    isStockLocked: true,
    fgShipmentLock: false,
    erpStockinPosted: false,
    inspectorName: null,
    inspectedAt: null,
    isOfflineEntry: false,
    measuredSummary: null,
    timeline: [
      { time: nowStr().slice(0, 16), actor: `${getRole().name}（${getRole().title}）`, event: `扫码同步 ERP 收料单生成待检批次 LOT-20261209-${seq}，入库锁生效` }
    ]
  };
  STATE.orders.unshift(newOrder);
  addAudit(newOrder.lotNo, "RECEIPT_LOCKED", "ERP 收料同步并打印待检码", `INIT -> PENDING_INSPECTION (is_stock_locked=true)`);
  toast(`已同步 ERP 新收料单并生成锁定批次 ${newOrder.lotNo}`, "ok");
  render();
  showLabelModal(newOrder.lotNo);
}

function startInspect(docNo) {
  STATE.activeInspectDocNo = docNo;
  navigate("ui-004");
}

function showLabelModal(lotNo) {
  const o = STATE.orders.find(x => x.lotNo === lotNo);
  if (!o) return;
  const st = STATUS_META[o.status]?.label || o.status;
  openModal(`
    <h3 style="margin-top:0;">70mm × 50mm 热敏批次状态标签预览（ZPL 打印仿真）</h3>
    <div class="thermal-label">
      <div class="thermal-head">
        <div><strong>华东一厂 PLT-HD01</strong><div class="small">IQC 质量状态卡</div></div>
        <div class="thermal-stamp ${o.status}">${st.split("（")[0]}</div>
      </div>
      <div class="small"><strong>批次号:</strong> ${o.lotNo}</div>
      <div class="small"><strong>物料:</strong> ${o.materialCode} ${o.materialName}</div>
      <div class="small"><strong>供应商:</strong> ${o.supplierName} (${o.supplierLotNo})</div>
      <div class="small"><strong>数量:</strong> ${o.receivedQty} ${o.unit} &nbsp;|&nbsp; <strong>检验员:</strong> ${o.inspectorName || "待检"}</div>
      <div class="fake-barcode"></div>
      <div style="text-align:center;font-size:11px;">*${o.lotNo}*</div>
    </div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;">
      <button class="btn" onclick="closeModal()">关闭</button>
      <button class="btn btn-primary" onclick="toast('已发送 ZPL 指令至热敏打印机 ZEBRA-WH-01','ok');closeModal();">确认打印标签</button>
    </div>
  `);
}

/* ==================== UI-002: 入库扫码防错校验 ==================== */
function renderUI002() {
  const quickBtns = STATE.orders.slice(0, 5).map(o => `
    <button class="btn btn-sm" onclick="runStockInCheck('${o.lotNo}')">
      扫 <span class="mono">${o.lotNo}</span> (${STATUS_META[o.status].label.split("（")[0]})
    </button>
  `).join("");

  let bannerHtml = `<div class="muted small">提示：扫描或点击上方模拟批次条码，体验 RULE-003 仓管入库强防错拦截。</div>`;
  if (STATE.lastStockCheck) {
    const c = STATE.lastStockCheck;
    bannerHtml = `
      <div class="result-banner ${c.level}">
        <h2>${c.headline}</h2>
        <div class="mono" style="margin-bottom:6px;">批次: ${c.lotNo} ｜ 物料: ${c.materialName} ｜ 当前状态: ${c.statusLabel}</div>
        <div>${c.detail}</div>
        ${c.allowConfirm ? `<div style="margin-top:12px;"><button class="btn btn-ok btn-lg" onclick="confirmStockIn('${c.lotNo}')">确认上架入良品仓（回写 ERP 过账）</button></div>` : ""}
      </div>
    `;
  }

  return `
    <div class="view-header">
      <div>
        <h1>仓管 PDA 入库前批次状态防错校验 <span class="chip chip-code">UI-002</span></h1>
        <div class="view-desc">承接 FR-002 / RULE-003：扫码实时核验批次锁，杜绝待检与不合格物料误入良品仓或误发产线。</div>
      </div>
    </div>

    <div class="card">
      <div class="scan-box">
        <input id="stockin-scan-input" placeholder="请用扫码枪扫描或输入批次号（按 Enter 校验）..." onkeydown="if(event.key==='Enter') runStockInCheck(this.value)" />
        <button class="btn btn-primary btn-lg" onclick="runStockInCheck(document.getElementById('stockin-scan-input').value)">立即校验</button>
      </div>
      <div class="toolbar">
        <span class="small muted">快捷模拟扫码：</span>
        ${quickBtns}
      </div>
      ${bannerHtml}
    </div>
  `;
}

function runStockInCheck(lotInput) {
  if (!getRole().canStockInCheck) {
    toast(`权限拦截（RBAC）：${getRole().title} 无仓库入库校验权限，请切至“仓库收货员”或“品质经理”`, "danger");
    return;
  }
  const lotNo = (lotInput || "").trim();
  const o = STATE.orders.find(x => x.lotNo.toLowerCase() === lotNo.toLowerCase());
  if (!o) {
    STATE.lastStockCheck = { level: "block", headline: "❌ 未找到该批次条码（拒绝入库）", lotNo: lotNo || "(空)", materialName: "-", statusLabel: "不存在", detail: "请核对是否已先完成 ERP 收料贴标（FR-001）。", allowConfirm: false };
    render();
    return;
  }
  const stLabel = STATUS_META[o.status]?.label || o.status;
  if (o.status === "PASSED" && !o.isStockLocked) {
    STATE.lastStockCheck = { level: "allow", headline: "✅ 绿灯放行：允许入良品仓", lotNo: o.lotNo, materialName: o.materialName, statusLabel: stLabel, detail: o.erpStockinPosted ? "该批次已完成 ERP 入库过账，请勿重复上架。" : "IQC 检验合格且未锁定，请上架至良品区并确认过账。", allowConfirm: !o.erpStockinPosted };
    toast(`批次 ${o.lotNo} 校验通过，允许入良品仓`, "ok");
  } else if (o.status === "MRB_CONCESSION" && !o.isStockLocked) {
    STATE.lastStockCheck = { level: "warn", headline: "⚠ 黄灯特采放行：须贴黄色特采标识入库", lotNo: o.lotNo, materialName: o.materialName, statusLabel: stLabel, detail: "该批次经品质经理 MRB 让步特采，请专区隔离存放并向产线明确标识限用条件。", allowConfirm: !o.erpStockinPosted };
    toast(`批次 ${o.lotNo} 为 MRB 特采放行，请按专区隔离入库`, "warn");
  } else {
    addAudit(o.lotNo, "STOCKIN_BLOCKED", `仓管尝试扫描冻结批次(${o.status})入良品仓被系统强拦截`, "HTTP 422: is_stock_locked=true");
    STATE.lastStockCheck = { level: "block", headline: "⛔ 红屏强拦截：禁止入良品仓！", lotNo: o.lotNo, materialName: o.materialName, statusLabel: stLabel, detail: `拦截规则 RULE-003 生效：当前批次仍处于【${stLabel}】冻结状态，系统已自动阻止入库并记入合规审计日志，请移至待检区或不合格隔离区！`, allowConfirm: false };
    toast(`防错拦截成功！禁止 ${o.lotNo}（${stLabel}）入良品仓`, "danger");
  }
  render();
}

function confirmStockIn(lotNo) {
  const o = STATE.orders.find(x => x.lotNo === lotNo);
  if (!o) return;
  o.erpStockinPosted = true;
  o.timeline.push({ time: nowStr().slice(0, 16), actor: `${getRole().name}（${getRole().title}）`, event: "PDA 扫码校验通过，已确认上架入良品仓并回写 ERP 过账" });
  addAudit(o.lotNo, "ERP_STOCKIN_POSTED", "仓管扫码确认入良品仓", "erp_stockin_posted: false -> true");
  STATE.lastStockCheck.allowConfirm = false;
  STATE.lastStockCheck.detail = "已确认上架并完成 ERP 入库过账（后续若尝试反审核将被 RULE-008 阻断）。";
  toast(`批次 ${o.lotNo} 已确认入良品仓并回写 ERP 过账`, "ok");
  render();
}

/* ==================== UI-003: SIP 规范与 AQL 方案 ==================== */
function renderUI003() {
  const cards = STATE.sips.map(s => {
    const sample500 = calcAql(500, s.level);
    return `
      <div class="card">
        <div class="card-title">
          <span>${s.materialName} <span class="mono small muted">(${s.materialCode})</span></span>
          <div style="display:flex;gap:6px;align-items:center;">
            <span class="chip chip-inspecting mono">当前生效 ${s.version}</span>
            <span class="chip ${s.level === "TIGHTENED" ? "chip-rejected" : "chip-passed"}">${s.level === "TIGHTENED" ? "加严检验" : "正常检验"}</span>
            <button class="btn btn-sm btn-primary" onclick="bumpSipVersion('${s.materialCode}')">发布升版 (RULE-004)</button>
          </div>
        </div>
        <div class="small muted" style="margin-bottom:10px;">
          图号：<span class="mono">${s.drawingNo}</span> ｜ GB/T 2828.1 一般水平 II：CR=${s.aqlCr} / MA=${s.aqlMa} / MI=${s.aqlMi} ｜ 示例（来料 500 件）：抽样 <strong class="mono">n=${sample500.n}, Ac=${sample500.maAc}, Re=${sample500.maRe}</strong>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>项目编码</th><th>检验项目</th><th>类型</th><th>缺陷等级</th><th>规格范围 (LSL ~ USL)</th><th>推荐量具</th></tr></thead>
            <tbody>
              ${s.items.map(it => `
                <tr>
                  <td class="mono">${it.code}</td>
                  <td><strong>${it.name}</strong></td>
                  <td>${it.type === "QUANTITATIVE" ? "计量型" : "计数型"}</td>
                  <td><span class="chip ${it.defectClass === "CR" ? "chip-rejected" : "chip-pending"}">${it.defectClass}</span></td>
                  <td class="mono">${it.lsl !== null ? `${it.lsl} ~ ${it.usl}` : "目视/功能判定"}</td>
                  <td>${it.tool}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }).join("");

  return `
    <div class="view-header">
      <div>
        <h1>物料检验规范（SIP）版本与 AQL 抽样方案 <span class="chip chip-code">UI-003</span></h1>
        <div class="view-desc">承接 FR-003 / RULE-004：发布新版本 SIP 自动归档旧版，在途/历史检验单固化原快照版本不受影响。</div>
      </div>
    </div>
    ${cards}
  `;
}

function bumpSipVersion(matCode) {
  if (!getRole().canEditSip) {
    toast(`权限拦截（RBAC）：${getRole().title} 无权修改/发布 SIP 规范，请切至“SQE/品质主管”或“品质经理”`, "danger");
    return;
  }
  const s = STATE.sips.find(x => x.materialCode === matCode);
  if (!s) return;
  const oldV = s.version;
  const m = oldV.match(/^V(\d+)\.(\d+)$/);
  s.version = m ? `V${m[1]}.${Number(m[2]) + 1}` : "V2.0";
  addAudit(matCode, "SIP_VERSION_PUBLISHED", `发布新版本检验规范，旧版 ${oldV} 自动归档`, `sip_version: ${oldV} -> ${s.version}`);
  toast(`已发布 ${matCode} 新版规范 ${s.version}！历史检验单仍锁定旧版 ${oldV} 快照（RULE-004）`, "ok");
  render();
}

/* ==================== UI-004: IQC 现场扫码抽检执行 ==================== */
function renderUI004() {
  const inspectable = STATE.orders.filter(o => ["PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"].includes(o.status));
  let active = STATE.orders.find(o => o.docNo === STATE.activeInspectDocNo);
  if (!active || !["PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"].includes(active.status)) {
    active = inspectable[0] || STATE.orders[0];
    if (active) STATE.activeInspectDocNo = active.docNo;
  }

  const sip = STATE.sips.find(s => s.materialCode === active.materialCode) || STATE.sips[0];
  const aql = calcAql(active.receivedQty, active.inspectionLevel);
  const canSubmit = ["PENDING_INSPECTION", "INSPECTING", "URGENT_RELEASED"].includes(active.status);

  const itemRows = sip.items.map((it, idx) => {
    if (it.type === "QUANTITATIVE") {
      const defVal = ((it.lsl + it.usl) / 2).toFixed(2);
      return `
        <tr>
          <td class="mono">${it.code}</td>
          <td><strong>${it.name}</strong><div class="small muted">量具：${it.tool}</div></td>
          <td><span class="chip ${it.defectClass === "CR" ? "chip-rejected" : "chip-pending"}">${it.defectClass}</span></td>
          <td class="mono">${it.lsl} ~ ${it.usl}</td>
          <td>
            <input type="number" step="0.01" class="input mono quant-input" data-lsl="${it.lsl}" data-usl="${it.usl}" data-name="${it.name}" data-class="${it.defectClass}" value="${defVal}" oninput="recalcInspectJudgment()" style="width:120px;min-height:40px;" />
          </td>
          <td id="item-res-${idx}"><span class="chip chip-passed">合格</span></td>
        </tr>
      `;
    }
    return `
      <tr>
        <td class="mono">${it.code}</td>
        <td><strong>${it.name}</strong><div class="small muted">量具：${it.tool}</div></td>
        <td><span class="chip ${it.defectClass === "CR" ? "chip-rejected" : "chip-pending"}">${it.defectClass}</span></td>
        <td>不良数 (Ac=${it.defectClass === "CR" ? 0 : aql.maAc})</td>
        <td>
          <input type="number" min="0" class="input mono attr-input" data-class="${it.defectClass}" data-name="${it.name}" value="0" oninput="recalcInspectJudgment()" style="width:120px;min-height:40px;" />
        </td>
        <td id="item-res-${idx}"><span class="chip chip-passed">合格</span></td>
      </tr>
    `;
  }).join("");

  return `
    <div class="view-header">
      <div>
        <h1>工业平板 / PDA 扫码抽检执行端 <span class="chip chip-code">UI-004</span></h1>
        <div class="view-desc">承接 FR-004 / RULE-005 & RULE-006：扫码带出固化 SIP 与 AQL 抽样数，超差自动标红拦截，支持弱网离线暂存。</div>
      </div>
    </div>

    <div class="card">
      <div class="scan-box">
        <input id="iqc-scan-input" placeholder="扫描待检批次条码调单（如 LOT-20261209-0001）..." onkeydown="if(event.key==='Enter') selectInspectByLot(this.value)" />
        <button class="btn btn-primary btn-lg" onclick="selectInspectByLot(document.getElementById('iqc-scan-input').value)">扫码调单</button>
      </div>
      <div class="toolbar">
        <span class="small muted">选择待检任务：</span>
        ${inspectable.length ? inspectable.map(o => `
          <button class="btn btn-sm ${o.docNo === active.docNo ? "btn-primary" : ""}" onclick="STATE.activeInspectDocNo='${o.docNo}';render();">
            <span class="mono">${o.lotNo}</span> · ${o.materialName.slice(0, 10)}
          </button>
        `).join("") : '<span class="small muted">当前所有待检批次已检完，可在 UI-001 模拟新 ERP 收料单。</span>'}
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>当前检验单：<span class="mono">${active.docNo}</span> / 批次 <span class="mono">${active.lotNo}</span></span>
        <span>${statusChip(active.status)}</span>
      </div>
      <div class="kpi-grid" style="margin-bottom:14px;">
        <div class="kpi-box"><div class="kpi-label">物料与固化规范</div><div style="font-weight:700;margin-top:4px;">${active.materialName}</div><div class="small mono muted">${active.materialCode} · SIP ${active.sipVersion}</div></div>
        <div class="kpi-box"><div class="kpi-label">来料数量 / 供应商</div><div class="kpi-val" style="font-size:20px;">${active.receivedQty} ${active.unit}</div><div class="small muted">${active.supplierName}</div></div>
        <div class="kpi-box warn"><div class="kpi-label">AQL 抽样方案 (${active.inspectionLevel === "TIGHTENED" ? "加严" : "正常"})</div><div class="kpi-val" style="font-size:20px;">n=${aql.n}</div><div class="small mono">CR: 0/1 · MA: Ac ${aql.maAc}/Re ${aql.maRe}</div></div>
        <div class="kpi-box" id="live-judge-box"><div class="kpi-label">系统实时 AQL 判定</div><div class="kpi-val" style="font-size:20px;color:#15803d;" id="live-judge-text">建议合格</div><div class="small muted" id="live-judge-sub">所有检验项在规格内</div></div>
      </div>

      <div class="table-wrap">
        <table>
          <thead><tr><th>编码</th><th>检验项目</th><th>缺陷级</th><th>标准 / AQL</th><th>实测值 / 不良数（试着改超差！）</th><th>单项判定</th></tr></thead>
          <tbody>${itemRows}</tbody>
        </table>
      </div>

      <div class="form-grid" style="margin-top:14px;">
        <div class="field">
          <label>不良现场拍照 / 附件（不合格时必传）</label>
          <select id="inspect-photo" class="input">
            <option value="">（未上传照片）</option>
            <option value="IMG_DEFECT_01.jpg">📷 已拍：IMG_DEFECT_01.jpg（尺寸/外观超差特写）</option>
          </select>
        </div>
        <div class="field">
          <label>检验备注 / 缺陷现象描述</label>
          <input id="inspect-note" class="input" placeholder="如：来料包装完好，实测数据已核对..." />
        </div>
      </div>

      <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:16px;">
        <button class="btn btn-ok btn-lg" ${canSubmit ? "" : "disabled"} onclick="submitInspection('${active.docNo}', 'PASSED')">✅ 提交合格放行（解锁入库）</button>
        <button class="btn btn-danger btn-lg" ${canSubmit ? "" : "disabled"} onclick="submitInspection('${active.docNo}', 'HOLD_REJECTED')">⛔ 提交不合格冻结（触发 MRB）</button>
        <button class="btn btn-lg" onclick="fillDemoOutOfSpec()">⚡ 一键填入超差实测值（测试 RULE-005 拦截）</button>
      </div>
    </div>
  `;
}

function selectInspectByLot(lotInput) {
  const o = STATE.orders.find(x => x.lotNo.toLowerCase() === (lotInput || "").trim().toLowerCase());
  if (!o) {
    toast("未找到对应批次号，请核对条码", "danger");
    return;
  }
  STATE.activeInspectDocNo = o.docNo;
  render();
  toast(`已扫码调出检验单 ${o.docNo}（SIP ${o.sipVersion}）`, "ok");
}

function fillDemoOutOfSpec() {
  const firstQuant = document.querySelector(".quant-input");
  if (firstQuant) {
    const usl = Number(firstQuant.dataset.usl);
    firstQuant.value = (usl + 0.08).toFixed(2);
  }
  const photo = document.getElementById("inspect-photo");
  if (photo) photo.value = "IMG_DEFECT_01.jpg";
  const note = document.getElementById("inspect-note");
  if (note) note.value = "实测尺寸超上限 +0.08mm，已拍照留证";
  recalcInspectJudgment();
  toast("已模拟超差数据！现在点击“提交合格放行”可验证 RULE-005 强拦截，或点击“提交不合格冻结”触发 MRB", "warn");
}

function evaluateCurrentInspection(docNo) {
  const o = STATE.orders.find(x => x.docNo === docNo);
  const aql = calcAql(o.receivedQty, o.inspectionLevel);
  let crFail = 0, maFail = 0, reasons = [];

  document.querySelectorAll(".quant-input").forEach((inp, i) => {
    const val = Number(inp.value);
    const lsl = Number(inp.dataset.lsl);
    const usl = Number(inp.dataset.usl);
    const cls = inp.dataset.class;
    const out = isNaN(val) || val < lsl || val > usl;
    inp.classList.toggle("out-of-spec", out);
    const rowCell = inp.closest("tr")?.lastElementChild;
    if (rowCell) rowCell.innerHTML = out ? '<span class="chip chip-rejected">超差 FAIL</span>' : '<span class="chip chip-passed">合格 PASS</span>';
    if (out) {
      if (cls === "CR") crFail++; else maFail++;
      reasons.push(`${inp.dataset.name} 实测 ${val} 超出 [${lsl}, ${usl}]`);
    }
  });

  document.querySelectorAll(".attr-input").forEach(inp => {
    const cnt = Number(inp.value) || 0;
    const cls = inp.dataset.class;
    const limit = cls === "CR" ? 0 : aql.maAc;
    const out = cnt > limit;
    inp.classList.toggle("out-of-spec", out);
    const rowCell = inp.closest("tr")?.lastElementChild;
    if (rowCell) rowCell.innerHTML = out ? `<span class="chip chip-rejected">超 AQL (${cnt}>${limit})</span>` : '<span class="chip chip-passed">合格 PASS</span>';
    if (out) {
      if (cls === "CR") crFail += cnt; else maFail += cnt;
      reasons.push(`${inp.dataset.name} 不良数 ${cnt} 超接收限 ${limit}`);
    }
  });

  const autoPass = crFail === 0 && maFail === 0;
  return { autoPass, reasons };
}

function recalcInspectJudgment() {
  const res = evaluateCurrentInspection(STATE.activeInspectDocNo);
  const txt = document.getElementById("live-judge-text");
  const sub = document.getElementById("live-judge-sub");
  const box = document.getElementById("live-judge-box");
  if (!txt) return;
  if (res.autoPass) {
    txt.textContent = "建议合格 (PASS)";
    txt.style.color = "#15803d";
    sub.textContent = "所有检验项均满足 AQL 与规格公差";
    box.className = "kpi-box ok";
  } else {
    txt.textContent = "自动判不合格 (FAIL)";
    txt.style.color = "#dc2626";
    sub.textContent = res.reasons[0] || "存在超差项";
    box.className = "kpi-box danger";
  }
}

function submitInspection(docNo, intendedStatus) {
  if (!getRole().canInspect) {
    toast(`权限拦截（RBAC）：${getRole().title} 无权执行检验提交，请切至“IQC 检验员”或“SQE/品质主管”`, "danger");
    return;
  }
  const o = STATE.orders.find(x => x.docNo === docNo);
  const evalRes = evaluateCurrentInspection(docNo);

  if (intendedStatus === "PASSED" && !evalRes.autoPass) {
    addAudit(docNo, "RULE_005_BLOCKED", "尝试将超差批次强行改判合格被 RULE-005 阻断", evalRes.reasons.join("; "));
    toast("⛔ 规则拦截（RULE-005 / 422）：存在超差或超 AQL 缺陷项，禁止普通检验员强行改判合格！必须提交不合格冻结并走 MRB 特采流程。", "danger");
    return;
  }

  const photo = document.getElementById("inspect-photo")?.value || "";
  const note = document.getElementById("inspect-note")?.value?.trim() || "";
  if (intendedStatus === "HOLD_REJECTED" && !photo) {
    toast("校验提示：提交不合格判定时必须上传至少 1 张现场不良照片留证！", "warn");
    return;
  }

  const summary = intendedStatus === "PASSED"
    ? `实测达标放行。${note || "全部指标在规格范围内。"}`
    : `${evalRes.reasons.join("；") || "现场判定不合格"}。${note} [附件:${photo}]`;

  if (STATE.isOffline) {
    STATE.offlineDrafts.push({ docNo, resultStatus: intendedStatus, summary, savedAt: nowStr() });
    toast(`断网暂存成功（EX-05）：检验单 ${docNo} 已写入本地离线草稿，待联网后一键幂等补传！`, "warn");
    updateBadges();
    return;
  }

  completeInspectionSubmission(o, intendedStatus, summary, false);
  render();
}

function completeInspectionSubmission(o, status, summary, wasOffline) {
  const prev = o.status;
  o.inspectorName = getRole().name;
  o.inspectedAt = nowStr().slice(0, 16);
  o.measuredSummary = summary;

  if (status === "PASSED") {
    o.status = "PASSED";
    o.isStockLocked = false;
    if (o.fgShipmentLock) {
      o.fgShipmentLock = false;
      o.timeline.push({ time: o.inspectedAt, actor: `${getRole().name}（${getRole().title}）`, event: "急放留样补检合格，自动解除下游成品出货锁！" });
    }
    o.timeline.push({ time: o.inspectedAt, actor: `${getRole().name}（${getRole().title}）`, event: `${wasOffline ? "[离线补录] " : ""}AQL 抽检合格放行（PASSED），解除入库锁并推送 ERP` });
    addAudit(o.docNo, "SUBMIT_PASSED", summary, `${prev} -> PASSED (is_stock_locked=false, offline=${wasOffline})`);
    toast(`检验单 ${o.docNo} 已合格放行！入库锁已解除，可打印绿色合格标签。`, "ok");
  } else {
    o.status = "MRB_REVIEWING";
    o.isStockLocked = true;
    const mrbNo = `MRB-20261209-00${STATE.mrbs.length + 1}`;
    STATE.mrbs.unshift({
      mrbNo,
      docNo: o.docNo,
      lotNo: o.lotNo,
      materialCode: o.materialCode,
      materialName: o.materialName,
      supplierName: o.supplierName,
      qty: o.receivedQty,
      inspectorName: o.inspectorName,
      defectDesc: summary,
      engSign: { signed: false, by: null, opinion: "" },
      prodSign: { signed: false, by: null, opinion: "" },
      decision: null,
      approver: null,
      status: "OPEN"
    });
    o.timeline.push({ time: o.inspectedAt, actor: `${getRole().name}（${getRole().title}）`, event: `${wasOffline ? "[离线补录] " : ""}判定不合格冻结并自动触发审理单 ${mrbNo}${o.fgShipmentLock ? "【紧急召回告警：保持成品出货锁】" : ""}` });
    addAudit(o.docNo, "SUBMIT_REJECTED", summary, `${prev} -> MRB_REVIEWING (triggered ${mrbNo})`);
    toast(`批次 ${o.lotNo} 已自动冻结锁定并生成 ${mrbNo}，请前往 MRB 工作台评审！`, "danger");
  }
}

/* ==================== UI-005: MRB / 急放 / 反审核红冲 ==================== */
function renderUI005() {
  const mrbCards = STATE.mrbs.map(m => `
    <div class="card">
      <div class="card-title">
        <span><span class="mono">${m.mrbNo}</span> · 批次 <span class="mono">${m.lotNo}</span>（${m.materialName} · ${m.qty}）</span>
        <span class="chip ${m.status === "OPEN" ? "chip-mrb" : "chip-passed"}">${m.status === "OPEN" ? "待会签/终审" : "已裁定: " + m.decision}</span>
      </div>
      <div class="small" style="margin-bottom:10px;background:#fef2f2;border:1px solid #fecaca;padding:8px 10px;border-radius:6px;">
        <strong>不合格实测摘要：</strong>${m.defectDesc} ｜ 原检验员：<strong class="mono">${m.inspectorName}</strong>（SoD 约束：终审人不得为 ${m.inspectorName}）
      </div>
      <div class="grid-2" style="margin-bottom:12px;">
        <div class="prd-card">
          <strong>1. 研发/工艺部门会签：</strong> ${m.engSign.signed ? `<span class="chip chip-passed">已签 (${m.engSign.by})</span>` : `<span class="chip chip-pending">待会签</span>`}
          <div class="small muted" style="margin-top:6px;">${m.engSign.opinion || "尚未填写技术评估意见"}</div>
          ${m.status === "OPEN" && !m.engSign.signed ? `<button class="btn btn-sm btn-primary" style="margin-top:8px;" onclick="signMrb('${m.mrbNo}','eng')">提交工艺会签意见</button>` : ""}
        </div>
        <div class="prd-card">
          <strong>2. 生产部门会签：</strong> ${m.prodSign.signed ? `<span class="chip chip-passed">已签 (${m.prodSign.by})</span>` : `<span class="chip chip-pending">待会签</span>`}
          <div class="small muted" style="margin-top:6px;">${m.prodSign.opinion || "尚未填写产线影响与隔离评估"}</div>
          ${m.status === "OPEN" && !m.prodSign.signed ? `<button class="btn btn-sm btn-primary" style="margin-top:8px;" onclick="signMrb('${m.mrbNo}','prod')">提交生产会签意见</button>` : ""}
        </div>
      </div>
      ${m.status === "OPEN" ? `
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn btn-warn" onclick="decideMrb('${m.mrbNo}','MRB_CONCESSION')">终审：让步特采放行</button>
          <button class="btn btn-primary" onclick="openSplitModal('${m.mrbNo}')">终审：挑拣返工拆批 (EX-01)</button>
          <button class="btn btn-danger" onclick="decideMrb('${m.mrbNo}','RETURNED')">终审：退货供应商</button>
          <button class="btn" onclick="decideMrb('${m.mrbNo}','SCRAPPED')">终审：判定报废</button>
        </div>
      ` : `<div class="small muted">终审人：<strong>${m.approver}</strong> ｜ 终审结果：<strong>${m.decision}</strong></div>`}
    </div>
  `).join("");

  const urgentCandidates = STATE.orders.filter(o => o.status === "PENDING_INSPECTION");
  const reverseCandidates = STATE.orders.filter(o => ["PASSED", "MRB_CONCESSION"].includes(o.status));

  return `
    <div class="view-header">
      <div>
        <h1>MRB 在线会签、受控紧急放行与反审核红冲 <span class="chip chip-code">UI-005</span></h1>
        <div class="view-desc">承接 FR-005 & FR-006：落实职责分离（RULE-007）、挑拣拆批血缘（EX-01）、双签急放成品出货锁与下游过账反审核阻断（RULE-008）。</div>
      </div>
    </div>

    ${mrbCards}

    <div class="grid-2">
      <div class="card">
        <div class="card-title"><span>受控紧急放行（双签 + 锁成品出货）</span><span class="chip chip-urgent">FR-006</span></div>
        <p class="small muted">产线急缺料时，允许品质经理与生产总监双签紧急放行，强制挂起下游成品出货锁直至 IQC 24h 内补检合格。</p>
        ${urgentCandidates.length ? urgentCandidates.map(o => `
          <div class="prd-card" style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <div><strong class="mono">${o.lotNo}</strong><div class="small muted">${o.materialName} (${o.receivedQty}${o.unit})</div></div>
            <button class="btn btn-sm btn-warn" onclick="triggerUrgentRelease('${o.docNo}')">双签紧急放行</button>
          </div>
        `).join("") : '<div class="small muted">暂无处于待检状态的批次。</div>'}
      </div>

      <div class="card">
        <div class="card-title"><span>特权反审核 / 红冲（下游过账强拦截）</span><span class="chip chip-rejected">RULE-008</span></div>
        <p class="small muted">对比演示：未过账批次（如 LOT-20261209-0003）允许反审核重锁；已过账批次（LOT-20261208-0041）将被系统强阻断！</p>
        ${reverseCandidates.map(o => `
          <div class="prd-card" style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <div>
              <strong class="mono">${o.lotNo}</strong> ${statusChip(o.status)}
              <div class="small muted">ERP入库过账：<strong>${o.erpStockinPosted ? "🔴 已过账（禁止反审核）" : "🟢 未过账（允许红冲）"}</strong></div>
            </div>
            <button class="btn btn-sm btn-danger" onclick="reverseOrder('${o.docNo}')">反审核红冲</button>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function signMrb(mrbNo, dept) {
  if (!getRole().canMrbSign) {
    toast(`权限拦截（RBAC）：${getRole().title} 无 MRB 会签权限`, "danger");
    return;
  }
  const m = STATE.mrbs.find(x => x.mrbNo === mrbNo);
  if (!m) return;
  if (dept === "eng") {
    m.engSign = { signed: true, by: `${getRole().name}(工艺)`, opinion: "经工艺评估，超差项可在下道精加工工序修正，同意在可控条件下评审处置。" };
  } else {
    m.prodSign = { signed: true, by: `${getRole().name}(生产)`, opinion: "产线交期紧张，可安排专用工装隔离跟踪，服从品质经理终审决议。" };
  }
  addAudit(mrbNo, "MRB_SIGNED", `${dept === "eng" ? "工艺" : "生产"}部门完成线上会签`, `signed_by=${getRole().name}`);
  toast(`${mrbNo} ${dept === "eng" ? "工艺" : "生产"}会签意见已提交！`, "ok");
  render();
}

function decideMrb(mrbNo, targetStatus) {
  const r = getRole();
  if (!r.canMrbDecide) {
    toast(`权限拦截（RBAC）：仅“品质经理”具备 MRB 终审裁定权（当前为 ${r.title}）`, "danger");
    return;
  }
  const m = STATE.mrbs.find(x => x.mrbNo === mrbNo);
  if (!m) return;
  if (r.name === m.inspectorName) {
    addAudit(mrbNo, "SOD_BLOCKED", "原检验员尝试终审自己提交的不合格单被 RULE-007 阻断", `inspector==approver==${r.name}`);
    toast("⛔ 职责分离拦截（RULE-007 / 403）：原检验员不可终审同一批次的 MRB！", "danger");
    return;
  }
  if (targetStatus === "MRB_CONCESSION" && (!m.engSign.signed || !m.prodSign.signed)) {
    toast("⛔ 规则拦截（RULE-007 / 422）：执行让步特采前，工艺部与生产部必须全部完成线上会签！", "warn");
    return;
  }
  const o = STATE.orders.find(x => x.docNo === m.docNo);
  m.status = "APPROVED";
  m.decision = STATUS_META[targetStatus].label;
  m.approver = `${r.name}（${r.title}）`;
  o.status = targetStatus;
  o.isStockLocked = targetStatus !== "MRB_CONCESSION";
  o.timeline.push({ time: nowStr().slice(0, 16), actor: m.approver, event: `MRB 终审裁定：${m.decision}（${o.isStockLocked ? "保持锁定" : "解锁并打黄色特采标识"}）` });
  addAudit(mrbNo, `MRB_${targetStatus}`, `品质经理终审裁定 ${m.decision}`, `lot_status -> ${targetStatus}, is_stock_locked=${o.isStockLocked}`);
  toast(`${mrbNo} 已终审为【${m.decision}】，批次状态与追溯档案已实时更新！`, "ok");
  render();
}

function openSplitModal(mrbNo) {
  if (!getRole().canMrbDecide) {
    toast("权限拦截：仅品质经理可执行 MRB 挑拣拆批终审", "danger");
    return;
  }
  const m = STATE.mrbs.find(x => x.mrbNo === mrbNo);
  const passQty = Math.round(m.qty * 0.85);
  const retQty = m.qty - passQty;
  openModal(`
    <h3 style="margin-top:0;">MRB 挑拣返工拆批（EX-01 父子批次血缘）</h3>
    <p class="small muted">原批次 <strong class="mono">${m.lotNo}</strong> 总数量 <strong>${m.qty}</strong>。拆批后两子批数量之和必须严格等于 ${m.qty}。</p>
    <div class="form-grid">
      <div class="field"><label>挑拣合格待复检子批 (${m.lotNo}-A)</label><input id="split-a" type="number" class="input mono" value="${passQty}" /></div>
      <div class="field"><label>挑拣不良退货子批 (${m.lotNo}-B)</label><input id="split-b" type="number" class="input mono" value="${retQty}" /></div>
    </div>
    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;">
      <button class="btn" onclick="closeModal()">取消</button>
      <button class="btn btn-primary" onclick="executeSplit('${mrbNo}')">确认拆批并生成复检任务</button>
    </div>
  `);
}

function executeSplit(mrbNo) {
  const m = STATE.mrbs.find(x => x.mrbNo === mrbNo);
  const o = STATE.orders.find(x => x.docNo === m.docNo);
  const aQty = Number(document.getElementById("split-a").value);
  const bQty = Number(document.getElementById("split-b").value);
  if (aQty <= 0 || bQty <= 0 || aQty + bQty !== m.qty) {
    toast(`校验失败（EX-01）：子批数量之和(${aQty + bQty})必须严格等于原批数量(${m.qty})！`, "danger");
    return;
  }
  m.status = "APPROVED";
  m.decision = `挑拣拆批 (${aQty}复检 / ${bQty}退货)`;
  m.approver = `${getRole().name}（${getRole().title}）`;
  o.status = "SORTING_REWORK";
  o.timeline.push({ time: nowStr().slice(0, 16), actor: m.approver, event: `执行挑拣拆批：${o.lotNo}-A (${aQty} 待复检) + ${o.lotNo}-B (${bQty} 退货)` });

  const childA = { ...o, docNo: o.docNo + "-A", lotNo: o.lotNo + "-A", parentLotNo: o.lotNo, receivedQty: aQty, status: "PENDING_INSPECTION", isStockLocked: true, timeline: [{ time: nowStr().slice(0, 16), actor: m.approver, event: `由父批 ${o.lotNo} 挑拣拆分生成复检子批（${aQty}），待 IQC 复检` }] };
  const childB = { ...o, docNo: o.docNo + "-B", lotNo: o.lotNo + "-B", parentLotNo: o.lotNo, receivedQty: bQty, status: "RETURNED", isStockLocked: true, timeline: [{ time: nowStr().slice(0, 16), actor: m.approver, event: `由父批 ${o.lotNo} 挑拣拆分生成退货子批（${bQty}），回写 ERP 退料单` }] };
  STATE.orders.unshift(childB);
  STATE.orders.unshift(childA);
  addAudit(o.lotNo, "LOT_SPLIT_REWORK", `MRB 挑拣拆批 ${aQty}/${bQty}`, `parent=${o.lotNo} -> ${childA.lotNo}, ${childB.lotNo}`);
  closeModal();
  toast(`拆批成功！已生成复检子批 ${childA.lotNo} 与退货子批 ${childB.lotNo}`, "ok");
  render();
}

function triggerUrgentRelease(docNo) {
  if (!getRole().canUrgent) {
    toast("权限拦截：紧急放行需品质经理与生产总监双签，请切换角色", "danger");
    return;
  }
  const o = STATE.orders.find(x => x.docNo === docNo);
  o.status = "URGENT_RELEASED";
  o.isStockLocked = false;
  o.fgShipmentLock = true;
  o.timeline.push({ time: nowStr().slice(0, 16), actor: "李四(品质经理) + 周总(生产总监) 双签", event: "批准受控紧急放行（URGENT_RELEASED），系统已强制挂载成品出货锁，24h 内须完成留样补检" });
  addAudit(o.docNo, "URGENT_RELEASED", "产线急缺料双签受控紧急放行", "PENDING_INSPECTION -> URGENT_RELEASED (fg_shipment_lock=true)");
  toast(`批次 ${o.lotNo} 已双签紧急放行，同时锁定下游成品出货直至补检合格！`, "warn");
  render();
}

function reverseOrder(docNo) {
  if (!getRole().canReverse) {
    toast(`权限拦截（RBAC）：${getRole().title} 无反审核红冲权限，仅品质经理或 IT 管理员可执行`, "danger");
    return;
  }
  const o = STATE.orders.find(x => x.docNo === docNo);
  if (o.erpStockinPosted) {
    addAudit(o.docNo, "REVERSE_BLOCKED_POSTED", "尝试反审核已入库过账单据被 RULE-008 阻断", "HTTP 422: erp_stockin_posted=true");
    toast("⛔ 反审核阻断（RULE-008 / EX-02）：该批次已在金蝶 ERP 完成入库过账！严禁直接红冲，请走仓库退库与 8D 异常流程。", "danger");
    return;
  }
  const prev = o.status;
  o.status = "INSPECTING";
  o.isStockLocked = true;
  o.timeline.push({ time: nowStr().slice(0, 16), actor: `${getRole().name}（${getRole().title}）`, event: `执行特权反审核红冲（原状态 ${prev} -> INSPECTING），批次重新冻结锁定` });
  addAudit(o.docNo, "ORDER_REVERSED", "发现实测数据录入有误，下游未过账执行反审核", `${prev} -> INSPECTING (is_stock_locked=true)`);
  toast(`反审核红冲成功！批次 ${o.lotNo} 已回退至检验中并重新锁定入库。`, "warn");
  render();
}

/* ==================== UI-006: 批次全链路追溯与审计日志 ==================== */
function renderUI006() {
  const q = (STATE.traceQuery || "").trim().toLowerCase();
  const matched = STATE.orders.find(o =>
    o.lotNo.toLowerCase().includes(q) ||
    o.supplierLotNo.toLowerCase().includes(q) ||
    o.poNo.toLowerCase().includes(q) ||
    o.docNo.toLowerCase().includes(q)
  ) || STATE.orders[0];

  const chips = STATE.orders.map(o => `
    <button class="btn btn-sm ${matched && o.lotNo === matched.lotNo ? "btn-primary" : ""}" onclick="STATE.traceQuery='${o.lotNo}';render();">
      <span class="mono">${o.lotNo}</span>
    </button>
  `).join("");

  return `
    <div class="view-header">
      <div>
        <h1>批次全链路正反向追溯与合规审计日志 <span class="chip chip-code">UI-006</span></h1>
        <div class="view-desc">承接 FR-007 / RULE-009：秒级穿透收料、实测、MRB、急放与入库全生命周期；审计日志只增不改，保留 ≥ 5 年。</div>
      </div>
      <button class="btn btn-primary" onclick="toast('已导出 IATF 16949 合规追溯档案包 (${matched.lotNo}_trace.csv)','ok')">导出审厂追溯档案</button>
    </div>

    <div class="card">
      <div class="toolbar">
        <input id="trace-input" class="input mono" style="width:320px;" value="${STATE.traceQuery}" placeholder="输入工厂批号 / 供应商批号 / 采购单号..." onkeydown="if(event.key==='Enter'){STATE.traceQuery=this.value;render();}" />
        <button class="btn btn-primary" onclick="STATE.traceQuery=document.getElementById('trace-input').value;render();">秒级追溯</button>
        <span class="small muted">快捷切换：</span>
        ${chips}
      </div>

      ${matched ? `
        <div class="prd-card" style="margin-bottom:14px;">
          <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
            <div><strong class="mono" style="font-size:15px;">${matched.lotNo}</strong> ｜ ${matched.materialName} (${matched.materialCode})</div>
            <div>${statusChip(matched.status)} ${matched.fgShipmentLock ? '<span class="chip chip-urgent">🔒 成品出货锁生效</span>' : ""}</div>
          </div>
          <div class="small muted mono">
            采购单: ${matched.poNo} ｜ ERP收料: ${matched.erpReceiptNo} ｜ 供应商: ${matched.supplierName} (供方批号: ${matched.supplierLotNo}) ｜ 固化 SIP: ${matched.sipVersion} ${matched.parentLotNo ? `｜ 父批次血缘: ${matched.parentLotNo}` : ""}
          </div>
          ${matched.measuredSummary ? `<div class="small" style="margin-top:6px;"><strong>检验实测结论：</strong>${matched.measuredSummary}</div>` : ""}
        </div>

        <h3 style="margin:0 0 10px;font-size:14px;">全生命周期时间轴（Timeline）</h3>
        <div class="timeline">
          ${matched.timeline.map(t => `
            <div class="tl-item">
              <div class="small muted mono">${t.time} · <strong>${t.actor}</strong></div>
              <div>${t.event}</div>
            </div>
          `).join("")}
        </div>
      ` : ""}
    </div>

    <div class="card">
      <div class="card-title"><span>不可篡改操作审计日志（audit_logs · 只增不改 · 共 ${STATE.auditLogs.length} 条）</span><span class="chip chip-closed">Append-Only ≥ 5 年</span></div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>时间戳</th><th>单据/批次</th><th>动作</th><th>操作人（角色）</th><th>终端</th><th>原因与变更快照</th></tr></thead>
          <tbody>
            ${STATE.auditLogs.map(l => `
              <tr>
                <td class="mono small">${l.time}</td>
                <td class="mono">${l.entity}</td>
                <td><span class="chip chip-code">${l.action}</span></td>
                <td>${l.operator} <span class="small muted">(${l.role})</span></td>
                <td class="mono small">${l.terminal}</td>
                <td class="small">${l.reason}<div class="mono muted">${l.snapshot}</div></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function jumpTrace(lotNo) {
  STATE.traceQuery = lotNo;
  navigate("ui-006");
}

/* ==================== UI-007: 供应商质量看板与加严预警 ==================== */
function renderUI007() {
  const alertsHtml = STATE.tighteningAlerts.map(a => `
    <div class="prd-card" style="border-left:4px solid ${a.applied ? "#16a34a" : "#dc2626"};display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
      <div>
        <strong>${a.supplierName} · ${a.materialName} (${a.materialCode})</strong>
        <div class="small muted">${a.reason}</div>
      </div>
      ${a.applied
        ? '<span class="chip chip-passed">✅ 已切换为加严抽检 (TIGHTENED)</span>'
        : `<button class="btn btn-danger btn-sm" onclick="applyTightening('${a.id}')">SQE 一键确认切换加严抽检</button>`}
    </div>
  `).join("");

  const suppliers = [
    { name: "宝华精密钢材有限公司", lots: 38, passRate: 97.4, cls: "ok" },
    { name: "精工紧固件科技", lots: 52, passRate: 94.2, cls: "ok" },
    { name: "苏南表面电镀外协厂", lots: 24, passRate: 87.5, cls: "warn" },
    { name: "宏达铝合金压铸厂", lots: 19, passRate: 78.9, cls: "danger" }
  ];

  const defects = [
    { name: "尺寸超公差 (DIM)", pct: 46, count: 14 },
    { name: "表面划伤/锈蚀 (APP)", pct: 27, count: 8 },
    { name: "气孔/裂纹压铸缺陷", pct: 17, count: 5 },
    { name: "材质证明缺失/混料", pct: 10, count: 3 }
  ];

  return `
    <div class="view-header">
      <div>
        <h1>供应商来料质量看板与动态加严预警 <span class="chip chip-code">UI-007</span></h1>
        <div class="view-desc">承接 FR-008 / RULE-010：T+0 自动汇总供应商批合格率（LRR）、不良帕累托与 GB/T 2828.1 加严转移预警。</div>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-box ok"><div class="kpi-label">当月来料批合格率 (LRR)</div><div class="kpi-val">92.5%</div><div class="kpi-sub">目标 ≥ 95.0% · 统计 133 批</div></div>
      <div class="kpi-box warn"><div class="kpi-label">MRB 特采占比</div><div class="kpi-val">4.5%</div><div class="kpi-sub">6 批经品质经理终审特采</div></div>
      <div class="kpi-box danger"><div class="kpi-label">超 24h 积压待检</div><div class="kpi-val">1</div><div class="kpi-sub">已触发企微超期催办</div></div>
      <div class="kpi-box"><div class="kpi-label">误入良品仓拦截次数</div><div class="kpi-val">${STATE.auditLogs.filter(x => x.action === "STOCKIN_BLOCKED").length}</div><div class="kpi-sub">本月误投料率 0%</div></div>
    </div>

    <div class="card">
      <div class="card-title"><span>动态加严抽检预警队列（RULE-010）</span><span class="chip chip-rejected">GB/T 2828.1 转移规则</span></div>
      ${alertsHtml}
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-title"><span>供应商来料批合格率排行（近 30 天）</span></div>
        ${suppliers.map(s => `
          <div class="bar-row">
            <div class="bar-meta"><span><strong>${s.name}</strong> <span class="small muted">(${s.lots}批)</span></span><strong class="mono">${s.passRate}%</strong></div>
            <div class="bar-track"><div class="bar-fill ${s.cls}" style="width:${s.passRate}%"></div></div>
          </div>
        `).join("")}
      </div>

      <div class="card">
        <div class="card-title"><span>高频来料不良缺陷帕累托（Top 4）</span></div>
        ${defects.map(d => `
          <div class="bar-row">
            <div class="bar-meta"><span>${d.name}</span><strong class="mono">${d.count} 批 (${d.pct}%)</strong></div>
            <div class="bar-track"><div class="bar-fill" style="width:${d.pct}%"></div></div>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function applyTightening(alertId) {
  if (!getRole().canEditSip) {
    toast("权限拦截：仅 SQE / 品质主管或品质经理可确认切换加严抽检", "danger");
    return;
  }
  const a = STATE.tighteningAlerts.find(x => x.id === alertId);
  if (!a) return;
  a.applied = true;
  const sip = STATE.sips.find(s => s.materialCode === a.materialCode);
  if (sip) sip.level = "TIGHTENED";
  addAudit(a.materialCode, "AQL_TIGHTENED_APPLIED", `确认 ${a.supplierName} 加严抽检预警`, "inspection_level -> TIGHTENED");
  toast(`已生效！后续 ${a.supplierName} 的 ${a.materialCode} 来料将自动按加严方案抽检`, "ok");
  render();
}

/* ==================== Main Render Loop ==================== */
function render() {
  document.querySelectorAll(".nav-item").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.view === STATE.currentView);
  });
  document.querySelectorAll(".pda-tab").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.pda === STATE.currentView);
  });

  const root = document.getElementById("view-root");
  if (STATE.currentView === "ui-001") root.innerHTML = renderUI001();
  else if (STATE.currentView === "ui-002") root.innerHTML = renderUI002();
  else if (STATE.currentView === "ui-003") root.innerHTML = renderUI003();
  else if (STATE.currentView === "ui-004") root.innerHTML = renderUI004();
  else if (STATE.currentView === "ui-005") root.innerHTML = renderUI005();
  else if (STATE.currentView === "ui-006") root.innerHTML = renderUI006();
  else if (STATE.currentView === "ui-007") root.innerHTML = renderUI007();

  updateBadges();
  if (!document.getElementById("prd-drawer").classList.contains("hidden")) {
    renderPrdDrawer();
  }
}

document.addEventListener("DOMContentLoaded", render);
