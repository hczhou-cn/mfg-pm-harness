/* ==========================================================================
   整车制造生产一致性管控系统 (COP) — 全栈前端 API 联调客户端
   100% 对接真实后端 SQLite REST API (/api/v1/...)
   ========================================================================== */

const app = {
  token: "",
  user: null,
  mode: "pc",
  view: "dashboard",
  cccTab: "certs",
  tabletTab: "inspect",
  dashboard: null,
  baselines: [],
  cccData: null,
  ecns: [],
  copTests: [],
  containments: [],
  auditData: null,
  traceResult: null,
  hmi: {
    selectedVin: "LSVCA2A10R2000101",
    offline: false,
    status: "IDLE",
    headline: "等待扫描车身 VIN 与关键件条码...",
    subline: "所有校验由后端 /api/v1/workshop/* 实时执行并落盘 SQLite",
    detail: ""
  },
  eol: {
    selectedVin: "LSVCA2A1XR2000106",
    offline: false,
    offlineQueue: [],
    lastHoldTag: null,
    items: [
      { item_code: "CHK-01", name: "整车铭牌（公告型号/VIN/整备质量）", result: "PASS", defect_code: "", photos: ["watermark_nameplate.jpg"] },
      { item_code: "CHK-02", name: "前后轮胎规格与 3C 标识", result: "PASS", defect_code: "", photos: [] },
      { item_code: "CHK-03", name: "前后灯具与玻璃 3C 强制认证标识", result: "PENDING", defect_code: "", photos: [] },
      { item_code: "CHK-04", name: "新能源尾标与环保标贴配置", result: "PASS", defect_code: "", photos: [] }
    ]
  }
};

async function api(method, path, body = null) {
  const headers = { "Content-Type": "application/json" };
  if (app.token) headers["X-Auth-Token"] = app.token;
  const resp = await fetch(path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : null
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const err = new Error(data.message || `HTTP ${resp.status}`);
    err.status = resp.status;
    err.code = data.error || "API_ERROR";
    err.payload = data;
    throw err;
  }
  return data;
}

function showToast(msg, type = "info") {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.innerHTML = msg;
  stack.appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; setTimeout(() => el.remove(), 250); }, 4000);
}

function openModal(title, bodyHtml, footerHtml, wide = false) {
  document.getElementById("modalTitle").textContent = title;
  document.getElementById("modalBody").innerHTML = bodyHtml;
  document.getElementById("modalFooter").innerHTML = footerHtml;
  document.getElementById("modalBox").className = wide ? "modal-box wide" : "modal-box";
  document.getElementById("modalBackdrop").classList.add("open");
}

function closeModal() {
  document.getElementById("modalBackdrop").classList.remove("open");
}

function statusPill(st) {
  const m = {
    InAssembly: ["总装中", "pill-info"], AssemblyBlocked: ["车间拦截", "pill-danger"],
    PendingEOL: ["待下线核查", "pill-warn"], EOLPassed: ["下线合格", "pill-pass"],
    Held: ["质量扣车(HOLD)", "pill-danger"], CertBlocked: ["发证拦截", "pill-danger"],
    CertReleased: ["已发证", "pill-pass"], CertVoided: ["已作废红冲", "pill-neutral"]
  };
  const [lbl, cls] = m[st] || [st, "pill-neutral"];
  return `<span class="pill ${cls}">${lbl}</span>`;
}

async function loginAs(username) {
  try {
    const res = await api("POST", "/api/v1/auth/login", { username, password: "cop123" });
    app.token = res.token;
    app.user = res.user;
    document.getElementById("sessionBadge").textContent = `${app.user.role_code} · ${app.user.plant_code}`;
    showToast(`已登录 <strong>${app.user.role_code} ${app.user.display_name}</strong>（数据隔离范围：${app.user.plant_code}）`, "pass");
    await refreshAndRender();
  } catch (e) {
    showToast(`登录失败：${e.message}`, "danger");
  }
}

async function switchMode(mode) {
  app.mode = mode;
  document.querySelectorAll(".term-btn").forEach(b => b.classList.toggle("active", b.dataset.mode === mode));
  document.getElementById("mode-pc").classList.toggle("hidden", mode !== "pc");
  document.getElementById("mode-hmi").classList.toggle("hidden", mode !== "hmi");
  document.getElementById("mode-tablet").classList.toggle("hidden", mode !== "tablet");
  await refreshAndRender();
}

async function switchView(view) {
  app.view = view;
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === view));
  if (app.mode !== "pc") { await switchMode("pc"); return; }
  await refreshAndRender();
}

async function refreshAndRender() {
  try {
    app.dashboard = await api("GET", "/api/v1/dashboard");
    const k = app.dashboard.kpis;
    document.getElementById("navCccAlert").textContent = k.cert_alerts;
    document.getElementById("navEcnOpen").textContent = k.open_ecns;
    document.getElementById("navCertBlock").textContent = k.held_vehicles + k.blocked_vehicles;
    document.getElementById("nav8dOpen").textContent = k.open_8d;

    if (app.mode === "pc") {
      if (app.view === "baselines") app.baselines = (await api("GET", "/api/v1/baselines/models")).baselines;
      else if (app.view === "ccc") app.cccData = await api("GET", "/api/v1/ccc-certificates");
      else if (app.view === "ecn") app.ecns = (await api("GET", "/api/v1/ecn-reviews")).ecn_reviews;
      else if (app.view === "coptest") app.copTests = (await api("GET", "/api/v1/cop-tests")).cop_tests;
      else if (app.view === "containment") app.containments = (await api("GET", "/api/v1/containment")).containments;
      else if (app.view === "audit") app.auditData = await api("GET", "/api/v1/audit/logs");
      renderPc();
    } else if (app.mode === "hmi") {
      renderHmi();
    } else {
      renderTablet();
    }
  } catch (e) {
    showToast(`接口加载异常 (${e.status || ""})：${e.message}`, "danger");
  }
}

/* ==================== PC Workspace Views ==================== */
function renderPc() {
  const el = document.getElementById("pc-main");
  const v = app.dashboard.vehicles;
  const k = app.dashboard.kpis;

  if (app.view === "dashboard") {
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>合规监控驾驶舱与迎审追溯 <span class="ui-tag">UI-001</span> <span class="ui-tag">FR-016</span></h2>
          <p>当前数据隔离视野：<strong>${app.dashboard.plant_scope}</strong> ｜ MES 白名单：<span class="mono">v${app.dashboard.whitelist_version}</span> ｜ 所有操作实时落盘 SQLite</p>
        </div>
        <div class="action-bar">
          <input id="dossierVin" class="input mono" style="width:200px;" value="${v[0] ? v[0].vin : "LSVCA2A10R2000101"}" />
          <button class="btn btn-primary" onclick="exportDossier(document.getElementById('dossierVin').value)">📦 导出单车迎审证据包</button>
        </div>
      </div>
      <div class="kpi-grid">
        <div class="kpi-card ${k.cert_suspended > 0 ? "danger" : "warn"}"><div class="kpi-label">3C 证书预警</div><div class="kpi-value">${k.cert_alerts}</div><div class="kpi-sub">暂停/失效 ${k.cert_suspended} 张</div></div>
        <div class="kpi-card ${k.held_vehicles > 0 ? "danger" : "pass"}"><div class="kpi-label">在库扣车 (HOLD)</div><div class="kpi-value">${k.held_vehicles}</div><div class="kpi-sub">拦截 ${k.blocked_vehicles} 台 · 特批 ${app.dashboard.special_release_count} 次</div></div>
        <div class="kpi-card info"><div class="kpi-label">ECN 合规待闭环</div><div class="kpi-value">${k.open_ecns}</div><div class="kpi-sub">未批先装服务端硬拦截</div></div>
        <div class="kpi-card pass"><div class="kpi-label">COP 抽检完成</div><div class="kpi-value">${k.cop_tests_passed}/${k.cop_tests_total}</div><div class="kpi-sub">8D 推进中 ${k.open_8d} 单</div></div>
      </div>
      <div class="card">
        <div class="card-header"><h3>🚗 实时单车一致性档案池（共 ${v.length} 台）</h3></div>
        <div class="table-wrap"><table>
          <thead><tr><th>VIN</th><th>基地</th><th>公告型号 / 车型</th><th>动力</th><th>位置</th><th>合规状态</th><th>活跃锁</th><th>操作</th></tr></thead>
          <tbody>${v.map(x => `
            <tr>
              <td class="mono"><strong>${x.vin}</strong></td>
              <td class="mono">${x.plant_code}</td>
              <td><span class="mono">${x.announcement_model}</span> · ${x.model_name}</td>
              <td><span class="pill pill-info">${x.powertrain_type}</span></td>
              <td>${x.location}</td>
              <td>${statusPill(x.cop_status)}</td>
              <td class="mono">${x.active_hold_count > 0 ? `<span class="pill pill-danger">🔒 ${x.active_hold_count}</span>` : "0"}</td>
              <td><button class="btn btn-sm btn-primary" onclick="exportDossier('${x.vin}')">迎审证据包</button></td>
            </tr>`).join("")}
          </tbody>
        </table></div>
      </div>`;
  } else if (app.view === "baselines") {
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>车型公告与配置基线库 (SSOT) <span class="ui-tag">UI-002</span> <span class="ui-tag">FR-001</span></h2>
          <p>服务端强校验 RULE-001(唯一性)、RULE-002(动力域必填)、EX-08(已引用禁反审核) 及未上市保密脱敏</p>
        </div>
        <button class="btn btn-primary" onclick="openNewBaselineModal()">➕ 新建公告基线 (API-101)</button>
      </div>
      <div class="card"><div class="table-wrap"><table>
        <thead><tr><th>ID</th><th>公告型号/批次</th><th>车型与配置</th><th>动力</th><th>环保公开号 / 电池规格</th><th>版本/密级</th><th>关联 VIN</th><th>操作</th></tr></thead>
        <tbody>${app.baselines.map(b => `
          <tr>
            <td class="mono">${b.id}</td>
            <td><strong class="mono">${b.announcement_model}</strong><br/><span style="font-size:11px;color:var(--text-muted);">${b.announcement_batch} · ${b.config_code}</span></td>
            <td>${b.model_name}</td>
            <td><span class="pill pill-info">${b.powertrain_type}</span></td>
            <td style="font-size:11.5px;"><div class="mono">${b.env_disclosure_no}</div><div>${b.battery_spec}</div></td>
            <td><span class="mono">${b.version_no}</span> ${b.confidential_level === "SECRET" ? '<span class="pill pill-danger">机密</span>' : '<span class="pill pill-pass">' + b.status + '</span>'}</td>
            <td class="mono">${b.referenced_vins}</td>
            <td><button class="btn btn-sm btn-danger" onclick="tryReverseBaseline('${b.id}')">测试反审核(EX-08)</button></td>
          </tr>`).join("")}
        </tbody>
      </table></div></div>`;
  } else if (app.view === "ccc") {
    const d = app.cccData;
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>3C 证书台账与白名单/ECU 基线 <span class="ui-tag">UI-003</span> <span class="ui-tag">FR-002</span></h2>
          <p>证书暂停 1 分钟内后端自动失效白名单、推送 WMS 冻库队列并作废相关待打证令牌 (RULE-003/EX-04)</p>
        </div>
        <button class="btn" onclick="scanCccExpiry()">🔍 执行临期巡检</button>
      </div>
      <div class="tabs">
        <button class="tab-btn ${app.cccTab === "certs" ? "active" : ""}" onclick="app.cccTab='certs';renderPc()">🛡️ 3C 证书 (${d.certificates.length})</button>
        <button class="tab-btn ${app.cccTab === "wl" ? "active" : ""}" onclick="app.cccTab='wl';renderPc()">📋 关键件白名单 (${d.whitelists.length})</button>
        <button class="tab-btn ${app.cccTab === "ecu" ? "active" : ""}" onclick="app.cccTab='ecu';renderPc()">💻 ECU 版本基线 (${d.ecu_baselines.length})</button>
      </div>
      ${app.cccTab === "certs" ? `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>证书号</th><th>大类</th><th>供应商</th><th>到期日(剩余)</th><th>状态</th><th>联动操作</th></tr></thead>
        <tbody>${d.certificates.map(c => `
          <tr>
            <td class="mono"><strong>${c.ccc_cert_no}</strong></td>
            <td>${c.part_category}</td>
            <td>${c.supplier_code} ${c.supplier_name}</td>
            <td class="mono">${c.expire_date} (${c.days_left}天)</td>
            <td><span class="pill ${c.cert_status === "Valid" ? "pill-pass" : c.cert_status === "ExpiringSoon" ? "pill-warn" : "pill-danger"}">${c.cert_status}</span></td>
            <td>${c.cert_status !== "Suspended"
              ? `<button class="btn btn-sm btn-danger" onclick="changeCertStatus('${c.ccc_cert_no}','Suspended')">⚡ 暂停证书(EX-04)</button>`
              : `<button class="btn btn-sm btn-success" onclick="changeCertStatus('${c.ccc_cert_no}','Valid')">🔄 恢复有效</button>`}</td>
          </tr>`).join("")}
        </tbody></table></div></div>`
      : app.cccTab === "wl" ? `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>ID</th><th>配置</th><th>类别</th><th>料号/名称</th><th>供应商</th><th>3C证书</th><th>状态</th></tr></thead>
        <tbody>${d.whitelists.map(w => `
          <tr>
            <td class="mono">${w.id}</td><td class="mono">${w.config_code}</td><td>${w.control_category}</td>
            <td><span class="mono">${w.part_no}</span> ${w.part_name}</td><td class="mono">${w.supplier_code}</td>
            <td class="mono">${w.ccc_cert_no}</td>
            <td><span class="pill ${w.whitelist_status === "ACTIVE" ? "pill-pass" : "pill-danger"}">${w.whitelist_status}</span></td>
          </tr>`).join("")}
        </tbody></table></div></div>`
      : `<div class="card"><div class="table-wrap"><table>
        <thead><tr><th>ID</th><th>配置</th><th>ECU</th><th>HW/SW</th><th>CALID</th><th>CVN</th><th>备案号</th></tr></thead>
        <tbody>${d.ecu_baselines.map(e => `
          <tr>
            <td class="mono">${e.id}</td><td class="mono">${e.config_code}</td><td><strong>${e.ecu_code}</strong> ${e.ecu_name}</td>
            <td class="mono">${e.hw_ver} / ${e.sw_ver}</td><td class="mono">${e.calid}</td>
            <td class="mono" style="color:var(--brand-primary);font-weight:700;">${e.cvn}</td><td class="mono">${e.ota_no}</td>
          </tr>`).join("")}
        </tbody></table></div></div>`}`;
  } else if (app.view === "ecn") {
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>PLM/ECN 变更前置评估与断点管控 <span class="ui-tag">UI-004</span> <span class="ui-tag">FR-003 / FR-004</span></h2>
          <p>服务端校验 RULE-005(自动免评)、RULE-006(SoD防自批)、RULE-007(未批复禁发白名单) 与 EX-02(断点回退)</p>
        </div>
        <div class="action-bar">
          <button class="btn" onclick="pushPlmEcn(false)">⚡ 模拟非受控 ECN</button>
          <button class="btn btn-warn" onclick="pushPlmEcn(true)">⚡ 模拟受控 ECN</button>
        </div>
      </div>
      <div class="card"><div class="table-wrap"><table>
        <thead><tr><th>评估单号</th><th>标题与配置</th><th>新旧料号</th><th>状态/批复</th><th>断点</th><th>操作</th></tr></thead>
        <tbody>${app.ecns.map(e => `
          <tr>
            <td class="mono"><strong>${e.review_no}</strong><br/><span style="font-size:11px;color:var(--text-muted);">${e.source_ecn_no}</span></td>
            <td>${e.title}<br/><span style="font-size:11px;color:var(--text-muted);">${e.affected_config} · 发起:${e.initiator_name}</span></td>
            <td class="mono" style="font-size:11.5px;">${e.old_part} → <strong>${e.new_part}</strong></td>
            <td><span class="pill ${e.status === "ActiveInMES" ? "pill-pass" : e.status === "Exempted" ? "pill-neutral" : "pill-warn"}">${e.status}</span><br/><span class="mono" style="font-size:11px;">${e.approval_doc_no || "无批复"}</span></td>
            <td class="mono" style="font-size:11.5px;">${e.breakpoint_value || "锁定"}</td>
            <td>
              ${e.status === "PendingAssessment" ? `<button class="btn btn-sm btn-primary" onclick="doAssessEcn('${e.review_no}')">法规评估</button>` : ""}
              ${e.status === "FilingInProgress" ? `<button class="btn btn-sm btn-danger" onclick="doReleaseEcn('${e.review_no}')">试发白名单(必拦)</button> <button class="btn btn-sm btn-primary" onclick="doUploadFiling('${e.review_no}')">上传批复</button>` : ""}
              ${e.status === "BreakpointReady" ? `<button class="btn btn-sm btn-success" onclick="doReleaseEcn('${e.review_no}')">电签放行断点</button>` : ""}
              ${e.status === "ActiveInMES" ? `<button class="btn btn-sm btn-warn" onclick="doRollbackEcn('${e.review_no}')">回退断点(EX-02)</button>` : ""}
            </td>
          </tr>`).join("")}
        </tbody></table></div></div>`;
  } else if (app.view === "certgate") {
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>合格证与环保清单发证前四重强校核工作台 <span class="ui-tag">UI-005</span> <span class="ui-tag">FR-010 / FR-011</span></h2>
          <p>真实后端 API-110/111/112：红线项强制 403 禁特批 (RULE-017)，支持 24h 令牌二次复核与红冲作废 (EX-03)</p>
        </div>
      </div>
      <div class="card"><div class="table-wrap"><table>
        <thead><tr><th>VIN / 车型</th><th>四重校核</th><th>差异诊断</th><th>状态/证号</th><th>操作</th></tr></thead>
        <tbody>${v.map(x => {
          const g = x.four_gates;
          return `<tr>
            <td><strong class="mono">${x.vin}</strong><br/><span style="font-size:11px;color:var(--text-muted);">${x.announcement_model} · ${x.powertrain_type}</span></td>
            <td><div class="gate-dots">
              <span class="gate-dot ${g.g1 ? "ok" : "fail"}">G1:${g.g1 ? "✓" : "✕"}</span>
              <span class="gate-dot ${g.g2 ? "ok" : "fail"}">G2:${g.g2 ? "✓" : "✕"}</span>
              <span class="gate-dot ${g.g3 ? "ok" : "fail"}">G3:${g.g3 ? "✓" : "✕"}</span>
              <span class="gate-dot ${g.g4 ? "ok" : "warn"}">G4:${g.g4 ? "✓" : "!"}</span>
            </div></td>
            <td style="font-size:11.5px;max-width:260px;">${g.all_pass ? '<span class="pill pill-pass">PASS</span>' : g.diffs.map(d => `<div style="color:${d.redline ? "#dc2626" : "#b45309"};">[${d.gate}] ${d.detail}</div>`).join("")}</td>
            <td>${statusPill(x.cop_status)}<div class="mono" style="font-size:11px;">${x.cert_no || ""}</div></td>
            <td>
              ${x.cop_status !== "CertReleased" ? `<button class="btn btn-sm btn-primary" onclick="doCertVerifyAndPrint('${x.vin}')">四重校核/出证</button>` : ""}
              ${x.cop_status !== "CertReleased" && !g.all_pass ? `<button class="btn btn-sm ${g.is_redline ? "btn-danger" : "btn-warn"}" onclick="doSpecialRelease('${x.vin}')">${g.is_redline ? "测红线特批(403)" : "总监特批放行"}</button>` : ""}
              ${x.cop_status === "CertReleased" ? `<button class="btn btn-sm btn-warn" onclick="doVoidCert('${x.vin}')">作废重打(EX-03)</button>` : ""}
            </td>
          </tr>`;
        }).join("")}
        </tbody></table></div></div>`;
  } else if (app.view === "coptest") {
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>COP 周期抽检计划与实测报告管理 <span class="ui-tag">UI-006</span> <span class="ui-tag">FR-012 / FR-013</span></h2>
          <p>支持周期+产量幂等排程、≥85% 限值余量预警与超差 FAIL 直连围堵</p>
        </div>
        <button class="btn btn-primary" onclick="doGenCopPlan()">📅 生成下月抽检计划</button>
      </div>
      <div class="card"><div class="table-wrap"><table>
        <thead><tr><th>任务号</th><th>车型与法规域</th><th>样车 VIN</th><th>指标/限值</th><th>判定</th><th>操作</th></tr></thead>
        <tbody>${app.copTests.map(t => `
          <tr>
            <td class="mono"><strong>${t.cop_task_no}</strong></td>
            <td><span class="mono">${t.announcement_model}</span> · ${t.domain}</td>
            <td class="mono">${t.sample_vin}</td>
            <td class="mono">${t.metric_name}: ${t.measured_val ?? "待录"} / ${t.limit_val} (${t.limit_ratio_pct ?? "-"}%)</td>
            <td><span class="pill ${t.judge === "PASS" ? "pill-pass" : t.judge === "FAIL" ? "pill-danger" : "pill-warn"}">${t.judge}</span></td>
            <td><button class="btn btn-sm btn-primary" onclick="openCopResultModal('${t.cop_task_no}', ${t.limit_val})">录入实测/报告</button></td>
          </tr>`).join("")}
        </tbody></table></div></div>`;
  } else if (app.view === "containment") {
    const tr = app.traceResult;
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>一致性偏差围堵追溯与 8D 整改闭环 <span class="ui-tag">UI-007</span> <span class="ui-tag">FR-014 / FR-015</span></h2>
          <p>一键反查受影响 VIN 池并执行多锁叠加批量扣车 (EX-10)；存在未解封 VIN 时服务端禁止关闭 8D (RULE-022)</p>
        </div>
      </div>
      <div class="card"><div class="card-body">
        <div class="toolbar">
          <input id="trKw" class="input mono" style="width:260px;" value="${tr ? tr.keyword : "LOT-20261201"}" />
          <button class="btn btn-primary" onclick="doTrace(false)">🔍 一键反向追溯</button>
          <button class="btn btn-danger" onclick="doTrace(true)">🔒 追溯并批量围堵 HOLD + WMS冻库</button>
        </div>
        ${tr ? `<div class="alert alert-danger">命中 <strong>${tr.total_matched} 台</strong>：在制(${tr.groups.in_assembly.length}) / 在库未发证(${tr.groups.in_plant_uncert.length}) / 已发证未发运(${tr.groups.cert_not_shipped.length}) / 已发运离厂(${tr.groups.shipped.length}) ${tr.containment_no ? "｜已建围堵单 " + tr.containment_no : ""}</div>` : ""}
      </div></div>
      <div class="card"><div class="table-wrap"><table>
        <thead><tr><th>8D 编号</th><th>主题</th><th>阶段</th><th>尚扣车数</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>${app.containments.map(c => `
          <tr>
            <td class="mono"><strong>${c.containment_no}</strong></td>
            <td>${c.title}</td>
            <td class="mono">${c.current_d_step}</td>
            <td class="mono"><span class="pill ${c.still_held_count > 0 ? "pill-danger" : "pill-pass"}">${c.still_held_count} 台</span></td>
            <td><span class="pill ${c.status === "Closed" ? "pill-pass" : "pill-warn"}">${c.status}</span></td>
            <td>
              <button class="btn btn-sm" onclick="do8DAction('${c.containment_no}','ADVANCE')">推进阶段</button>
              <button class="btn btn-sm btn-success" onclick="do8DAction('${c.containment_no}','CLOSE')">审批关单(RULE-022)</button>
            </td>
          </tr>`).join("")}
        </tbody></table></div></div>`;
  } else if (app.view === "audit") {
    const a = app.auditData;
    el.innerHTML = `
      <div class="page-header">
        <div class="page-title-group">
          <h2>只增不改审计日志与 WMS 冻库队列 <span class="ui-tag">UI-008</span></h2>
          <p>实时查询 SQLite audit_logs 与 wms_freeze_queue 持久化记录</p>
        </div>
      </div>
      <div class="card"><div class="card-header"><h3>📦 WMS 库内质量冻结指令队列 (${a.wms_freeze_queue.length})</h3></div>
        <div class="table-wrap"><table>
          <thead><tr><th>时间</th><th>供应商</th><th>料号/批次</th><th>原因</th><th>状态</th></tr></thead>
          <tbody>${a.wms_freeze_queue.length ? a.wms_freeze_queue.map(w => `<tr><td class="mono">${w.created_at}</td><td class="mono">${w.supplier_code}</td><td class="mono">${w.part_no} / ${w.lot_no}</td><td>${w.reason}</td><td><span class="pill pill-danger">${w.status}</span></td></tr>`).join("") : `<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">暂无库内冻结指令（可在 3C 证书页暂停证书触发）</td></tr>`}</tbody>
        </table></div>
      </div>
      <div class="card"><div class="card-header"><h3>🧾 Append-Only 审计流水 (${a.audit_logs.length})</h3></div>
        <div class="table-wrap"><table>
          <thead><tr><th>时间</th><th>角色/人员</th><th>终端</th><th>动作</th><th>明细</th><th>签名摘要</th></tr></thead>
          <tbody>${a.audit_logs.map(l => `<tr><td class="mono">${l.created_at}</td><td>${l.role_code} ${l.user_name}</td><td class="mono">${l.terminal}</td><td class="mono"><strong>${l.action_type}</strong></td><td>${l.detail}</td><td class="mono" style="font-size:11px;">${l.esign_hash}</td></tr>`).join("")}</tbody>
        </table></div>
      </div>`;
  }
}

/* ==================== PC Action Handlers ==================== */
async function exportDossier(vin) {
  try {
    const d = await api("GET", `/api/v1/audit/vin-dossier/${encodeURIComponent(vin.trim())}/export`);
    openModal(`监管迎审全景证据包 — ${d.vin}`, `
      <div class="alert alert-pass"><strong>SHA-256 完整性校验码：</strong><span class="mono" style="word-break:break-all;">${d.integrity_sha256}</span></div>
      <pre style="background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;max-height:380px;overflow:auto;font-size:11.5px;">${JSON.stringify(d, null, 2)}</pre>
    `, `<button class="btn btn-primary" onclick="closeModal()">关闭</button>`, true);
  } catch (e) { showToast(`导出失败 (${e.status})：${e.message}`, "danger"); }
}

function openNewBaselineModal() {
  openModal("新建车型公告基线 (API-101 / RULE-002)", `
    <div class="form-grid">
      <div class="form-field"><label>公告型号*</label><input id="fModel" class="input mono" value="CQ7000PHEV09" /></div>
      <div class="form-field"><label>批次*</label><input id="fBatch" class="input" value="第389批" /></div>
      <div class="form-field"><label>配置码*</label><input id="fCfg" class="input mono" value="CFG-PHEV-200MAX" /></div>
      <div class="form-field"><label>动力类型*</label><select id="fPow" class="select"><option value="PHEV">PHEV</option><option value="BEV">BEV</option><option value="ICE">ICE</option></select></div>
      <div class="form-field"><label>车型名*</label><input id="fName" class="input" value="领航 S7 超混版" /></div>
      <div class="form-field"><label>环保公开号(ICE/PHEV必填)</label><input id="fEnv" class="input mono" placeholder="留空测试 RULE-002" /></div>
      <div class="form-field full"><label>电池规格(BEV/PHEV必填)</label><input id="fBat" class="input" placeholder="如 宁德时代 36kWh LFP" /></div>
    </div>`, `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="submitNewBaseline()">提交发布</button>`);
}

async function submitNewBaseline() {
  try {
    const r = await api("POST", "/api/v1/baselines/models", {
      announcement_model: document.getElementById("fModel").value,
      announcement_batch: document.getElementById("fBatch").value,
      config_code: document.getElementById("fCfg").value,
      powertrain_type: document.getElementById("fPow").value,
      model_name: document.getElementById("fName").value,
      env_disclosure_no: document.getElementById("fEnv").value,
      battery_spec: document.getElementById("fBat").value
    });
    closeModal();
    showToast(`发布成功：${r.baseline_id}（白名单 v${r.whitelist_version}）`, "pass");
    await refreshAndRender();
  } catch (e) { showToast(`拦截 (${e.status})：${e.message}`, "danger"); }
}

async function tryReverseBaseline(id) {
  try {
    await api("POST", `/api/v1/baselines/models/${id}/reverse`, {});
    showToast("该基线尚无下游引用，允许修改", "pass");
  } catch (e) { showToast(`服务端拦截 (${e.status})：${e.message}`, "danger"); }
}

async function changeCertStatus(certNo, st) {
  try {
    const r = await api("PATCH", `/api/v1/ccc-certificates/${certNo}/status`, { cert_status: st, reason: "在线应急状态更新" });
    showToast(`3C 证书 ${certNo} -> <strong>${st}</strong>，联动白名单 ${r.impacted_whitelists} 条，WMS冻库 ${r.wms_freeze_dispatched} 条`, st === "Valid" ? "pass" : "danger");
    await refreshAndRender();
  } catch (e) { showToast(`操作失败 (${e.status})：${e.message}`, "danger"); }
}

async function scanCccExpiry() {
  try {
    const r = await api("POST", "/api/v1/ccc-certificates/scan-expiry", {});
    showToast(`临期巡检完成：${JSON.stringify(r)}`, "info");
    await refreshAndRender();
  } catch (e) { showToast(e.message, "danger"); }
}

async function pushPlmEcn(controlled) {
  const rand = Math.floor(100 + Math.random() * 900);
  try {
    const r = await api("POST", "/api/v1/ecn-reviews/inbound", controlled ? {
      source_ecn_no: `PLM-ECN-2026-9${rand}`, title: "领航 S5 前挡风玻璃导入二供(命中CCC_A)",
      affected_config: "CFG-ICE-20T", old_part: "GLS-FW-51002", new_part: "GLS-FW-51002-XY", new_supplier_code: "S052",
      initiator_id: "u_r2", initiator_name: "李浩然(研究院)"
    } : {
      source_ecn_no: `PLM-ECN-2026-8${rand}`, title: "星辰 E7 后备箱卡扣换色(非受控件)",
      affected_config: "CFG-EV-610MAX", old_part: "CLP-01", new_part: "CLP-02", initiator_id: "u_r2", initiator_name: "李浩然(研究院)"
    });
    showToast(`ECN ${r.review_no} -> <strong>${r.status}</strong>`, r.status === "Exempted" ? "pass" : "warn");
    await refreshAndRender();
  } catch (e) { showToast(`失败：${e.message}`, "danger"); }
}

async function doAssessEcn(no) {
  try {
    const r = await api("POST", `/api/v1/ecn-reviews/${no}/assess`, { decision: "NEED_FILING" });
    showToast(`${no} 已评估 -> ${r.status}`, "info");
    await refreshAndRender();
  } catch (e) { showToast(`服务端拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doUploadFiling(no) {
  try {
    const r = await api("POST", `/api/v1/ecn-reviews/${no}/filing`, { approval_doc_no: "MIIT-EXT-2026-" + Math.floor(1000 + Math.random() * 9000) });
    showToast(`批复核验通过：${r.approval_doc_no}`, "pass");
    await refreshAndRender();
  } catch (e) { showToast(`拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doReleaseEcn(no) {
  try {
    const r = await api("POST", `/api/v1/ecn-reviews/${no}/release-breakpoint`, {
      breakpoint_type: "BY_VIN", breakpoint_value: "LSVCA2A1XR2000106", esign_token: "ESIGN-OK"
    });
    showToast(`断点放行成功！白名单 ${r.whitelist_id} (v${r.whitelist_version})`, "pass");
    await refreshAndRender();
  } catch (e) { showToast(`服务端硬拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doRollbackEcn(no) {
  try {
    const r = await api("POST", `/api/v1/ecn-reviews/${no}/rollback`, {});
    showToast(`已紧急回退断点 (EX-02)，白名单 v${r.whitelist_version}`, "warn");
    await refreshAndRender();
  } catch (e) { showToast(e.message, "danger"); }
}

async function doCertVerifyAndPrint(vin) {
  try {
    const r = await api("POST", "/api/v1/cert-gate/verify", { vins: [vin] });
    const item = r.results[0];
    if (item.gate_result === "PASS") {
      const p = await api("POST", "/api/v1/cert-gate/confirm-print", { vin, gate_token: item.gate_token });
      showToast(`四重校核 PASS 并打印出证！证号：<span class="mono">${p.cert_no}</span>`, "pass");
    } else {
      showToast(`四重校核拦截 (${item.gate_result})：${item.diffs.map(d => d.detail).join("；")}`, "danger");
    }
    await refreshAndRender();
  } catch (e) { showToast(`拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doSpecialRelease(vin) {
  try {
    const r = await api("POST", "/api/v1/cert-gate/special-release", {
      vin, reason: "现场核实非红线辅贴实物齐全，批准受控特批放行", director_esign_token: "DIRECTOR-ESIGN"
    });
    showToast(`总监特批放行成功！证号 ${r.cert_no}，基地特批计数=${r.special_release_count}`, "warn");
    await refreshAndRender();
  } catch (e) { showToast(`服务端拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doVoidCert(vin) {
  try {
    const r = await api("POST", "/api/v1/cert-gate/void-reprint", {
      vin, void_reason: "发证打印机卡纸损毁", void_photo_url: "void_cut_corner.jpg"
    });
    showToast(`原证 ${r.voided_cert_no} 已软作废红冲 (EX-03)，请重新四重校核出证！`, "info");
    await refreshAndRender();
  } catch (e) { showToast(`拦截：${e.message}`, "danger"); }
}

async function doGenCopPlan() {
  try {
    const r = await api("POST", "/api/v1/cop-tests/plans/generate", { period_month: "2027-01" });
    showToast(r.created ? `已生成抽检单 ${r.cop_task_no} (样车 ${r.sample_vin})` : `当期抽检单 ${r.cop_task_no} 已存在(幂等去重)`, "pass");
    await refreshAndRender();
  } catch (e) { showToast(e.message, "danger"); }
}

function openCopResultModal(taskNo, limitVal) {
  openModal(`录入实测数据与报告 — ${taskNo}`, `
    <div class="alert alert-info">法规限值 <strong>${limitVal}</strong> ｜ 85% 预警线 <strong>${(limitVal * 0.85).toFixed(2)}</strong></div>
    <div class="form-grid">
      <div class="form-field"><label>实测值*</label><input id="mVal" class="input mono" type="number" step="0.1" value="31.2" /></div>
      <div class="form-field"><label>盖章报告 URL (RULE-020必填)</label><input id="mPdf" class="input" value="/reports/${taskNo}_signed.pdf" /></div>
    </div>`, `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="submitCopRes('${taskNo}')">提交归档</button>`);
}

async function submitCopRes(taskNo) {
  try {
    const r = await api("POST", `/api/v1/cop-tests/tasks/${taskNo}/results`, {
      measured_val: document.getElementById("mVal").value,
      report_pdf_url: document.getElementById("mPdf").value
    });
    closeModal();
    showToast(`判定 <strong>${r.judge}</strong>（限值占比 ${r.limit_ratio_pct}%）`, r.judge === "FAIL" ? "danger" : r.judge === "WARNING_MARGIN" ? "warn" : "pass");
    await refreshAndRender();
  } catch (e) { showToast(`拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doTrace(execHold) {
  try {
    app.traceResult = await api("POST", "/api/v1/containment/trace-and-hold", {
      keyword: document.getElementById("trKw").value, execute_hold: execHold
    });
    showToast(execHold ? `已执行批量围堵扣车 ${app.traceResult.containment_no} 并触发 WMS 冻库！` : `反查命中 ${app.traceResult.total_matched} 台车辆`, execHold ? "danger" : "info");
    await refreshAndRender();
  } catch (e) { showToast(`拦截 (${e.status})：${e.message}`, "danger"); }
}

async function do8DAction(no, action) {
  try {
    const r = await api("POST", `/api/v1/containment/${no}/8d`, {
      action, D4: "供应商打标机焦距漂移未点检", D6: "连续验证 30 件全合格"
    });
    showToast(`8D 单 ${no} -> <strong>${r.status} (${r.current_d_step})</strong>`, "pass");
    await refreshAndRender();
  } catch (e) { showToast(`服务端拦截 (${e.status})：${e.message}`, "danger"); }
}

/* ==================== Mode 2: Workshop HMI (UI-009) ==================== */
function renderHmi() {
  const vins = app.dashboard.vehicles;
  const v = vins.find(x => x.vin === app.hmi.selectedVin) || vins[0];
  const stCls = app.hmi.status === "PASS" ? "state-pass" : app.hmi.status === "BLOCK" ? "state-block" : app.hmi.status === "HOLD" ? "state-hold" : "";
  document.getElementById("mode-hmi").innerHTML = `
    <div class="hmi-header">
      <div>
        <div style="font-size:16px;font-weight:800;">🏭 总装工位关键件扫码防错与 ECU 版本校验一体机 <span class="ui-tag">UI-009</span></div>
        <div style="font-size:12px;color:#94a3b8;">后端真实校验 API-105 / API-106 / API-107 ｜ 白名单 v${app.dashboard.whitelist_version}</div>
      </div>
      <div style="display:flex;gap:8px;">
        <button class="btn ${app.hmi.offline ? "btn-warn" : ""}" onclick="app.hmi.offline=!app.hmi.offline;renderHmi()">${app.hmi.offline ? "⚠️ 离线标记已开启(EX-06)" : "🟢 正常在线模式"}</button>
        <button class="btn btn-primary" onclick="switchMode('pc')">返回 PC 管理中枢</button>
      </div>
    </div>
    <div class="hmi-layout">
      <div class="hmi-panel">
        <select class="hmi-input" style="font-size:14px;" onchange="app.hmi.selectedVin=this.value;renderHmi()">
          ${vins.map(x => `<option value="${x.vin}" ${x.vin === v.vin ? "selected" : ""}>${x.vin} (${x.powertrain_type})</option>`).join("")}
        </select>
        <div class="hmi-preset-grid">
          <button class="hmi-preset-btn" onclick="hmiScan('BAT-768-LFP01','S001','001PE24000001A61209'+Math.floor(1000+Math.random()*9000))">✅ 合规动力电池包扫码 (PASS)</button>
          <button class="hmi-preset-btn" onclick="hmiScan('SBT-FR-88201','S012','SBT-S012-20261209-'+Math.floor(1000+Math.random()*9000))">🛡️ 安全带扫码（联动 UI-003 3C暂停拦截）</button>
          <button class="hmi-preset-btn" onclick="hmiScan('CAT-G6B-3301B','S045','CAT-UNFILED-001')">❌ 误扫未批复二供三元催化器 (BLOCK)</button>
          <button class="hmi-preset-btn" onclick="hmiScan('BAT-768-LFP01','S001','001PE24000001A6120600201')">🔁 电池 SN 跨车复用拦截 (409 RULE-009)</button>
          <button class="hmi-preset-btn" onclick="hmiEcu(false)">💻 电检 ECU CVN 不符拦截 (FR-006)</button>
          <button class="hmi-preset-btn" onclick="hmiEcu(true)">💻 电检 ECU 刷写全通过 (FR-006)</button>
        </div>
      </div>
      <div class="hmi-result-stage ${stCls}">
        <div>
          <div class="mono" style="opacity:0.85;">VIN: ${v.vin} · ${v.config_code}</div>
          <div class="hmi-big-status" style="margin-top:12px;">${app.hmi.headline}</div>
          <div style="font-size:15px;margin-top:8px;">${app.hmi.subline}</div>
          ${app.hmi.detail ? `<div class="hmi-detail-box">${app.hmi.detail}</div>` : ""}
        </div>
        <div>
          ${app.hmi.status === "BLOCK" ? `<button class="btn btn-lg btn-warn" onclick="hmiLineOff('${v.vin}')">✍️ 呼叫质量主管授权带病下线/强制扣车 (FR-007)</button>` : ""}
        </div>
      </div>
    </div>`;
}

async function hmiScan(partNo, sup, barcode) {
  try {
    const r = await api("POST", "/api/v1/workshop/part-verify", {
      vin: app.hmi.selectedVin, station_code: "GA-L1-ST08", part_no: partNo,
      supplier_code: sup, part_barcode: barcode, scan_seq: String(Date.now()), is_offline_capture: app.hmi.offline
    });
    app.hmi.status = r.result;
    app.hmi.headline = r.result === "PASS" ? "✅ PASS 校验通过" : "⛔ BLOCK 拦截！";
    app.hmi.subline = r.detail;
    app.hmi.detail = `后端返回代码：<code>${r.reason_code}</code> ｜ 条码：<span class="mono">${barcode}</span>`;
  } catch (e) {
    app.hmi.status = "BLOCK";
    app.hmi.headline = `⛔ ${e.status} 拦截！`;
    app.hmi.subline = e.message;
    app.hmi.detail = `错误码：<code>${e.code}</code>`;
  }
  await refreshAndRender();
}

async function hmiEcu(ok) {
  const v = app.dashboard.vehicles.find(x => x.vin === app.hmi.selectedVin);
  const payload = v.config_code === "CFG-EV-610MAX"
    ? [{ ecu_code: "VCU", cvn: ok ? "9F4A2B1C" : "DEAD0001" }, { ecu_code: "BMS", cvn: "7C8D1E04" }]
    : [{ ecu_code: "ECM", cvn: ok ? "D4E5F611" : "A1B2C3D4" }];
  try {
    const r = await api("POST", "/api/v1/workshop/ecu-verify", { vin: v.vin, ecu_list: payload });
    app.hmi.status = r.result;
    app.hmi.headline = r.result === "PASS" ? "✅ ECU CALID/CVN 全匹配" : "⛔ ECU 版本不符红线拦截！";
    app.hmi.subline = r.detail;
    app.hmi.detail = "";
  } catch (e) {
    app.hmi.status = "BLOCK";
    app.hmi.headline = `⛔ ${e.status} ECU 校验拦截`;
    app.hmi.subline = e.message;
    app.hmi.detail = "";
  }
  await refreshAndRender();
}

async function hmiLineOff(vin) {
  try {
    const r = await api("POST", "/api/v1/workshop/controlled-lineoff", {
      vin, station_code: "GA-L1-ST08", esign_token: "QM-ESIGN-LIVE"
    });
    app.hmi.status = "HOLD";
    app.hmi.headline = "⚠️ 已电签授权带病下线 · 强制 HOLD";
    app.hmi.subline = `已绑定扣车锁 ${r.hold_lock_id}（当前活跃锁 ${r.active_hold_count} 把），路由至 ${r.rework_zone}`;
    app.hmi.detail = "发证门控已自动硬锁止，请切至「下线工业平板」完成返修复检解锁！";
    await refreshAndRender();
  } catch (e) { showToast(`服务端权限拦截 (${e.status})：${e.message}`, "danger"); }
}

/* ==================== Mode 3: EOL Tablet (UI-010 / UI-011) ==================== */
function renderTablet() {
  const vins = app.dashboard.vehicles;
  const v = vins.find(x => x.vin === app.eol.selectedVin) || vins[0];
  const held = vins.filter(x => x.active_hold_count > 0);
  document.getElementById("mode-tablet").innerHTML = `
    <div class="tablet-device">
      <div class="tablet-statusbar">
        <strong>📱 下线(EOL)实车一致性工业平板（真实后端 API-108 / API-109）</strong>
        <div style="display:flex;gap:8px;">
          <button class="btn btn-sm ${app.eol.offline ? "btn-warn" : ""}" onclick="toggleEolOffline()">${app.eol.offline ? "恢复联网续传 (" + app.eol.offlineQueue.length + ")" : "模拟弱网离线(EX-07)"}</button>
          <button class="btn btn-sm btn-primary" onclick="switchMode('pc')">返回 PC 端</button>
        </div>
      </div>
      <div class="tablet-content">
        <div style="display:flex;gap:8px;">
          <button class="btn btn-lg ${app.tabletTab === "inspect" ? "btn-primary" : ""}" onclick="app.tabletTab='inspect';renderTablet()">📋 实车点检 (UI-010)</button>
          <button class="btn btn-lg ${app.tabletTab === "rework" ? "btn-danger" : ""}" onclick="app.tabletTab='rework';renderTablet()">🔧 返修复检解锁 (UI-011 · ${held.length}台)</button>
        </div>
        ${app.tabletTab === "inspect" ? `
          <select class="select" style="min-height:46px;font-size:14px;" onchange="app.eol.selectedVin=this.value;renderTablet()">
            ${vins.map(x => `<option value="${x.vin}" ${x.vin === v.vin ? "selected" : ""}>${x.vin} · ${x.model_name} (${x.cop_status})</option>`).join("")}
          </select>
          ${app.eol.items.map((it, idx) => `
            <div class="eol-check-item ${it.result === "FAIL" ? "item-fail" : it.result === "PASS" ? "item-pass" : ""}">
              <div>
                <strong>${it.item_code} ${it.name}</strong>
                ${it.result === "FAIL" ? `<div style="margin-top:6px;"><button class="btn btn-sm btn-warn" onclick="app.eol.items[${idx}].photos=['watermark_${v.vin}.jpg'];showToast('已拍摄防伪水印照','pass');renderTablet()">📷 ${it.photos.length ? "已拍水印照✓" : "拍摄水印照片(RULE-013必填)"}</button></div>` : ""}
              </div>
              <div class="touch-btn-group">
                <button class="touch-btn ${it.result === "PASS" ? "selected-pass" : ""}" onclick="app.eol.items[${idx}].result='PASS';renderTablet()">✓ 合格</button>
                <button class="touch-btn ${it.result === "FAIL" ? "selected-fail" : ""}" onclick="app.eol.items[${idx}].result='FAIL';app.eol.items[${idx}].defect_code='DEF-3C';renderTablet()">✕ 不合格</button>
              </div>
            </div>`).join("")}
          <button class="btn btn-lg btn-primary" onclick="submitEol()">${app.eol.offline ? "💾 离线暂存本地" : "✅ 提交下线点检至后端"}</button>
          ${app.eol.lastHoldTag ? `<div class="hold-tag-card"><strong>🖨️ 100×70mm 红色扣车隔离单：</strong>${app.eol.lastHoldTag}</div>` : ""}
        ` : `
          ${held.length === 0 ? `<div class="alert alert-pass">当前无待返修扣车车辆！</div>` : held.map(h => `
            <div class="card"><div class="card-body">
              <div><strong class="mono">${h.vin}</strong> · ${h.model_name} <span class="pill pill-danger">活跃锁: ${h.active_hold_count}</span></div>
              ${h.hold_locks.filter(l => l.status === "OPEN").map(lk => `
                <div style="margin-top:8px;display:flex;justify-content:space-between;align-items:center;background:#fef2f2;padding:10px;border-radius:8px;">
                  <div><strong class="mono">${lk.lock_id}</strong> · ${lk.reason}</div>
                  <button class="btn btn-success" onclick="doUnlockHold('${lk.lock_id}')">🔄 换件复扫并复检解锁</button>
                </div>`).join("")}
              <div style="margin-top:8px;font-size:11.5px;color:var(--text-secondary);"><strong>零件谱系(RULE-015)：</strong>${h.parts.map(p => `[${p.install_status}]${p.part_no}:${p.part_barcode}`).join(" | ")}</div>
            </div></div>`).join("")}
        `}
      </div>
    </div>`;
}

async function toggleEolOffline() {
  app.eol.offline = !app.eol.offline;
  if (!app.eol.offline && app.eol.offlineQueue.length) {
    for (const q of app.eol.offlineQueue) {
      await api("POST", "/api/v1/eol/inspections/submit", q);
    }
    showToast(`网络已恢复，已自动续传 ${app.eol.offlineQueue.length} 条离线点检记录 (EX-07)！`, "pass");
    app.eol.offlineQueue = [];
    await refreshAndRender();
  } else {
    renderTablet();
  }
}

async function submitEol() {
  const payload = {
    vin: app.eol.selectedVin,
    items: app.eol.items,
    is_offline_capture: app.eol.offline,
    captured_at: new Date().toISOString().slice(0, 19).replace("T", " ")
  };
  if (app.eol.offline) {
    app.eol.offlineQueue.push(payload);
    showToast("已离线加密暂存，恢复网络后自动断点续传！", "warn");
    renderTablet();
    return;
  }
  try {
    const r = await api("POST", "/api/v1/eol/inspections/submit", payload);
    app.eol.lastHoldTag = r.hold_lock_id ? `${r.hold_lock_id} · VIN ${r.vin} 已同步 MES 锁车并锁止发证` : null;
    showToast(`提交成功：${r.overall_result} ${r.hold_lock_id ? "(已扣车 " + r.hold_lock_id + ")" : ""}`, r.overall_result === "PASS" ? "pass" : "danger");
    await refreshAndRender();
  } catch (e) { showToast(`服务端拦截 (${e.status})：${e.message}`, "danger"); }
}

async function doUnlockHold(lockId) {
  try {
    const r = await api("POST", `/api/v1/eol/holds/${lockId}/unlock`, {
      new_part_barcode: "LMP-NEW-" + Math.floor(1000 + Math.random() * 9000),
      rework_verify_photos: ["rework_after_ok.jpg"]
    });
    showToast(`锁 ${lockId} 已解除，剩余活跃锁 ${r.remaining_hold_count} 把，当前状态 ${r.cop_status}`, r.remaining_hold_count === 0 ? "pass" : "warn");
    await refreshAndRender();
  } catch (e) { showToast(`拦截 (${e.status})：${e.message}`, "danger"); }
}

document.addEventListener("DOMContentLoaded", () => loginAs("qm_director"));
