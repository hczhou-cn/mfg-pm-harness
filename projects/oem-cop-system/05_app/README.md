# 整车制造生产一致性管控系统 (COP) — 全栈可运行软件交付包

> **项目标识**：`oem-cop-system`  
> **技术栈**：Python 3.9+ 标准库 (`ThreadingHTTPServer` + `SQLite3 WAL`) + 原生 HTML5/CSS3/ES6 前端（**零外部第三方包与零 CDN 依赖，内网开箱即跑**）

---

## 1. 环境要求与一键启动

- **运行环境**：仅需本机已安装 `Python 3.9+`（无需 `pip install`，无需联网）。
- **一键初始化并启动服务**：

  ```bash
  python3 projects/oem-cop-system/05_app/run.py --reset-db --port 8088
  ```
- **访问地址**：打开浏览器访问 `http://127.0.0.1:8088`（同一端口同时托管三端前端界面与 `/api/v1/*` REST 接口）。

---

## 2. 默认测试账号表（按 RBAC 角色与基地隔离）

> 统一测试密码：`cop123`（界面右上角支持一键切换账号并实时向后端 `/api/v1/auth/login` 签发 `X-Auth-Token`）

| 角色代码 | 用户名            | 密码       | 角色名称与姓名           | 基地数据权限     | 核心职责与测试重点                                       |
|:---- |:-------------- |:--------:|:----------------- |:----------:|:----------------------------------------------- |
| `R1` | `reg_admin`    | `cop123` | 法规认证工程师 · 张明远     | `ALL`（全基地） | 维护公告基线(含未上市保密车型)、3C 证书、ECN 评估与上传批复、设定断点         |
| `R2` | `bom_eng`      | `cop123` | BOM/ECN 工程师 · 李浩然 | `ALL`      | 模拟 PLM 推送 ECN；可用于测试 `RULE-006` 发起人自批 SoD 403 拦截 |
| `R3` | `qm_director`  | `cop123` | 基地质量总监 · 陈志强      | `P01`（一基地） | 授权带病下线、返修复检解锁、非红线特批放行、审批关闭 8D（测试红线特批必拦 403）     |
| `R3` | `grp_director` | `cop123` | 集团质量副总 · 周宏达      | `ALL`（全基地） | 查看跨基地驾驶舱全景、WMS 冻库与全集团审计流水                       |
| `R4` | `cop_eng`      | `cop123` | COP 质量工程师 · 王静    | `P01`      | 生成 COP 抽检计划、一键反向追溯 VIN 池与批量围堵、推进 8D             |
| `R5` | `ga_operator`  | `cop123` | 总装工位操作员 · 刘伟      | `P01`      | 总装工位防错终端扫码；可用于测试越权带病下线/维护基线 403 拦截              |
| `R6` | `eol_insp`     | `cop123` | 下线核查员(EOL) · 赵磊   | `P01`      | 下线工业平板点检、水印拍照、一键扣车（Hold）与离线暂存续传                 |
| `R7` | `cert_clerk`   | `cop123` | 合格证专员 · 孙丽        | `P01`      | 合格证与环保清单四重校核、打印出证、作废重打（红冲 `EX-03`）              |
| `R8` | `lab_sqe`      | `cop123` | 试验/SQE 专员 · 周涛    | `P01`      | 录入 COP 实测数据（≥85% 余量预警 / 超差 FAIL）与更新 3C 证书状态     |
| `R3` | `p02_qm`       | `cop123` | 二基地质量经理 · 林峰      | `P02`（二基地） | 用于验证多基地数据隔离（`P01` 与 `P02` 互相禁止访问/导出对方 VIN）      |

---

## 3. 核心 REST API 契约索引（对齐 PRD 7.2 节）

| 接口编号       | Method & Path                                      | 关联 FR        | 说明                                        |
|:---------- |:-------------------------------------------------- |:------------ |:----------------------------------------- |
| `API-AUTH` | `POST /api/v1/auth/login`                          | 全局           | 账号密码登录签发 `X-Auth-Token`                   |
| `API-101`  | `POST /api/v1/baselines/models`                    | `FR-001`     | 新建车型公告基线（含 `RULE-001` / `RULE-002`）       |
| `API-101R` | `POST /api/v1/baselines/models/{id}/reverse`       | `FR-001`     | 已引用基线反审核删改拦截（`EX-08`）                     |
| `API-102`  | `PATCH /api/v1/ccc-certificates/{certNo}/status`   | `FR-002`     | 3C 证书暂停/恢复联动白名单与 WMS 冻库（`RULE-003`）       |
| `API-103`  | `POST /api/v1/ecn-reviews/inbound`                 | `FR-003`     | PLM ECN 入站自动初筛（`RULE-005`）                |
| `API-104`  | `POST /api/v1/ecn-reviews/{no}/release-breakpoint` | `FR-004`     | 设定 VIN/日期断点放行（`RULE-007` 硬拦截未批先装）         |
| `API-105`  | `POST /api/v1/workshop/part-verify`                | `FR-005`     | 车间关键件扫码防错（`RULE-009` 409 / `RULE-010` 幂等） |
| `API-106`  | `POST /api/v1/workshop/ecu-verify`                 | `FR-006`     | 核心 ECU `CALID/CVN` 刷写比对（`RULE-011`）       |
| `API-107`  | `POST /api/v1/workshop/controlled-lineoff`         | `FR-007`     | 质量主管电签授权带病下线强制 Hold（`RULE-012`）           |
| `API-108`  | `POST /api/v1/eol/inspections/submit`              | `FR-008`     | 下线平板点检提交与离线续传（`RULE-013` / `EX-07`）       |
| `API-109`  | `POST /api/v1/eol/holds/{lockId}/unlock`           | `FR-009`     | 返修换件谱系留痕与多锁解封（`RULE-015` / `EX-10`）       |
| `API-110`  | `POST /api/v1/cert-gate/verify` & `confirm-print`  | `FR-010`     | 发证前四重强校核与 24h 令牌二次复核（`RULE-016`）          |
| `API-111`  | `POST /api/v1/cert-gate/special-release`           | `FR-011`     | 非红线总监特批放行（红线永久 403 `RULE-017/018`）        |
| `API-112`  | `POST /api/v1/cert-gate/void-reprint`              | `FR-011`     | 合格证作废重打软作废红冲（`EX-03`）                     |
| `API-113`  | `POST /api/v1/cop-tests/plans/generate`            | `FR-012`     | 周期+产量幂等生成 COP 抽检计划（`RULE-019`）            |
| `API-114`  | `POST /api/v1/cop-tests/tasks/{no}/results`        | `FR-013`     | 实测录入、≥85% 余量预警与超差 FAIL（`RULE-020`）        |
| `API-115`  | `POST /api/v1/containment/trace-and-hold` & `8d`   | `FR-014/015` | VIN 池一键反向围堵与 8D 关单门控（`RULE-021/022`）      |
| `API-116`  | `GET /api/v1/audit/vin-dossier/{vin}/export`       | `FR-016`     | 6 环节迎审证据包导出含 SHA-256（`RULE-023/024`）      |

---

## 4. 运行自动化测试

```bash
python3 -m unittest discover -s projects/oem-cop-system/05_app/tests -v
```
