# mfg-pm-harness — 制造业 B 端产品经理工程化 Agent Harness

`mfg-pm-harness` 是一套面向 **制造业 B 端产品经理（MES / QMS / WMS / APS / EAM / PLM / SRM / IIoT / EHS）** 的端到端软件工程流水线框架。它将碎片化业务痛点通过标准化 **6 阶段 Stage-Gate 流水线** 依次转化为 **Intake → BRD → PRD → 高保真可交互原型 → 测试用例与 UAT 清单 → 可运行全栈软件产品**，并支持**任意阶段停靠打包交付**与**随时恢复推进**。

---

## 核心特性

- **按需加载的模块化 Skills（`.agent/skills/`）**：每个阶段独立封装为 Antigravity Skill，遵循渐进式披露，避免单次上下文膨胀。
- **制造业 B 端领域内核（`AGENTS.md` + `templates/`）**：内建三流合一、多级工厂组织模型、批次全链路追溯、异常与逆向流（退料/返工/MRB特采/报废/反审核红冲）、RBAC+数据权限+审计留痕、PC 与 PDA/工位平板端侧适配。
- **端到端需求追溯闭环（`rtm.csv` + `gate_check.py`）**：自动校验 `PAIN-XX → BR-XX → FR-XXX → UI-XXX → TC-XXX → 代码模块` 链路完整度，拦截空占位符、缺失章节与未覆盖的 P0 需求。
- **任意阶段自由停靠与一键打包（`export_bundle.py`）**：可随时在 BRD（立项）、PRD（外包/估工）、高保真原型（车间走查）、测试用例（QA/UAT）或最终成品任意节点停靠，自动产出 `delivery_summary.md`、离线可浏览 `index.html` 交付门户页及 `.zip` 压缩包。

---

## 目录结构

```text
mfg-pm-harness/
├── AGENTS.md                        # 总控协议：制造业原则、状态机、Stage-Gate 协作规范
├── .agent/skills/                   # 6 个阶段独立 Skill（按需加载）
│   ├── 00-intake-clarify/SKILL.md
│   ├── 01-brd-author/SKILL.md
│   ├── 02-prd-author/SKILL.md
│   ├── 03-prototype-builder/SKILL.md
│   ├── 04-testcase-designer/SKILL.md
│   └── 05-fullstack-dev/SKILL.md
├── templates/                       # 制造业 B 端标准化文档与矩阵模板
│   ├── intake_template.md
│   ├── brd_template.md
│   ├── prd_template.md
│   ├── rtm_template.csv
│   └── testcase_template.csv
├── scripts/                         # 零外部依赖 Python 3.9+ 自动化工具
│   ├── init_project.py              # 初始化新需求目录与 state.json
│   ├── gate_check.py                # 阶段质量自检、RTM 闭环校验与审批状态流转
│   └── export_bundle.py             # 按停靠阶段打包交付物（含索引页与 zip）
└── projects/                        # 业务需求孵化区（每个需求独立子目录）
```

---

## 快速上手

### 1. 直接对 Agent 发起新需求（推荐）
在工作区中直接描述你的制造业现场痛点并指明期望停靠阶段，例如：
> “我们冲压和机加车间的来料 IQC 检验还在用纸质单据+Excel汇总，导致不合格批次常误流入产线、客诉追溯要翻半天档案。请启动一个新项目 `qms-iqc-workbench`，先做到 `03_prototype` 高保真原型停下来给品质经理和车间主管评审。”

Agent 会自动执行 `init_project.py` → 逐阶段按需加载 Skill → 跑通 `gate_check.py` → 输出简洁《阶段评审摘要卡》等待你拍板。

### 2. 手动 CLI 命令速查
```bash
# 初始化项目（设定停靠于高保真原型阶段）
python3 scripts/init_project.py \
  --slug qms-iqc-workbench \
  --name "来料质检 IQC 工作台" \
  --domain QMS \
  --stop-at 03_prototype

# 执行阶段门控质量自检并写回 state.json
python3 scripts/gate_check.py --project qms-iqc-workbench --stage 01_brd --update-state

# 记录 PM 评审通过并推进至下一阶段
python3 scripts/gate_check.py --project qms-iqc-workbench --stage 01_brd \
  --record-decision approved --comment "商业范围与 KPI 确认通过"

# 在任意阶段停靠并打包交付（生成 delivery_summary.md、index.html 索引页与 zip）
python3 scripts/export_bundle.py --project qms-iqc-workbench --up-to 03_prototype

# 后续恢复一个已停靠的项目，继续往后推进
python3 scripts/gate_check.py --project qms-iqc-workbench --set-stop-at 05_app
```

---

## 内置示范案例（`projects/`）

仓库自带两个完整的制造业 B 端示范项目，可直接参考各阶段产物质量与 RTM 追溯结构：

| 项目目录 | 所属领域 | 停靠/完成阶段 | 包含产物 |
| :--- | :--- | :--- | :--- |
| [`projects/qms-iqc-workbench/`](projects/qms-iqc-workbench/) | QMS（来料质检 IQC） | `05_app`（全链路完成） | Intake、BRD、PRD、高保真交互原型、测试用例与 UAT 清单、可运行全栈应用（含自动化测试与 `WALKTHROUGH.md`）、RTM 追溯矩阵 |
| [`projects/oem-cop-system/`](projects/oem-cop-system/) | QMS（整车生产一致性 COP） | `03_prototype`（原型停靠） | Intake、BRD、PRD、高保真交互原型、RTM 追溯矩阵、`delivery_summary.md` |

> 注：`projects/*/exports/` 下的打包产物已通过 `.gitignore` 忽略，如需导出离线门户与 zip 包，可随时运行 `python3 scripts/export_bundle.py --project <slug> --up-to <stage>` 一键重建。

---

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。

