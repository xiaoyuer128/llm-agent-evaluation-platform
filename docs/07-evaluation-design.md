# 07 AI 评测方案

**v1.1 路线细化 · 待审查。** 确定性规则已有。以下 Run、对比、报告、校准和 Agent 示例为计划与验收夹具，无实测结论。

## 首次评测场景

P2-06 用一个经授权的 OpenAI 兼容端点和 10 条合成售后工单验证端到端。输入沿用 M1-05，以下是建议冻结的完整 JSONL 样例，三类标签互斥。可复制到导入预检。内容和外发仍须审查。

```jsonl
{"case_key":"ticket-001","input":{"question":"包裹迟迟未送达，请查一下进度。"},"expectation":{"accepted_answers":["物流查询"]},"tags":["shipping"]}
{"case_key":"ticket-002","input":{"question":"同一笔订单被扣款两次，请人工核实。"},"expectation":{"accepted_answers":["人工复核"]},"tags":["critical","billing"]}
{"case_key":"ticket-003","input":{"question":"我想退掉未拆封的耳机，在哪申请？"},"expectation":{"accepted_answers":["退货咨询"]},"tags":["returns"]}
{"case_key":"ticket-004","input":{"question":"快递显示已到站，预计什么时候派送？"},"expectation":{"accepted_answers":["物流查询"]},"tags":["shipping"]}
{"case_key":"ticket-005","input":{"question":"退货需要寄回所有赠品吗？"},"expectation":{"accepted_answers":["退货咨询"]},"tags":["returns"]}
{"case_key":"ticket-006","input":{"question":"支付记录出现两笔相同订单扣费，麻烦核实。"},"expectation":{"accepted_answers":["人工复核"]},"tags":["critical","billing"]}
{"case_key":"ticket-007","input":{"question":"能查到这个包裹现在在哪个城市吗？"},"expectation":{"accepted_answers":["物流查询"]},"tags":["shipping"]}
{"case_key":"ticket-008","input":{"question":"已经签收三天了，还能申请退货吗？"},"expectation":{"accepted_answers":["退货咨询"]},"tags":["returns"]}
{"case_key":"ticket-009","input":{"question":"订单已经发货了，怎么查看快递单号？"},"expectation":{"accepted_answers":["物流查询"]},"tags":["shipping"]}
{"case_key":"ticket-010","input":{"question":"收到的鞋偏小，退货运费由谁承担？"},"expectation":{"accepted_answers":["退货咨询"]},"tags":["returns"]}
```

与 [P1-03 样例](https://github.com/xiaoyuer128/llm-agent-evaluation-platform/blob/03d824d72db5d11f2071208da1508368e4d8e80e/frontend/public/tickets.jsonl) 逐行一致。向空草稿按此顺序导入，ordinal 从 0 起，按 [发布算法](04-database-design.md#p1-身份与数据集) 离线复算的预期 checksum 为 `a0a8edca4a42d7aff6cf27b4f01bd746883944e308dc28b7cbf34a24f54e2934`。这是规范化样本数组的摘要。验收时核对实际发布值，改动样本或顺序后重新审查，不能沿用原授权。

- Prompt A 固定系统指令“仅输出一个标签，取值为物流查询、退货咨询、人工复核。重复扣款转人工复核。”用户消息只含 question。Prompt B 改为“为工单分类。若重复扣款，选人工复核。只回复物流查询、退货咨询、人工复核中的一个标签。”标签、数据与评分规则不变。Quick 通过模板选定 A，P2-07 选择 B 后另建 Run。不得把期望答案或关键标签传给候选。
- 冻结同一规则 Profile，`exact_match` 的 `required=true`、`hard_gate=true`、权重 1。适配器将返回文本交给已有评分器。答案正确计 1，错误计 0，超时或评分技术失败无分。硬规则只影响该样本的 final_score，发布政策单独按关键标签判断。
- Quick 使用一个目标、repeat_count=1，先预估再确认。核对十项有效评分、每项调用/尝试、总额和证据，0 分仍属有效。外发未批准或只跑通 Fake 时，真实验收保持待办。首次联通不提供发布许可。
- 默认只改变一项。模型 A/B 可用相同 Prompt 的不同配置。若同时改变模型和 Prompt，列出变化并明确无法归因。Manifest 和结果随 Run 固定，修复另建 Run。

## 规则与证据 P2

复用 M1-07 的 `RuleConfig`、`RuleEvidence`、`ScoreResult` 与 `score_candidate()`。Worker 从已发布样本读取期望字典，适配器输出单独校验。候选无效格式或不符合条件是有证据的 0 分，必需期望缺失和任何显式非法期望是技术失败。可选缺失项跳过。只有 scoring 成功才有分数，技术失败 final_score=null。

| 规则 | 策略 |
| --- | --- |
| Exact Match | NFKC、strip、casefold 可独立配置，命中任一答案 |
| Numeric Comparison | 同单位 Decimal，误差 ≤ max(绝对容差、相对容差 × 参考绝对值) |
| JSON Comparison | 对象键无序、数组有序、布尔和数字区分，额外字段由规则显式开启；差异用 JSON Pointer |

分阶段 `Σ(权重 × 有效归一分) / Σ有效权重`，覆盖率为有效权重/配置权重。计算用 Decimal，输出最终四位 HALF_UP，阶段合并使用未舍入值。P3 合并 Rule 与 Judge 时，评分器须额外提供未舍入阶段值，保留已公开四位结果和硬门禁语义。规则硬门禁未命中时，仅最终分强制 0；必需分数技术失败优先。证据含稳定 code、来源工件 ID、规则或维度版本、可访问的位置及安全摘要；证据有效性受资源权限和留存约束。

## Experiment Reproducibility Manifest P2

Run 创建时固定 `schema_version`、workspace、数据版本 ID 与 checksum、样本范围和摘要、目标顺序、配置 ID/revision、适配器和 API 模型标识、候选/裁判 Prompt 版本与 hash、Profile/Rubric、规则版本、统计设置、预算币种和价格版本、重复次数、并发、配置参数、代码提交和锁文件摘要。P4 追加 Agent 图、Tool Registry、Contract、依赖版本。缺必需引用拒绝提交。Manifest 用 UTF-8 canonical JSON（键排序、数组顺序保留、十进制字符串、无多余空白）计算 SHA-256，供应商实际模型标识、seed 是否受支持及输出摘要在工件中另存。重跑固定配置，但供应商可能在同一名称下改变生成结果。禁止导出凭据及全部数据集原文。

## Cost-aware Evaluation P2–P4

P2-03 的 `POST /runs:estimate` 使用与提交一致的限制和定价。P2 纯 LLM 的首轮调用数为样本数 × 目标数 × 重复数。P3 每个启用 Judge 的项另加一次裁判和至多一次结构修复，校准只计裁判侧。P4 按契约允许的最大模型步骤估算候选侧上界。按每次输入 Token 保守上界、最大输出 Token 与冻结的每百万 Token 价格，逐项算出费用上界并向上取至 8 位小数后相加。估算仅含首轮，重试仍须逐次预留。不能确定上界、币种或首轮超预算时不允许真实启动。预估不占额度、不出站。Fake 单列。

- 候选模型、Judge、Agent 模型步骤、重试与一次格式修复均占调用额度。Worker 出站前核验租约和凭据状态，以保守 Token 上界与相同币种价格预留；无法定价或保守估算时拒绝真实调用。供应商无 usage 则保持未知，不能填零。
- 在短事务按 Run 锁分配 Token、费用和次数，不把单 Run 并发当作供应商账户限额。候选、Judge 各有请求速率和在途上限，按 workspace/endpoint 控制，Redis 失效时暂停真实出站。
- 用量按 stage、attempt、call_no 结算。未知费用保留预留，记录覆盖与未知分量；实报超限记录事实、告警并阻止后续调用。Dashboard、详情分列各币种，区分估计与已知费用。报告回链两侧用量。快速模式提交前显示估算依据，失败时仍可查看已发生费用。

## 跨运行诊断 P2-07

显式指定同一工作空间的基线和候选 Run/Target，按数据版本的 `ordinal`、`repeat_no` 稳定展示。以应有的 `case_key × repeat_no` 全集为左侧，分别连接两组结果。不能只对成功样本做内连接。单项缺失返回 null，失败保留错误码。可比较的分差为候选减基线；负、正、零分别计 regression、improvement、unchanged，缺任一有效分为 missing。技术失败显示错误码，硬规则状态展示两侧的 `hard_gate_failed`。只有 P3-03a 报告才结合政策和样本标签认定关键违规。

P2-07 先核对两侧数据 checksum、样本范围、重复数、评分实现、Profile 版本和统计设置。比较只作诊断，口径不符返回 `409 RUN_NOT_COMPARABLE`。P3 可独立建立正式报告，对合法终态但不可比的两侧保存证据不足原因。两个请求都须先校验归属和权限。

## Evidence-based Release Gate P3

### P3-03a 规则政策与证据

发布负责人事先固定已认可的基线、待评变更及政策修订号。首版采用两个单目标 Run。不能自动拿最近一次运行当基线，不能根据本次成绩改阈值后沿用原报告。政策修改产生新 revision。首版只允许规则 Profile 和 `require_trusted_judge=false`，不依赖 Judge 表。Judge 政策留待 P3-02。

1. 比较双方同空间、用途为评测、终态且目标归属正确的 Run。校验数据 checksum、样本范围、重复数、评分实现与 Profile 版本、统计口径，P3 Judge 另核对 Rubric 和 Judge，P4 另核对契约版本。取消、不可比、关键证据不可核验或未满足必要的校准要求时记 `insufficient_evidence`。
2. 用 P2-07 的配对全集，`eligible_count` 为计划配对数，`paired_count` 为双方都有有效分的对数，覆盖率为后者除以前者。缺项、取消和失败不缩小分母。质量差为有效配对分差的算术平均。聚合用 Decimal，阈值比较前不做显示舍入。无有效分或分母为零时指标为 null。
3. 延迟只用相同有效配对上的候选调用时长（成功工件的 latency_ms），两侧均须齐全。P95 用升序第 `ceil(0.95 × n)` 项，比值为候选 P95 / 基线 P95。基线为 0、必需值未知或配对不足均为证据不足。费用独立按币种展示，保留尝试和未知用量，本版费用上限由运行预算执行。
4. 关键样本由版本化 `critical_tags` 精确匹配任一标签。政策列出的每个标签都须覆盖至少一条计划样本并有适用硬规则，否则记证据不足。空列表表示业务方明确未指定关键标签。核对硬规则证据与执行状态，基线通过而候选新增硬门禁失败或明确执行失败计一次关键退化。若关键侧缺记录、缺必要证据或基线无法判定，记证据不足。明确执行失败有终态和错误证据，与记录缺失分开。报告同时列出所有已知违规。
5. 先核验可比性、关键证据、覆盖率、最少有效数和必需指标。证据不足优先；证据充足时任何关键退化、质量差低于下限或延迟比超过上限均为 `failed`，其余 `passed`。结果和原因固化在报告中。分数提升不能抵销关键退化。`queued/running/ready/error` 是报告计算状态，计算异常为 error，无 verdict。
6. 政策起点建议覆盖率 ≥0.95、最少 30 对、质量差 ≥−0.02、P95 比值 ≤1.20、critical_tags 含 critical，均待领域评审。多次重复以 case_key 聚类。后续统计选项按簇 bootstrap，固定 seed、次数和置信水平，区间作审查证据，政策依点估计。未开启时区间为 null。

### P3-03b 独立复核和 CI

- 报告默认 `blocked`。只有 ready 且 passed 可进入决策。政策要求复核且未审为 `review_required`。独立 admin 不能是报告创建人或候选提交人。审批记录只追加，按 (created_at,id) 最新生效。拒绝为 blocked。通过且无需复核或已获批准为 `allowed`。失败和证据不足不接受放行。
- 受保护的发布流程在候选执行前登记待发变更标识、workspace_id、基线 Run/Target、预期候选配置和 policy_id。区分被测应用的版本与评测平台的代码 SHA。待候选和报告生成，由有权读取报告及 Manifest 的负责人核对候选配置、两侧 Run/Target 和两份 Manifest 摘要，登记 report_id 并锁定清单。缺匹配证据时不得登记。
- CI 以实际待发变更查受保护清单。令牌仅能在指定空间读取报告决策字段，不能自行推断两侧版本、读取 Manifest 或创建绑定。不采信来自 PR 的清单替换、报告 ID 或工作流参数。
- CI 在有界等待内读取受控映射指定的报告，核对空间、报告与政策，且仅 `ready + passed + allowed` 返回成功。复核待定、撤权、超时、绑定错误及解析异常均阻断。重发前重新取决定。合成演练和 Fake 结果限定测试环境，禁止登记为生产发布证据。CI 只给检查结果，不直接部署。

### V1-34 发布演练

独立使用 40 条合成夹具，固定一个 critical 及其余普通样本。基线正确 36 条（含 critical），候选修复 3 条普通错误。假定延迟比为 1，阈值采用上述起点并要求独立复核。以下是**预期结果**。

| 用例 | 可核对的计算 | 报告与操作 |
| --- | --- | --- |
| 新增关键误判 | 38/40 对 36/40，质量差 +0.05，关键退化 1 | failed，blocked，查看对应硬规则 |
| 同一关键项缺失 | 有效 39/40，覆盖 0.975，虽超过 0.95 仍缺关键证据 | insufficient_evidence，blocked，补测 |
| 修复关键项后新建运行 | 39/40 对 36/40，质量差 +0.075，无新增关键退化 | passed，review_required，独立批准后 allowed |
| 仅使用首次 10 条 | 即使全部正确，最多 10 对，低于 30 | insufficient_evidence，不能为演示调低发布阈值 |

构造方法供离线测试复用。用 `gate-001` 至 `gate-040` 作为稳定键，仅 001 为 critical。令基线错在 037–040，候选修复 037–039 但错在 001、040，修复版仅错在 040。缺证据用例单独移除候选 001 的结果，保留计划项。另测候选 001 有明确执行失败证据时配对覆盖同为 39/40，但关键退化为 1，其他条件满足时判 failed。两种情况都要阻断。

## Failure-to-Regression P3

从失败侧栏带出来源 RunItem。用户脱敏并明确填写 input 与正确 expectation，选择可写同类草稿，先看新案例预览再提交。事务保存来源与新增项，重复提升返回原项；不同载荷报冲突。后续由数据集操作者按正常发布流程形成新版本。原失败记录和旧发布版本可追溯。

若要增加失败案例的边界变体，先在新草稿导入原集合，再以新的唯一 case_key 提升变体。核对新增行与来源后发布新 checksum。基线和修复版须在新版本上分别重跑，再生成新报告，禁止拿旧基线和新样本直接比较。

V1-34 用原 40 条和从 001 生成的脱敏边界变体 `gate-041`（同样带 critical）。两侧都正确处理新项，其他结果不变。新报告应为基线 37/41、修复版 40/41、覆盖 41/41、质量差 3/41、关键退化 0。要求复核的政策下，新报告达到 `ready + passed` 后先显示 `review_required`，独立批准并重新绑定后才可通过测试 CI。

## Judge Trust Center P3

1. 管理员为启用的 Judge Profile 选择一组已提交候选工件，并在草稿中分层划分 tune/holdout。两位标注者独立给每项能够判定的金标，分歧由管理员裁决。冻结写 `gold_hash`、标签、分区、候选来源与 rubric hash；同一案例不能同时进入两区。
2. 调优仅用 tune，验收只用 holdout；替换模型、Prompt、Rubric、归一算法或分区后产生新校准。启动创建只重判 Judge 的校准用途 Run，使用 P2 任务、限流和预算。校准 Run 从常规 Overview 聚合排除。
3. Judge 使用匿名候选、固定系统指令和独立证据索引。候选、参考和工具返回一律是不可信数据，无权限调用工具或访问秘密。响应使用 `{dimensions:[{name,score:int(0–4),reason:string(1–1000),evidence_refs:string[]}] }`，拒绝额外/重复/未知维度和越界。引用必须属于本样本，必需项有证据；只允许一次有预算的结构修复，仍失败为 `JUDGE_INVALID_OUTPUT`。可选缺失跳过，有效的 0–4 分除以 4 后独立归一。
4. 输出 `trusted/untrusted/insufficient_evidence`，记录同意率、二分类混淆计数、维度差异、各切片配对支持量、缺失原因及有效样本数。二分类以所有必需维度 ≥ Profile 的 pass_raw 为 Judge 的接受判定，与冻结人工标签对比。默认提案 `min_holdout=30`、`min_agreement="0.80"`，待人工定标。未达到可判定样本数为证据不足，样本足够但未达到同意率为不可信。查看分歧并重新标注只作用于新校准，旧报告留存。

校准完成前，含 Judge 的发布报告一律证据不足。P3-02 将 `judge_calibration_id` 固定在要求可信 Judge 的政策修订上，禁止自动选择最新校准。仅在 Judge、Rubric、Profile 和冻结金标版本匹配时允许可信 Judge 支持发布，固定校准 ID 与信任状态。校准变化后须更新政策修订并重新生成报告，不回写旧结论。

## Agent Behavior Contract Testing P4

优先核验夹具能够证明的业务终态。例如在只读订单快照校验审批记录与金额，不能根据“退款成功”的回复认定已到账。只将审批等必要先决条件、禁用工具和参数边界设为硬约束，允许多条合规路径。只读快照不能证明真实资金变动。可写模拟环境属于后续独立评审项。

契约版本由受控 LangGraph graph_ref、Tool Registry 版本、只读 fixture、流程断言和限制组成。`AgentContractSpec` 采用 `{required_tools:string[],forbidden_tools:string[],allowed_paths:Step[][],completion_assertions:Assertion[],max_steps:int,critical_checks:string[]}`。`Step={tool,arguments:Assertion[]}`，`Assertion={pointer,op:eq|exists,value?:JSON}`；所有名称来自注册表，pointer 指向夹具状态或经校验工具参数。缺必需契约或无法核验证据属于技术失败；有终止证据而未业务完成可正常评分为低分。

工具轨迹按 Attempt 和 ordinal 记录，比较参数、顺序和状态，不能让一次调用重复匹配多个期望。选择满足顺序约束的最大匹配路径，平局按必需步数少、配置顺序在先。工具调用准确率=匹配正确调用/实际调用，必需召回=匹配必需步/期望必需步，任务完成率=完成数/可判定任务数；分母为 0 返回 null。错误、重复和禁止调用进入实际分母，critical_checks 未满足触发硬门禁。记录终态、首个差异位置、路径、参数摘要、用量和按需呈现的调用时间线。P4 不执行真实写工具、不接受任意脚本。
