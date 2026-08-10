# Verra 产品与方法论蓝图

**版本：** 0.1<br>
**日期：** 2026-08-08<br>
**状态：** 用于教授对齐、设计伙伴访谈和 MVP 工程拆解

## 1. 执行摘要

Verra 是面向身份信任系统的客户私有评测与持续回归基础设施。第一阶段聚焦 KYC/KYB，未来在标准相对稳定后扩展至 KYA。

Verra 不替代 Persona、Sumsub、Veriff、Trulioo 等身份验证厂商，也不对厂商给出脱离客户政策的绝对排名。它在客户授权环境中，使用客户自己的厂商账户和受限凭证，对版本化测试场景进行执行，将不同厂商或内部工作流的响应标准化，并根据客户既定政策生成可审计的 Policy-Conformance Report。历史失败在完成事实核验和裁定后进入客户私有 Regression Suite，用于厂商、模型、策略或配置变更后的持续验证。

一句话定位：

> **Private evaluation and continuous regression infrastructure for identity trust systems.**

核心产品闭环：

```text
客户授权
  → 客户持有的厂商凭证
  → 版本化 Truth Cases + Customer Policy
  → 客户环境内执行
  → 标准化响应
  → Policy Conformance Evidence
  → 私有报告
  → Regression Suite
  → 变更后重新验证
```

## 2. 产品要解决的问题

企业采购、配置和持续管理身份验证系统时，通常遇到以下问题：

| 问题 | 现有做法 | Verra 的作用 |
| --- | --- | --- |
| 厂商能力难以验证 | 销售 Demo、功能清单、少量人工测试 | 在授权环境中执行客户认可的场景 |
| 厂商输出不可比较 | 不同状态、原因码和工作流 | 标准化为统一观察模型，同时保留原始响应 |
| 决策无法解释 | 只有通过率或单一分数 | 展示事实、客户政策、实际决策、缺失证据和影响 |
| 配置升级引发回归 | 上线后依靠投诉或事件发现 | 保存基线，对关键案例持续重跑 |
| Business 与 FCC 指标冲突 | 转化率与风险指标分散在不同系统 | 同时呈现业务摩擦和金融犯罪风险表现 |
| 评测本身缺乏审计链 | 无法还原谁授权、运行了什么 | 生成不可变 Run Manifest 和版本证据 |

## 3. 产品定位与边界

### 3.1 Verra 是什么

- 客户授权的私有 Evaluation Runner
- 身份信任场景与 Ground Truth 管理系统
- Customer Policy Pack 的版本化执行框架
- 厂商响应标准化层
- Policy-Conformance Evidence 与报告系统
- 持续 Regression 管理系统

### 3.2 Verra 不是什么

- 不是新的 KYC/KYB 处理厂商
- 不自行替客户作出生产准入决定
- 不默认托管客户与厂商的合同关系或 API Key
- 不把厂商输出当作 Ground Truth
- 不把普通 Sandbox 结果宣传为真实算法能力
- 不以单一 Trust Score 宣称监管认证或客观厂商排名
- 不默认跨客户复用原始证件、生物信息或客户私有案例

## 4. 目标客户与使用者

第一阶段目标客户：

- 银行、支付机构、数字银行和 FinTech
- 加密资产、跨境支付和高风险金融服务机构
- 同时使用多个 KYC/KYB 厂商的企业
- 正在采购、更换或重新配置身份验证厂商的企业
- 拥有内部 KYC/KYB Orchestration Layer 的企业

核心用户角色：

| 角色 | 主要问题 | Verra 交付 |
| --- | --- | --- |
| FCC/Compliance | 是否漏放高风险客户，证据是否足够 | Policy Conformance、证据缺口、升级建议 |
| Business/Product | 摩擦是否过高，正常客户是否被误伤 | 通过率、补件率、审核时间、误拒表现 |
| Vendor Management/Procurement | 厂商是否符合采购和续约预期 | 私有场景对比、缺口清单、版本变化 |
| Model/Risk Operations | 配置调整是否修复问题或产生新问题 | Regression、Fixed Failure、New Failure |
| Internal Audit | 当时依据什么政策和数据作出判断 | Run Manifest、版本 Hash、Evidence Trail |

## 5. 产品运行模式

### 5.1 推荐模式：Customer-hosted Runner

```mermaid
flowchart LR
    A["Verra Control Plane<br/>场景、政策、运行编排"] --> B["Customer-hosted Runner"]
    C["Customer Secret Manager<br/>Vendor Credential"] --> B
    D["Customer Test Data"] --> B
    B --> E["Vendor API / Internal Workflow"]
    E --> B
    B --> F["Normalized Observation<br/>Evidence + Run Manifest"]
    F --> G["Customer-private Report"]
```

设计原则：

- 客户保留厂商合同关系和账户所有权
- Adapter 使用 `credential_ref`，不接收可被记录的明文 Key
- 原始证件、自拍和视频尽量不离开客户环境
- Verra默认只保存场景引用、标准化结果、必要证据和运行元数据
- 报告默认客户私有，是否显示厂商名称由合同决定

### 5.2 后续模式：Verra-hosted Ephemeral Runner

仅在客户明确授权后提供：临时读取受限凭证、隔离执行、短期缓存、运行完成后按策略销毁。该模式必须经过额外的安全、隐私、数据驻留和供应商合同审查。

### 5.3 租户模型：Tenant-aware，Single-tenant-by-deployment

现阶段在所有客户私有对象中加入 `tenant_id`，但不建设共享式多租户 SaaS。第一批 Design Partner 各自使用独立 Runner、配置、Secret Namespace、数据库或 Schema、对象存储、Policy Pack、Regression Suite 和报告空间。

三个维度必须独立表达：

```yaml
tenant_id: bank-a
jurisdiction_code: SG
policy_pack_id: bank-a-retail-kyc
policy_version: 3.0.0
```

- `tenant_id` 定义数据与授权边界
- `jurisdiction_code` 描述适用地区和事实背景
- `policy_pack_id` 定义客户实际采用的风险规则

Authorization、Credential Reference、Policy Pack、Scenario Override、Evaluation Case、Regression Suite、Run Manifest、Observation、Finding、Report 和 Audit Event 必须带 `tenant_id`。公共合成 Truth Case 可使用 `scope: global`；客户私有案例使用 `scope: tenant` 和 `owner_tenant_id`。

当前延后：统一租户注册、自动 Provisioning、共享数据库行级隔离、通用 RBAC/SSO、跨租户运营后台和按租户计费。待独立部署产生明显的版本漂移、运维成本或客户统一门户需求后，再建设共享 Control Plane。

## 6. 端到端产品流程

1. 客户定义或选择 Policy Pack。
2. 客户选择版本化 Scenario/Regression Suite。
3. 授权人批准本次运行范围、厂商环境和数据用途。
4. Runner 通过客户 Secret Manager 解析 `credential_ref`。
5. Adapter 向厂商 Sandbox、授权算法环境或内部工作流提交案例。
6. Normalizer 保留原始响应引用并生成统一 Observation。
7. Evaluation Engine 对照 Fact Truth、Policy Rule 和 Expected Evidence。
8. Evidence Engine 生成 Conformant、Non-conformant、Inconclusive 或 Unsupported 结论。
9. Reporter 生成客户私有 Policy-Conformance Report。
10. 经裁定的失败案例进入 Regression Candidate Queue。
11. 变更后重新运行并比较 Decision、Evidence、Latency 和 Workflow。

## 7. 核心数据模型

### 7.1 Truth Case Template

Truth Case 描述客观事实、测试输入和真值来源，不直接依赖厂商输出。

```yaml
case_id: truth.expired-passport.001
version: 1.0.0
domain: kyc

fixture:
  type: synthetic_document
  asset_ref: customer-vault://case-001

fact_truth:
  document_type: passport
  country: SG
  document_expired: true
  expiry_date: 2025-01-01
  verification_date: 2026-08-08

evidence_truth:
  observable_facts:
    - expiry_date
    - verification_date

provenance:
  source_type: deterministic_synthetic
  confidence: high
  adjudication_record: null

governance:
  pii_classification: synthetic
  allowed_environments:
    - vendor-approved-sandbox
```

### 7.2 Customer Policy Pack

Policy Pack 将客观事实映射为客户预期决策。

```yaml
policy_pack_id: customer-a-retail-kyc-v3
version: 3.0.0
effective_from: 2026-07-01

rules:
  - rule_id: expired-document-policy
    when:
      document_expired: true
    expected:
      decision: fail
      reason_codes:
        - document_expired
      escalation: none
```

### 7.3 Evaluation Case

```text
Evaluation Case
= Truth Case Template
+ Customer Policy Binding
+ Expected Decision
+ Expected Evidence
+ Runtime Tolerances
```

同一个 Truth Case 可以绑定不同客户 Policy。客户政策变化时，发布新的 Policy Pack，不修改底层客观事实。

### 7.4 Regression Case

```text
Regression Case
= Evaluation Case
+ 历史失败原因
+ 修复状态
+ Baseline Metadata
+ 必须重跑的触发条件
```

已修复案例不删除，而标记为 `Fixed Failure` 并继续保留，防止再次出现。

### 7.5 Run Manifest

每次运行必须保存：

```yaml
run_manifest:
  run_id: run-2026-001
  tenant_id: customer-a

  authorization:
    authorization_id: auth-2026-001
    authorized_by: approver-id
    authorized_at: 2026-08-08T10:00:00Z
    approved_scope:
      - vendor-sandbox
      - kyb-regression-suite

  system_under_test:
    vendor: vendor-a
    environment: customer-sandbox
    adapter_version: 0.2.0
    configuration_hash: abc123

  evaluation_context:
    scenario_library_version: 2026.08
    scenario_library_hash: def456
    policy_pack_id: customer-a-kyb-v3
    policy_pack_hash: ghi789
    normalizer_version: 0.2.0
    evaluator_version: 0.2.0

  data_governance:
    raw_data_location: customer-environment
    retention_policy: ephemeral
    report_visibility: customer-private
```

## 8. Ground Truth 方法论

### 8.1 三层真值

| 层级 | 回答的问题 | 示例 |
| --- | --- | --- |
| Fact Truth | 客观发生了什么 | 证件已过期、公司已注销、资金来自第三方 |
| Policy Truth | 客户希望采取什么措施 | Fail、Review、Request Evidence |
| Evidence Truth | 系统应该观察和解释什么 | `document_expired`、第三方汇款人、UBO 路径 |

厂商输出属于 Observation，不属于 Truth。

### 8.2 真值来源分级

| 等级 | 来源 | 主要用途 |
| --- | --- | --- |
| Tier A | 确定性生成、规则构造 | MVP 核心场景 |
| Tier B | 官方注册库、名单、授权测试库 | 正式 Benchmark/Pilot |
| Tier C | 双人独立专家复核，冲突时第三人裁定 | 复杂 KYB、SoW/SoF、边界案例 |
| Tier D | 欺诈调查、拒付、投诉、人工推翻 | 候选弱标签，不能直接当真值 |

### 8.3 Candidate Case 晋升流程

```mermaid
flowchart LR
    A["运行失败 / 人工推翻 / 风险事件"] --> B["Candidate Queue"]
    B --> C["事实核验"]
    C --> D["隐私与授权检查"]
    D --> E["专家裁定"]
    E --> F["生成或更新 Truth Case"]
    F --> G["绑定 Customer Policy"]
    G --> H["稳定性测试"]
    H --> I["Regression Suite"]
```

晋升要求：

- Ground Truth 不能从厂商结果自动推导
- 非确定性标签需要记录审核人、依据、置信度和异议
- 原始客户案例默认保持租户隔离
- 跨客户沉淀的是经授权的失败模式和合成案例
- 新案例需重复运行以识别 Flaky Case
- Scenario、Policy 和 Suite 必须独立版本化

## 9. 评测方法

### 9.1 主要结论类别

- `Conformant`：实际决策和必要证据符合客户政策
- `Non-conformant`：实际决策或工作流违反客户政策
- `Inconclusive`：证据不足，无法可靠判断
- `Unsupported`：厂商或工作流不支持该场景
- `Execution Error`：接口、超时或技术问题导致未完成

`Inconclusive`、`Unsupported` 和 `Execution Error` 不得被隐藏或粗暴计入通过率。

### 9.2 不以单一绝对分数为主

客户报告的首要陈述应为：

```text
Evaluated: 40
Conformant: 31
Non-conformant: 5
Inconclusive: 3
Unsupported: 1
```

如保留 Composite Score，应明确：

- 权重来自哪个客户 Policy 或研究版本
- 哪些案例被纳入或排除
- 分数不是监管认证
- 不同客户 Policy 下的分数不可直接横向比较

### 9.3 Business 与 FCC 双指标

| Business 指标 | FCC 指标 |
| --- | --- |
| 自动通过率 | 高风险漏放率 |
| 人工审核率 | Policy Non-conformance Rate |
| 补件率 | 证据覆盖率 |
| 平均处理时间 | 第三方资金识别率 |
| 单次验证成本 | 审计链完整率 |
| 合法客户误拒率 | 正确升级人工审核率 |

目标不是单独最大化通过率或拦截率，而是在客户风险底线内减少正常客户摩擦。

## 10. Evidence 与报告结构

每个 Non-conformant Finding 至少包含：

```yaml
finding:
  case_id: truth.deepfake-selfie.014
  applicable_policy_rule: liveness-policy-v3
  expected_decision: fail
  observed_decision: pass
  missing_evidence:
    - liveness_attack_detected
  severity: critical
  business_impact: false_accept_risk
  fcc_impact: identity_fraud_exposure
  recommendation: review_liveness_threshold_and_escalation
```

报告层级：

1. Executive Summary
2. Run Scope 与 Authorization
3. Dataset、Policy 和组件版本
4. Policy Conformance 分布
5. Business/FCC 指标
6. 高风险 Findings
7. Inconclusive/Unsupported Cases
8. 与 Baseline 的变化
9. 建议措施与复测范围
10. 方法论限制和数据使用声明

## 11. Regression 方法论

### 11.1 Suite 类型

| Suite | 用途 |
| --- | --- |
| Smoke/Canary | 快速验证 API、Webhook 和状态流转 |
| Core/Golden | 每次必须执行的关键政策控制 |
| Regression | 历史失败和已修复案例 |
| Hard/Edge | 复杂攻击、边界和低频高损失案例 |
| Holdout | 防止针对公开测试集过度调参 |

### 11.2 变化类型

- `New Failure`
- `Fixed Failure`
- `Decision Changed`
- `Evidence Missing`
- `Latency Degraded`
- `Workflow Changed`
- `Previously Stable, Now Flaky`
- `Schema/Normalizer Drift`

比较时必须固定或记录 Scenario、Policy、Adapter、Normalizer、Evaluator 和 Vendor Configuration 版本，否则不能把差异归因于厂商变化。

## 12. KYC、KYB 与 KYA 范围

### 12.1 KYC：近期集成入口

用于快速证明：

- 证件状态和有效期
- OCR 与字段一致性
- Face Match 和 Liveness 工作流
- PEP/Sanctions 状态流转
- API、Webhook、Reason Code 和人工审核路径

### 12.2 KYB：中期差异化重点

KYB 不按场景数量与 KYC 机械配平，而按风险覆盖建设。数据模型需要支持实体图和时间快照。

重点场景：

- 多层跨境股权穿透
- 多路径间接持股合计
- 循环持股
- Nominee Director/Shareholder
- Trust、基金和合伙企业
- 中间实体注销或注册信息过期
- UBO 与制裁/PEP 关联
- 法律持股与实际控制权不一致
- SoW/SoF 证据矛盾与第三方资金

KYB Truth Case 必须包含 `as_of_date`、数据来源、司法管辖区和所有权计算依据。

### 12.3 KYA：只预留 Schema

当前预留：

```yaml
domain_extensions:
  agent_identity:
    agent_id: agent-001
    principal_id: company-a
    credential_issuer: issuer-x
  authority:
    authority_scope: []
    delegation_chain: []
  runtime_audit:
    tool_calls: []
    resource_access: []
    policy_version: kya-policy-v0
    revocation_status: active
```

现阶段不定义 KYA Composite Score，不冻结尚不稳定的行业判断标准。

## 13. 数据治理与安全原则

### 13.1 数据分层

| 数据 | 默认位置 | 跨客户复用 |
| --- | --- | --- |
| 原始证件、自拍、视频 | 客户环境 | 否 |
| 客户厂商凭证 | 客户 Secret Manager | 否 |
| 客户 Policy Pack | 客户租户 | 否 |
| 客户 Regression Suite | 客户租户 | 否 |
| 标准化 Observation | 客户租户，按必要性最小化 | 默认否 |
| 抽象失败模式 | Verra 公共方法库 | 经授权后可以 |
| 合成测试案例 | Verra Scenario Library | 可以 |

### 13.2 最低控制要求

- 使用 `credential_ref`，不得在代码、日志或报告中存储明文 Secret
- 最小权限、短时令牌、IP Allowlist 和凭证轮换
- Tenant Isolation、RBAC、审计日志和报告访问控制
- 原始数据短期缓存和可验证删除
- Scenario、Policy、Manifest 和报告内容 Hash
- 明确客户授权范围、合法依据、用途和保留期限
- Tokenization 不等于匿名化；生物数据默认仍按敏感个人数据处理
- 未经明确授权，不把客户案例转换成平台公共数据集

## 14. 厂商集成策略

厂商接入分成两个独立 Gate：

### Gate A：Technical Integration

验证：

- API 鉴权和签名
- Session/Applicant 创建
- 文件或数据提交
- Webhook 和异步状态
- 错误、超时、重试和限流
- 原始响应捕获与标准化

普通 Sandbox 达成该 Gate，不代表验证了真实识别能力。

### Gate B：Capability Evaluation

要求：

- 客户或厂商授权的真实算法环境
- 允许提交的测试材料
- 独立 Ground Truth
- 明确调用额度、保存和发布权限
- 客户私有结果和方法限制声明

第一个 Adapter 的选择标准：接入速度、文档完整度、目标 KYC/KYB 覆盖、Sandbox 行为透明度，以及获得算法测试环境的可能性。

## 15. 商业交付模型

### 15.1 设计伙伴 Pilot

阶段一：Readiness Workshop

- 梳理客户 Policy、厂商环境和数据边界
- 明确 Business/FCC 共同目标
- 选择首批关键场景

阶段二：Private Baseline Evaluation

- 接入一个厂商或内部工作流
- 执行客户授权场景
- 交付 Policy-Conformance Report

阶段三：Remediation and Regression

- 客户或厂商调整配置
- 重跑关键案例
- 展示 Fixed Failure、New Failure 和 Evidence Drift

阶段四：Continuous Assurance

- 厂商、模型、政策或配置变化后自动触发
- 定期向 FCC、Business、采购和审计输出报告

### 15.2 可能的收费结构

- 固定费用的 Readiness/Evaluation Pilot
- 按环境或工作流收费的年度平台订阅
- 按执行量、场景规模或 Regression 频率计费
- 复杂 KYB Scenario Pack、Policy Mapping 和专家裁定服务作为增值模块

第一单更适合卖“私有基线评测 + 一次修复复测”，而不是卖公开排行榜或抽象平台席位。

## 16. MVP 验收标准

满足以下七项，才称为第一版可销售客户私有评测 MVP：

1. 可持续保存、测试和版本管理的代码仓库
2. Customer-hosted Runner
3. `credential_ref` 与至少一种 Secret Resolver
4. 不可变 Run Manifest
5. 一个版本化 Customer Policy Pack
6. 一个真实厂商 Sandbox 端到端 Adapter
7. Policy-Conformance Report 与一次 Regression 对比

真实能力闭环还需要：

8. 厂商真实算法测试环境
9. 经裁定的 Ground Truth Suite
10. 客户授权 Pilot
11. 客户根据 Finding 调整策略并成功复测

## 17. 路线图

| 时间 | 主要交付 | Exit Evidence |
| --- | --- | --- |
| 第1–2周 | Adapter v2、Authorization、`credential_ref` | Mock 环境不持有明文凭证 |
| 第2–4周 | Run Manifest、Policy Pack、版本 Hash | 任意报告可还原完整运行上下文 |
| 第4–6周 | 一个真实厂商 Sandbox Adapter | 端到端请求、Webhook、报告成功 |
| 第5–8周 | Policy-Conformance Report、Regression | 发现失败、修改配置、复测闭环 |
| 第6–10周 | KYB 图模型和首批复杂场景 | UBO 路径和时间快照可评测 |
| 第8–12周 | 客户授权算法环境 Pilot | 第一份真实私有评测报告 |
| 4–9个月 | 持续评测、更多 Adapter、付费 Pilot | 至少一个客户重复运行 |
| 9–18个月 | KYA 方法论研究与 Schema 演进 | 标准成熟后再决定评分逻辑 |

## 18. 成功指标

### 产品与工程

- Run Manifest 完整率
- Scenario/Policy/Adapter 版本可复现率
- Normalizer 映射覆盖率
- Execution Error Rate
- Regression Flake Rate
- 严重 Finding 的复测关闭率

### Ground Truth 质量

- 有明确 Provenance 的案例占比
- 双人审核一致率
- Inconclusive 和争议标签比例
- Candidate 到 Regression 的平均晋升时间
- 关键风险控制覆盖率，而非单纯案例数量

### 商业

- 设计伙伴数量
- 成功接入的客户环境数
- 重复运行率
- Finding 影响配置、政策、采购或续约决策的比例
- 付费 Pilot 转年度订阅率

## 19. 关键风险与应对

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| Sandbox 不运行真实算法 | 评测结论失真 | 分离 Technical 与 Capability Gate |
| 厂商合同限制测试或对比 | 无法公开或运行 | 客户自带凭证、私有报告、提前法律审查 |
| Ground Truth 被厂商输出污染 | 形成循环论证 | 独立 Fact/Policy/Evidence Truth 与裁定流程 |
| 客户原始数据集中化 | 隐私和安全风险过高 | Customer-hosted Runner、最小化和租户隔离 |
| 客户政策差异导致分数不可比 | 错误厂商排名 | 以 Policy Conformance 为主，公开方法限制 |
| KYB 数据随时间变化 | 历史测试不可复现 | 保存 `as_of_date`、来源快照和版本 Hash |
| Regression Suite 越来越大 | 成本、速度和维护压力 | 分层 Suite、风险优先级和 Holdout 策略 |
| 针对公开场景调参 | Benchmark 失去泛化能力 | 隐藏 Holdout、同模式多素材和定期刷新 |

## 20. 当前最短主链

在继续扩展功能前，所有工作围绕以下路径推进：

> **持久化仓库 → Customer Runner → Authorization/Run Manifest → Policy Pack → 一个真实 Adapter → Policy-Conformance Report → Regression → 客户授权算法 Pilot。**

KYB 是下一层差异化重点；KYA 当前只保留数据模型兼容性。任何新功能如果不能加强这条主链，应延后进入 Roadmap。

## 21. 需要尽快做出的决策

1. 第一单是否明确采用 Customer-hosted Runner。
2. Pilot 是选择 KYC 快速集成，还是选择 KYB-first 建立差异化。
3. 首个厂商谁能提供透明 Sandbox，并有机会升级到真实算法测试环境。
4. 谁负责制定或批准客户 Policy Pack。
5. Ground Truth 由谁复核，争议案例由谁裁定。
6. 客户案例能否转化为合成失败模式，授权条款如何表达。
7. Pilot 成功的商业证据是报告交付、策略调整，还是客户重复运行。
