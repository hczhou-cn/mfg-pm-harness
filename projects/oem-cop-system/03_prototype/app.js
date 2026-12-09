/* ==========================================================================
   整车制造生产一致性管控系统 (COP) — 核心交互与状态机仿真引擎
   覆盖 UI-001 ~ UI-011 | 完整映射 FR-001 ~ FR-016 & RULE-001 ~ RULE-024
   ========================================================================== */

const ROLES = {
  R1: { code: "R1", name: "法规认证工程师", user: "张明远(法规部)", canBaseline: true, canApproveECN: true, canBreakpoint: true, canHoldUnlock: false, canSpecialRelease: false, canEolInspect: false, canCertGate: false, canCopTest: false, canContainment: false },
  R2: { code: "R2", name: "BOM/ECN 工程师", user: "李浩然(研究院)", canBaseline: false, canApproveECN: false, canBreakpoint: false, canHoldUnlock: false, canSpecialRelease: false, canEolInspect: false, canCertGate: false, canCopTest: false, canContainment: false },
  R3: { code: "R3", name: "基地质量总监/经理", user: "陈志强(质量总监)", canBaseline: false, canApproveECN: false, canBreakpoint: true, canHoldUnlock: true, canSpecialRelease: true, canEolInspect: false, canCertGate: false, canCopTest: true, canContainment: true },
  R4: { code: "R4", name: "COP 质量工程师", user: "王静(COP科)", canBaseline: false, canApproveECN: false, canBreakpoint: false, canHoldUnlock: true, canSpecialRelease: false, canEolInspect: true, canCertGate: false, canCopTest: true, canContainment: true },
  R5: { code: "R5", name: "总装工位操作员", user: "刘伟(总装一班)", canBaseline: false, canApproveECN: false, canBreakpoint: false, canHoldUnlock: false, canSpecialRelease: false, canEolInspect: false, canCertGate: false, canCopTest: false, canContainment: false },
  R6: { code: "R6", name: "下线核查员(EOL)", user: "赵磊(EOL检测线)", canBaseline: false, canApproveECN: false, canBreakpoint: false, canHoldUnlock: false, canSpecialRelease: false, canEolInspect: true, canCertGate: false, canCopTest: false, canContainment: false },
  R7: { code: "R7", name: "合格证专员", user: "孙丽(合格证室)", canBaseline: false, canApproveECN: false, canBreakpoint: false, canHoldUnlock: false, canSpecialRelease: false, canEolInspect: false, canCertGate: true, canCopTest: false, canContainment: false },
  R8: { code: "R8", name: "试验/SQE 专员", user: "周涛(试验中心)", canBaseline: false, canApproveECN: false, canBreakpoint: false, canHoldUnlock: false, canSpecialRelease: false, canEolInspect: false, canCertGate: false, canCopTest: true, canContainment: false }
};

const PRD_MAP = {
  dashboard: {
    ui: "UI-001",
    title: "集团/基地两级 COP 合规驾驶舱与迎审追溯",
    brs: ["BR-08"],
    frs: ["FR-016"],
    rules: ["RULE-023", "RULE-024"],
    scripts: [
      "切换顶部【基地】下拉框，观察多基地数据隔离与 KPI 动态变化。",
      "在右侧输入 VIN（如 LSVCA2A10R2000101）点击「生成迎审证据包」，体验 6 环节全链路追溯与 SHA-256 防伪摘要。",
      "在其他模块执行证书暂停、扣车或特批后，返回驾驶舱观察指标实时联动。"
    ]
  },
  baselines: {
    ui: "UI-002",
    title: "车型公告与环保/新能源配置基线库（SSOT）",
    brs: ["BR-01"],
    frs: ["FR-001"],
    rules: ["RULE-001", "RULE-002", "EX-08"],
    scripts: [
      "切换角色至 R1（法规认证工程师），点击「+ 新建/扩展公告基线」，选择纯电(BEV)或插混(PHEV)留空必填项，验证 RULE-002 动态校验。",
      "点击「查看版本 Diff」，对比 v1.0 与 v2.0 公告参数差异。",
      "尝试修改已发布(Published)且被 VIN 引用的基线，验证 EX-08 下游存在性反审核拦截。"
    ]
  },
  ccc: {
    ui: "UI-003",
    title: "3C 证书台账与受控关键件/ECU 版本白名单目录",
    brs: ["BR-01"],
    frs: ["FR-002"],
    rules: ["RULE-003", "RULE-004", "EX-04"],
    scripts: [
      "点击安全带 3C 证书行的「模拟证书暂停(Suspended)」，触发 RULE-003/EX-04：自动失效关联白名单、推送 MES 拦截与 WMS 冻库预警。",
      "切换下方「受控关键件白名单」与「核心 ECU 版本基线(CALID/CVN)」Tab，查看混线燃油/新能源双轨规则。"
    ]
  },
  ecn: {
    ui: "UI-004",
    title: "PLM/ECN 与供应商变更一致性前置评估及断点放行",
    brs: ["BR-02"],
    frs: ["FR-003", "FR-004"],
    rules: ["RULE-005", "RULE-006", "RULE-007", "RULE-008", "EX-02"],
    scripts: [
      "点击「模拟 PLM 推送非受控 ECN（地毯卡扣）」，验证 RULE-005 秒级免评放行(Exempted)。",
      "点击「模拟 PLM 推送受控 ECN（三元催化器换二供）」，自动拦截进入 PendingAssessment。",
      "切换角色至 R2（发起人）尝试审批自己发起的 ECN，验证 RULE-006 职责分离(SoD)拦截。",
      "对尚在报备中(FilingInProgress)的 ECN 点击「发布至 MES 白名单」，验证 RULE-007 未批先装硬拦截；上传批复后设定 VIN 断点放行。"
    ]
  },
  certgate: {
    ui: "UI-005",
    title: "合格证与环保随车清单发证前四重强校核工作台",
    brs: ["BR-05"],
    frs: ["FR-010", "FR-011"],
    rules: ["RULE-016", "RULE-017", "RULE-018", "EX-03"],
    scripts: [
      "点击绿灯车辆「执行四重校核并签发令牌」，获取 24h 一次性 gate_token。",
      "对红线拦截车辆（ECU CVN 不符 / 活跃 Hold）尝试点击「特批放行」，验证 RULE-017/018 法规红线严禁任何级别特批(403)。",
      "切换角色至 R3（基地质量总监），对非红线差异车辆执行电子签名特批放行，观察特批率更新。",
      "对已发证车辆点击「作废重打(红冲)」，演练 EX-03 剪角留痕与重检闭环。"
    ]
  },
  coptest: {
    ui: "UI-006",
    title: "COP 周期抽检计划与实测报告限值预警",
    brs: ["BR-06"],
    frs: ["FR-012", "FR-013"],
    rules: ["RULE-019", "RULE-020", "EX-09"],
    scripts: [
      "点击「滚动生成月度抽检计划」，演示按周期(6个月)与累计产量(5,000台)双维度触发。",
      "点击待录入试验任务的「录入实测数据与报告」，输入 NOx=31.2(限值35，占比89.1%) 触发 WARNING_MARGIN 预警，或输入 37.5 触发 FAIL 并一键跳转紧急围堵！"
    ]
  },
  containment: {
    ui: "UI-007",
    title: "一致性偏差受影响 VIN 池反向追溯与 8D 整改闭环",
    brs: ["BR-07"],
    frs: ["FR-014", "FR-015"],
    rules: ["RULE-021", "RULE-022", "EX-10"],
    scripts: [
      "输入批次号 LOT-20261201 或点击快捷追溯按钮，秒级分组展示在制/在库/已发证/已发运 VIN 池。",
      "点击「一键执行批量围堵」，自动锁定厂内 VIN（多锁计数器 active_hold_count+1）并向 WMS 下发冻库指令。",
      "打开 8D 整改详情，在仍有未解封扣车 VIN 时尝试「关闭 8D 单」，验证 RULE-022 拦截。"
    ]
  },
  audit: {
    ui: "UI-008",
    title: "只增不改审计日志与外部集成监控中心",
    brs: ["BR-03", "BR-05", "BR-07", "BR-08"],
    frs: ["FR-005", "FR-006", "FR-007", "FR-011", "FR-015"],
    rules: ["RULE-010", "RULE-015", "RULE-023"],
    scripts: [
      "你在原型中执行的每一次发布、暂停、扫码、扣车、特批与解锁均会实时写入顶部审计流水，附带操作角色、终端与 SHA-256 防伪摘要。"
    ]
  },
  hmi: {
    ui: "UI-009",
    title: "总装工位关键件扫码防错与 ECU 版本校验一体机",
    brs: ["BR-03"],
    frs: ["FR-005", "FR-006", "FR-007"],
    rules: ["RULE-009", "RULE-010", "RULE-011", "RULE-012", "EX-01", "EX-05", "EX-06"],
    scripts: [
      "点击左侧预设扫码场景（合规件 PASS / 错件 BLOCK / 3C 暂停 BLOCK / 电池 SN 跨车复用 409 / ECU CVN 不符 BLOCK），或在输入框直接按回车模拟扫码枪提交。",
      "触发 BLOCK 后点击「呼叫质量主管授权带病下线」：若当前为 R5 操作员将触发 RBAC 拦截；切为 R3 质量总监电签授权后自动绑定 HOLD 并推送下线返修区。",
      "切换「MES 断网本地缓存降级模式」，体验 EX-06 离线标记与网络恢复补传复核。"
    ]
  },
  tablet: {
    ui: "UI-010 / UI-011",
    title: "下线(EOL)实车一致性工业防尘平板与返修复检解锁",
    brs: ["BR-04"],
    frs: ["FR-008", "FR-009"],
    rules: ["RULE-013", "RULE-014", "RULE-015", "EX-07", "EX-10"],
    scripts: [
      "选择或扫描待检 VIN，查看车型公告标准图与大触控按钮(≥48px)，标记某项「不合格」后直接提交将触发 RULE-013（未拍照拦截）；点击「拍摄防伪水印照片」后一键提交扣车，实时生成 100×70mm 红色隔离单。",
      "开启「PDI 停车场弱网离线模式」提交点检，观察离线暂存队列与网络恢复后一键断点续传(EX-07)。",
      "切换到「返修复检与解锁(UI-011)」Tab，完成换件新条码复扫与 R3 审批解锁，验证 RULE-015 保留原错装件(REPLACED)+新合规件(ACTIVE)完整谱系。"
    ]
  }
};

/* ==================== Initial Simulation State ==================== */
const state = {
  terminalMode: "pc",      // pc | hmi | tablet
  pcView: "dashboard",     // dashboard | baselines | ccc | ecn | certgate | coptest | containment | audit
  cccTab: "certs",         // certs | whitelist | ecu
  tabletTab: "inspect",    // inspect | rework
  role: "R3",
  plant: "P01",
  prdDrawerOpen: false,
  whitelistVersion: 2026120904,
  hmiOfflineMode: false,
  tabletOfflineMode: false,
  tabletOfflineQueue: [],

  // 1. 车型公告基线 (FR-001)
  baselines: [
    {
      id: "BL-001",
      model: "CQ7000BEV08",
      batch: "第388批",
      configCode: "CFG-EV-610MAX",
      name: "星辰 E7 纯电长续航版",
      powertrain: "BEV",
      envNo: "— (纯电免排放公开)",
      batterySpec: "宁德时代 LFP-76.8kWh / 国标24位码",
      motorSpec: "TZ210XS088 / 180kW",
      tireSpec: "235/50 R19",
      curbWeight: "1945 kg",
      version: "v2.0",
      status: "Published",
      confidential: "INTERNAL",
      referencedVins: 1420,
      effectiveAt: "2026-11-15",
      prevDiff: [
        { field: "轮胎选装规格", oldVal: "225/55 R18", newVal: "225/55 R18; 235/50 R19 (新增)" },
        { field: "整备质量", oldVal: "1920 kg", newVal: "1945 kg" },
        { field: "VCU 软件备案号", oldVal: "OTA-2026-0811 (v3.1.2)", newVal: "OTA-2026-1102 (v3.2.0)" }
      ]
    },
    {
      id: "BL-002",
      model: "CQ6470PHEV03",
      batch: "第386批",
      configCode: "CFG-PHEV-120PRO",
      name: "领航 S6 插混旗舰版",
      powertrain: "PHEV",
      envNo: "CN ZG G6 H2 08840012",
      batterySpec: "弗迪刀片 LFP-18.9kWh",
      motorSpec: "1.5T混动专用 + TZ200XSA / 145kW",
      tireSpec: "235/55 R19",
      curbWeight: "1890 kg",
      version: "v1.2",
      status: "Published",
      confidential: "INTERNAL",
      referencedVins: 2860,
      effectiveAt: "2026-10-08",
      prevDiff: [
        { field: "三元催化器封装厂", oldVal: "华域精密(S021)", newVal: "华域精密(S021) + 威孚高科(S045)" },
        { field: "发动机 ECU CVN", oldVal: "A1B2C3E0", newVal: "A1B2C3FF" }
      ]
    },
    {
      id: "BL-003",
      model: "CQ6460ICE02",
      batch: "第385批",
      configCode: "CFG-ICE-20T",
      name: "领航 S5 国六b燃油版",
      powertrain: "ICE",
      envNo: "CN ZG G6 H1 08840009",
      batterySpec: "— (燃油车型)",
      motorSpec: "CA4GC20TD-35 / 165kW (国六b)",
      tireSpec: "225/60 R18",
      curbWeight: "1630 kg",
      version: "v1.0",
      status: "Published",
      confidential: "INTERNAL",
      referencedVins: 4820,
      effectiveAt: "2026-07-01",
      prevDiff: [
        { field: "初始发布版本", oldVal: "—", newVal: "第385批首版公告基线" }
      ]
    },
    {
      id: "BL-004",
      model: "CQ7000BEV08",
      batch: "第384批",
      configCode: "CFG-EV-610MAX",
      name: "星辰 E7 纯电长续航版（旧版归档）",
      powertrain: "BEV",
      envNo: "—",
      batterySpec: "宁德时代 LFP-76.8kWh",
      motorSpec: "TZ210XS088 / 180kW",
      tireSpec: "225/55 R18",
      curbWeight: "1920 kg",
      version: "v1.0",
      status: "Archived",
      confidential: "INTERNAL",
      referencedVins: 980,
      effectiveAt: "2026-06-10",
      prevDiff: []
    }
  ],

  // 2. 3C 证书台账 (FR-002)
  cccCerts: [
    { certNo: "2024011104610011", partCategory: "安全带总成(CCC_A)", supplierCode: "S012", supplierName: "奥托立夫汽车安全系统", expireDate: "2027-08-20", daysLeft: 254, status: "Valid", plant: "ALL" },
    { certNo: "2023011301589204", partCategory: "前挡风夹层玻璃(CCC_A)", supplierCode: "S018", supplierName: "福耀玻璃工业集团", expireDate: "2027-01-02", daysLeft: 24, status: "ExpiringSoon", plant: "ALL" },
    { certNo: "2024011101623309", partCategory: "LED前照灯总成(CCC_B)", supplierCode: "S033", supplierName: "星宇车灯股份", expireDate: "2027-02-05", daysLeft: 58, status: "ExpiringSoon", plant: "ALL" },
    { certNo: "2025011106701122", partCategory: "动力电池系统(NEV_3E)", supplierCode: "S001", supplierName: "宁德时代新能源", expireDate: "2028-11-30", daysLeft: 722, status: "Valid", plant: "ALL" },
    { certNo: "2024011208550912", partCategory: "三元催化转化器(ENV)", supplierCode: "S021", supplierName: "华域精密排放系统", expireDate: "2027-09-15", daysLeft: 280, status: "Valid", plant: "ALL" }
  ],

  // 3. 受控关键件合规白名单 (FR-002 / FR-005)
  whitelistParts: [
    { id: "WL-01", configCode: "CFG-EV-610MAX", category: "NEV_3E", partNo: "BAT-768-LFP01", partName: "76.8kWh 动力电池包", supplierCode: "S001", certNo: "2025011106701122", breakpoint: "IMMEDIATE", status: "ACTIVE" },
    { id: "WL-02", configCode: "CFG-EV-610MAX", category: "CCC_A", partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", certNo: "2024011104610011", breakpoint: "IMMEDIATE", status: "ACTIVE" },
    { id: "WL-03", configCode: "CFG-PHEV-120PRO", category: "ENV", partNo: "CAT-G6B-3301A", partName: "国六b三元催化器(一供)", supplierCode: "S021", certNo: "2024011208550912", breakpoint: "IMMEDIATE", status: "ACTIVE" },
    { id: "WL-04", configCode: "CFG-PHEV-120PRO", category: "CCC_A", partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", certNo: "2024011104610011", breakpoint: "IMMEDIATE", status: "ACTIVE" },
    { id: "WL-05", configCode: "CFG-ICE-20T", category: "CCC_A", partNo: "GLS-FW-51002", partName: "前挡风夹层玻璃", supplierCode: "S018", certNo: "2023011301589204", breakpoint: "IMMEDIATE", status: "ACTIVE" },
    { id: "WL-06", configCode: "CFG-ICE-20T", category: "CCC_B", partNo: "LMP-HL-90210", partName: "右前 LED 大灯总成", supplierCode: "S033", certNo: "2024011101623309", breakpoint: "IMMEDIATE", status: "ACTIVE" }
  ],

  // 4. 核心 ECU 软硬件版本基线 (FR-002 / FR-006)
  ecuBaselines: [
    { id: "ECU-01", configCode: "CFG-EV-610MAX", ecuCode: "VCU", ecuName: "整车控制器", hwVer: "HW-VCU-4.2", swVer: "SW-3.2.0-OTA", calid: "CAL-EV7-VCU-320", cvn: "9F4A2B1C", otaNo: "OTA-2026-1102" },
    { id: "ECU-02", configCode: "CFG-EV-610MAX", ecuCode: "BMS", ecuName: "电池管理系统", hwVer: "HW-BMS-2.5", swVer: "SW-2.8.1", calid: "CAL-EV7-BMS-281", cvn: "7C8D1E04", otaNo: "OTA-2026-1102" },
    { id: "ECU-03", configCode: "CFG-PHEV-120PRO", ecuCode: "ECM", ecuName: "发动机控制器(国六b)", hwVer: "HW-BOSCH-MG1", swVer: "SW-PHEV-6B4", calid: "CAL-S6-ECM-6B4", cvn: "A1B2C3FF", otaNo: "ENV-CN6-202609" },
    { id: "ECU-04", configCode: "CFG-ICE-20T", ecuCode: "ECM", ecuName: "发动机控制器(国六b)", hwVer: "HW-UAES-ME17", swVer: "SW-ICE-20T3", calid: "CAL-S5-ECM-203", cvn: "D4E5F611", otaNo: "ENV-CN6-202607" }
  ],

  // 5. ECN 变更一致性评估单 (FR-003 / FR-004)
  ecnReviews: [
    {
      reviewNo: "COP-ECN-20261205-001",
      sourceEcnNo: "PLM-ECN-2026-8841",
      sourceType: "PLM_ECN",
      title: "领航 S6 插混导入二供威孚三元催化器（降本切换）",
      affectedConfig: "CFG-PHEV-120PRO",
      oldPart: "CAT-G6B-3301A (S021)",
      newPart: "CAT-G6B-3301B (S045)",
      impactedDomains: ["ENV 环保公开", "ANNOUNCEMENT 公告"],
      initiatorRole: "R2",
      initiatorName: "李浩然(研究院)",
      status: "FilingInProgress",
      filingDocNo: "",
      filingCompleted: false,
      breakpointType: "",
      breakpointValue: "",
      createdAt: "2026-12-05 10:15"
    },
    {
      reviewNo: "COP-ECN-20261207-002",
      sourceEcnNo: "PLM-ECN-2026-8902",
      sourceType: "OTA_SW_CHG",
      title: "星辰 E7 纯电 VCU 能量回收标定软件升版 v3.2.1",
      affectedConfig: "CFG-EV-610MAX",
      oldPart: "VCU SW-3.2.0 (CVN:9F4A2B1C)",
      newPart: "VCU SW-3.2.1 (CVN:9F4A2B99)",
      impactedDomains: ["NEV_OTA 软件备案"],
      initiatorRole: "R2",
      initiatorName: "李浩然(研究院)",
      status: "BreakpointReady",
      filingDocNo: "MIIT-OTA-2026-1206-088",
      filingCompleted: true,
      breakpointType: "",
      breakpointValue: "",
      createdAt: "2026-12-07 15:40"
    },
    {
      reviewNo: "COP-ECN-20261208-003",
      sourceEcnNo: "PLM-ECN-2026-8955",
      sourceType: "PLM_ECN",
      title: "星辰 E7 后备箱毛毡护板卡扣颜色变更（非受控件）",
      affectedConfig: "CFG-EV-610MAX",
      oldPart: "CLP-TRK-001",
      newPart: "CLP-TRK-002",
      impactedDomains: [],
      initiatorRole: "R2",
      initiatorName: "李浩然(研究院)",
      status: "Exempted",
      filingDocNo: "免评自动放行",
      filingCompleted: true,
      breakpointType: "IMMEDIATE",
      breakpointValue: "立即生效",
      createdAt: "2026-12-08 09:02"
    }
  ],

  // 6. 单车一致性合规档案池 (贯通 FR-005 ~ FR-016)
  vehicles: [
    {
      vin: "LSVCA2A10R2000101",
      plant: "P01",
      configCode: "CFG-EV-610MAX",
      modelName: "星辰 E7 纯电长续航版",
      announcementModel: "CQ7000BEV08",
      powertrain: "BEV",
      location: "厂内在库未发证",
      copStatus: "EOLPassed",
      activeHoldCount: 0,
      holdLocks: [],
      ecuOk: true,
      ecuDetail: "VCU(9F4A2B1C)✓ / BMS(7C8D1E04)✓",
      eolStatus: "PASS",
      eolPhotos: 2,
      certStatus: "Pending",
      certNo: "",
      gateToken: "",
      isRedlineIssue: false,
      nonRedlineNote: "",
      parts: [
        { partNo: "BAT-768-LFP01", partName: "76.8kWh动力电池包", supplierCode: "S001", barcode: "001PE24000001A6120900101", lotNo: "LOT-CATL-2612", certNo: "2025011106701122", installStatus: "ACTIVE", offline: false },
        { partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", barcode: "SBT-S012-20261201-00101", lotNo: "LOT-20261201", certNo: "2024011104610011", installStatus: "ACTIVE", offline: false }
      ]
    },
    {
      vin: "LSVCA2A12R2000102",
      plant: "P01",
      configCode: "CFG-PHEV-120PRO",
      modelName: "领航 S6 插混旗舰版",
      announcementModel: "CQ6470PHEV03",
      powertrain: "PHEV",
      location: "厂内在库未发证",
      copStatus: "CertBlocked",
      activeHoldCount: 0,
      holdLocks: [],
      ecuOk: false,
      ecuDetail: "ECM CVN 实测 A1B2C3D4 ≠ 备案 A1B2C3FF (红线不符!)",
      eolStatus: "PASS",
      eolPhotos: 2,
      certStatus: "Blocked",
      certNo: "",
      gateToken: "",
      isRedlineIssue: true,
      nonRedlineNote: "",
      parts: [
        { partNo: "CAT-G6B-3301A", partName: "国六b三元催化器", supplierCode: "S021", barcode: "CAT-S021-20261204-00102", lotNo: "LOT-HY-261204", certNo: "2024011208550912", installStatus: "ACTIVE", offline: false },
        { partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", barcode: "SBT-S012-20261201-00102", lotNo: "LOT-20261201", certNo: "2024011104610011", installStatus: "ACTIVE", offline: false }
      ]
    },
    {
      vin: "LSVCA2A14R2000103",
      plant: "P01",
      configCode: "CFG-ICE-20T",
      modelName: "领航 S5 国六b燃油版",
      announcementModel: "CQ6460ICE02",
      powertrain: "ICE",
      location: "厂内在库未发证",
      copStatus: "CertBlocked",
      activeHoldCount: 0,
      holdLocks: [],
      ecuOk: true,
      ecuDetail: "ECM(D4E5F611)✓",
      eolStatus: "PASS",
      eolPhotos: 2,
      certStatus: "Blocked",
      certNo: "",
      gateToken: "",
      isRedlineIssue: false,
      nonRedlineNote: "后窗装饰能效辅贴批次同步延迟（非法规红线，允许质量总监电签特批）",
      parts: [
        { partNo: "GLS-FW-51002", partName: "前挡风夹层玻璃", supplierCode: "S018", barcode: "GLS-S018-20261205-00103", lotNo: "LOT-FY-261205", certNo: "2023011301589204", installStatus: "ACTIVE", offline: false },
        { partNo: "LMP-HL-90210", partName: "右前LED大灯总成", supplierCode: "S033", barcode: "LMP-S033-20261206-00103", lotNo: "LOT-XY-261206", certNo: "2024011101623309", installStatus: "ACTIVE", offline: false }
      ]
    },
    {
      vin: "LSVCA2A16R2000104",
      plant: "P01",
      configCode: "CFG-ICE-20T",
      modelName: "领航 S5 国六b燃油版",
      announcementModel: "CQ6460ICE02",
      powertrain: "ICE",
      location: "返修隔离区",
      copStatus: "Held",
      activeHoldCount: 1,
      holdLocks: [
        { lockId: "HOLD-20261209-01", source: "下线EOL点检", reason: "右前大灯 3C 标识印刷模糊需换件复检", createdAt: "2026-12-09 09:42", status: "OPEN", partToReplace: "LMP-HL-90210" }
      ],
      ecuOk: true,
      ecuDetail: "ECM(D4E5F611)✓",
      eolStatus: "FAIL",
      eolPhotos: 1,
      certStatus: "Blocked",
      certNo: "",
      gateToken: "",
      isRedlineIssue: true,
      nonRedlineNote: "",
      parts: [
        { partNo: "GLS-FW-51002", partName: "前挡风夹层玻璃", supplierCode: "S018", barcode: "GLS-S018-20261205-00104", lotNo: "LOT-FY-261205", certNo: "2023011301589204", installStatus: "ACTIVE", offline: false },
        { partNo: "LMP-HL-90210", partName: "右前LED大灯总成", supplierCode: "S033", barcode: "LMP-S033-20261206-BAD04", lotNo: "LOT-XY-261206", certNo: "2024011101623309", installStatus: "ACTIVE", offline: false }
      ]
    },
    {
      vin: "LSVCA2A18R2000105",
      plant: "P01",
      configCode: "CFG-PHEV-120PRO",
      modelName: "领航 S6 插混旗舰版",
      announcementModel: "CQ6470PHEV03",
      powertrain: "PHEV",
      location: "已发证未发运",
      copStatus: "CertReleased",
      activeHoldCount: 0,
      holdLocks: [],
      ecuOk: true,
      ecuDetail: "ECM(A1B2C3FF)✓",
      eolStatus: "PASS",
      eolPhotos: 3,
      certStatus: "Issued",
      certNo: "WDC20261209008815",
      gateToken: "GT-9981A2C4-USED",
      isRedlineIssue: false,
      nonRedlineNote: "",
      parts: [
        { partNo: "CAT-G6B-3301A", partName: "国六b三元催化器", supplierCode: "S021", barcode: "CAT-S021-20261204-00105", lotNo: "LOT-HY-261204", certNo: "2024011208550912", installStatus: "ACTIVE", offline: false },
        { partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", barcode: "SBT-S012-20261201-00105", lotNo: "LOT-20261201", certNo: "2024011104610011", installStatus: "ACTIVE", offline: false }
      ]
    },
    {
      vin: "LSVCA2A1XR2000106",
      plant: "P01",
      configCode: "CFG-EV-610MAX",
      modelName: "星辰 E7 纯电长续航版",
      announcementModel: "CQ7000BEV08",
      powertrain: "BEV",
      location: "总装下线待检(EOL)",
      copStatus: "PendingEOL",
      activeHoldCount: 0,
      holdLocks: [],
      ecuOk: true,
      ecuDetail: "VCU(9F4A2B1C)✓ / BMS(7C8D1E04)✓",
      eolStatus: "PENDING",
      eolPhotos: 0,
      certStatus: "Pending",
      certNo: "",
      gateToken: "",
      isRedlineIssue: false,
      nonRedlineNote: "",
      ecnTightened: true,
      parts: [
        { partNo: "BAT-768-LFP01", partName: "76.8kWh动力电池包", supplierCode: "S001", barcode: "001PE24000001A6120900106", lotNo: "LOT-CATL-2612", certNo: "2025011106701122", installStatus: "ACTIVE", offline: false },
        { partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", barcode: "SBT-S012-20261201-00106", lotNo: "LOT-20261201", certNo: "2024011104610011", installStatus: "ACTIVE", offline: false }
      ]
    },
    {
      vin: "LSVCB9B11R2000201",
      plant: "P02",
      configCode: "CFG-EV-610MAX",
      modelName: "星辰 E7 纯电长续航版",
      announcementModel: "CQ7000BEV08",
      powertrain: "BEV",
      location: "已发运离厂(华东大区)",
      copStatus: "CertReleased",
      activeHoldCount: 0,
      holdLocks: [],
      ecuOk: true,
      ecuDetail: "VCU(9F4A2B1C)✓ / BMS(7C8D1E04)✓",
      eolStatus: "PASS",
      eolPhotos: 2,
      certStatus: "Issued",
      certNo: "WDC20261206007201",
      gateToken: "GT-8812F1E0-USED",
      isRedlineIssue: false,
      nonRedlineNote: "",
      parts: [
        { partNo: "BAT-768-LFP01", partName: "76.8kWh动力电池包", supplierCode: "S001", barcode: "001PE24000001A6120600201", lotNo: "LOT-CATL-2612", certNo: "2025011106701122", installStatus: "ACTIVE", offline: false },
        { partNo: "SBT-FR-88201", partName: "主驾预紧限力安全带", supplierCode: "S012", barcode: "SBT-S012-20261201-00201", lotNo: "LOT-20261201", certNo: "2024011104610011", installStatus: "ACTIVE", offline: false }
      ]
    }
  ],

  // 7. COP 周期抽检试验任务 (FR-012 / FR-013)
  copTests: [
    {
      taskNo: "COP-TEST-202612-001",
      plant: "P01",
      model: "CQ6460ICE02",
      modelName: "领航 S5 国六b燃油版",
      domain: "国六环保 WLTC 排放 + OBD",
      triggerRule: "累计产量 4,820 / 5,000 台 (达96.4%阈值触发)",
      sampleVin: "LSVCA2A14R2000103",
      lab: "中汽研(天津)排放实验室",
      dueDate: "2026-12-22",
      metricName: "NOx 实测排放 (mg/km)",
      limitVal: 35.0,
      measuredVal: null,
      ratioPct: null,
      judge: "IN_PROGRESS",
      reportUploaded: false
    },
    {
      taskNo: "COP-TEST-202612-002",
      plant: "P01",
      model: "CQ7000BEV08",
      modelName: "星辰 E7 纯电长续航版",
      domain: "新能源 CLTC 续驶里程与电耗 COP",
      triggerRule: "每 6 个月定期触发（距到期 12 天）",
      sampleVin: "LSVCA2A10R2000101",
      lab: "主机厂内部新能源试验中心",
      dueDate: "2026-12-21",
      metricName: "百公里电耗实测 (kWh/100km)",
      limitVal: 14.5,
      measuredVal: 12.1,
      ratioPct: 83.4,
      judge: "PASS",
      reportUploaded: true
    },
    {
      taskNo: "COP-TEST-202611-009",
      plant: "P01",
      model: "CQ6470PHEV03",
      modelName: "领航 S6 插混旗舰版",
      domain: "国六 PEMS 实际道路排放抽检",
      triggerRule: "年度必检计划",
      sampleVin: "LSVCA2A18R2000105",
      lab: "襄阳达安汽车检测中心",
      dueDate: "2026-11-30",
      metricName: "PN 颗粒物数量 (×10¹¹ #/km)",
      limitVal: 6.0,
      measuredVal: 5.28,
      ratioPct: 88.0,
      judge: "WARNING_MARGIN",
      reportUploaded: true
    }
  ],

  // 8. 异常围堵与 8D 整改单 (FR-014 / FR-015)
  containments: [
    {
      no: "COP-8D-20261209-001",
      plant: "P01",
      title: "领航 S5 右前 LED 大灯 3C 标识模糊批次围堵与供应商整改",
      source: "下线 EOL 实车核查拦截",
      criteria: "料号 LMP-HL-90210 / 供应商 S033 / 批次 LOT-XY-261206",
      owner: "王静(COP科) + 周涛(SQE)",
      currentStep: "D4",
      status: "InProgress",
      affectedVins: ["LSVCA2A16R2000104"],
      shippedCount: 0,
      wmsFrozen: true,
      dSummary: {
        D1: "成立跨部门小组（COP质量、总装、SQE、星宇车灯品质经理）",
        D2: "EOL 下线抽查发现 1 台车右前大灯 3C 激光打标浅淡模糊，存在飞检不符合风险",
        D3: "已扣车 1 台（HOLD-20261209-01），并向 WMS 冻结同批次库内余料 42 只",
        D4: "初步定位供应商激光打标机焦距偏移未按班次首件点检（待补充验证报告）",
        D5: "",
        D6: "",
        D7: "",
        D8: ""
      }
    }
  ],

  // 9. 审计日志 (只增不改)
  auditLogs: [
    { time: "2026-12-09 09:42:18", role: "R6 下线核查员(EOL)", user: "赵磊", plant: "P01", terminal: "EOL-TAB-02", action: "EOL_HOLD_LOCK", detail: "LSVCA2A16R2000104 下线核查不合格（大灯3C标识模糊），一键扣车 HOLD-20261209-01", hash: "sha256:9a4e...7c11" },
    { time: "2026-12-09 08:55:04", role: "R7 合格证专员", user: "孙丽", plant: "P01", terminal: "PC-CERT-01", action: "CERT_GATE_BLOCK", detail: "LSVCA2A12R2000102 四重校核红线拦截：ECM CVN(A1B2C3D4 ≠ A1B2C3FF)", hash: "sha256:5b2f...19a8" },
    { time: "2026-12-08 09:02:11", role: "SYSTEM", user: "ECN自动初筛引擎", plant: "ALL", terminal: "API-001", action: "ECN_AUTO_EXEMPT", detail: "PLM-ECN-2026-8955 未命中一致性受控清单，5秒内自动免评放行(RULE-005)", hash: "sha256:3e88...04d2" }
  ],

  // HMI 状态
  hmi: {
    selectedVin: "LSVCA2A10R2000101",
    station: "GA-L1-ST08（底盘/三电关键件绑定工位）",
    scanValue: "",
    status: "IDLE", // IDLE | PASS | BLOCK | HOLD
    headline: "等待扫描车身 VIN 与关键件条码...",
    subline: "支持工业扫码枪 HID 回车自动提交，或点击左侧仿真场景按钮快速演练",
    detail: null,
    history: []
  },

  // EOL 平板当前点检状态
  eolForm: {
    selectedVin: "LSVCA2A1XR2000106",
    items: [
      { code: "CHK-01", name: "整车铭牌（公告型号/VIN/整备质量/日期）", standard: "与第388批 CQ7000BEV08 基线完全一致", result: "PASS", defectCode: "", photo: null },
      { code: "CHK-02", name: "前后轮胎规格、负荷指数及 3C 标识", standard: "235/50 R19，带清晰 CCC 模压标识", result: "PASS", defectCode: "", photo: null },
      { code: "CHK-03", name: "前后灯具与安全玻璃 3C 强制认证标识", standard: "标识清晰完整，与白名单供应商一致", result: "PENDING", defectCode: "", photo: null },
      { code: "CHK-04", name: "新能源尾标、充电口警示标贴与高压标识", standard: "符合公告照片位置与国标警示要求", result: "PASS", defectCode: "", photo: null },
      { code: "CHK-05", name: "OBD / ECU 软硬件版本复核（MES电检联动）", standard: "VCU(9F4A2B1C) & BMS(7C8D1E04) 自动核验通过", result: "PASS", defectCode: "", photo: null }
    ],
    lastHoldTag: null
  },

  specialReleaseCount: 0,
  traceResult: null
};

/* ==================== Helper Utilities ==================== */
function nowTimeStr() {
  const d = new Date();
  const pad = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function fakeHash(seed) {
  let h = 2166136261;
  const s = seed + Date.now();
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h += (h << 1) + (h << 4) + (h << 7) + (h << 8) + (h << 24);
  }
  return "sha256:" + (h >>> 0).toString(16).padStart(8, "0") + "..." + ((h * 31) >>> 0).toString(16).slice(0, 4);
}

function getCurrentRole() {
  return ROLES[state.role];
}

function getPlantVehicles() {
  if (state.plant === "ALL") return state.vehicles;
  return state.vehicles.filter(v => v.plant === state.plant);
}

function addAudit(action, detail, terminal = "PC-COP-WEB") {
  const r = getCurrentRole();
  state.auditLogs.unshift({
    time: nowTimeStr(),
    role: `${r.code} ${r.name}`,
    user: r.user,
    plant: state.plant,
    terminal,
    action,
    detail,
    hash: fakeHash(action + detail)
  });
}

function showToast(msg, type = "info") {
  const stack = document.getElementById("toastStack");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.innerHTML = msg;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.25s";
    setTimeout(() => el.remove(), 260);
  }, 3800);
}

function openModal(title, bodyHtml, footerHtml, wide = false) {
  document.getElementById("modalTitle").textContent = title;
  document.getElementById("modalBody").innerHTML = bodyHtml;
  document.getElementById("modalFooter").innerHTML = footerHtml;
  const box = document.getElementById("modalBox");
  box.className = wide ? "modal-box wide" : "modal-box";
  document.getElementById("modalBackdrop").classList.add("open");
}

function closeModal() {
  document.getElementById("modalBackdrop").classList.remove("open");
}

function copStatusPill(status) {
  const map = {
    InAssembly: ["总装装配中", "pill-info"],
    AssemblyBlocked: ["车间防错拦截", "pill-danger"],
    PendingEOL: ["待下线核查", "pill-warn"],
    EOLPassed: ["下线核查合格", "pill-pass"],
    Held: ["质量扣车(HOLD)", "pill-danger"],
    ReworkPendingCheck: ["返修待复检", "pill-warn"],
    CertBlocked: ["发证校核拦截", "pill-danger"],
    CertReleased: ["已放行发证", "pill-pass"],
    CertVoided: ["合格证已作废", "pill-neutral"]
  };
  const [label, cls] = map[status] || [status, "pill-neutral"];
  return `<span class="pill ${cls}">${label}</span>`;
}

function certStatusPill(status) {
  const map = {
    Valid: ["有效 Valid", "pill-pass"],
    ExpiringSoon: ["临期预警", "pill-warn"],
    Suspended: ["已暂停 Suspended", "pill-danger"],
    Revoked: ["已撤销 Revoked", "pill-danger"],
    Expired: ["已过期 Expired", "pill-danger"]
  };
  const [label, cls] = map[status] || [status, "pill-neutral"];
  return `<span class="pill ${cls}">${label}</span>`;
}

function ecnStatusPill(status) {
  const map = {
    AutoScreening: ["自动初筛中", "pill-info"],
    Exempted: ["非受控免评放行", "pill-neutral"],
    PendingAssessment: ["待法规合规评估", "pill-warn"],
    FilingInProgress: ["法规扩项报备中(锁定)", "pill-danger"],
    BreakpointReady: ["批复就绪·待设断点", "pill-info"],
    ActiveInMES: ["断点已生效(MES白名单)", "pill-pass"],
    RolledBack: ["断点已紧急回退", "pill-warn"],
    Rejected: ["合规驳回", "pill-danger"]
  };
  const [label, cls] = map[status] || [status, "pill-neutral"];
  return `<span class="pill ${cls}">${label}</span>`;
}

/* ==================== Navigation & Topbar Actions ==================== */
function switchTerminalMode(mode) {
  state.terminalMode = mode;
  document.querySelectorAll(".term-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.mode === mode);
  });
  document.getElementById("mode-pc").classList.toggle("hidden", mode !== "pc");
  document.getElementById("mode-hmi").classList.toggle("hidden", mode !== "hmi");
  document.getElementById("mode-tablet").classList.toggle("hidden", mode !== "tablet");
  renderAll();
}

function switchPcView(view) {
  state.pcView = view;
  if (state.terminalMode !== "pc") {
    switchTerminalMode("pc");
    return;
  }
  document.querySelectorAll(".nav-item").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });
  renderAll();
}

function onPlantChange(val) {
  state.plant = val;
  showToast(`已切换组织数据隔离视图：<strong>${val === "ALL" ? "集团总览（全基地）" : val === "P01" ? "一基地（混线）" : "二基地（纯电）"}</strong>`, "info");
  renderAll();
}

function onRoleChange(val) {
  state.role = val;
  const r = getCurrentRole();
  showToast(`已切换当前登录角色：<strong>${r.code} ${r.name}</strong>（${r.user}），页面 RBAC 按钮权限已实时生效`, "info");
  renderAll();
}

function togglePrdDrawer() {
  state.prdDrawerOpen = !state.prdDrawerOpen;
  document.getElementById("prdDrawer").classList.toggle("open", state.prdDrawerOpen);
  document.getElementById("prdDrawerBtn").classList.toggle("active", state.prdDrawerOpen);
  renderPrdDrawer();
}

function renderPrdDrawer() {
  const key = state.terminalMode === "pc" ? state.pcView : state.terminalMode;
  const meta = PRD_MAP[key] || PRD_MAP.dashboard;
  const r = getCurrentRole();
  document.getElementById("prdDrawerBody").innerHTML = `
    <div style="margin-bottom:12px;">
      <div style="font-size:11px; color:#94a3b8; margin-bottom:4px;">当前活跃视图编号</div>
      <div style="font-size:16px; font-weight:800; color:#38bdf8;" class="mono">${meta.ui}</div>
      <div style="font-size:13px; font-weight:600; color:#fff; margin-top:2px;">${meta.title}</div>
    </div>
    <div style="margin-bottom:10px;">
      <div style="font-size:11px; color:#94a3b8; margin-bottom:4px;">关联商业需求 (BR) & 功能需求 (FR)</div>
      <div>${meta.brs.map(b => `<span class="prd-chip">${b}</span>`).join("")}${meta.frs.map(f => `<span class="prd-chip" style="background:#065f46;color:#6ee7b7;">${f}</span>`).join("")}</div>
    </div>
    <div style="margin-bottom:10px;">
      <div style="font-size:11px; color:#94a3b8; margin-bottom:4px;">本页激活的核心业务规则 / 异常流</div>
      <div>${meta.rules.map(rl => `<span class="prd-chip" style="background:#78350f;color:#fde68a;">${rl}</span>`).join("")}</div>
    </div>
    <div class="prd-script-box">
      <strong style="color:#7dd3fc;">🎯 评审走查推荐演练步骤：</strong>
      <ol style="margin-top:6px;">
        ${meta.scripts.map(s => `<li>${s}</li>`).join("")}
      </ol>
    </div>
    <div class="prd-script-box" style="margin-top:12px;">
      <strong style="color:#cbd5e1;">🔐 当前 RBAC 权限快照：</strong>
      <div style="margin-top:6px; color:#94a3b8;">
        角色：<strong style="color:#fff;">${r.code} ${r.name}</strong><br/>
        数据范围：<strong style="color:#fff;">${state.plant === "ALL" ? "集团全基地" : "仅 " + state.plant + " 基地隔离"}</strong><br/>
        发证红线特批：<strong style="color:#f87171;">全角色永久禁止 (RULE-017)</strong>
      </div>
    </div>
  `;
}

function updateBadges() {
  const plantVins = getPlantVehicles();
  const certAlert = state.cccCerts.filter(c => c.status !== "Valid").length;
  const ecnPending = state.ecnReviews.filter(e => ["PendingAssessment", "FilingInProgress", "BreakpointReady"].includes(e.status)).length;
  const certBlocked = plantVins.filter(v => v.copStatus === "CertBlocked" || v.copStatus === "Held" || v.copStatus === "AssemblyBlocked").length;
  const testAlert = state.copTests.filter(t => t.judge !== "PASS").length;
  const open8d = state.containments.filter(c => c.status !== "Closed").length;

  document.getElementById("badge-baselines").textContent = state.baselines.length;
  document.getElementById("badge-ccc").textContent = certAlert;
  document.getElementById("badge-ecn").textContent = ecnPending;
  document.getElementById("badge-certgate").textContent = certBlocked;
  document.getElementById("badge-coptest").textContent = testAlert;
  document.getElementById("badge-containment").textContent = open8d;
  document.getElementById("badge-audit").textContent = state.auditLogs.length;
}

function renderAll() {
  updateBadges();
  renderPrdDrawer();
  if (state.terminalMode === "pc") renderPcWorkspace();
  else if (state.terminalMode === "hmi") renderHmiWorkspace();
  else renderTabletWorkspace();
}

/* ==================== PC Views Renderer ==================== */
function renderPcWorkspace() {
  const container = document.getElementById("pc-main");
  switch (state.pcView) {
    case "dashboard": container.innerHTML = tplDashboard(); break;
    case "baselines": container.innerHTML = tplBaselines(); break;
    case "ccc": container.innerHTML = tplCcc(); break;
    case "ecn": container.innerHTML = tplEcn(); break;
    case "certgate": container.innerHTML = tplCertGate(); break;
    case "coptest": container.innerHTML = tplCopTest(); break;
    case "containment": container.innerHTML = tplContainment(); break;
    case "audit": container.innerHTML = tplAudit(); break;
  }
}

/* -------------------- UI-001: 合规驾驶舱与迎审追溯 -------------------- */
function tplDashboard() {
  const vins = getPlantVehicles();
  const heldCnt = vins.filter(v => v.activeHoldCount > 0 || v.copStatus === "Held").length;
  const blockedCnt = vins.filter(v => v.copStatus === "CertBlocked" || v.copStatus === "AssemblyBlocked").length;
  const certAlertCnt = state.cccCerts.filter(c => c.status !== "Valid").length;
  const certSuspended = state.cccCerts.filter(c => c.status === "Suspended" || c.status === "Revoked").length;
  const ecnOpen = state.ecnReviews.filter(e => ["PendingAssessment", "FilingInProgress"].includes(e.status)).length;
  const testPassCnt = state.copTests.filter(t => t.judge === "PASS" || t.judge === "WARNING_MARGIN").length;

  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>合规监控驾驶舱与迎审追溯 <span class="ui-tag">UI-001</span> <span class="ui-tag">FR-016</span></h2>
        <p>实时聚合当前视野（${state.plant === "ALL" ? "集团全基地" : state.plant + " 基地"}）的法规基线、3C 证书、车间防错、发证四重校核与 COP 抽检态势</p>
      </div>
      <div class="action-bar">
        <button class="btn" onclick="switchTerminalMode('hmi')">🏭 切到车间防错终端演示</button>
        <button class="btn btn-primary" onclick="openVinDossierModal('${vins[0] ? vins[0].vin : "LSVCA2A10R2000101"}')">📦 一键演示单车迎审证据包</button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card ${certSuspended > 0 ? "danger" : "warn"}">
        <div class="kpi-label">3C 证书预警（临期/暂停）</div>
        <div class="kpi-value">${certAlertCnt} <span style="font-size:13px;font-weight:600;color:var(--text-muted);">张</span></div>
        <div class="kpi-sub">暂停/失效 ${certSuspended} 张 · 60天内到期 ${certAlertCnt - certSuspended} 张</div>
      </div>
      <div class="kpi-card ${heldCnt > 0 ? "danger" : "pass"}">
        <div class="kpi-label">当前在库扣车 (HOLD) 车辆</div>
        <div class="kpi-value">${heldCnt} <span style="font-size:13px;font-weight:600;color:var(--text-muted);">台</span></div>
        <div class="kpi-sub">发证/车间拦截 ${blockedCnt} 台 · 发证特批累计 ${state.specialReleaseCount} 次</div>
      </div>
      <div class="kpi-card info">
        <div class="kpi-label">ECN 变更合规未闭环</div>
        <div class="kpi-value">${ecnOpen} <span style="font-size:13px;font-weight:600;color:var(--text-muted);">单</span></div>
        <div class="kpi-sub">未批先装硬拦截率 100% · MES白名单 v${state.whitelistVersion}</div>
      </div>
      <div class="kpi-card pass">
        <div class="kpi-label">下线一致性一次合格率 (FPY)</div>
        <div class="kpi-value">98.6%</div>
        <div class="kpi-sub">COP 抽检完成 ${testPassCnt}/${state.copTests.length} 项 · 含 1 项余量预警</div>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <div class="card-header">
          <h3>📦 监管飞检 / 迎审单车全链路一键追溯（≤ 2分钟打包）</h3>
          <span class="pill pill-info">RULE-023 防伪摘要</span>
        </div>
        <div class="card-body">
          <div class="toolbar">
            <input id="dashVinInput" class="input mono" style="flex:1;" placeholder="输入 17 位 VIN（如 LSVCA2A10R2000101）" value="${vins[0] ? vins[0].vin : "LSVCA2A10R2000101"}" />
            <button class="btn btn-primary" onclick="openVinDossierModal(document.getElementById('dashVinInput').value)">🔍 检索并生成迎审包</button>
          </div>
          <div style="font-size:12px; color:var(--text-secondary); margin-bottom:10px;">快捷抽查样本 VIN（点击立即预览全景证据链）：</div>
          <div style="display:flex; flex-wrap:wrap; gap:6px;">
            ${vins.map(v => `
              <button class="btn btn-sm mono" onclick="openVinDossierModal('${v.vin}')">
                ${v.vin} · ${v.powertrain}
              </button>
            `).join("")}
          </div>
          <div class="alert alert-info" style="margin-top:12px; margin-bottom:0;">
            <span>ℹ️</span>
            <div>迎审包自动聚合 6 大环节只读快照：<strong>① 生效公告/3C/环保基线 → ② 关联 ECN 批复 → ③ 车间实装关键件条码与 ECU CALID/CVN → ④ 下线实车水印照片 → ⑤ 合格证四重校核快照 → ⑥ 同期 COP 抽检盖章报告</strong>。</div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3>📉 近 30 日一致性拦截原因 Top 分布</h3>
          <span class="pill pill-neutral">基地隔离统计</span>
        </div>
        <div class="card-body">
          <div class="bar-list">
            <div class="bar-row">
              <span>ECU CALID/CVN 不符</span>
              <div class="bar-track"><div class="bar-fill danger" style="width:78%;"></div></div>
              <span class="mono">14 次</span>
            </div>
            <div class="bar-row">
              <span>3C 标识模糊/错装混装</span>
              <div class="bar-track"><div class="bar-fill warn" style="width:62%;"></div></div>
              <span class="mono">11 次</span>
            </div>
            <div class="bar-row">
              <span>ECN 未批复企图切线</span>
              <div class="bar-track"><div class="bar-fill danger" style="width:45%;"></div></div>
              <span class="mono">8 次</span>
            </div>
            <div class="bar-row">
              <span>下线铭牌/尾标配置偏差</span>
              <div class="bar-track"><div class="bar-fill" style="width:34%;"></div></div>
              <span class="mono">6 次</span>
            </div>
            <div class="bar-row">
              <span>3C 证书临期/暂停拦截</span>
              <div class="bar-track"><div class="bar-fill warn" style="width:22%;"></div></div>
              <span class="mono">4 次</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>🚗 当前视野单车一致性合规全景实时池（${vins.length} 台仿真样本）</h3>
        <span class="mono" style="font-size:11.5px; color:var(--text-muted);">点击右侧按钮可跨模块联动处置</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>VIN 识别代号</th>
              <th>基地</th>
              <th>公告型号 / 车型</th>
              <th>动力</th>
              <th>物理位置</th>
              <th>单车合规状态</th>
              <th>活跃扣车锁</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            ${vins.map(v => `
              <tr>
                <td class="mono"><strong>${v.vin}</strong></td>
                <td class="mono">${v.plant}</td>
                <td><span class="mono">${v.announcementModel}</span><br/><span style="color:var(--text-muted);font-size:11.5px;">${v.modelName}</span></td>
                <td><span class="pill ${v.powertrain === "BEV" ? "pill-info" : v.powertrain === "PHEV" ? "pill-pass" : "pill-neutral"}">${v.powertrain}</span></td>
                <td>${v.location}</td>
                <td>${copStatusPill(v.copStatus)}</td>
                <td class="mono">${v.activeHoldCount > 0 ? `<span class="pill pill-danger">🔒 ${v.activeHoldCount} 把锁</span>` : "0"}</td>
                <td>
                  <button class="btn btn-sm" onclick="openVinDossierModal('${v.vin}')">迎审档案</button>
                  <button class="btn btn-sm" onclick="switchPcView('certgate')">发证门控</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function openVinDossierModal(vin) {
  const v = state.vehicles.find(x => x.vin === vin.trim());
  if (!v) {
    showToast(`未检索到 VIN：<strong>${vin}</strong>（或无该基地访问权限）`, "danger");
    return;
  }
  const bl = state.baselines.find(b => b.configCode === v.configCode && b.status === "Published") || state.baselines[0];
  const relTest = state.copTests.find(t => t.model === v.announcementModel);
  const sha = fakeHash(v.vin + v.copStatus);
  addAudit("EXPORT_VIN_DOSSIER", `检索并预览单车 ${v.vin} 全链路迎审追溯证据包 (${sha})`);

  const body = `
    <div class="alert alert-pass">
      <span>✅</span>
      <div><strong>单车迎审追溯证据链已聚合完成（耗时 1.4s）</strong><br/>防伪校验摘要：<span class="mono">${sha}</span> ｜ 留存期限：≥ 10 年（不可篡改）</div>
    </div>
    <div class="grid-2" style="margin-bottom:14px;">
      <div style="background:#f8fafc;border:1px solid var(--border-color);border-radius:8px;padding:10px 12px;">
        <div><strong>VIN：</strong><span class="mono">${v.vin}</span></div>
        <div><strong>公告型号：</strong><span class="mono">${v.announcementModel}</span> (${bl.batch} / ${bl.version})</div>
        <div><strong>车型与动力：</strong>${v.modelName}（${v.powertrain}）</div>
      </div>
      <div style="background:#f8fafc;border:1px solid var(--border-color);border-radius:8px;padding:10px 12px;">
        <div><strong>当前合规状态：</strong>${copStatusPill(v.copStatus)}</div>
        <div><strong>合格证状态：</strong>${v.certNo ? `<span class="mono">${v.certNo}</span>` : v.certStatus}</div>
        <div><strong>活跃扣车锁：</strong>${v.activeHoldCount} 把</div>
      </div>
    </div>
    <div class="timeline">
      <div class="timeline-item pass">
        <strong>① 生效法规基线快照 (FR-001)</strong>
        <div style="color:var(--text-secondary);">锁定基线 <span class="mono">${bl.id} (${bl.version})</span> · 轮胎 ${bl.tireSpec} · 环保公开号 <span class="mono">${bl.envNo}</span></div>
      </div>
      <div class="timeline-item pass">
        <strong>② 车间实装关键件与 3C 谱系 (FR-005 / RULE-015)</strong>
        <div style="margin-top:4px;">
          ${v.parts.map(p => `<div class="mono" style="font-size:11.5px;">[${p.installStatus}] ${p.partNo} ${p.partName} | 供应商:${p.supplierCode} | 条码:${p.barcode} | 3C:${p.certNo} ${p.offline ? "<span class='pill pill-warn'>离线补录</span>" : ""}</div>`).join("")}
        </div>
      </div>
      <div class="timeline-item ${v.ecuOk ? "pass" : "danger"}">
        <strong>③ 核心 ECU 软硬件与 CALID/CVN 电检校验 (FR-006)</strong>
        <div style="color:${v.ecuOk ? "var(--status-pass)" : "var(--status-danger)"};" class="mono">${v.ecuDetail}</div>
      </div>
      <div class="timeline-item ${v.eolStatus === "PASS" ? "pass" : "danger"}">
        <strong>④ 下线 (EOL) 实车核查与水印照片 (FR-008/009)</strong>
        <div>核查结论：<strong>${v.eolStatus}</strong> ｜ 已关联防伪水印照片：<strong>${v.eolPhotos} 张</strong></div>
      </div>
      <div class="timeline-item ${v.certStatus === "Issued" ? "pass" : "danger"}">
        <strong>⑤ 发证前四重强校核门控 (FR-010/011)</strong>
        <div>发证状态：<strong>${v.certStatus}</strong> ｜ 令牌：<span class="mono">${v.gateToken || "未签发"}</span></div>
      </div>
      <div class="timeline-item pass">
        <strong>⑥ 同期公告车型 COP 抽检报告关联 (FR-012/013)</strong>
        <div>${relTest ? `${relTest.taskNo} · ${relTest.domain} · 判定：${relTest.judge}（${relTest.lab}）` : "已关联年度有效抽检报告"}</div>
      </div>
    </div>
  `;
  const footer = `
    <button class="btn" onclick="closeModal()">关闭</button>
    <button class="btn btn-primary" onclick="downloadVinDossier('${v.vin}','${sha}')">⬇️ 一键导出迎审 PDF/JSON 证据包</button>
  `;
  openModal(`监管迎审全景证据链 — ${v.vin}`, body, footer, true);
}

function downloadVinDossier(vin, sha) {
  const v = state.vehicles.find(x => x.vin === vin);
  const payload = { exportedAt: nowTimeStr(), integrityHash: sha, vehicle: v, auditSummary: state.auditLogs.slice(0, 5) };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `COP_Audit_Dossier_${vin}.json`;
  a.click();
  URL.revokeObjectURL(url);
  showToast(`已生成并下载单车 <strong>${vin}</strong> 迎审证据包（含 SHA-256 校验码）`, "pass");
}

/* -------------------- UI-002: 公告与配置基线库 -------------------- */
function tplBaselines() {
  const canEdit = getCurrentRole().canBaseline;
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>车型公告与环保/新能源配置基线库（SSOT） <span class="ui-tag">UI-002</span> <span class="ui-tag">FR-001</span></h2>
        <p>统一管控工信部公告、国六环保信息公开与新能源三电参数基线；发布即冻结，历史 VIN 永久锁定原版本</p>
      </div>
      <div class="action-bar">
        <button class="btn btn-primary" onclick="openNewBaselineModal()">
          ➕ 新建 / 扩展公告基线 ${!canEdit ? "(需R1角色)" : ""}
        </button>
      </div>
    </div>

    ${!canEdit ? `<div class="alert alert-warn"><span>🔐</span><div>当前登录角色为 <strong>${getCurrentRole().code} ${getCurrentRole().name}</strong>（只读权限）。如需新建或发布公告基线，请将顶部角色切换为 <strong>R1 法规认证工程师</strong>。</div></div>` : ""}

    <div class="card">
      <div class="card-header">
        <h3>📚 在产与历史公告配置基线清单</h3>
        <span class="pill pill-info">RULE-001 唯一版本 · RULE-002 动力域强制校验</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>基线 ID</th>
              <th>公告型号 / 批次</th>
              <th>车型配置名称</th>
              <th>动力</th>
              <th>环保公开号 / 三电规格</th>
              <th>版本与状态</th>
              <th>关联 VIN 数</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            ${state.baselines.map(b => `
              <tr>
                <td class="mono">${b.id}</td>
                <td><strong class="mono">${b.model}</strong><br/><span style="font-size:11.5px;color:var(--text-muted);">${b.batch} · ${b.configCode}</span></td>
                <td>${b.name}<br/><span style="font-size:11.5px;color:var(--text-muted);">轮胎 ${b.tireSpec} · 整备 ${b.curbWeight}</span></td>
                <td><span class="pill ${b.powertrain === "BEV" ? "pill-info" : b.powertrain === "PHEV" ? "pill-pass" : "pill-neutral"}">${b.powertrain}</span></td>
                <td style="font-size:11.5px;"><div class="mono">${b.envNo}</div><div style="color:var(--text-muted);">${b.batterySpec}</div></td>
                <td><span class="mono" style="font-weight:700;">${b.version}</span> ${b.status === "Published" ? '<span class="pill pill-pass">已发布冻结</span>' : '<span class="pill pill-neutral">历史归档</span>'}</td>
                <td class="mono">${b.referencedVins.toLocaleString()} 台</td>
                <td>
                  <button class="btn btn-sm" onclick="openBaselineDiffModal('${b.id}')">版本 Diff</button>
                  <button class="btn btn-sm" onclick="tryModifyBaseline('${b.id}')">反审核修改</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function tryModifyBaseline(id) {
  const b = state.baselines.find(x => x.id === id);
  if (!getCurrentRole().canBaseline) {
    showToast("权限拒绝 (403)：仅 R1 法规认证工程师可操作公告基线", "danger");
    return;
  }
  if (b.referencedVins > 0) {
    addAudit("BASELINE_REVERSE_BLOCKED", `拦截对已发布基线 ${b.id}(${b.model} ${b.version}) 的直接修改：已被 ${b.referencedVins} 台 VIN 引用 (EX-08)`);
    showToast(`<strong>拦截 (EX-08 / RULE-001)</strong>：基线 ${b.id} (${b.version}) 已被 <strong>${b.referencedVins} 台生产车辆</strong>引用，严禁直接反审核删改！请通过「新建/扩展公告基线」派生新版本。`, "danger");
  }
}

function openBaselineDiffModal(id) {
  const b = state.baselines.find(x => x.id === id);
  const rows = b.prevDiff.length
    ? b.prevDiff.map(d => `<tr><td><strong>${d.field}</strong></td><td style="background:#fef2f2;color:#991b1b;">${d.oldVal}</td><td style="background:#f0fdf4;color:#166534;">${d.newVal}</td></tr>`).join("")
    : `<tr><td colspan="3" style="text-align:center;color:var(--text-muted);">该版本无前置对比记录</td></tr>`;
  openModal(
    `公告基线版本差异对比 — ${b.model} (${b.version})`,
    `<table><thead><tr><th>技术参数项</th><th>上一版本值</th><th>当前版本 (${b.version})</th></tr></thead><tbody>${rows}</tbody></table>`,
    `<button class="btn btn-primary" onclick="closeModal()">确认关闭</button>`
  );
}

function openNewBaselineModal() {
  if (!getCurrentRole().canBaseline) {
    showToast("权限拒绝 (403)：当前角色无权维护公告基线，请切换至 <strong>R1 法规认证工程师</strong>", "danger");
    return;
  }
  const body = `
    <div class="alert alert-info"><span>📐</span><div>系统将实时执行 <strong>RULE-002</strong>：选 <code>BEV/PHEV/REEV</code> 必填动力电池与电机规格；选 <code>ICE/PHEV/REEV</code> 必填环保信息公开编号。</div></div>
    <div class="form-grid">
      <div class="form-field"><label>公告车型型号 <span class="req-star">*</span></label><input id="blModel" class="input mono" value="CQ7000BEV09" /></div>
      <div class="form-field"><label>公告批次号 <span class="req-star">*</span></label><input id="blBatch" class="input" value="第389批" /></div>
      <div class="form-field"><label>车型配置代码 <span class="req-star">*</span></label><input id="blConfig" class="input mono" value="CFG-PHEV-180MAX" /></div>
      <div class="form-field"><label>动力类型 (驱动校验) <span class="req-star">*</span></label>
        <select id="blPower" class="select">
          <option value="PHEV">PHEV 插电混动（需双填环保+三电）</option>
          <option value="BEV">BEV 纯电动（必填三电）</option>
          <option value="ICE">ICE 传统燃油（必填环保公开号）</option>
          <option value="REEV">REEV 增程式（需双填环保+三电）</option>
        </select>
      </div>
      <div class="form-field"><label>车型商业名称 <span class="req-star">*</span></label><input id="blName" class="input" value="领航 S7 超混长续航版" /></div>
      <div class="form-field"><label>环保信息公开编号（ICE/PHEV/REEV 必填）</label><input id="blEnv" class="input mono" placeholder="留空提交可测试 RULE-002 拦截" /></div>
      <div class="form-field"><label>动力电池系统规格（BEV/PHEV/REEV 必填）</label><input id="blBat" class="input" placeholder="如：宁德时代 36.8kWh LFP" /></div>
      <div class="form-field"><label>轮胎规格</label><input id="blTire" class="input mono" value="245/45 R20" /></div>
    </div>
  `;
  const footer = `
    <button class="btn" onclick="closeModal()">取消</button>
    <button class="btn btn-primary" onclick="submitNewBaseline()">校验并发布新基线</button>
  `;
  openModal("新建 / 扩展车型公告与配置基线 (FR-001)", body, footer);
}

function submitNewBaseline() {
  const model = document.getElementById("blModel").value.trim();
  const batch = document.getElementById("blBatch").value.trim();
  const configCode = document.getElementById("blConfig").value.trim();
  const powertrain = document.getElementById("blPower").value;
  const name = document.getElementById("blName").value.trim();
  const envNo = document.getElementById("blEnv").value.trim();
  const batSpec = document.getElementById("blBat").value.trim();
  const tireSpec = document.getElementById("blTire").value.trim() || "235/50 R19";

  if (!model || !batch || !configCode || !name) {
    showToast("422 校验失败：请填写公告型号、批次、配置代码与名称", "danger");
    return;
  }
  if (["ICE", "PHEV", "REEV"].includes(powertrain) && !envNo) {
    showToast("<strong>422 规则拦截 (RULE-002)</strong>：动力类型为 " + powertrain + " 时，【环保信息公开编号】为强制必填项！", "danger");
    return;
  }
  if (["BEV", "PHEV", "REEV"].includes(powertrain) && !batSpec) {
    showToast("<strong>422 规则拦截 (RULE-002)</strong>：动力类型为 " + powertrain + " 时，【动力电池系统规格】为强制必填项！", "danger");
    return;
  }
  if (state.baselines.some(b => b.model === model && b.batch === batch && b.configCode === configCode)) {
    showToast("<strong>409 唯一性冲突 (RULE-001)</strong>：同一公告型号+批次+配置代码已存在！", "danger");
    return;
  }
  const newId = `BL-00${state.baselines.length + 1}`;
  state.baselines.unshift({
    id: newId, model, batch, configCode, name, powertrain,
    envNo: envNo || "— (纯电免排放公开)",
    batterySpec: batSpec || "— (燃油车型)",
    motorSpec: powertrain === "ICE" ? "2.0T 国六b" : "电驱系统 180kW",
    tireSpec, curbWeight: "1980 kg", version: "v1.0", status: "Published",
    confidential: "INTERNAL", referencedVins: 0, effectiveAt: nowTimeStr().slice(0, 10),
    prevDiff: [{ field: "新建基线", oldVal: "—", newVal: `${model} ${batch}` }]
  });
  state.whitelistVersion++;
  addAudit("BASELINE_PUBLISH", `发布新公告基线 ${newId} (${model} / ${powertrain})，白名单升版至 v${state.whitelistVersion}`);
  closeModal();
  showToast(`已发布公告基线 <strong>${model} (${batch})</strong>，MES 白名单同步升版至 v${state.whitelistVersion}`, "pass");
  renderAll();
}

/* -------------------- UI-003: 3C 证书台账与白名单/ECU -------------------- */
function tplCcc() {
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>3C 证书台账与受控关键件/ECU 白名单 <span class="ui-tag">UI-003</span> <span class="ui-tag">FR-002</span></h2>
        <p>证书到期 90/60/30 天自动红黄灯预警；证书暂停/撤销 1 分钟内自动失效 MES 白名单并预警 WMS 冻库（RULE-003）</p>
      </div>
      <div class="action-bar">
        <span class="pill pill-info mono">当前下发 MES 白名单版本：v${state.whitelistVersion}</span>
      </div>
    </div>

    <div class="tabs">
      <button class="tab-btn ${state.cccTab === "certs" ? "active" : ""}" onclick="state.cccTab='certs';renderAll()">🛡️ 3C 证书台账 (${state.cccCerts.length})</button>
      <button class="tab-btn ${state.cccTab === "whitelist" ? "active" : ""}" onclick="state.cccTab='whitelist';renderAll()">📋 受控关键件合规白名单 (${state.whitelistParts.length})</button>
      <button class="tab-btn ${state.cccTab === "ecu" ? "active" : ""}" onclick="state.cccTab='ecu';renderAll()">💻 核心 ECU 软硬件/CALID/CVN 基线 (${state.ecuBaselines.length})</button>
    </div>

    ${state.cccTab === "certs" ? `
      <div class="card">
        <div class="card-header">
          <h3>🛡️ 关键零部件 3C 强制性认证证书监控</h3>
          <span style="font-size:12px;color:var(--text-muted);">点击「模拟证书暂停」可真实联动总装工位拦截与发证门控！</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>3C 证书编号</th><th>零部件大类</th><th>供应商</th><th>有效期至 / 剩余天数</th><th>证书状态</th><th>应急模拟操作</th></tr>
            </thead>
            <tbody>
              ${state.cccCerts.map(c => `
                <tr>
                  <td class="mono"><strong>${c.certNo}</strong></td>
                  <td>${c.partCategory}</td>
                  <td><span class="mono">${c.supplierCode}</span> ${c.supplierName}</td>
                  <td class="mono">${c.expireDate} <span style="color:${c.daysLeft <= 30 ? "#dc2626" : c.daysLeft <= 60 ? "#d97706" : "#15803d"};">(${c.daysLeft}天)</span></td>
                  <td>${certStatusPill(c.status)}</td>
                  <td>
                    ${c.status !== "Suspended"
                      ? `<button class="btn btn-sm btn-danger" onclick="toggleCertSuspend('${c.certNo}', true)">⚡ 模拟证书暂停 (EX-04)</button>`
                      : `<button class="btn btn-sm btn-success" onclick="toggleCertSuspend('${c.certNo}', false)">🔄 恢复有效 (Valid)</button>`
                    }
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    ` : state.cccTab === "whitelist" ? `
      <div class="card">
        <div class="card-header"><h3>📋 车型受控关键件动态白名单（实时推送 MES）</h3></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>ID</th><th>车型配置</th><th>管控类别</th><th>零件图号与名称</th><th>授权供应商</th><th>绑定 3C 证书</th><th>断点策略</th><th>白名单状态</th></tr>
            </thead>
            <tbody>
              ${state.whitelistParts.map(w => `
                <tr>
                  <td class="mono">${w.id}</td>
                  <td class="mono">${w.configCode}</td>
                  <td><span class="pill pill-info">${w.category}</span></td>
                  <td><strong class="mono">${w.partNo}</strong><br/><span style="font-size:11.5px;color:var(--text-muted);">${w.partName}</span></td>
                  <td class="mono">${w.supplierCode}</td>
                  <td class="mono">${w.certNo}</td>
                  <td class="mono">${w.breakpoint}</td>
                  <td>${w.status === "ACTIVE" ? '<span class="pill pill-pass">生效中 ACTIVE</span>' : '<span class="pill pill-danger">已失效 INVALID_CERT</span>'}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    ` : `
      <div class="card">
        <div class="card-header"><h3>💻 核心 ECU 软硬件版本号与 CALID/CVN 备案基线</h3></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>ID</th><th>车型配置</th><th>控制器</th><th>硬件版本</th><th>软件版本</th><th>CALID</th><th>法定校验码 CVN</th><th>备案文号</th></tr>
            </thead>
            <tbody>
              ${state.ecuBaselines.map(e => `
                <tr>
                  <td class="mono">${e.id}</td>
                  <td class="mono">${e.configCode}</td>
                  <td><strong>${e.ecuCode}</strong> · ${e.ecuName}</td>
                  <td class="mono">${e.hwVer}</td>
                  <td class="mono">${e.swVer}</td>
                  <td class="mono">${e.calid}</td>
                  <td class="mono" style="color:var(--brand-primary);font-weight:700;">${e.cvn}</td>
                  <td class="mono">${e.otaNo}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
    `}
  `;
}

function toggleCertSuspend(certNo, suspend) {
  const cert = state.cccCerts.find(c => c.certNo === certNo);
  if (!cert) return;
  cert.status = suspend ? "Suspended" : (cert.daysLeft <= 60 ? "ExpiringSoon" : "Valid");
  let impactedCount = 0;
  state.whitelistParts.forEach(w => {
    if (w.certNo === certNo) {
      w.status = suspend ? "INVALID_CERT" : "ACTIVE";
      impactedCount++;
    }
  });
  state.whitelistVersion++;
  if (suspend) {
    addAudit("CCC_CERT_SUSPENDED", `证书 ${certNo}(${cert.supplierName}) 状态变更为 Suspended，${impactedCount} 条白名单自动置 INVALID_CERT，推送 MES v${state.whitelistVersion} 并通知 WMS 冻库 (RULE-003/EX-04)`);
    showToast(`<strong>RULE-003 / EX-04 联动已触发！</strong><br/>证书 ${certNo} 已暂停 → ${impactedCount} 条白名单立即失效 → MES 白名单升版 v${state.whitelistVersion} → 已发送 WMS 库内冻结预警！可立即前往「工位终端」或「发证校核台」验证强拦截效果。`, "danger");
  } else {
    addAudit("CCC_CERT_RESTORED", `证书 ${certNo} 恢复有效，${impactedCount} 条白名单重新激活 (v${state.whitelistVersion})`);
    showToast(`证书 ${certNo} 已恢复有效，${impactedCount} 条白名单重新激活`, "pass");
  }
  renderAll();
}

/* -------------------- UI-004: ECN 变更前置评估与断点管控 -------------------- */
function tplEcn() {
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>PLM/ECN 与供应商变更一致性前置评估 <span class="ui-tag">UI-004</span> <span class="ui-tag">FR-003 / FR-004</span></h2>
        <p>非受控件 5 秒自动免评放行（RULE-005）；受控件强制法规评估与扩项绑定，未批复严禁写入车间白名单（RULE-007）</p>
      </div>
      <div class="action-bar">
        <button class="btn" onclick="simulatePlmEcn(false)">⚡ 模拟 PLM 推送非受控 ECN（秒级免评）</button>
        <button class="btn btn-warn" onclick="simulatePlmEcn(true)">⚡ 模拟 PLM 推送受控 ECN（环保/3C拦截）</button>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>🔀 ECN / 供应商变更合规评估队列</h3>
        <span class="pill pill-warn">SoD 约束：发起人(R2)不可自批合规放行</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>评估单号 / PLM ECN</th>
              <th>变更说明与车型</th>
              <th>变更前后件/版本</th>
              <th>命中法规域</th>
              <th>状态与批复凭证</th>
              <th>生效断点</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            ${state.ecnReviews.map(e => `
              <tr>
                <td class="mono"><strong>${e.reviewNo}</strong><br/><span style="color:var(--text-muted);font-size:11px;">${e.sourceEcnNo}</span></td>
                <td>${e.title}<br/><span class="mono" style="font-size:11px;color:var(--text-muted);">${e.affectedConfig} · 发起人:${e.initiatorName}</span></td>
                <td class="mono" style="font-size:11.5px;">旧: ${e.oldPart}<br/>新: <strong>${e.newPart}</strong></td>
                <td>${e.impactedDomains.length ? e.impactedDomains.map(d => `<span class="pill pill-danger">${d}</span>`).join(" ") : '<span class="pill pill-neutral">未命中受控件</span>'}</td>
                <td>${ecnStatusPill(e.status)}<br/><span class="mono" style="font-size:11px;color:var(--text-muted);">${e.filingDocNo || "尚未上传批复文号"}</span></td>
                <td class="mono" style="font-size:11.5px;">${e.breakpointValue || "未设定(锁定)"}</td>
                <td>
                  <div style="display:flex;gap:4px;flex-wrap:wrap;">
                    ${e.status === "PendingAssessment" ? `<button class="btn btn-sm btn-primary" onclick="assessEcn('${e.reviewNo}')">法规评估</button>` : ""}
                    ${e.status === "FilingInProgress" ? `
                      <button class="btn btn-sm btn-danger" onclick="tryReleaseBreakpoint('${e.reviewNo}')">发布白名单</button>
                      <button class="btn btn-sm btn-primary" onclick="uploadEcnFiling('${e.reviewNo}')">上传批复</button>
                    ` : ""}
                    ${e.status === "BreakpointReady" ? `<button class="btn btn-sm btn-success" onclick="openBreakpointModal('${e.reviewNo}')">设定断点放行</button>` : ""}
                    ${e.status === "ActiveInMES" ? `<button class="btn btn-sm btn-warn" onclick="rollbackEcnBreakpoint('${e.reviewNo}')">紧急回退(EX-02)</button>` : ""}
                  </div>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function simulatePlmEcn(isControlled) {
  const seq = String(state.ecnReviews.length + 1).padStart(3, "0");
  const reviewNo = `COP-ECN-20261209-${seq}`;
  if (!isControlled) {
    state.ecnReviews.unshift({
      reviewNo,
      sourceEcnNo: `PLM-ECN-2026-90${seq}`,
      sourceType: "PLM_ECN",
      title: "星辰 E7 中控储物盒防滑垫纹理微调（非一致性受控件）",
      affectedConfig: "CFG-EV-610MAX",
      oldPart: "MAT-CNS-101",
      newPart: "MAT-CNS-102",
      impactedDomains: [],
      initiatorRole: "R2",
      initiatorName: "李浩然(研究院)",
      status: "Exempted",
      filingDocNo: "自动免评放行",
      filingCompleted: true,
      breakpointType: "IMMEDIATE",
      breakpointValue: "立即生效",
      createdAt: nowTimeStr().slice(0, 16)
    });
    addAudit("ECN_AUTO_EXEMPT", `${reviewNo} 自动初筛未命中受控目录，秒级免评放行并回调 PLM (RULE-005)`);
    showToast(`<strong>RULE-005 秒级免评放行！</strong><br/>${reviewNo} 未命中 3C/环保/三电/ECU 受控清单，已自动置为 Exempted 并回调 PLM，不增加研发审批负担。`, "pass");
  } else {
    state.ecnReviews.unshift({
      reviewNo,
      sourceEcnNo: `PLM-ECN-2026-91${seq}`,
      sourceType: "PLM_ECN",
      title: "领航 S5 前挡风玻璃导入二供信义玻璃（命中 CCC_A 受控件）",
      affectedConfig: "CFG-ICE-20T",
      oldPart: "GLS-FW-51002 (S018)",
      newPart: "GLS-FW-51002-XY (S052)",
      impactedDomains: ["CCC A类安全件"],
      initiatorRole: "R2",
      initiatorName: "李浩然(研究院)",
      status: "PendingAssessment",
      filingDocNo: "",
      filingCompleted: false,
      breakpointType: "",
      breakpointValue: "",
      createdAt: nowTimeStr().slice(0, 16)
    });
    addAudit("ECN_INTERCEPTED", `${reviewNo} 命中 CCC A类安全件，已自动拦截并推送 R1 法规工程师评估`);
    showToast(`<strong>已触发合规前置拦截！</strong><br/>${reviewNo} 命中 <code>CCC A类安全件</code>，已锁定不可写入车间白名单，请切换至 R1 法规工程师进行评估。`, "warn");
  }
  renderAll();
}

function assessEcn(reviewNo) {
  const e = state.ecnReviews.find(x => x.reviewNo === reviewNo);
  if (state.role === e.initiatorRole) {
    addAudit("SOD_VIOLATION_BLOCKED", `拦截 R2 发起人尝试自批 ${reviewNo} (RULE-006 SoD)`);
    showToast("<strong>403 职责分离拦截 (RULE-006 SoD)</strong>：ECN 发起人(R2)严禁自批法规合规结论！请将顶部角色切换为 <strong>R1 法规认证工程师</strong>。", "danger");
    return;
  }
  if (!getCurrentRole().canApproveECN) {
    showToast("权限不足 (403)：请切换至 <strong>R1 法规认证工程师</strong> 执行合规影响评估。", "danger");
    return;
  }
  e.status = "FilingInProgress";
  addAudit("ECN_ASSESSED", `R1 评估 ${reviewNo} 需走 3C/环保扩项报备，锁定进入 FilingInProgress`);
  showToast(`${reviewNo} 已评估为「需法规扩项报备」，新料号继续锁定禁止上线（RULE-007）`, "info");
  renderAll();
}

function tryReleaseBreakpoint(reviewNo) {
  const e = state.ecnReviews.find(x => x.reviewNo === reviewNo);
  if (!e.filingCompleted) {
    addAudit("ECN_PREMATURE_RELEASE_BLOCKED", `阻断未批先装：${reviewNo} 尚在 FilingInProgress 无官方批复文号，禁止写入 MES 白名单 (RULE-007)`);
    showToast(`<strong>422 硬拦截 (RULE-007 杜绝未批先装)</strong>：${reviewNo} 尚有未完成的强制法规扩项报备，系统底层严禁将其发布至车间 MES 白名单！请先「上传批复」。`, "danger");
  }
}

function uploadEcnFiling(reviewNo) {
  const e = state.ecnReviews.find(x => x.reviewNo === reviewNo);
  if (!getCurrentRole().canApproveECN) {
    showToast("权限不足 (403)：仅 <strong>R1 法规认证工程师</strong> 可核验上传官方批复文号。", "danger");
    return;
  }
  e.filingDocNo = "MEE-CN6-2026-EXT-" + Math.floor(1000 + Math.random() * 9000);
  e.filingCompleted = true;
  e.status = "BreakpointReady";
  addAudit("ECN_FILING_APPROVED", `${reviewNo} 已上传官方批复文号 ${e.filingDocNo}，状态转为 BreakpointReady`);
  showToast(`已核验批复文号 <span class="mono">${e.filingDocNo}</span>，现可「设定断点放行」至 MES 白名单！`, "pass");
  renderAll();
}

function openBreakpointModal(reviewNo) {
  if (!getCurrentRole().canBreakpoint) {
    showToast("权限不足 (403)：设定生效断点需 <strong>R1 法规工程师</strong> 或 <strong>R3 基地质量总监</strong> 会签。", "danger");
    return;
  }
  const e = state.ecnReviews.find(x => x.reviewNo === reviewNo);
  openModal(
    `设定合规切换断点并发布 MES 白名单 — ${reviewNo}`,
    `
      <div class="alert alert-pass"><span>✅</span><div>官方批复文号已核验：<strong class="mono">${e.filingDocNo}</strong>。生效后将自动触发 <strong>RULE-014</strong>（断点后连续 20 台下线实车 100% 加严重点核查）。</div></div>
      <div class="form-grid">
        <div class="form-field"><label>断点控制类型</label>
          <select id="bpType" class="select">
            <option value="BY_VIN">按起始 VIN 号切换 (BY_VIN)</option>
            <option value="BY_DATE">按生效日期时间切换 (BY_DATE)</option>
          </select>
        </div>
        <div class="form-field"><label>生效断点值 <span class="req-star">*</span></label>
          <input id="bpValue" class="input mono" value="LSVCA2A1XR2000106" />
        </div>
        <div class="form-field full"><label>电子签名复核口令（任意非空模拟电签） <span class="req-star">*</span></label>
          <input id="bpSign" class="input mono" type="password" value="888888" />
        </div>
      </div>
    `,
    `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-success" onclick="confirmBreakpointRelease('${reviewNo}')">✍️ 电子签名并发布至 MES 白名单</button>`
  );
}

function confirmBreakpointRelease(reviewNo) {
  const bpType = document.getElementById("bpType").value;
  const bpVal = document.getElementById("bpValue").value.trim();
  const sign = document.getElementById("bpSign").value.trim();
  if (!bpVal || !sign) {
    showToast("请填写断点值与电子签名口令", "danger");
    return;
  }
  const e = state.ecnReviews.find(x => x.reviewNo === reviewNo);
  e.breakpointType = bpType;
  e.breakpointValue = `${bpType}: ${bpVal}`;
  e.status = "ActiveInMES";
  state.whitelistVersion++;
  addAudit("ECN_BREAKPOINT_RELEASED", `${reviewNo} 经电签放行断点(${e.breakpointValue})，MES白名单升版至 v${state.whitelistVersion}，已激活连续20台EOL加严核查(RULE-014)`);
  closeModal();
  showToast(`<strong>断点放行成功！</strong>MES 白名单已更新至 <span class="mono">v${state.whitelistVersion}</span>，并回调 PLM 解锁工艺切换。`, "pass");
  renderAll();
}

function rollbackEcnBreakpoint(reviewNo) {
  if (!getCurrentRole().canBreakpoint) {
    showToast("权限不足 (403)：断点紧急回退需 R1 或 R3 角色审批。", "danger");
    return;
  }
  const e = state.ecnReviews.find(x => x.reviewNo === reviewNo);
  e.status = "RolledBack";
  e.breakpointValue += " [已回退原一供]";
  state.whitelistVersion++;
  addAudit("ECN_BREAKPOINT_ROLLBACK", `${reviewNo} 触发紧急切回原件 (EX-02)，MES 白名单恢复原合法版本 v${state.whitelistVersion}`);
  showToast(`已执行 <strong>EX-02 断点紧急回退</strong>：新件已移出 MES 白名单，已装新件历史 VIN 追溯快照保持不变。`, "warn");
  renderAll();
}

/* -------------------- UI-005: 合格证与环保清单四重校核台 -------------------- */
function evaluateFourGates(v) {
  const g1 = v.activeHoldCount === 0 && v.copStatus !== "Held" && v.copStatus !== "AssemblyBlocked" && v.eolStatus === "PASS";
  const hasSuspendedCert = v.parts.some(p => {
    const c = state.cccCerts.find(x => x.certNo === p.certNo);
    return c && (c.status === "Suspended" || c.status === "Revoked" || c.status === "Expired");
  });
  const g2 = !hasSuspendedCert;
  const g3 = v.ecuOk;
  const g4 = !v.nonRedlineNote;
  const isRedline = !g1 || !g2 || !g3;
  const reasons = [];
  if (!g1) reasons.push(v.activeHoldCount > 0 ? `存在 ${v.activeHoldCount} 把活跃质量扣车锁(HOLD)` : `下线核查未通过(${v.eolStatus})`);
  if (!g2) reasons.push("实装受控关键件关联 3C 证书已暂停/失效");
  if (!g3) reasons.push(v.ecuDetail);
  if (!g4) reasons.push(v.nonRedlineNote);
  return { g1, g2, g3, g4, allPass: g1 && g2 && g3 && g4, isRedline, reasons };
}

function tplCertGate() {
  const vins = getPlantVehicles();
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>合格证与环保随车清单发证前四重强校核工作台 <span class="ui-tag">UI-005</span> <span class="ui-tag">FR-010 / FR-011</span></h2>
        <p>发证打印前强制执行：① 状态/围堵 → ② 实装关键件/3C有效 → ③ ECU CALID/CVN → ④ 公告参数 四重校核；法规红线项严禁特批</p>
      </div>
      <div class="action-bar">
        <span class="pill pill-danger">RULE-017 法规红线一票否决</span>
        <span class="pill pill-neutral">本基地特批累计：${state.specialReleaseCount} 次</span>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>🪪 待发证与已发证车辆四重门控实时状态池</h3>
        <span style="font-size:12px;color:var(--text-muted);">G1:状态/EOL · G2:关键件/3C · G3:ECU/溯源 · G4:参数辅材</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>VIN / 公告车型</th>
              <th>四重自动化校验明细</th>
              <th>拦截差异诊断与红线定级</th>
              <th>当前状态 / 合格证号</th>
              <th>门控操作</th>
            </tr>
          </thead>
          <tbody>
            ${vins.map(v => {
              const g = evaluateFourGates(v);
              return `
                <tr>
                  <td><strong class="mono">${v.vin}</strong><br/><span style="font-size:11.5px;color:var(--text-muted);">${v.announcementModel} · ${v.powertrain}</span></td>
                  <td>
                    <div class="gate-dots">
                      <span class="gate-dot ${g.g1 ? "ok" : "fail"}">G1:${g.g1 ? "✓" : "✕"}</span>
                      <span class="gate-dot ${g.g2 ? "ok" : "fail"}">G2:${g.g2 ? "✓" : "✕"}</span>
                      <span class="gate-dot ${g.g3 ? "ok" : "fail"}">G3:${g.g3 ? "✓" : "✕"}</span>
                      <span class="gate-dot ${g.g4 ? "ok" : "warn"}">G4:${g.g4 ? "✓" : "!"}</span>
                    </div>
                  </td>
                  <td style="max-width:290px;">
                    ${g.allPass
                      ? `<span class="pill pill-pass">四重校验全绿 PASS</span>`
                      : `${g.isRedline ? `<span class="pill pill-danger">红线拦截 REDLINE_BLOCK</span>` : `<span class="pill pill-warn">非红线差异</span>`}
                         <div style="font-size:11.5px;color:#991b1b;margin-top:3px;">${g.reasons.join("；")}</div>`
                    }
                  </td>
                  <td>
                    ${copStatusPill(v.copStatus)}
                    ${v.certNo ? `<div class="mono" style="font-size:11px;margin-top:3px;">证号: ${v.certNo}</div>` : ""}
                    ${v.gateToken ? `<div class="mono" style="font-size:10.5px;color:var(--status-info);">Token: ${v.gateToken}</div>` : ""}
                  </td>
                  <td>
                    <div style="display:flex;gap:5px;flex-wrap:wrap;">
                      ${v.copStatus !== "CertReleased" && g.allPass ? `<button class="btn btn-sm btn-success" onclick="issueCertToken('${v.vin}')">签发令牌并打印出证</button>` : ""}
                      ${v.copStatus !== "CertReleased" && !g.allPass ? `
                        <button class="btn btn-sm ${g.isRedline ? "btn-danger" : "btn-warn"}" onclick="trySpecialRelease('${v.vin}')">
                          ${g.isRedline ? "测试红线特批(必拦)" : "质量总监特批放行"}
                        </button>
                      ` : ""}
                      ${v.copStatus === "CertReleased" ? `<button class="btn btn-sm btn-warn" onclick="openVoidReprintModal('${v.vin}')">作废重打(EX-03)</button>` : ""}
                    </div>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function issueCertToken(vin) {
  if (!getCurrentRole().canCertGate && state.role !== "R3") {
    showToast("权限提示：发证操作建议切换至 <strong>R7 合格证专员</strong>（或 R3 经理演示）", "warn");
  }
  const v = state.vehicles.find(x => x.vin === vin);
  const g = evaluateFourGates(v);
  if (!g.allPass) {
    showToast("发证前二次复核失败：车辆存在未闭环一致性差异，禁止签发令牌！", "danger");
    return;
  }
  v.gateToken = "GT-" + Math.random().toString(36).slice(2, 10).toUpperCase() + "-24H";
  v.certNo = "WDC20261209" + String(Math.floor(100000 + Math.random() * 899999));
  v.copStatus = "CertReleased";
  v.certStatus = "Issued";
  v.location = "已发证未发运";
  addAudit("CERT_RELEASED", `${vin} 通过四重一致性校核，签发令牌 ${v.gateToken} 并完成合格证(${v.certNo})与环保清单打印`);
  showToast(`<strong>四重校核 PASS！</strong><br/>已签发 24h 一次性令牌 <span class="mono">${v.gateToken}</span>，合格证号 <span class="mono">${v.certNo}</span> 已生成并归档快照。`, "pass");
  renderAll();
}

function trySpecialRelease(vin) {
  const v = state.vehicles.find(x => x.vin === vin);
  const g = evaluateFourGates(v);
  if (g.isRedline) {
    addAudit("REDLINE_SPECIAL_RELEASE_DENIED", `阻断对 ${vin} 的法规红线特批请求(${g.reasons.join(";")}) — RULE-017/018 强制返回 403`);
    showToast(`<strong>403 法规红线永久禁令 (RULE-017 / RULE-018)</strong>：<br/>${vin} 触发法规红线（${g.reasons[0]}），<strong>任何级别人员（含质量总监与管理员）均无特批权限</strong>！必须退回返修或恢复 3C 证书后重检。`, "danger");
    return;
  }
  if (!getCurrentRole().canSpecialRelease) {
    showToast("<strong>403 权限不足</strong>：非红线发证特批仅允许 <strong>R3 基地质量总监</strong> 电子签名审批，请切换顶部角色。", "danger");
    return;
  }
  openModal(
    `基地质量总监受控特批放行（非红线）— ${vin}`,
    `
      <div class="alert alert-warn"><span>⚠️</span><div>差异说明：<strong>${v.nonRedlineNote}</strong><br/>本特批将强制记录电子签名并计入集团驾驶舱「基地发证特批率」考核指标（RULE-018）。</div></div>
      <div class="form-field"><label>总监特批理由 <span class="req-star">*</span></label><textarea id="srReason" class="textarea">现场核实辅贴实物已张贴，系上游标签同步延迟，批准放行出证并限今日内补录台账。</textarea></div>
      <div class="form-field" style="margin-top:10px;"><label>电子签名口令 <span class="req-star">*</span></label><input id="srSign" class="input mono" type="password" value="DIRECTOR-SIGN" /></div>
    `,
    `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-warn" onclick="confirmSpecialRelease('${vin}')">✍️ 电子签名批准特批放行</button>`
  );
}

function confirmSpecialRelease(vin) {
  const reason = document.getElementById("srReason").value.trim();
  if (!reason) return;
  const v = state.vehicles.find(x => x.vin === vin);
  v.nonRedlineNote = "";
  v.gateToken = "GT-SPEC-" + Math.random().toString(36).slice(2, 8).toUpperCase();
  v.certNo = "WDC20261209S" + String(Math.floor(10000 + Math.random() * 89999));
  v.copStatus = "CertReleased";
  v.certStatus = "Issued(特批)";
  v.location = "已发证未发运";
  state.specialReleaseCount++;
  addAudit("CERT_SPECIAL_RELEASED", `R3 质量总监电签特批放行非红线车辆 ${vin}，证号 ${v.certNo}，理由：${reason}`);
  closeModal();
  showToast(`已记录电子签名并特批放行 <strong>${vin}</strong>，集团驾驶舱特批计数已实时 +1`, "warn");
  renderAll();
}

function openVoidReprintModal(vin) {
  const v = state.vehicles.find(x => x.vin === vin);
  openModal(
    `合格证作废重打（红冲审计 EX-03）— ${vin}`,
    `
      <div class="alert alert-warn"><span>🧾</span><div>原合格证号：<strong class="mono">${v.certNo}</strong>。作废后原记录仅做软作废留痕（不可删除），并强制重新触发一次四重一致性校核方可重打。</div></div>
      <div class="form-field"><label>作废原因分类 <span class="req-star">*</span></label>
        <select id="voidReason" class="select">
          <option>打印机卡纸导致原合格证损毁</option>
          <option>发运前非一致性辅项变更需重印</option>
          <option>环保随车清单二维码打印模糊</option>
        </select>
      </div>
      <div class="form-field" style="margin-top:10px;"><label>原证剪角销毁拍照凭证（模拟已上传）</label><input class="input" value="void_cut_corner_${v.certNo}.jpg ✓" readonly /></div>
    `,
    `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-danger" onclick="confirmVoidCert('${vin}')">确认作废(红冲)并退回重检</button>`
  );
}

function confirmVoidCert(vin) {
  const reason = document.getElementById("voidReason").value;
  const v = state.vehicles.find(x => x.vin === vin);
  const oldCert = v.certNo;
  v.copStatus = "CertVoided";
  v.certStatus = "Voided(待重检)";
  v.gateToken = "";
  v.certNo = "";
  addAudit("CERT_VOIDED", `${vin} 原合格证 ${oldCert} 已软作废红冲（${reason}），已退回重新执行四重校核 (EX-03)`);
  closeModal();
  showToast(`原合格证 <span class="mono">${oldCert}</span> 已留痕作废，现请重新点击「签发令牌并打印出证」完成重打！`, "info");
  renderAll();
}

/* -------------------- UI-006: COP 周期抽检试验 -------------------- */
function tplCopTest() {
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>COP 周期抽检计划与试验实测报告管理 <span class="ui-tag">UI-006</span> <span class="ui-tag">FR-012 / FR-013</span></h2>
        <p>按法规周期与累计产量（如每 6 个月 / 每满 5,000 台先到为准）自动排程；实测值 ≥ 85% 限值自动标黄预警，超差直连 8D 围堵</p>
      </div>
      <div class="action-bar">
        <button class="btn btn-primary" onclick="generateCopPlan()">📅 滚动触发新周期抽检计划</button>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>🧪 年度 / 月度 COP 抽检任务与实测余量监控</h3>
        <span class="pill pill-warn">内控余量预警线：≥ 85% 法规限值</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>抽检单号</th>
              <th>公告车型与试验域</th>
              <th>触发规则 / 样车 VIN</th>
              <th>承检机构与期限</th>
              <th>关键实测指标 vs 法规限值</th>
              <th>判定结论</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            ${state.copTests.map(t => `
              <tr>
                <td class="mono"><strong>${t.taskNo}</strong></td>
                <td><strong class="mono">${t.model}</strong><br/><span style="font-size:11.5px;color:var(--text-muted);">${t.domain}</span></td>
                <td style="font-size:11.5px;">${t.triggerRule}<br/>样车：<span class="mono" style="color:var(--brand-primary);">${t.sampleVin}</span> <span class="pill pill-info" style="font-size:10px;">COP_SAMPLE</span></td>
                <td style="font-size:11.5px;">${t.lab}<br/><span class="mono">截止: ${t.dueDate}</span></td>
                <td class="mono" style="font-size:12px;">
                  ${t.measuredVal !== null
                    ? `${t.metricName}: <strong>${t.measuredVal}</strong> / ${t.limitVal} (<span style="color:${t.ratioPct > 100 ? "#dc2626" : t.ratioPct >= 85 ? "#d97706" : "#15803d"};font-weight:700;">${t.ratioPct}%</span>)`
                    : `${t.metricName}: 待录入 (限值 ${t.limitVal})`
                  }
                </td>
                <td>
                  ${t.judge === "PASS" ? '<span class="pill pill-pass">PASS 合格</span>'
                    : t.judge === "WARNING_MARGIN" ? '<span class="pill pill-warn">余量不足预警(≥85%)</span>'
                    : t.judge === "FAIL" ? '<span class="pill pill-danger">FAIL 超差不合格</span>'
                    : '<span class="pill pill-info">试验进行中</span>'
                  }
                </td>
                <td>
                  <button class="btn btn-sm btn-primary" onclick="openCopResultModal('${t.taskNo}')">录入实测/报告</button>
                  ${t.judge === "FAIL" ? `<button class="btn btn-sm btn-danger" onclick="switchPcView('containment')">🚨 立即围堵</button>` : ""}
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function generateCopPlan() {
  const no = `COP-TEST-202612-00${state.copTests.length + 1}`;
  state.copTests.unshift({
    taskNo: no,
    plant: state.plant === "ALL" ? "P01" : state.plant,
    model: "CQ7000BEV08",
    modelName: "星辰 E7 纯电长续航版",
    domain: "3C 整车电磁兼容(EMC)与安全带复测",
    triggerRule: "年度 COP 周期滚动自动触发（提前30天预警）",
    sampleVin: "LSVCA2A1XR2000106",
    lab: "上海机动车检测认证技术研究中心",
    dueDate: "2027-01-08",
    metricName: "辐射骚扰峰值 (dBμV/m)",
    limitVal: 54.0,
    measuredVal: null,
    ratioPct: null,
    judge: "IN_PROGRESS",
    reportUploaded: false
  });
  addAudit("COP_PLAN_GENERATED", `按周期规则自动生成抽检委托单 ${no}，锁定样车 LSVCA2A1XR2000106 (RULE-019)`);
  showToast(`已生成新抽检委托单 <span class="mono">${no}</span> 并为样车打上 <code>COP_SAMPLE</code> 标签`, "pass");
  renderAll();
}

function openCopResultModal(taskNo) {
  const t = state.copTests.find(x => x.taskNo === taskNo);
  openModal(
    `录入 COP 试验实测数据与盖章报告 — ${t.taskNo}`,
    `
      <div class="alert alert-info"><span>🧪</span><div>检测项：<strong>${t.metricName}</strong> ｜ 法规限值：<strong>${t.limitVal}</strong> ｜ 85% 预警线：<strong>${(t.limitVal * 0.85).toFixed(2)}</strong><br/>测试建议：输入 <code>31.2</code> 体验余量预警，或输入 <code>37.5</code> 体验超差 FAIL 触发应急围堵(EX-09)。</div></div>
      <div class="form-grid">
        <div class="form-field"><label>实测数值 <span class="req-star">*</span></label><input id="copMeasured" type="number" step="0.1" class="input mono" value="${t.measuredVal ?? 31.2}" /></div>
        <div class="form-field"><label>盖章 PDF 试验报告上传 (RULE-020 必填)</label>
          <select id="copReport" class="select">
            <option value="YES">已上传：${t.taskNo}_盖章报告.pdf ✓</option>
            <option value="NO">暂未上传（可测试 RULE-020 拦截）</option>
          </select>
        </div>
      </div>
    `,
    `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-primary" onclick="submitCopResult('${t.taskNo}')">计算限值占比并归档</button>`
  );
}

function submitCopResult(taskNo) {
  const val = parseFloat(document.getElementById("copMeasured").value);
  const hasReport = document.getElementById("copReport").value === "YES";
  if (isNaN(val)) { showToast("请输入有效实测数值", "danger"); return; }
  if (!hasReport) {
    showToast("<strong>422 规则拦截 (RULE-020)</strong>：关闭归档 COP 试验任务前必须上传盖章 PDF 试验报告！", "danger");
    return;
  }
  const t = state.copTests.find(x => x.taskNo === taskNo);
  const ratio = Number(((val / t.limitVal) * 100).toFixed(1));
  t.measuredVal = val;
  t.ratioPct = ratio;
  t.reportUploaded = true;
  if (ratio > 100) {
    t.judge = "FAIL";
    addAudit("COP_TEST_FAIL", `${taskNo} 实测值 ${val} 超出限值 ${t.limitVal}(${ratio}%) 判定 FAIL，触发紧急围堵预警 (EX-09)`);
    closeModal();
    showToast(`<strong>🚨 试验超差 FAIL (${ratio}%)！</strong><br/>已向集团质量总监发送红灯告警，请立即点击「立即围堵」反查受影响 VIN 池！`, "danger");
  } else if (ratio >= 85) {
    t.judge = "WARNING_MARGIN";
    addAudit("COP_TEST_MARGIN_WARN", `${taskNo} 实测值 ${val} 达法规限值 ${ratio}% (≥85%)，判定 WARNING_MARGIN 并推送趋势预警`);
    closeModal();
    showToast(`<strong>⚠️ 合格但余量不足 (${ratio}% ≥ 85%)</strong>：报告已防篡改归档，系统已自动向研发与质量部推送余量预警！`, "warn");
  } else {
    t.judge = "PASS";
    addAudit("COP_TEST_PASS", `${taskNo} 实测值 ${val} (${ratio}%) 判定 PASS，盖章报告已归档`);
    closeModal();
    showToast(`试验结论 <strong>PASS (${ratio}%)</strong>，盖章报告已归档至迎审证据链！`, "pass");
  }
  renderAll();
}

/* -------------------- UI-007: 异常围堵追溯与 8D 整改 -------------------- */
function tplContainment() {
  const tr = state.traceResult;
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>一致性偏差 VIN 池一键围堵与 8D 整改闭环 <span class="ui-tag">UI-007</span> <span class="ui-tag">FR-014 / FR-015</span></h2>
        <p>按批次/供应商/证书/ECU 一键定位全厂受影响 VIN 池，支持多锁叠加防误解封（EX-10）与 8D 未处置完禁关单（RULE-022）</p>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>🔍 一键反向追溯受影响 VIN 池（目标 ≤ 3分钟）</h3>
        <span class="pill pill-danger">RULE-021 多锁并发叠加机制</span>
      </div>
      <div class="card-body">
        <div class="toolbar">
          <input id="traceKeyword" class="input mono" style="width:280px;" placeholder="输入批次号/料号/3C证书号..." value="${tr ? tr.keyword : "LOT-20261201"}" />
          <button class="btn btn-primary" onclick="runReverseTrace(document.getElementById('traceKeyword').value)">⚡ 一键反向追溯</button>
          <button class="btn btn-sm" onclick="runReverseTrace('LOT-20261201')">快捷：安全带批次 LOT-20261201</button>
          <button class="btn btn-sm" onclick="runReverseTrace('2024011104610011')">快捷：3C证书 2024011104610011</button>
        </div>
        ${tr ? `
          <div class="alert alert-danger" style="justify-content:space-between;align-items:center;">
            <div>
              <strong>追溯命中 ${tr.matched.length} 台关联车辆（耗时 0.08s）</strong>：
              厂内可立即拦截 <strong>${tr.inPlant.length} 台</strong> ｜ 已发运离厂（需市场排查） <strong>${tr.shipped.length} 台</strong>
            </div>
            <button class="btn btn-danger" onclick="executeBatchContainment()">🔒 一键批量扣车 HOLD + WMS 冻库 + 建 8D 单</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>命中 VIN</th><th>基地</th><th>车型</th><th>当前位置分组</th><th>当前锁数</th><th>命中零件条码 / 批次</th></tr></thead>
              <tbody>
                ${tr.matched.map(v => `
                  <tr>
                    <td class="mono"><strong>${v.vin}</strong></td>
                    <td class="mono">${v.plant}</td>
                    <td>${v.modelName}</td>
                    <td><span class="pill ${v.location.includes("离厂") ? "pill-warn" : "pill-danger"}">${v.location}</span></td>
                    <td class="mono">${v.activeHoldCount} 把</td>
                    <td class="mono" style="font-size:11.5px;">${v.parts.map(p => `${p.partNo}(${p.lotNo})`).join(" / ")}</td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
        ` : `<div style="color:var(--text-muted);font-size:12.5px;">点击上方「一键反向追溯」，即可按批次或 3C 证书号瞬间筛选跨基地在制/在库/已发运 VIN 池。</div>`}
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>📋 一致性偏差 8D 整改闭环台账</h3>
        <span class="pill pill-info">RULE-022 存在未处置扣车 VIN 时禁止关闭 8D</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>8D 编号</th><th>异常主题与来源</th><th>责任人</th><th>当前阶段</th><th>关联扣车池 / WMS冻库</th><th>状态</th><th>操作</th></tr></thead>
          <tbody>
            ${state.containments.map(c => {
              const stillHeld = c.affectedVins.filter(vin => {
                const v = state.vehicles.find(x => x.vin === vin);
                return v && v.activeHoldCount > 0;
              }).length;
              return `
                <tr>
                  <td class="mono"><strong>${c.no}</strong></td>
                  <td>${c.title}<br/><span style="font-size:11.5px;color:var(--text-muted);">${c.source} · ${c.criteria}</span></td>
                  <td>${c.owner}</td>
                  <td><span class="pill pill-info mono">${c.currentStep}</span></td>
                  <td>涉及 ${c.affectedVins.length} 台（尚扣车 <strong style="color:${stillHeld > 0 ? "#dc2626" : "#15803d"};">${stillHeld} 台</strong>） · ${c.wmsFrozen ? "WMS已冻库✓" : ""}</td>
                  <td>${c.status === "Closed" ? '<span class="pill pill-pass">已关闭 Closed</span>' : '<span class="pill pill-warn">整改推进中</span>'}</td>
                  <td>
                    <button class="btn btn-sm btn-primary" onclick="open8DModal('${c.no}')">8D 详情 / 闭环</button>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

function runReverseTrace(keyword) {
  const kw = keyword.trim();
  if (!kw) return;
  const matched = state.vehicles.filter(v =>
    v.parts.some(p => p.lotNo.includes(kw) || p.partNo.includes(kw) || p.certNo.includes(kw) || p.supplierCode.includes(kw)) ||
    v.announcementModel.includes(kw)
  );
  const inPlant = matched.filter(v => !v.location.includes("离厂"));
  const shipped = matched.filter(v => v.location.includes("离厂"));
  state.traceResult = { keyword: kw, matched, inPlant, shipped };
  addAudit("REVERSE_TRACE_VIN", `按条件 [${kw}] 反向追溯命中 ${matched.length} 台车（厂内 ${inPlant.length} 台，已离厂 ${shipped.length} 台）`);
  renderAll();
}

function executeBatchContainment() {
  const tr = state.traceResult;
  if (!tr || !tr.matched.length) return;
  const cNo = `COP-8D-20261209-00${state.containments.length + 1}`;
  tr.inPlant.forEach(v => {
    v.activeHoldCount += 1;
    v.copStatus = "Held";
    v.holdLocks.push({
      lockId: `HOLD-B-${Math.floor(1000 + Math.random() * 9000)}`,
      source: `批量围堵 ${cNo}`,
      reason: `命中批次/证书围堵条件 [${tr.keyword}]`,
      createdAt: nowTimeStr().slice(0, 16),
      status: "OPEN",
      partToReplace: "SBT-FR-88201"
    });
  });
  state.containments.unshift({
    no: cNo,
    plant: state.plant,
    title: `应急批量围堵：命中 [${tr.keyword}] 一致性风险排查`,
    source: "一键反向追溯批量围堵",
    criteria: `检索条件：${tr.keyword}`,
    owner: getCurrentRole().user,
    currentStep: "D3",
    status: "InProgress",
    affectedVins: tr.inPlant.map(v => v.vin),
    shippedCount: tr.shipped.length,
    wmsFrozen: true,
    dSummary: {
      D1: "已自动拉通质量、总装、物流与 SQE 应急围堵小组",
      D2: `反向追溯命中 ${tr.matched.length} 台，其中厂内 ${tr.inPlant.length} 台立即锁定，已离厂 ${tr.shipped.length} 台已导出预警清单`,
      D3: `已对 ${tr.inPlant.length} 台厂内车执行多锁叠加 HOLD 并向 WMS 下发同批次库内冻结`,
      D4: "", D5: "", D6: "", D7: "", D8: ""
    }
  });
  addAudit("BATCH_CONTAINMENT_HOLD", `创建围堵单 ${cNo}：批量锁定 ${tr.inPlant.length} 台厂内车（多锁叠加），WMS 已下发冻库指令`);
  showToast(`<strong>批量围堵已生效 (${cNo})！</strong><br/>已锁定 <strong>${tr.inPlant.length} 台</strong>厂内车（发证已自动阻断），并向 WMS 下发冻库指令；${tr.shipped.length} 台已发运车已单独分组。`, "danger");
  renderAll();
}

function open8DModal(no) {
  const c = state.containments.find(x => x.no === no);
  const steps = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"];
  const idx = steps.indexOf(c.currentStep);
  const stillHeldVins = c.affectedVins.filter(vin => {
    const v = state.vehicles.find(x => x.vin === vin);
    return v && v.activeHoldCount > 0;
  });
  const body = `
    <div style="margin-bottom:8px;"><strong>${c.title}</strong></div>
    <div class="stepper-8d">
      ${steps.map((s, i) => `<div class="step-8d ${c.status === "Closed" || i < idx ? "done" : i === idx ? "current" : ""}">${s}</div>`).join("")}
    </div>
    <div class="alert ${stillHeldVins.length > 0 ? "alert-danger" : "alert-pass"}">
      <span>${stillHeldVins.length > 0 ? "🔒" : "✅"}</span>
      <div>当前围堵池状态：关联 ${c.affectedVins.length} 台厂内车，仍有 <strong>${stillHeldVins.length} 台处于 HOLD 扣车状态</strong>（${stillHeldVins.join(", ") || "全部已返修解锁"}）。</div>
    </div>
    <div class="form-grid">
      <div class="form-field full"><label>D3 临时围堵措施</label><input class="input" value="${c.dSummary.D3}" readonly /></div>
      <div class="form-field full"><label>D4 根因分析</label><input id="d4Input" class="input" value="${c.dSummary.D4 || "供应商工艺漂移未按要求开展首件一致性点检"}" /></div>
      <div class="form-field full"><label>D5/D6 永久措施与效果验证</label><input id="d6Input" class="input" value="${c.dSummary.D6 || "已增加防错视觉复检并连续抽验 30 件全合格"}" /></div>
    </div>
  `;
  const footer = `
    <button class="btn" onclick="closeModal()">关闭</button>
    <button class="btn btn-primary" onclick="advance8DStep('${c.no}')">推进至下一阶段</button>
    <button class="btn btn-success" onclick="tryClose8D('${c.no}')">审批关闭 8D 单 (RULE-022)</button>
  `;
  openModal(`8D 整改闭环工作台 — ${c.no}`, body, footer, true);
}

function advance8DStep(no) {
  const c = state.containments.find(x => x.no === no);
  c.dSummary.D4 = document.getElementById("d4Input").value.trim();
  c.dSummary.D6 = document.getElementById("d6Input").value.trim();
  const steps = ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"];
  const next = Math.min(steps.length - 1, steps.indexOf(c.currentStep) + 1);
  c.currentStep = steps[next];
  addAudit("8D_STEP_ADVANCED", `${no} 推进至 ${c.currentStep}`);
  closeModal();
  showToast(`8D 单 <strong>${no}</strong> 已更新并推进至 <strong>${c.currentStep}</strong>`, "info");
  renderAll();
}

function tryClose8D(no) {
  const c = state.containments.find(x => x.no === no);
  const stillHeld = c.affectedVins.filter(vin => {
    const v = state.vehicles.find(x => x.vin === vin);
    return v && v.activeHoldCount > 0;
  });
  if (stillHeld.length > 0) {
    addAudit("8D_CLOSE_BLOCKED", `拦截关闭 ${no}：仍有 ${stillHeld.length} 台受影响扣车 VIN 未完成返修复检解锁 (RULE-022)`);
    showToast(`<strong>422 规则拦截 (RULE-022)</strong>：围堵池中仍有 <strong>${stillHeld.length} 台扣车 VIN</strong>（${stillHeld[0]} 等）未完成返修解锁，严禁关闭 8D 整改单！请先至「下线工业平板 → 返修复检解锁」处置。`, "danger");
    return;
  }
  c.currentStep = "D8";
  c.status = "Closed";
  addAudit("8D_CLOSED", `${no} 经质量经理审批正式闭环关闭`);
  closeModal();
  showToast(`8D 整改单 <strong>${no}</strong> 已完成全部验证并正式关闭！`, "pass");
  renderAll();
}

/* -------------------- UI-008: 审计日志与外部接口监控 -------------------- */
function tplAudit() {
  return `
    <div class="page-header">
      <div class="page-title-group">
        <h2>只增不改审计日志与外部系统集成监控 <span class="ui-tag">UI-008</span></h2>
        <p>所有关键业务状态变迁、电子签名与拦截事件均实时记录防篡改审计快照（留存 ≥ 10 年）</p>
      </div>
    </div>

    <div class="grid-3" style="margin-bottom:16px;">
      <div class="card" style="margin-bottom:0;"><div class="card-body">
        <div style="display:flex;justify-content:space-between;"><strong>API-001 PLM (ECN/BOM)</strong><span class="pill pill-pass">在线 42ms</span></div>
        <div style="font-size:11.5px;color:var(--text-muted);margin-top:4px;">双向事件推送 · 死信补偿队列：0 条</div>
      </div></div>
      <div class="card" style="margin-bottom:0;"><div class="card-body">
        <div style="display:flex;justify-content:space-between;"><strong>API-002/003 MES (防错/白名单)</strong><span class="pill ${state.hmiOfflineMode ? "pill-warn" : "pill-pass"}">${state.hmiOfflineMode ? "模拟断网降级缓存" : "在线 118ms"}</span></div>
        <div style="font-size:11.5px;color:var(--text-muted);margin-top:4px;">白名单版本 v${state.whitelistVersion} · 幂等键保护开启</div>
      </div></div>
      <div class="card" style="margin-bottom:0;"><div class="card-body">
        <div style="display:flex;justify-content:space-between;"><strong>API-005 既有合格证/环保发证</strong><span class="pill pill-pass">在线 86ms</span></div>
        <div style="font-size:11.5px;color:var(--text-muted);margin-top:4px;">四重校核同步门控 · 令牌单次有效</div>
      </div></div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3>🧾 实时操作与合规决策审计流水（Append-Only）</h3>
        <span class="pill pill-info mono">共 ${state.auditLogs.length} 条记录</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>时间戳</th><th>操作角色 / 账号</th><th>基地 / 终端</th><th>动作标识</th><th>审计明细</th><th>完整性摘要</th></tr></thead>
          <tbody>
            ${state.auditLogs.map(l => `
              <tr>
                <td class="mono" style="white-space:nowrap;">${l.time}</td>
                <td>${l.role}<br/><span style="font-size:11px;color:var(--text-muted);">${l.user}</span></td>
                <td class="mono">${l.plant} / ${l.terminal}</td>
                <td class="mono"><strong>${l.action}</strong></td>
                <td>${l.detail}</td>
                <td class="mono" style="font-size:11px;color:var(--brand-primary);">${l.hash}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>
  `;
}

/* ==================== Mode 2: Workshop HMI Terminal (UI-009) ==================== */
function renderHmiWorkspace() {
  const h = state.hmi;
  const v = state.vehicles.find(x => x.vin === h.selectedVin) || state.vehicles[0];
  const stageCls = h.status === "PASS" ? "state-pass" : h.status === "BLOCK" ? "state-block" : h.status === "HOLD" ? "state-hold" : "";

  document.getElementById("mode-hmi").innerHTML = `
    <div class="hmi-header">
      <div>
        <div style="font-size:16px;font-weight:800;display:flex;align-items:center;gap:8px;">
          🏭 总装车间关键件扫码防错与 ECU 版本校验一体机
          <span class="ui-tag">UI-009</span> <span class="ui-tag">FR-005 / FR-006 / FR-007</span>
        </div>
        <div style="font-size:12px;color:#94a3b8;margin-top:2px;">
          当前工位：<strong style="color:#fff;">${h.station}</strong> ｜ 白名单缓存：<span class="mono" style="color:#38bdf8;">v${state.whitelistVersion}</span> ｜ 节拍 SLA：≤ 300ms
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <button class="btn ${state.hmiOfflineMode ? "btn-warn" : ""}" onclick="toggleHmiOffline()">
          ${state.hmiOfflineMode ? "⚠️ 已切至 MES 断网本地缓存模式 (EX-06)" : "🟢 生产网在线直连（点此模拟断网降级）"}
        </button>
        <button class="btn btn-primary" onclick="switchTerminalMode('pc')">返回 PC 管理中枢</button>
      </div>
    </div>

    <div class="hmi-layout">
      <div class="hmi-panel">
        <div>
          <label style="font-size:12px;color:#94a3b8;display:block;margin-bottom:5px;">当前工位过点车身 VIN</label>
          <select class="hmi-input" style="font-size:14px;" onchange="state.hmi.selectedVin=this.value;renderAll()">
            ${state.vehicles.map(x => `<option value="${x.vin}" ${x.vin === v.vin ? "selected" : ""}>${x.vin} (${x.powertrain} · ${x.modelName})</option>`).join("")}
          </select>
        </div>

        <div>
          <label style="font-size:12px;color:#94a3b8;display:block;margin-bottom:5px;">扫码枪输入（HID 回车自动触发比对）</label>
          <input id="hmiScanInput" class="hmi-input" placeholder="扫描关键件条码后按 Enter..." value="${h.scanValue}"
                 onkeydown="if(event.key==='Enter') runHmiVerify(this.value)" />
        </div>

        <div>
          <div style="font-size:12px;color:#94a3b8;margin-bottom:7px;font-weight:700;">⚡ 一键仿真扫码场景（现场走查快捷演练）：</div>
          <div class="hmi-preset-grid">
            <button class="hmi-preset-btn" onclick="runHmiVerify('BAT-768-LFP01|S001|001PE24000001A612099988')">
              ✅ <strong>场景1：合规动力电池包扫码</strong><br/><span class="mono" style="font-size:11px;color:#86efac;">BAT-768-LFP01 | S001 | 新国标24位码</span>
            </button>
            <button class="hmi-preset-btn" onclick="runHmiVerify('SBT-FR-88201|S012|SBT-S012-20261209-9901')">
              🛡️ <strong>场景2：安全带扫码（联动 UI-003 3C 证书状态）</strong><br/><span class="mono" style="font-size:11px;color:#fde68a;">若已在 UI-003 暂停 S012 证书则实时红屏拦截!</span>
            </button>
            <button class="hmi-preset-btn" onclick="runHmiVerify('CAT-G6B-3301B|S045|CAT-S045-UNFILED-001')">
              ❌ <strong>场景3：误扫未批复二供三元催化器 / 错装件</strong><br/><span class="mono" style="font-size:11px;color:#fca5a5;">CAT-G6B-3301B | S045 (未放行/错配拦截)</span>
            </button>
            <button class="hmi-preset-btn" onclick="runHmiVerify('BAT-768-LFP01|S001|001PE24000001A6120600201')">
              🔁 <strong>场景4：电池包 SN 跨车重复扫码 (RULE-009 / 409)</strong><br/><span class="mono" style="font-size:11px;color:#fca5a5;">条码已绑定他车 LSVCB9B11R2000201</span>
            </button>
            <button class="hmi-preset-btn" onclick="runHmiEcuVerify(false)">
              💻 <strong>场景5：电检工位 ECU CVN 不符拦截 (FR-006)</strong><br/><span class="mono" style="font-size:11px;color:#fca5a5;">实测 CVN: A1B2C3D4 ≠ 备案合法 CVN</span>
            </button>
            <button class="hmi-preset-btn" onclick="runHmiEcuVerify(true)">
              💻 <strong>场景6：电检工位 ECU 刷写全量通过 (FR-006)</strong><br/><span class="mono" style="font-size:11px;color:#86efac;">CALID / CVN 全控制器比对 PASS</span>
            </button>
          </div>
        </div>
      </div>

      <div class="hmi-result-stage ${stageCls}">
        <div>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
            <span class="mono" style="font-size:13px;opacity:0.85;">TARGET VIN: ${v.vin} ｜ ${v.announcementModel} (${v.configCode})</span>
            ${state.hmiOfflineMode ? '<span class="pill pill-warn">离线缓存模式 · 事后自动复核</span>' : '<span class="pill pill-pass">MES-COP 实时联机</span>'}
          </div>
          <div class="hmi-big-status">${h.headline}</div>
          <div style="font-size:16px;margin-top:8px;opacity:0.92;">${h.subline}</div>

          ${h.detail ? `
            <div class="hmi-detail-box">
              <div style="font-size:13px;line-height:1.7;">${h.detail}</div>
            </div>
          ` : ""}
        </div>

        <div style="margin-top:20px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
          ${h.status === "BLOCK" ? `
            <div style="display:flex;gap:10px;flex-wrap:wrap;">
              <button class="btn btn-lg btn-warn" onclick="openControlledLineoffModal('${v.vin}')">
                ✍️ 呼叫质量主管授权「带病下线 / 强制扣车」(FR-007)
              </button>
              <button class="btn btn-lg" onclick="runHmiVerify('BAT-768-LFP01|S001|001PE24000001A612099988')">
                🔄 现场更换合规正件复扫
              </button>
            </div>
          ` : `<div style="font-size:12.5px;opacity:0.8;">操作提示：当前工位遵循「一线零增负」原则，扫码枪回车自动完成核验与追溯入库。</div>`}
          <div class="mono" style="font-size:12px;opacity:0.8;">本次耗时：142 ms</div>
        </div>
      </div>
    </div>
  `;
}

function toggleHmiOffline() {
  state.hmiOfflineMode = !state.hmiOfflineMode;
  showToast(state.hmiOfflineMode
    ? "已切换至 <strong>MES 本地白名单缓存模式 (EX-06)</strong>：产线不停机，离线扫码将打离线标记并待恢复后自动全量复核。"
    : "生产网已恢复直连！离线期间缓存记录已自动触发事后一致性复核。", state.hmiOfflineMode ? "warn" : "pass");
  renderAll();
}

function runHmiVerify(raw) {
  const h = state.hmi;
  h.scanValue = raw;
  const v = state.vehicles.find(x => x.vin === h.selectedVin);
  const [partNo, sup, barcode] = raw.split("|");

  // 1. Check unique SN cross-vehicle reuse (RULE-009)
  const dupVehicle = state.vehicles.find(x => x.vin !== v.vin && x.parts.some(p => p.barcode === barcode && p.installStatus === "ACTIVE"));
  if (dupVehicle) {
    h.status = "BLOCK";
    h.headline = "⛔ 409 拦截：序列号跨车复用！";
    h.subline = `该唯一序列号已绑定至其他在产/已出厂车辆，严禁二次装车 (RULE-009 / EX-05)`;
    h.detail = `<strong>扫码条码：</strong><span class="mono">${barcode}</span><br/><strong>原绑定车辆：</strong><span class="mono">${dupVehicle.vin}</span> (${dupVehicle.modelName})<br/><strong>处置要求：</strong>核实是否误扫或拆车件挪用；严禁跳过绑定。`;
    v.copStatus = "AssemblyBlocked";
    addAudit("HMI_SN_CONFLICT_409", `${v.vin} 扫码 ${barcode} 触发跨车复用拦截（原绑定 ${dupVehicle.vin}）`, "GA-L1-ST08");
    renderAll();
    return;
  }

  // 2. Check whitelist match
  const wl = state.whitelistParts.find(w => w.partNo === partNo && w.supplierCode === sup && (w.configCode === v.configCode || partNo === "SBT-FR-88201"));
  if (!wl) {
    h.status = "BLOCK";
    h.headline = "⛔ BLOCK 拦截：非合规白名单物料！";
    h.subline = `物料 ${partNo} (${sup}) 不属于当前车辆配置 ${v.configCode} 的已放行合规白名单`;
    h.detail = `<strong>可能原因：</strong>① 混线拿错邻近车型零件；② 涉及的 ECN 变更尚未完成法规报备与断点放行（RULE-007）。<br/><strong>动作指令：</strong>MES 工位已锁止过点，已触发车间声光安灯报警！`;
    v.copStatus = "AssemblyBlocked";
    addAudit("HMI_PART_BLOCK", `${v.vin} 扫码非白名单物料 ${partNo}(${sup})，触发防错拦截`, "GA-L1-ST08");
    renderAll();
    return;
  }

  // 3. Check 3C certificate status (RULE-003)
  const cert = state.cccCerts.find(c => c.certNo === wl.certNo);
  if (wl.status !== "ACTIVE" || (cert && ["Suspended", "Revoked", "Expired"].includes(cert.status))) {
    h.status = "BLOCK";
    h.headline = "⛔ BLOCK 拦截：3C 证书已暂停/失效！";
    h.subline = `零件 ${wl.partName} 关联的 3C 证书 ${wl.certNo} 当前处于 [${cert ? cert.status : "INVALID"}] 状态 (RULE-003)`;
    h.detail = `<strong>供应商：</strong>${sup} ${cert ? cert.supplierName : ""}<br/><strong>合规红线：</strong>禁止使用证书暂停期间的受控关键件装车，请立即隔离同批次线边物料！`;
    v.copStatus = "AssemblyBlocked";
    addAudit("HMI_CERT_INVALID_BLOCK", `${v.vin} 扫码零件 ${partNo} 因 3C 证书 ${wl.certNo} 失效被实时拦截`, "GA-L1-ST08");
    renderAll();
    return;
  }

  // PASS
  h.status = "PASS";
  h.headline = "✅ PASS 校验通过 · 允许放行";
  h.subline = `关键件 ${wl.partName} (${partNo}) 与 3C 证书 ${wl.certNo} 核验完全一致`;
  h.detail = `<strong>已写入单车追溯档案：</strong>条码 <span class="mono">${barcode}</span> · 供应商 <span class="mono">${sup}</span> · 采集模式：${state.hmiOfflineMode ? "<strong>离线缓存(is_offline_capture=1)</strong>" : "在线实时"}`;
  if (v.copStatus === "AssemblyBlocked") v.copStatus = "PendingEOL";
  addAudit("HMI_PART_PASS", `${v.vin} 扫码 ${partNo}(${barcode}) 防错通过${state.hmiOfflineMode ? "[离线缓存]" : ""}`, "GA-L1-ST08");
  renderAll();
}

function runHmiEcuVerify(pass) {
  const h = state.hmi;
  const v = state.vehicles.find(x => x.vin === h.selectedVin);
  if (!pass) {
    v.ecuOk = false;
    v.ecuDetail = "电检实测 CVN(A1B2C3D4) ≠ 环保/OTA 备案 CVN";
    v.copStatus = "AssemblyBlocked";
    h.status = "BLOCK";
    h.headline = "⛔ BLOCK 拦截：ECU CALID/CVN 版本不符！";
    h.subline = `电检刷写设备回传的控制器校验码与国家备案基线不一致 (FR-006 / RULE-011)`;
    h.detail = `<strong>差异控制器：</strong>主控 ECU/VCU ｜ <strong>实测 CVN：</strong><span class="mono">A1B2C3D4</span> ｜ <strong>备案合法 CVN：</strong><span class="mono">A1B2C3FF / 9F4A2B1C</span><br/><strong>门控联动：</strong>已自动锁定该车合格证红线门控，禁止下线放行。`;
    addAudit("HMI_ECU_BLOCK", `${v.vin} 电检 ECU CVN 比对失败，触发红线拦截`, "EOL-FLASH-01");
  } else {
    v.ecuOk = true;
    v.ecuDetail = "全量必检控制器 CALID/CVN 比对通过✓";
    if (v.copStatus === "AssemblyBlocked") v.copStatus = "PendingEOL";
    h.status = "PASS";
    h.headline = "✅ PASS：ECU 软硬件与 CALID/CVN 全匹配";
    h.subline = `该车型（${v.powertrain}）全部必检控制器软件版本均命中最新合法备案集合`;
    h.detail = `<strong>校验明细：</strong>VCU/ECM/BMS 软硬件号与 CVN 校验码全部 PASS，已自动归档至单车档案。`;
    addAudit("HMI_ECU_PASS", `${v.vin} 电检 ECU CALID/CVN 校验全通过`, "EOL-FLASH-01");
  }
  renderAll();
}

function openControlledLineoffModal(vin) {
  if (!getCurrentRole().canHoldUnlock) {
    addAudit("CONTROLLED_LINEOFF_DENIED", `拦截 ${getCurrentRole().code} 尝试无权执行 ${vin} 带病下线放行`);
    showToast(`<strong>403 权限拦截 (SoD / FR-007)</strong>：当前角色为 <strong>${getCurrentRole().code} ${getCurrentRole().name}</strong>，无权批准「带病下线」！请将顶部角色切换为 <strong>R3 基地质量总监</strong> 或 <strong>R4 COP质量工程师</strong> 进行电子签名授权。`, "danger");
    return;
  }
  openModal(
    `质量授权「带病下线 / 强制扣车 (Hold)」— ${vin}`,
    `
      <div class="alert alert-warn"><span>⚠️</span><div><strong>RULE-012 强制约定</strong>：批准带病下线仅释放当前总装工位节拍防停线，系统将<strong>自动对该 VIN 绑定 HOLD 扣车锁并锁定合格证打印</strong>，强制路由至下线返修区换件复检。</div></div>
      <div class="form-grid">
        <div class="form-field"><label>异常处置原因</label>
          <select id="loReason" class="select">
            <option>线边合规批次临时缺料，先流转至下线返修区更换</option>
            <option>电检设备通信异常，移至返修区重新刷写 ECU</option>
          </select>
        </div>
        <div class="form-field"><label>指定返修工位</label><input id="loZone" class="input" value="总装返修区 R-02" /></div>
        <div class="form-field full"><label>质量主管电子签名口令 <span class="req-star">*</span></label><input id="loSign" class="input mono" type="password" value="QM-ESIGN-2026" /></div>
      </div>
    `,
    `<button class="btn" onclick="closeModal()">取消</button><button class="btn btn-warn" onclick="confirmControlledLineoff('${vin}')">✍️ 电子签名授权带病下线(强制Hold)</button>`
  );
}

function confirmControlledLineoff(vin) {
  const reason = document.getElementById("loReason").value;
  const zone = document.getElementById("loZone").value;
  const v = state.vehicles.find(x => x.vin === vin);
  const lockId = `HOLD-LO-${Math.floor(1000 + Math.random() * 9000)}`;
  v.copStatus = "Held";
  v.activeHoldCount += 1;
  v.location = zone;
  v.holdLocks.push({ lockId, source: "车间带病下线", reason, createdAt: nowTimeStr().slice(0, 16), status: "OPEN", partToReplace: "BAT-768-LFP01" });
  state.hmi.status = "HOLD";
  state.hmi.headline = "⚠️ 已授权带病下线 · 强制 HOLD 扣车";
  state.hmi.subline = `工位已释放过点，车辆强制锁定 [${lockId}] 并路由至 ${zone}`;
  state.hmi.detail = `授权人：${getCurrentRole().user}（已留存电子签名） ｜ 合格证打印门控已自动硬锁止。可立即切换至「📱 下线工业平板 → 返修复检」演练闭环！`;
  addAudit("CONTROLLED_LINEOFF_HOLD", `${vin} 经 ${getCurrentRole().user} 电签授权带病下线，自动绑定扣车锁 ${lockId} (RULE-012)`, "GA-L1-ST08");
  closeModal();
  showToast(`已授权带病下线并自动绑定扣车锁 <span class="mono">${lockId}</span>！`, "warn");
  renderAll();
}

/* ==================== Mode 3: EOL Industrial Tablet (UI-010 / UI-011) ==================== */
function renderTabletWorkspace() {
  const f = state.eolForm;
  const v = state.vehicles.find(x => x.vin === f.selectedVin) || state.vehicles[0];
  const heldVehicles = state.vehicles.filter(x => x.activeHoldCount > 0 || x.copStatus === "Held");

  document.getElementById("mode-tablet").innerHTML = `
    <div class="tablet-device">
      <div class="tablet-statusbar">
        <div style="display:flex;align-items:center;gap:10px;">
          <strong>📱 下线(EOL)实车一致性核查工业平板</strong>
          <span class="ui-tag">${state.tabletTab === "inspect" ? "UI-010 · FR-008" : "UI-011 · FR-009"}</span>
          <span class="pill ${state.tabletOfflineMode ? "pill-warn" : "pill-pass"}">${state.tabletOfflineMode ? "📶 弱网离线暂存模式 (EX-07)" : "📶 厂区 Wi-Fi 正常"}</span>
        </div>
        <div style="display:flex;gap:8px;align-items:center;">
          <button class="btn btn-sm ${state.tabletOfflineMode ? "btn-warn" : ""}" onclick="toggleTabletOffline()">
            ${state.tabletOfflineMode ? "恢复网络并续传 (" + state.tabletOfflineQueue.length + ")" : "模拟停车场断网"}
          </button>
          <button class="btn btn-sm btn-primary" onclick="switchTerminalMode('pc')">返回 PC 端</button>
        </div>
      </div>

      <div class="tablet-content">
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button class="btn btn-lg ${state.tabletTab === "inspect" ? "btn-primary" : ""}" onclick="state.tabletTab='inspect';renderAll()">
            📋 实车一致性点检与拍照 (UI-010)
          </button>
          <button class="btn btn-lg ${state.tabletTab === "rework" ? "btn-danger" : ""}" onclick="state.tabletTab='rework';renderAll()">
            🔧 扣车返修换件与复检解锁 (UI-011 · 待解 ${heldVehicles.length} 台)
          </button>
        </div>

        ${state.tabletTab === "inspect" ? `
          <div class="card" style="margin-bottom:0;">
            <div class="card-body">
              <div class="grid-2" style="align-items:center;">
                <div>
                  <label style="font-size:12px;font-weight:700;color:var(--text-secondary);">扫码选择待检车辆 VIN（戴手套大尺寸下拉）</label>
                  <select class="select" style="width:100%;min-height:46px;font-size:14px;margin-top:5px;" onchange="state.eolForm.selectedVin=this.value;renderAll()">
                    ${state.vehicles.map(x => `<option value="${x.vin}" ${x.vin === v.vin ? "selected" : ""}>${x.vin} · ${x.modelName} (${x.copStatus})</option>`).join("")}
                  </select>
                  <div style="margin-top:8px;display:flex;gap:6px;flex-wrap:wrap;">
                    <span class="pill pill-info mono">${v.announcementModel}</span>
                    <span class="pill pill-neutral">${v.powertrain}</span>
                    ${v.ecnTightened ? '<span class="pill pill-warn">⚡ ECN断点切换后连续20台100%加严必检 (RULE-014)</span>' : ""}
                  </div>
                  <div style="margin-top:8px;font-size:12.5px;color:var(--text-secondary);">
                    <strong>车间联动摘要：</strong>ECU 电检 <strong style="color:${v.ecuOk ? "#15803d" : "#dc2626"};">${v.ecuDetail}</strong>
                  </div>
                </div>

                <!-- Standard Announcement Reference Schematic SVG (Zero external images!) -->
                <div style="background:#0f172a;color:#e2e8f0;border-radius:10px;padding:12px;">
                  <div style="font-size:11.5px;color:#93c5fd;margin-bottom:6px;">📐 公告标准实车配置核对图（${v.announcementModel}）</div>
                  <svg viewBox="0 0 360 110" width="100%" height="96" xmlns="http://www.w3.org/2000/svg">
                    <rect x="6" y="6" width="348" height="98" rx="8" fill="#1e293b" stroke="#334155"/>
                    <path d="M55 72 L78 44 L145 34 L235 34 L285 50 L312 56 L312 74 L55 74 Z" fill="#3b82f6" fill-opacity="0.28" stroke="#60a5fa" stroke-width="2"/>
                    <circle cx="105" cy="76" r="14" fill="#0f172a" stroke="#94a3b8" stroke-width="3"/>
                    <circle cx="265" cy="76" r="14" fill="#0f172a" stroke="#94a3b8" stroke-width="3"/>
                    <circle cx="298" cy="60" r="4" fill="#fbbf24"/>
                    <text x="18" y="24" fill="#93c5fd" font-size="10">① 前挡玻璃3C</text>
                    <text x="155" y="24" fill="#86efac" font-size="10">② B柱整车铭牌</text>
                    <text x="275" y="24" fill="#fde68a" font-size="10">③ LED灯3C</text>
                    <text x="80" y="100" fill="#cbd5e1" font-size="10">轮胎 235/50 R19</text>
                    <text x="235" y="100" fill="#cbd5e1" font-size="10">尾标/充电口标贴</text>
                  </svg>
                </div>
              </div>
            </div>
          </div>

          <div style="display:flex;flex-direction:column;gap:10px;">
            ${f.items.map((it, idx) => `
              <div class="eol-check-item ${it.result === "FAIL" ? "item-fail" : it.result === "PASS" ? "item-pass" : ""}">
                <div style="flex:1;min-width:240px;">
                  <div style="font-size:14px;font-weight:700;"><span class="mono" style="color:var(--brand-primary);">${it.code}</span> ${it.name}</div>
                  <div style="font-size:12px;color:var(--text-secondary);">核对基准：${it.standard}</div>
                  ${it.result === "FAIL" ? `
                    <div style="margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                      <select class="select" style="min-height:40px;" onchange="state.eolForm.items[${idx}].defectCode=this.value">
                        <option value="DEF-3C-MARK" ${it.defectCode === "DEF-3C-MARK" ? "selected" : ""}>缺陷分类：3C 标识缺失/模糊</option>
                        <option value="DEF-NAMEPLATE" ${it.defectCode === "DEF-NAMEPLATE" ? "selected" : ""}>缺陷分类：铭牌参数错印</option>
                        <option value="DEF-TIRE" ${it.defectCode === "DEF-TIRE" ? "selected" : ""}>缺陷分类：轮胎规格与公告不符</option>
                      </select>
                      <button class="btn btn-warn" style="min-height:40px;" onclick="captureWatermarkPhoto(${idx}, '${v.vin}')">
                        📷 ${it.photo ? "重新拍摄防伪水印照" : "拍摄现场水印照片 (RULE-013必填)"}
                      </button>
                    </div>
                  ` : ""}
                  ${it.photo ? `<div class="photo-thumb-grid"><div class="photo-thumb">${it.photo}</div></div>` : ""}
                </div>
                <div class="touch-btn-group">
                  <button class="touch-btn ${it.result === "PASS" ? "selected-pass" : ""}" onclick="setEolItemResult(${idx}, 'PASS')">✓ 合格</button>
                  <button class="touch-btn ${it.result === "FAIL" ? "selected-fail" : ""}" onclick="setEolItemResult(${idx}, 'FAIL')">✕ 不合格</button>
                  <button class="touch-btn ${it.result === "NA" ? "selected-na" : ""}" onclick="setEolItemResult(${idx}, 'NA')">不适用</button>
                </div>
              </div>
            `).join("")}
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
            <div style="font-size:12.5px;color:var(--text-secondary);">
              离线暂存队列：<strong class="mono">${state.tabletOfflineQueue.length}</strong> 条 ｜ 提交含不合格项将自动触发一键扣车并生成 100×70mm 红色隔离单
            </div>
            <button class="btn btn-lg btn-primary" onclick="submitEolInspection()">
              ${state.tabletOfflineMode ? "💾 离线加密暂存本地 (待联网续传)" : "✅ 提交下线核查结果"}
            </button>
          </div>

          ${f.lastHoldTag ? `
            <div class="hold-tag-card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong style="font-size:15px;">🖨️ 100×70mm 蓝牙热敏打印预览 — COP 质量扣车隔离单（红牌）</strong>
                <span class="mono" style="font-weight:800;">${f.lastHoldTag.lockId}</span>
              </div>
              <div style="margin-top:6px;font-size:13px;">
                <strong>VIN：</strong><span class="mono">${f.lastHoldTag.vin}</span> ｜ <strong>扣车时间：</strong><span class="mono">${f.lastHoldTag.time}</span><br/>
                <strong>不合格明细：</strong>${f.lastHoldTag.reason}<br/>
                <strong>状态指令：</strong>MES 已禁止发运出库，合格证系统已硬拦截打印，请移交返修区处置！
              </div>
            </div>
          ` : ""}
        ` : `
          <div class="card" style="margin-bottom:0;">
            <div class="card-header">
              <h3>🔧 在库扣车 (HOLD) 车辆返修换件复扫与复检解锁台 (UI-011 / FR-009)</h3>
              <span class="pill pill-info">RULE-015 保留拆换前后完整谱系 · EX-10 多锁叠加</span>
            </div>
            <div class="card-body">
              ${heldVehicles.length === 0 ? `<div class="alert alert-pass"><span>✅</span><div>当前无待返修扣车车辆！</div></div>` : heldVehicles.map(hv => `
                <div style="border:1px solid #fca5a5;background:#fff;border-radius:10px;padding:14px;margin-bottom:12px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
                    <div>
                      <strong class="mono" style="font-size:15px;">${hv.vin}</strong> · ${hv.modelName}
                      <span class="pill pill-danger">🔒 活跃锁数：${hv.activeHoldCount}</span>
                    </div>
                    <span class="mono" style="font-size:12px;color:var(--text-muted);">当前位置：${hv.location}</span>
                  </div>
                  <div style="margin-top:10px;">
                    ${hv.holdLocks.filter(l => l.status === "OPEN").map(lk => `
                      <div style="background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:10px 12px;margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                        <div>
                          <div><strong class="mono">${lk.lockId}</strong> [${lk.source}]</div>
                          <div style="font-size:12px;color:#991b1b;">原因：${lk.reason}</div>
                        </div>
                        <button class="btn btn-lg btn-success" onclick="reworkAndUnlock('${hv.vin}', '${lk.lockId}')">
                          🔄 扫描合规新件 + 复检审批解此锁
                        </button>
                      </div>
                    `).join("")}
                  </div>
                  <div style="margin-top:8px;font-size:11.5px;color:var(--text-secondary);">
                    <strong>实装件谱系 (RULE-015)：</strong>
                    ${hv.parts.map(p => `<span class="mono" style="margin-right:10px;">[${p.installStatus}] ${p.partNo}:${p.barcode}</span>`).join("")}
                  </div>
                </div>
              `).join("")}
            </div>
          </div>
        `}
      </div>
    </div>
  `;
}

function setEolItemResult(idx, res) {
  state.eolForm.items[idx].result = res;
  if (res === "FAIL" && !state.eolForm.items[idx].defectCode) {
    state.eolForm.items[idx].defectCode = "DEF-3C-MARK";
  }
  renderAll();
}

function captureWatermarkPhoto(idx, vin) {
  const ts = nowTimeStr();
  const svg = `
    <svg viewBox="0 0 180 110" width="170" height="104" xmlns="http://www.w3.org/2000/svg">
      <rect width="180" height="110" fill="#1e293b"/>
      <rect x="18" y="16" width="144" height="58" rx="6" fill="#334155" stroke="#ef4444" stroke-width="2" stroke-dasharray="4 3"/>
      <text x="90" y="48" text-anchor="middle" fill="#fca5a5" font-size="11" font-weight="bold">实车缺陷局部取证</text>
      <rect x="0" y="78" width="180" height="32" fill="rgba(15,23,42,0.88)"/>
      <text x="6" y="90" fill="#38bdf8" font-size="8.5" font-family="monospace">VIN: ${vin}</text>
      <text x="6" y="102" fill="#e2e8f0" font-size="8" font-family="monospace">${ts} · EOL-02 · ${getCurrentRole().user.slice(0,2)}</text>
    </svg>
  `;
  state.eolForm.items[idx].photo = svg;
  showToast("已拍摄现场缺陷照片并自动叠加「VIN + 工位 + 时间戳」防伪水印！", "pass");
  renderAll();
}

function toggleTabletOffline() {
  state.tabletOfflineMode = !state.tabletOfflineMode;
  if (!state.tabletOfflineMode && state.tabletOfflineQueue.length > 0) {
    const cnt = state.tabletOfflineQueue.length;
    state.tabletOfflineQueue.forEach(rec => {
      addAudit("EOL_OFFLINE_SYNCED", `${rec.vin} 离线暂存核查记录已按幂等键断点续传（实际采集时间 ${rec.capturedAt}，is_offline_capture=1）`, "EOL-TAB-02");
    });
    state.tabletOfflineQueue = [];
    showToast(`<strong>网络已恢复！</strong>已自动将 <strong>${cnt} 条</strong>离线暂存点检记录与水印照片断点续传至服务器并标注补录标记 (EX-07)。`, "pass");
  } else {
    showToast(state.tabletOfflineMode ? "已模拟进入 PDI 停车场 Wi-Fi 盲区（开启离线暂存模式）" : "Wi-Fi 已恢复连接", "info");
  }
  renderAll();
}

function submitEolInspection() {
  const f = state.eolForm;
  const v = state.vehicles.find(x => x.vin === f.selectedVin);
  const failedItems = f.items.filter(i => i.result === "FAIL");
  const pendingItems = f.items.filter(i => i.result === "PENDING");
  if (pendingItems.length > 0) {
    showToast(`仍有 ${pendingItems.length} 项未判定，请先完成全部点检项（点击绿色合格或红色不合格）`, "warn");
    return;
  }
  const missingPhoto = failedItems.find(i => !i.photo);
  if (missingPhoto) {
    showToast(`<strong>422 规则拦截 (RULE-013)</strong>：不合格项「${missingPhoto.name}」必须上传至少 1 张现场水印照片后方可提交！`, "danger");
    return;
  }

  if (state.tabletOfflineMode) {
    state.tabletOfflineQueue.push({ vin: v.vin, capturedAt: nowTimeStr(), failedCount: failedItems.length });
    showToast(`<strong>已离线加密暂存 (EX-07)</strong>：${v.vin} 点检记录已写入平板本地队列（实际时间 ${nowTimeStr().slice(11)}），恢复网络后将自动续传。`, "warn");
    renderAll();
    return;
  }

  if (failedItems.length > 0) {
    const lockId = `HOLD-EOL-${Math.floor(1000 + Math.random() * 9000)}`;
    const reason = failedItems.map(i => `${i.name}(${i.defectCode})`).join("；");
    v.eolStatus = "FAIL";
    v.copStatus = "Held";
    v.activeHoldCount += 1;
    v.eolPhotos += failedItems.length;
    v.location = "返修隔离区";
    v.holdLocks.push({ lockId, source: "下线EOL点检", reason, createdAt: nowTimeStr().slice(0, 16), status: "OPEN", partToReplace: "LMP-HL-90210" });
    f.lastHoldTag = { lockId, vin: v.vin, time: nowTimeStr(), reason };
    addAudit("EOL_FAIL_HOLD", `${v.vin} 下线核查不合格，一键扣车 ${lockId} 并生成红色隔离单：${reason}`, "EOL-TAB-02");
    showToast(`<strong>已一键扣车 (${lockId})！</strong>MES 已锁止出库，合格证已硬拦截，下方已生成 100×70mm 红色隔离单预览。`, "danger");
  } else {
    v.eolStatus = "PASS";
    if (v.activeHoldCount === 0) v.copStatus = "EOLPassed";
    v.eolPhotos += 1;
    v.location = "厂内在库未发证";
    f.lastHoldTag = null;
    addAudit("EOL_PASS", `${v.vin} 下线实车一致性点检全项合格，已允许进入发证四重校核`, "EOL-TAB-02");
    showToast(`<strong>${v.vin} 下线核查全项 PASS！</strong>已更新为 EOLPassed，可前往「合格证四重校核台」出证。`, "pass");
  }
  renderAll();
}

function reworkAndUnlock(vin, lockId) {
  if (!getCurrentRole().canHoldUnlock) {
    showToast(`<strong>403 权限拦截 (SoD)</strong>：解锁扣车需 <strong>R3 基地质量经理</strong> 或 <strong>R4 COP质量工程师</strong> 复检审批！请切换顶部角色。`, "danger");
    return;
  }
  const v = state.vehicles.find(x => x.vin === vin);
  const lk = v.holdLocks.find(x => x.lockId === lockId);
  if (!lk) return;

  // RULE-015: mark old bad part as REPLACED and append new ACTIVE part (never delete!)
  const oldPart = v.parts.find(p => p.partNo === lk.partToReplace && p.installStatus === "ACTIVE");
  if (oldPart) {
    oldPart.installStatus = "REPLACED";
    v.parts.push({
      ...oldPart,
      barcode: oldPart.barcode.replace("BAD", "NEW") + "-R1",
      installStatus: "ACTIVE"
    });
  }
  lk.status = "CLOSED";
  v.activeHoldCount = Math.max(0, v.activeHoldCount - 1);
  if (v.activeHoldCount === 0) {
    v.copStatus = "EOLPassed";
    v.eolStatus = "PASS";
    v.location = "厂内在库未发证";
    addAudit("HOLD_UNLOCKED_COMPLETE", `${vin} 返修换件复扫并通过复检，解除锁 ${lockId}，剩余锁数 0，向 MES 下发 UNHOLD 并恢复 EOLPassed (RULE-015)`, "EOL-TAB-02");
    showToast(`<strong>返修复检解锁成功！</strong><br/>已保留原件(REPLACED)+新件(ACTIVE)完整谱系，剩余活跃锁 <strong>0</strong>，已向 MES 发送 <code>UNHOLD</code> 并恢复发证资格！`, "pass");
  } else {
    addAudit("HOLD_PARTIAL_UNLOCK", `${vin} 解除锁 ${lockId}，但仍有 ${v.activeHoldCount} 把其他围堵锁未解除，维持 HOLD (EX-10)`, "EOL-TAB-02");
    showToast(`已解除锁 <span class="mono">${lockId}</span>，但依据 <strong>EX-10 多锁叠加机制</strong>，该车仍有 <strong>${v.activeHoldCount} 把活跃锁</strong>未解除，继续维持扣车防误放行！`, "warn");
  }
  renderAll();
}

/* ==================== Bootstrap ==================== */
document.addEventListener("DOMContentLoaded", () => {
  renderAll();
});
