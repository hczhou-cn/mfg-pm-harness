# 产品需求文档（PRD）— 来料质检 IQC 数字化工作台

> **项目标识**：`qms-iqc-workbench`  
> **所属业务域**：QMS（质量管理）  
> **文档版本**：`v0.1`  
> **上游依据**：`01_brd.md` (`v1.0`)  
> **更新日期**：2026-12-09

---

## 1. 文档信息与需求概述
### 1.1 产品定位与核心价值
本产品是部署于制造基地内部的质量执行子系统，覆盖原料仓到货收料报检、IQC 现场移动化 AQL 抽检判定、不合格品自动隔离锁与 MRB 线上评审、受控紧急放行、全链路批次正反向追溯及供应商来料质量看板，通过条码与状态机强约束实现“单据流、实物流、信息流”三流合一。

### 1.2 业务术语表（制造业领域词汇）
| 术语/缩写 | 英文全称 | 本项目内精确定义 |
| :--- | :--- | :--- |
| `IQC` | Incoming Quality Control | 来料质量检验，外购原材料及外协加工件入良品仓前的质量准入关卡 |
| `SIP` | Standard Inspection Procedure | 物料检验规范，定义特定物料版本的检验项目、规格上下限（USL/LSL）、量具与抽样标准 |
| `AQL` | Acceptable Quality Limit | 接收质量限（按 GB/T 2828.1），决定给定来料批量下的抽样数 `n`、接收数 `Ac` 与拒收数 `Re` |
| `MRB` | Material Review Board | 不合格品审理委员会（由品质、工艺、生产、采购组成），对超差批次裁定特采/挑拣/退货/报废 |
| `紧急放行` | Urgent / Deviation Release | 产线急缺料时经双签授权先投入使用、事后补检并锁定成品出货直至 IQC 补检闭环的受控流程 |
| `反审核/红冲` | Unapprove / Reversal | 发现错判时的受控回退操作，仅允许在下游未生成入库/领料单据时执行并强制留痕 |
| `LOT` | Lot / Batch Number | 工厂内部唯一来料批次号（格式 `LOT-YYYYMMDD-XXXX`），绑定供应商批号与全链路质量记录 |

### 1.3 需求总览与 BR 映射
| 功能编号 | 功能模块 | 功能名称 | 关联 BR | 优先级 | 适用终端 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `FR-001` | 收料报检与防错 | ERP 收料同步、批次码生成与待检状态锁 | `BR-01` | P0 | PDA / PC |
| `FR-002` | 入库放行拦截 | 仓管入库前批次状态扫码校验与防错拦截 | `BR-01` | P0 | PDA |
| `FR-003` | 检验标准主数据 | 物料检验规范（SIP）版本管理与 AQL 抽样方案配置 | `BR-02` | P0 | PC |
| `FR-004` | IQC 现场检验 | 工业平板/PDA 扫码抽检、实测录入、自动判定与状态标签打印 | `BR-02` | P0 | 工业平板 / PDA |
| `FR-005` | 异常审理闭环 | 不合格品自动隔离与 MRB 线上会签（特采/挑拣/退货/报废） | `BR-03` | P0 | PC / 移动审批 |
| `FR-006` | 受控例外与逆向 | 受控紧急放行（双签+成品出货锁）与特权反审核红冲 | `BR-03` | P0 | PC |
| `FR-007` | 追溯与合规审计 | 批次全链路正反向追溯档案与不可篡改审计日志 | `BR-04` | P0 | PC |
| `FR-008` | 供应商质量分析 | 供应商来料合格率看板、缺陷帕累托与连续不合格加严预警 | `BR-05` | P1 | PC / 看板大屏 |

---

## 2. 角色与权限矩阵（RBAC 与数据范围）
### 2.1 角色定义与数据隔离策略
- **多级组织数据隔离**：所有单据强制携带 `plant_code`（工厂编码）与 `warehouse_code`（仓库编码）。非集团管理员仅能查询和操作所属工厂授权仓库的数据；华东一厂编码默认 `PLT-HD01`。
- **职责分离（SoD）**：
  - IQC 检验单的提交人（`inspector_id`）不可担任同一单据的 MRB 终审人或反审核执行人；
  - 紧急放行必须由“品质经理”和“生产总监”两名不同账号双签确认。
- **敏感字段脱敏**：采购单价（`unit_price`）、采购金额（`total_amount`）及供应商商务返点字段仅对采购/财务/厂长角色可见，对 IQC 检验员、仓库收货员与车间人员返回 `null` 且前端不渲染。

### 2.2 功能权限矩阵
| 模块 / 核心操作 | 仓库收货员 | IQC 检验员 | SQE / 品质主管 | MRB 会签委员 | 品质经理 | IT 管理员 | 数据范围约束 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 收料扫码贴标 / 入库状态校验 | ✅ | ❌ | ✅ | ❌ | ✅ | ✅ | 本工厂原料仓 |
| 维护 SIP 规范与 AQL 方案 | ❌ | ❌（只读） | ✅ | ❌ | ✅ | ✅ | 本工厂 |
| 扫码领单 / 实测录入 / 提交判定 | ❌ | ✅ | ✅ | ❌ | ❌ | ❌ | 本工厂待检任务 |
| 发起 MRB 审理单 | ❌ | ✅（自动触发） | ✅ | ❌ | ✅ | ❌ | 本工厂不合格单 |
| MRB 会签（工艺/生产/采购意见） | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | 被指派审理单 |
| MRB 特采/挑拣/退货终审放行 | ❌ | ❌ | ❌ | ❌ | ✅ | ❌ | 本工厂，需满足 SoD |
| 紧急放行审批（双签） | ❌ | ❌ | ❌ | ✅（生产总监） | ✅（品质经理） | ❌ | 本工厂，双人双签 |
| 检验单反审核 / 红冲 | ❌ | ❌ | ❌ | ❌ | ✅（填原因） | ✅（应急） | 下游无入库单时允许 |
| 批次全链路追溯 / 审计日志查看 | ❌ | ✅（脱敏） | ✅ | ✅ | ✅ | ✅ | 本工厂，只读不可删 |
| ERP 异常队列重推 / 系统配置 | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ | 全局 |

---

## 3. 业务流程与状态机
### 3.1 端到端核心业务流程图
```mermaid
flowchart TD
    A[ERP生成采购收料单] --> B[仓库PDA扫码收料打印待检批次码\n批次状态=PENDING_INSPECTION]
    B --> C{是否急缺料?}
    C -->|正常路径| D[IQC扫码调取最新SIP与AQL抽样数\n状态=INSPECTING]
    C -->|受控急放| U1[品质经理+生产总监双签急放\n状态=URGENT_RELEASED + 锁定成品出货]
    U1 --> D
    D --> E[录入实测值/不良数/拍照提交]
    E --> F{系统按AQL自动判定\n致命=0 且 不良数<=Ac?}
    F -->|合格| G[状态=PASSED\n打印绿色合格标 + 回写ERP可入良品仓]
    F -->|不合格| H[状态=HOLD_REJECTED\n自动锁定禁止入库 + 触发MRB评审单]
    H --> I[MRB多部门在线会签 + 品质经理终审]
    I -->|让步特采| J[状态=MRB_CONCESSION\n打印黄色特采标 + 回写ERP特采入库]
    I -->|挑拣返工| K[状态=SORTING_REWORK\n挑拣后拆批复检]
    K --> D
    I -->|退货| L[状态=RETURNED\n打印红色退货标 + 回写ERP退料单]
    I -->|报废| M[状态=SCRAPPED\n转入废品区并扣账]
    G --> N[仓管PDA入库扫码校验通过 -> 入良品仓]
    J --> N
```

### 3.2 核心单据（IQC 检验单 / 批次）状态机
```mermaid
stateDiagram-v2
    [*] --> PENDING_INSPECTION: ERP收料同步生成待检批次
    PENDING_INSPECTION --> INSPECTING: IQC扫码开始检验
    PENDING_INSPECTION --> URGENT_RELEASED: 双签紧急放行(锁成品出货)
    URGENT_RELEASED --> INSPECTING: 补检开始
    INSPECTING --> PASSED: 实测达标(Ac内)提交放行
    INSPECTING --> HOLD_REJECTED: 超差/致命缺陷自动拦截冻结
    HOLD_REJECTED --> MRB_REVIEWING: 进入MRB在线会签
    MRB_REVIEWING --> MRB_CONCESSION: 终审判定让步特采
    MRB_REVIEWING --> SORTING_REWORK: 终审判定挑拣返工
    MRB_REVIEWING --> RETURNED: 终审判定退货供应商
    MRB_REVIEWING --> SCRAPPED: 终审判定报废
    SORTING_REWORK --> PENDING_INSPECTION: 挑拣完成生成复检子批
    PASSED --> INSPECTING: 反审核红冲(仅下游无入库单时)
    MRB_CONCESSION --> HOLD_REJECTED: 反审核红冲(仅下游无入库单时)
    PASSED --> CLOSED: ERP入库完成回执
    MRB_CONCESSION --> CLOSED: ERP特采入库回执
    RETURNED --> CLOSED: ERP退货出库回执
    SCRAPPED --> CLOSED: 报废处理完成
    CLOSED --> [*]
```

### 3.3 状态流转约束表
| 当前状态 | 触发动作 | 目标状态 | 允许角色 | 前置条件 / 校验规则 | 触发副作用（账实/消息/审计） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `PENDING_INSPECTION` | 开始检验 | `INSPECTING` | IQC 检验员 / 主管 | 物料已绑定生效 SIP（或通用兜底模板） | 锁定当前检验员，记录开始时间与终端号 |
| `PENDING_INSPECTION` | 紧急放行 | `URGENT_RELEASED` | 品质经理 + 生产总监 | 必须完成双人双签并填写急放理由 | 写入成品出货联动锁标记，生成 24h 补检催办 |
| `INSPECTING` | 提交合格 | `PASSED` | IQC 检验员 / 主管 | 全部必检项已填，致命缺陷=0，主要/次要不良数≤Ac | 解除批次入库锁；异步回写 ERP 放行入库；写审计日志 |
| `INSPECTING` | 提交不合格 | `HOLD_REJECTED` | 系统自动 / IQC 检验员 | 存在致命缺陷≥1 或 不良数≥Re，须上传≥1张不良照片 | 强制冻结批次禁止入良品仓；自动创建 MRB 单并企微通知 |
| `MRB_REVIEWING` | 终审特采 | `MRB_CONCESSION` | 品质经理 | 工艺与生产会签均已表态，且终审人≠检验员（SoD） | 解除入库锁并打标“特采”；回写 ERP 特采入库；写审计日志 |
| `PASSED` / `MRB_CONCESSION` | 反审核红冲 | `INSPECTING` / `HOLD_REJECTED` | 品质经理 / IT 管理员 | 校验 ERP 下游入库单未生成/未过账；必须填写红冲原因 | 撤回 ERP 放行指令；重锁批次；记录红冲快照审计日志 |

---

## 4. 功能需求详述

### 4.1 `FR-001`：ERP 收料同步、批次码生成与待检状态锁
- **关联商业需求**：`BR-01` ｜ **优先级**：P0 ｜ **适用终端**：PDA / PC
- **前置条件**：金蝶云星空 ERP 已审核生成采购收料通知单。
- **交互与处理流程**：
  1. 系统通过 `API-001` 准实时拉取 ERP 采购收料单（含采购单号、供应商、物料编码、来料数量、供应商批号），自动按 `plant_code + erp_receipt_no + material_code` 幂等生成 IQC 待检任务；
  2. 仓库收货员使用 PDA 扫描送货单条码，核对实收数量并点击“生成批次码”；
  3. 系统生成唯一工厂批次号 `LOT-YYYYMMDD-XXXX`，初始质量状态强制锁定为 `PENDING_INSPECTION`，同步驱动热敏打印机打印黄色待检标签。
- **核心业务规则**：
  - `RULE-001`（幂等防重）：同一 `erp_receipt_no + erp_line_no` 重复推送或重复扫码时返回已有批次单，严禁重复创建待检任务。
  - `RULE-002`（默认冻结）：所有新建来料批次默认处于“待检冻结（`is_stock_locked = true`）”状态，未经 IQC 放行或受控急放不可解锁。
- **验收标准（AC）**：
  - **Given** ERP 推送收料单 `REC-20261209-001`（数量 500 件） **When** 仓库员 PDA 扫码确认收料 **Then** 生成唯一批次号 `LOT-20261209-0001`，状态为 `PENDING_INSPECTION`，`is_stock_locked = true`，重复提交同一单行返回 `409` 或幂等提示且不重复建单。

### 4.2 `FR-002`：仓管入库前批次状态扫码校验与防错拦截
- **关联商业需求**：`BR-01` ｜ **优先级**：P0 ｜ **适用终端**：PDA
- **前置条件**：仓库员准备将待检区物料移入良品仓上架。
- **交互与处理流程**：
  1. 仓管员打开 PDA“入库校验”页面，扫描批次标签；
  2. 系统实时查询批次质量状态并高对比度声光反馈：绿屏“允许入良品仓”（`PASSED`）、黄屏“特采入库-请专区隔离标识”（`MRB_CONCESSION`）、红屏蜂鸣拦截“禁止入库”（`PENDING_INSPECTION` / `INSPECTING` / `HOLD_REJECTED` / `RETURNED` / `SCRAPPED`）；
  3. 仅允许放行的状态可点击“确认入良品仓”并记录入库库位。
- **核心业务规则**：
  - `RULE-003`（强拦截防错）：服务端强制拦截 `is_stock_locked = true` 或状态非 `{PASSED, MRB_CONCESSION}` 的入库请求，返回 `422 Unprocessable Entity` 并记录一次违规入库尝试告警日志。
- **验收标准（AC）**：
  - **Given** 批次 `LOT-20261209-0002` 状态为 `HOLD_REJECTED` **When** 仓管员扫描尝试入良品仓 **Then** 页面弹出红色阻断告警且后端接口拒绝入库，良品仓库存不变，审计日志记入拦截事件。

### 4.3 `FR-003`：物料检验规范（SIP）版本管理与 AQL 抽样方案配置
- **关联商业需求**：`BR-02` ｜ **优先级**：P0 ｜ **适用终端**：PC
- **前置条件**：SQE / 品质主管已登录 PC 管理端。
- **交互与处理流程**：
  1. 维护物料检验规范主表（关联物料编码、图纸号、版本号如 `V1.0`、检验项目列表：尺寸/外观/材质证明、标准值、上限 USL、下限 LSL、缺陷等级 CR/MA/MI、推荐量具）；
  2. 支持按 **GB/T 2828.1 一般检验水平 II** 自动查表配置 AQL 规则（如 CR=0, MA=0.65, MI=1.5）及检验严格度（正常/加严/放宽）；
  3. 发布新版本 SIP 时自动将旧版本置为 `ARCHIVED`，正在检验中的老单据保留原快照版本不受影响，新领单自动拉取最新生效版本；支持 Excel 模板批量导入。
- **核心业务规则**：
  - `RULE-004`（版本快照隔离）：检验单进入 `INSPECTING` 时必须固化当前生效 SIP 的版本快照，后续 SIP 升版不得篡改历史检验单的判定基准。
- **验收标准（AC）**：
  - **Given** 物料 `MAT-ST-001` 存在 `V1.0` 生效 SIP **When** SQE 发布 `V2.0` 后新来料扫码建单 **Then** 新检验单自动加载 `V2.0` 指标，历史已检单据仍完整保留 `V1.0` 基准。

### 4.4 `FR-004`：工业平板/PDA 扫码抽检、实测录入、自动判定与状态标签打印
- **关联商业需求**：`BR-02` ｜ **优先级**：P0 ｜ **适用终端**：工业平板 / PDA
- **前置条件**：存在 `PENDING_INSPECTION` 或 `URGENT_RELEASED` 待检任务。
- **交互与处理流程**：
  1. 检验员扫码批次标签，系统自动带出物料 SIP 检验项与根据来料数量和当前严格度算出的 **应抽样数 `n`、Ac、Re**；
  2. 计量型项目输入实测数值（支持多样本连续录入），系统实时比对 `[LSL, USL]` 超差自动标红；计数型项目录入致命/主要/次要不良数并支持现场拍照上传不良图片；
  3. 点击“提交判定”：系统依据 AQL 规则自动给出建议结论（合格/不合格）；若判定合格则解锁放行并弹出打印绿色合格标；若判定不合格则强制要求至少 1 张照片/缺陷代码，提交后自动锁定批次并生成 MRB 评审单。
- **核心业务规则**：
  - `RULE-005`（AQL 自动判定公式）：满足 `cr_defect == 0` 且 `ma_defect <= ma_ac` 且 `mi_defect <= mi_ac` 且所有计量样本均在 `[LSL, USL]` 内，系统自动判定为 `PASSED`；任一条件违反即判定 `HOLD_REJECTED`，禁止普通检验员手动强改结论为合格。
  - `RULE-006`（弱网暂存与幂等提交）：现场平板支持“保存本地草稿”，断网恢复提交时携带前端 `client_request_id` 幂等键防重复提交。
- **验收标准（AC）**：
  - **Given** 来料 500 件、AQL MA=0.65（抽样 `n=50, Ac=1, Re=2`） **When** 检验员录入主要不良数 `2` 并尝试强选“合格放行” **Then** 系统强制阻断合格提交，仅允许以 `HOLD_REJECTED` 提交并自动创建 MRB 单。

### 4.5 `FR-005`：不合格品自动隔离与 MRB 线上会签（特采/挑拣/退货/报废）
- **关联商业需求**：`BR-03` ｜ **优先级**：P0 ｜ **适用终端**：PC / 移动审批
- **前置条件**：检验单判定 `HOLD_REJECTED` 并自动生成 `MRB-YYYYMMDD-XXXX` 审理单。
- **交互与处理流程**：
  1. MRB 单自动汇总物料信息、批次号、来料数量、超差实测明细与不良照片，并通过企微/钉钉通知工艺、生产、采购会签；
  2. 会签委员在线填写评估意见（如工艺评估“尺寸超差 +0.02mm 不影响装配”）；
  3. 品质经理综合会签意见做出终审裁定：
     - **让步特采（`MRB_CONCESSION`）**：填写特采范围/限用条件，解锁入库并打标“特采”；
     - **挑拣返工（`SORTING_REWORK`）**：指定挑拣责任方（厂内/供应商），挑拣完成后拆分为合格待复检子批与不良退货子批；
     - **退货（`RETURNED`）**：触发 ERP 采购退料通知单，打印红色退货标签；
     - **报废（`SCRAPPED`）**：生成报废单并计入供应商扣款依据。
- **核心业务规则**：
  - `RULE-007`（MRB 职责分离与必填会签）：执行特采终审前必须至少具备 1 条研发/工艺会签意见与 1 条生产会签意见，且 `approver_id != inspector_id`。
- **验收标准（AC）**：
  - **Given** 检验员张三提交了不合格单触发 `MRB-001` **When** 张三尝试调用特采终审接口，或工艺尚未会签时品质经理点击特采 **Then** 系统均返回 `403/422` 阻断；待会签齐备后由品质经理李四终审通过，批次变更为 `MRB_CONCESSION` 并写入审计日志。

### 4.6 `FR-006`：受控紧急放行（双签+成品出货锁）与特权反审核红冲
- **关联商业需求**：`BR-03` ｜ **优先级**：P0 ｜ **适用终端**：PC
- **前置条件**：待检批次因产线急缺料需申请急放，或已放行单据发现错判需反审核。
- **交互与处理流程**：
  1. **受控紧急放行**：生产主管发起急放申请 → 品质经理与生产总监两人双签确认 → 批次置为 `URGENT_RELEASED` 并附加 `fg_shipment_lock = true`（关联下游工单成品出货锁），24 小时内强制提醒 IQC 完成留样补检；补检合格自动解锁成品出货，补检不合格立刻推送召回停线告警；
  2. **特权反审核红冲**：品质经理对误判的 `PASSED` 或 `MRB_CONCESSION` 单据点击“反审核”，填写必选原因；系统实时查询 ERP 该批次是否已过账入库/被产线领用——若未过账则回退单据至 `INSPECTING`/`HOLD_REJECTED` 并重新锁定批次，若已过账则强阻断并提示走“车间退料+8D 异常处理”。
- **核心业务规则**：
  - `RULE-008`（反审核下游强校验）：若 ERP 回执显示该批次已入库过账（`erp_stockin_posted = true`），服务端绝对禁止直接反审核，防止账实割裂。
- **验收标准（AC）**：
  - **Given** 批次已判定 `PASSED` 且 ERP 尚未入库过账 **When** 品质经理填写原因执行反审核 **Then** 状态回退为 `INSPECTING`、`is_stock_locked` 恢复 `true` 且完整留存前后快照；若已入库过账则阻断反审核。

### 4.7 `FR-007`：批次全链路正反向追溯档案与不可篡改审计日志
- **关联商业需求**：`BR-04` ｜ **优先级**：P0 ｜ **适用终端**：PC
- **前置条件**：系统存在历史检验、MRB、急放或反审核记录。
- **交互与处理流程**：
  1. 支持按工厂批次号 `lot_no`、供应商批号 `supplier_lot_no`、采购单号 `po_no`、物料编码或供应商名称进行毫秒级检索；
  2. 展开单批次全生命周期时间轴（Timeline）：ERP 收料 → 贴标入待检 → 检验实测值与不良图片（含 SIP 快照版本）→ MRB 会签与终审记录 → 仓管入库/退货记录；支持一键导出合规追溯 PDF/CSV 档案包供主机厂审厂；
  3. 审计日志模块展示全量操作留痕（操作人、角色、工位/终端、IP、时间、动作、原因、变更前后 JSON diff），不提供修改或删除入口。
- **核心业务规则**：
  - `RULE-009`（审计只增不改）：`audit_logs` 表在应用层与数据库权限层面仅授予 `INSERT / SELECT`，禁止 `UPDATE / DELETE`，数据保留期 ≥ 5 年。
- **验收标准（AC）**：
  - **Given** 某批次经历“收料 → 不合格冻结 → MRB 特采 → 入库” **When** 品质经理在追溯页输入供应商批号查询 **Then** 3 秒内返回完整时间轴、所有实测明细与会签审批人快照，审计记录无任何修改/删除按钮。

### 4.8 `FR-008`：供应商来料质量看板与动态加严提醒
- **关联商业需求**：`BR-05` ｜ **优先级**：P1 ｜ **适用终端**：PC / 看板大屏
- **前置条件**：系统已累积 IQC 检验单数据。
- **交互与处理流程**：
  1. 展示核心 KPI 卡片：今日待检批次、超 24h 积压批次数、当月来料批合格率（LRR）、MRB 特采占比、退货批次；
  2. 按供应商与物料维度生成批合格率排行榜、不良缺陷代码帕累托图（Pareto）及 30 天趋势；
  3. 系统依据 GB/T 2828.1 转移规则监测同一“供应商 + 物料”组合：连续 5 批中有 2 批初检不合格时，自动推送“建议切换至加严检验”预警卡片，SQE 一键确认生效。
- **核心业务规则**：
  - `RULE-010`（动态加严触发）：同一 `supplier_code + material_code` 最近 5 批初检记录中 `HOLD_REJECTED` 次数 ≥ 2 时，自动生成加严提醒并标记该组合建议严格度为 `TIGHTENED`。
- **验收标准（AC）**：
  - **Given** 某供应商某物料连续 4 批中出现 2 批不合格 **When** 第 2 批不合格单提交完成 **Then** 看板立即出现“建议加严抽检”预警并展示在待办提醒中。

---

## 5. 字段字典与数据模型
### 5.1 核心实体关系（ER 概览）
```mermaid
erDiagram
    SIP_STANDARDS ||--o{ SIP_ITEMS : defines
    IQC_INSPECTION_ORDERS }o--|| SIP_STANDARDS : snapshots
    IQC_INSPECTION_ORDERS ||--o{ IQC_INSPECTION_ITEMS : records
    IQC_INSPECTION_ORDERS ||--o| MRB_REVIEWS : triggers
    MRB_REVIEWS ||--o{ MRB_SIGNATURES : collects
    IQC_INSPECTION_ORDERS ||--o{ AUDIT_LOGS : audits
```

### 5.2 主单据字段字典（`iqc_inspection_orders`）
| 字段中文名 | 字段标识 | 类型与长度 | 必填 | 默认值 / 生成规则 | 校验规则与枚举值 | 数据来源 / 权限说明 |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| 检验单号 | `doc_no` | `VARCHAR(32)` | 是 | `IQC-YYYYMMDD-0001` | 工厂内唯一，不可编辑 | 系统生成 |
| 工厂批次号 | `lot_no` | `VARCHAR(64)` | 是 | `LOT-YYYYMMDD-0001` | 唯一追溯主键，支持拆批加后缀 `-A/-B` | 收料扫码生成 |
| 所属工厂编码 | `plant_code` | `VARCHAR(32)` | 是 | `PLT-HD01` | 数据权限强制过滤字段 | ERP 同步 |
| 仓库编码 | `warehouse_code` | `VARCHAR(32)` | 是 | `WH-RAW-01` | 数据权限过滤字段 | ERP 同步 |
| ERP 收料单号 | `erp_receipt_no` | `VARCHAR(64)` | 是 | 无 | 与 `erp_line_no` 组成联合唯一幂等键 | ERP 同步 |
| ERP 收料行号 | `erp_line_no` | `INT` | 是 | `1` | 正整数 | ERP 同步 |
| 采购单号 | `po_no` | `VARCHAR(64)` | 是 | 无 | 不可编辑 | ERP 同步 |
| 供应商编码 | `supplier_code` | `VARCHAR(32)` | 是 | 无 | 关联 ERP 供应商主数据 | ERP 同步 |
| 供应商批号 | `supplier_lot_no` | `VARCHAR(64)` | 否 | 无 | 字母数字及连字符，用于反向追溯 | 收料扫码/录入 |
| 物料编码 | `material_code` | `VARCHAR(64)` | 是 | 无 | 关联 ERP 物料与生效 SIP | ERP 同步 |
| 来料数量 | `received_qty` | `DECIMAL(14,3)` | 是 | 无 | 必须 `> 0` | ERP 同步/实收核对 |
| 采购单价 | `unit_price` | `DECIMAL(14,4)` | 否 | `NULL` | 非负；**敏感字段脱敏** | 仅采购/财务/厂长可见 |
| 固化 SIP 版本 | `sip_version` | `VARCHAR(16)` | 否 | 领单时固化 | 如 `V1.0`，领单后不可变更 | SIP 快照 |
| 检验严格度 | `inspection_level` | `VARCHAR(16)` | 是 | `NORMAL` | `NORMAL` / `TIGHTENED` / `REDUCED` | AQL 规则 |
| 抽样数量 | `sample_qty` | `INT` | 否 | AQL 自动计算 | `1 <= sample_qty <= received_qty` | 系统计算 |
| 批次质量状态 | `status` | `VARCHAR(32)` | 是 | `PENDING_INSPECTION` | 见 3.2 状态机全部枚举 | 状态机严格控制 |
| 入库锁定标志 | `is_stock_locked` | `BOOLEAN` | 是 | `true` | 仅 `PASSED`/`MRB_CONCESSION` 解锁 | 系统强控 |
| 成品出货锁 | `fg_shipment_lock` | `BOOLEAN` | 是 | `false` | 紧急放行时置 `true`，补检合格置 `false` | 急放联动 |
| ERP 入库已过账 | `erp_stockin_posted` | `BOOLEAN` | 是 | `false` | 为 `true` 时禁止反审核 | ERP 回执 |
| 检验员 ID | `inspector_id` | `VARCHAR(32)` | 否 | 领单人 | 与 MRB 终审人校验 SoD | 当前登录人 |
| 离线补录标记 | `is_offline_entry` | `BOOLEAN` | 是 | `false` | 弱网暂存后补传时置 `true` | 终端同步 |
| 实际检验时间 | `inspected_at` | `DATETIME` | 否 | 提交时间 | ISO 8601 带时区 | 终端/服务端 |

### 5.3 核心关联表摘要
- `iqc_inspection_items`（检验实测明细）：`id`, `order_id`, `item_code`, `item_name`, `item_type (QUANTITATIVE/ATTRIBUTE)`, `defect_class (CR/MA/MI)`, `lsl`, `usl`, `measured_values_json`, `defect_qty`, `item_result (PASS/FAIL)`, `photo_urls_json`。
- `mrb_reviews`（MRB 审理单）：`mrb_no`, `order_id`, `lot_no`, `decision (CONCESSION/SORTING/RETURN/SCRAP)`, `concession_scope`, `approver_id`, `approved_at`, `status (OPEN/APPROVED/CLOSED)`。
- `audit_logs`（只增不改审计日志）：`log_id`, `plant_code`, `entity_type`, `entity_id`, `action`, `operator_id`, `operator_role`, `terminal_id`, `reason`, `before_json`, `after_json`, `created_at`。

---

## 6. 异常处理与逆向流程
| 异常场景编号 | 异常类型 | 触发条件 | 系统处理机制 | 账实一致保障与审计要求 |
| :--- | :--- | :--- | :--- | :--- |
| `EX-01` | MRB 挑拣拆批 | MRB 裁定 `SORTING_REWORK`，原批 500 件挑出 460 件待复检、40 件退货 | 系统支持将 `LOT-xxx` 拆分为 `LOT-xxx-A`（460 件重回待检复检）与 `LOT-xxx-B`（40 件转 `RETURNED`），校验子批数量之和严格等于原批数量 | 保留 `parent_lot_no` 血缘指针，追溯时完整串联父子批次 |
| `EX-02` | 反审核 / 红冲拦截 | 品质经理尝试反审核已放行单据，但 ERP 侧仓管已完成入库过账 | 实时校验 `erp_stockin_posted`，若为 `true` 直接阻断并提示先由仓库在 ERP 退库或发起车间 8D 异常；未过账则允许回退并重锁 | 强制填写红冲原因，写入 `before_json/after_json` 快照 |
| `EX-03` | 紧急放行后补检不合格 | 批号已 `URGENT_RELEASED` 投产，后续留样补检判定不合格 | 保持 `fg_shipment_lock = true` 严禁成品出货，立刻向品质经理、生产总监及车间主管推送红色紧急召回停线告警并强制转入 MRB/8D | 全过程时间戳与双签电子记录不可篡改 |
| `EX-04` | 重复扫码 / 并发提交 | 检验员手抖连续点击提交，或两台 PDA 同时扫描同一待检批次 | 领单采用乐观锁版本号 `version` 互斥；写接口要求请求头携带 `Idempotency-Key`，重复提交返回 `409 Conflict` 或原结果 | 杜绝重复回写 ERP 入库数量导致库存翻倍 |
| `EX-05` | 弱网 / 断网现场录入 | 原料仓月台 Wi-Fi 瞬断，平板无法实时提交实测值 | 前端将表单与照片暂存至本地 IndexedDB/LocalStorage，顶部显示黄色“离线草稿待同步”提示；网络恢复后自动或一键幂等补传 | 服务端置 `is_offline_entry = true`，同时保留现场实际检验时间与入库同步时间 |
| `EX-06` | ERP 接口超时/回写失败 | 判定合格后回写金蝶 ERP 放行接口超时或返回错误 | 事务内先落本地状态并写入 `integration_outbox` 发件箱；后台按指数退避重试 3 次，仍失败则进入 IT 异常补偿队列并企微告警，支持人工一键重推 | 未收到 ERP 成功回执前单据不进入 `CLOSED`，避免两边账实不一致 |

---

## 7. 接口契约与外部集成
### 7.1 外部系统集成清单
| 接口编号 | 对接系统 | 方向 | 触发时机 / 频率 | 关键字段与幂等键 | 失败重试与人工补偿机制 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `API-001` | 金蝶云星空 ERP（收料单） | 拉取 / Webhook 推送 | ERP 收料单审核后准实时（保底每 5 分钟轮询增量） | `erp_receipt_no + erp_line_no` | 幂等去重；拉取失败告警并按游标断点续拉 |
| `API-002` | 金蝶云星空 ERP（质检结果回写） | 推送 | 检验单进入 `PASSED` / `MRB_CONCESSION` / `RETURNED` / 反审核时 | `doc_no + action + version` | 自动重试 3 次（10s/30s/120s），失败进异常队列由 IT 人工重推 |
| `API-003` | 企业微信 / 钉钉消息 | 推送 | 触发 MRB 会签、紧急放行审批、超 24h 待检预警、加严抽检提醒 | `event_id` | 失败重试 2 次并记录发送日志，不阻塞主业务事务 |

### 7.2 核心内部 REST API 契约概要
| 接口编号 | Method & Path | 关联 FR | 请求关键参数 | 响应结构与关键错误码 |
| :--- | :--- | :---: | :--- | :--- |
| `API-101` | `POST /api/v1/iqc/receipts/scan` | `FR-001` | `erp_receipt_no`, `supplier_lot_no`, `received_qty` | `200 OK {lot_no, doc_no, status}` / `409` 重复收料 |
| `API-102` | `POST /api/v1/iqc/lots/{lot_no}/stockin-check` | `FR-002` | `warehouse_code`, `bin_code` | `200 OK {allowed: true}` / `422` 批次冻结禁止入库 |
| `API-103` | `GET /api/v1/sips/active?material_code=...` | `FR-003` | `material_code`, `received_qty` | `200 OK {sip_version, aql_plan, items[]}` |
| `API-104` | `POST /api/v1/iqc/orders/{doc_no}/submit` | `FR-004` | Header `Idempotency-Key`; `items[]`, `photos[]`, `client_inspected_at` | `200 OK {status, mrb_no?}` / `409` 并发冲突 / `422` 违反 AQL 强拦截 |
| `API-105` | `POST /api/v1/mrb/{mrb_no}/decide` | `FR-005` | `decision`, `concession_scope`, `comment` | `200 OK {lot_status}` / `403` 违反 SoD / `422` 缺少必签会签 |
| `API-106` | `POST /api/v1/iqc/orders/{doc_no}/reverse` | `FR-006` | `reason` | `200 OK {status}` / `403` 无权限 / `422` 下游 ERP 已过账阻断 |
| `API-107` | `GET /api/v1/trace/lots?q=...` | `FR-007` | `q`（支持批次号/供应商批号/采购单号） | `200 OK {timeline[], order, mrb, audit_logs[]}` |
| `API-108` | `GET /api/v1/analytics/suppliers/dashboard` | `FR-008` | `plant_code`, `date_from`, `date_to` | `200 OK {kpis, supplier_rank[], pareto[], tightening_alerts[]}` |

---

## 8. 非功能需求与现场适配
- **性能与并发**：单工位 PDA 扫码调单与入库状态校验响应 `< 300ms`（P95）；单批次全链路追溯查询 `< 1.5s`；支持单基地 50 台 PDA/平板及 100 名 PC 用户并发操作。
- **现场终端体验**：
  - 工业平板/PDA 关键操作按钮高度 `≥ 44px`，采用高对比度状态色（绿=合格、黄=待检/特采、红=拦截/不合格），戴轻薄棉纱手套可无误触操作；
  - 输入框原生监听扫码枪 HID 键盘模拟回车（`Enter`）自动触发查询或跳格，减少触屏点按；
  - 内置 `70mm × 50mm` 热敏条码标签打印模板（包含 QR/Code128 批次码、物料编码、数量、质量状态大号反白角标、检验员与日期）。
- **审计与可追溯性**：所有写操作通过统一中间件落库 `audit_logs`（含 `operator_id`, `terminal_id`, `before_json`, `after_json`），只增不改，在线保留 ≥ 5 年并支持冷归档。
- **期初迁移与上线切换**：提供 `SIP 检验规范` 标准 Excel 导入模板与校验工具；上线前针对原料仓在途未检批次执行一次期初贴标盘点，确保新旧台账平稳割接。
