# 07 AI 评测方案

**v1.0 设计 · 规则模块已有，其余按 P2–P4 实施。**

## 规则与证据 P2

复用 M1-07 的 `RuleConfig`、`RuleEvidence`、`ScoreResult` 与 `score_candidate()`。API 传已发布期望字典，适配器输出单独校验。候选无效格式或不符合条件是有证据的 0 分，必需期望缺失和任何显式非法期望是技术失败。可选缺失项跳过。只有 scoring 成功才有分数，技术失败 final_score=null。

| 规则 | 策略 |
| --- | --- |
| Exact Match | NFKC、strip、casefold 可独立配置，命中任一答案 |
| Numeric Comparison | 同单位 Decimal，误差 ≤ max(绝对容差、相对容差 × 参考绝对值) |
| JSON Comparison | 对象键无序、数组有序、布尔和数字区分，额外字段由规则显式开启；差异用 JSON Pointer |

分阶段 `Σ(权重 × 有效归一分) / Σ有效权重`，覆盖率为有效权重/配置权重。计算用 Decimal，输出最终四位 HALF_UP，阶段合并使用未舍入值。P3 合并 Rule 与 Judge 时，评分器须额外提供未舍入阶段值，保留已公开四位结果和硬门禁语义。规则硬门禁未命中时，仅最终分强制 0；必需分数技术失败优先。证据含稳定 code、来源工件 ID、规则或维度版本、可访问的位置及安全摘要；证据有效性受资源权限和留存约束。

## Experiment Reproducibility Manifest P2

Run 创建时固定 `schema_version`、workspace、数据版本 ID 与 checksum、样本范围和摘要、目标顺序、配置 ID/revision、适配器和 API 模型标识、候选/裁判 Prompt 版本与 hash、Profile/Rubric、规则版本、统计设置、预算币种和价格版本、重复次数、并发、配置参数、代码提交和锁文件摘要。P4 追加 Agent 图、Tool Registry、Contract、依赖版本。缺必需引用拒绝提交。Manifest 用 UTF-8 canonical JSON（键排序、数组顺序保留、十进制字符串、无多余空白）计算 SHA-256，供应商实际模型标识、seed 是否受支持及输出摘要在工件中另存。重跑固定配置，但供应商可能在同一名称下改变生成结果。禁止导出凭据及全部数据集原文。

## Cost-aware Evaluation P2–P4

- 候选模型、Judge、Agent 模型步骤、重试与一次格式修复均占调用额度。Worker 出站前核验租约和凭据状态，以保守 Token 上界与相同币种价格预留；无法定价或保守估算时拒绝真实调用。供应商无 usage 则保持未知，不能填零。
- 在短事务按 Run 锁分配 Token、费用和次数，不把单 Run 并发当作供应商账户限额。候选、Judge 各有请求速率和在途上限，按 workspace/endpoint 控制，Redis 失效时暂停真实出站。
- 用量按 stage、attempt、call_no 结算。未知费用保留预留，记录覆盖与未知分量；实报超限记录事实、告警并阻止后续调用。Dashboard、详情和报告分列各币种，保留估算和已知分隔。快速模式提交前显示估算依据，失败时仍可查看已发生费用。

## Judge Trust Center P3

1. 管理员为启用的 Judge Profile 选择一组已提交候选工件，并在草稿中分层划分 tune/holdout。两位标注者独立给每项能够判定的金标，分歧由管理员裁决。冻结写 `gold_hash`、标签、分区、候选来源与 rubric hash；同一案例不能同时进入两区。
2. 调优仅用 tune，验收只用 holdout；替换模型、Prompt、Rubric、归一算法或分区后产生新校准。启动创建只重判 Judge 的校准用途 Run，使用 P2 任务、限流和预算。校准 Run 从常规 Overview 聚合排除。
3. Judge 使用匿名候选、固定系统指令和独立证据索引。候选、参考和工具返回一律是不可信数据，无权限调用工具或访问秘密。响应使用 `{dimensions:[{name,score:int(0–4),reason:string(1–1000),evidence_refs:string[]}] }`，拒绝额外/重复/未知维度和越界。引用必须属于本样本，必需项有证据；只允许一次有预算的结构修复，仍失败为 `JUDGE_INVALID_OUTPUT`。可选缺失跳过，有效的 0–4 分除以 4 后独立归一。
4. 输出 `trusted/untrusted/insufficient_evidence`，记录同意率、二分类混淆计数、维度差异、各切片配对支持量、缺失原因及有效样本数。二分类以所有必需维度 ≥ Profile 的 pass_raw 为 Judge 的接受判定，与冻结人工标签对比。默认提案 `min_holdout=30`、`min_agreement="0.80"`，待人工定标。未达到可判定样本数为证据不足，样本足够但未达到同意率为不可信。查看分歧并重新标注只作用于新校准，旧报告留存。

## Evidence-based Release Gate P3

1. 候选与基线均为同工作空间终态 Run 的目标。以 `case_key × repeat_no` 配对，要求数据 checksum、评分器、Rubric、Judge 版本、重复次数及统计设置一致；模型与待评 Prompt 可不同。口径变更先重跑基线。Agent 扩展 P4 要求指定契约口径可比。
2. 覆盖分母为双方应配对样本数，缺结果及技术失败不从分母移除。每项展示两侧 ID、分差、败因；质量差按同一有效分对计算，延迟口径分开统计，基线 P95 为 0 时比值未知。重复样本按 case_key 聚类；可选 Advanced 的 bootstrap 设置记录 seed、次数和置信水平，按 cluster 重采样并附区间。
3. Policy 版本定义覆盖率、最少配对数、质量下限、P95 上限、关键标签与 Judge 信任要求。建议起点覆盖率 ≥0.95、最少配对数 30、平均分差 ≥−0.02、P95 比值 ≤1.20；critical_tags 所标样本不得出现新增硬门禁或执行失败。门禁采用点估计，置信区间作为审查证据，阈值待领域评审。若要求 Judge，使用与两侧 Profile 快照一致的可信校准，冻结 calibration ID 和信任状态。
4. 机器结论 `passed/failed/insufficient_evidence`。不可比、覆盖不足、关键指标未知或 Judge 无法提供可信依据 → 证据不足；有足够证据且违反政策 → failed；全满足 → passed。报告固定政策、来源、统计、证据引用和关键差异。报告计算状态 `queued/running/ready/error`。
5. `effective_decision` 默认 blocked。机器 passed 且无需复核或独立复核 approved 时 allowed；机器 passed 且等待所需复核时 review_required；人工 rejected 时 blocked。复核追加、保留理由和 Request ID，按 (created_at,id) 最新生效，复核不得直接放行失败或证据不足。CI 只认 allowed，其他状态都阻断。

## Failure-to-Regression P3

从失败侧栏带出来源 RunItem。用户脱敏并明确填写 input 与正确 expectation，选择可写同类草稿，先看新案例预览再提交。事务保存来源与新增项，重复提升返回原项；不同载荷报冲突。后续由数据集操作者按正常发布流程形成新版本。原失败记录和旧发布版本可追溯。

## Agent Behavior Contract Testing P4

契约版本由受控 LangGraph graph_ref、Tool Registry 版本、只读 fixture、流程断言和限制组成。`AgentContractSpec` 采用 `{required_tools:string[],forbidden_tools:string[],allowed_paths:Step[][],completion_assertions:Assertion[],max_steps:int,critical_checks:string[]}`。`Step={tool,arguments:Assertion[]}`，`Assertion={pointer,op:eq|exists,value?:JSON}`；所有名称来自注册表，pointer 指向夹具状态或经校验工具参数。缺必需契约或无法核验证据属于技术失败；有终止证据而未业务完成可正常评分为低分。

工具轨迹按 Attempt 和 ordinal 记录，比较参数、顺序和状态，不能让一次调用重复匹配多个期望。选择满足顺序约束的最大匹配路径，平局按必需步数少、配置顺序在先。工具调用准确率=匹配正确调用/实际调用，必需召回=匹配必需步/期望必需步，任务完成率=完成数/可判定任务数；分母为 0 返回 null。错误、重复和禁止调用进入实际分母，critical_checks 未满足触发硬门禁。记录终态、首个差异位置、路径、参数摘要、用量和按需呈现的调用时间线。P4 不执行真实写工具、不接受任意脚本。
