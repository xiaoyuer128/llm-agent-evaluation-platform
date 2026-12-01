# 04 数据库设计

**v1.0 目标设计 · PostgreSQL 17。** 当前迁移 `0001_m1_core` 仅有 datasets、dataset_versions、dataset_items、model_configs、audit_events。下表其余表及新字段按阶段迁移。

## 数据库 ER 图

```mermaid
erDiagram
    AUTH_LOGIN_BUCKETS {
        string scope PK
        string key_digest PK
        timestamp window_started_at PK
    }
    USERS ||--o{ USER_SESSIONS : authenticates
    USERS ||--o{ DATASETS : creates
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : authorizes
    WORKSPACES ||--o{ WORKSPACE_API_TOKENS : scopes
    WORKSPACES ||--o{ AUDIT_EVENTS : records
    WORKSPACES ||--o{ DATASETS : owns
    DATASETS ||--o{ DATASET_VERSIONS : versions
    DATASET_VERSIONS ||--o{ DATASET_ITEMS : contains
    WORKSPACES ||--o{ MODEL_CREDENTIALS : owns
    WORKSPACES ||--o{ MODEL_CONFIGS : owns
    MODEL_CREDENTIALS o|--o{ MODEL_CONFIGS : referenced_by
    MODEL_CONFIGS ||--o{ MODEL_PRICES : priced_by
    WORKSPACES ||--o{ PROMPT_VERSIONS : owns
    WORKSPACES ||--o{ EVALUATION_PROFILES : owns
    PROMPT_VERSIONS o|--o{ EVALUATION_PROFILES : supplies_rubric_prompt
    DATASET_VERSIONS ||--o{ RUNS : evaluates
    EVALUATION_PROFILES ||--o{ RUNS : grades
    RUNS ||--|{ RUN_TARGETS : compares
    MODEL_CONFIGS ||--o{ RUN_TARGETS : configures
    RUN_TARGETS ||--|{ RUN_ITEMS : runs
    DATASET_ITEMS ||--o{ RUN_ITEMS : input
    RUN_ITEMS ||--o{ EXECUTION_ATTEMPTS : tries
    RUN_ITEMS ||--o{ OUTBOX_EVENTS : dispatches
    RUN_ITEMS ||--o| CANDIDATE_ARTIFACTS : produces
    EXECUTION_ATTEMPTS ||--o{ USAGE_RECORDS : meters
    EXECUTION_ATTEMPTS ||--o{ TOOL_CALLS : traces
    RUN_ITEMS ||--o| EVALUATION_RESULTS : scores
    RUNS ||--|| EXPERIMENT_MANIFESTS : pins
    RUNS ||--|| RUN_SUMMARIES : projects
    WORKSPACES ||--o{ OVERVIEW_DAILY : aggregates
    EVALUATION_PROFILES ||--o{ JUDGE_CALIBRATIONS : calibrates
    JUDGE_CALIBRATIONS ||--o{ JUDGE_CALIBRATION_CASES : splits
    JUDGE_CALIBRATION_CASES ||--o{ CALIBRATION_LABELS : reviewed_by
    RELEASE_GATE_POLICIES ||--o{ REGRESSION_REPORTS : governs
    RUN_TARGETS ||--o{ REGRESSION_REPORTS : compared_with
    REGRESSION_REPORTS ||--o{ REPORT_REVIEWS : reviewed_by
    REGRESSION_REPORTS ||--o{ REGRESSION_REPORT_PAIRS : substantiates
    RUN_ITEMS ||--o{ REGRESSION_PROMOTIONS : promotes
    DATASET_ITEMS ||--o| REGRESSION_PROMOTIONS : destination
    AGENT_CONTRACT_VERSIONS o|--o{ RUNS : verifies
```

## 租户与迁移约定

业务主键 UUID；UTC `timestamptz`；计数、延迟、Token 非负；金额 `numeric(18,8)`，评分 `numeric(5,4)`，币种 ISO 4217。默认 NOT NULL、外键 RESTRICT。JSONB 保存结构化工件，入口使用 Pydantic 校验，用户频繁过滤字段使用真实列。下文 `?` 表示可空。所有工作空间数据行共享 `workspace_id`，组合 FK `(workspace_id, parent_id)`、目标唯一键 `(workspace_id,id)` 强制隔离。平台级用户、会话无 workspace_id。查询必须按同一空间筛选，即使 UUID 全局唯一。

P1 给既有五表新增 nullable workspace_id，创建经批准的导入空间并核对所有权，使用一个专用已禁用的历史 Actor 映射原开发 UUID，同时保留审计行原 UUID 于迁移审计映射；回填计数、checkums 和引用对账后，添加 NOT NULL、工作区唯一约束与外键。无法确认归属时中止迁移。在预发验证空库和现有快照 upgrade，保持 `0001_m1_core` 原样。生产不可逆迁移的恢复走已演练备份。现有 Fake 的 `credential_ref=NULL`，P2 增加 `credential_id`，旧列保留兼容，禁止写入新引用或秘密。

## P1 身份与数据集

| 表 | 字段与约束 |
| --- | --- |
| `users` | id, login_name, password_hash, disabled_at?, created_at；login_name 去空白、小写唯一，禁用账户的会话全部撤销 |
| `user_sessions` | id, user_id, token_digest, csrf_digest, expires_at, revoked_at?, created_at；token_digest 唯一，按 (user_id,expires_at) 清理 |
| `auth_login_buckets` | scope, key_digest, window_started_at, attempt_count, expires_at；组合 PK (scope,key_digest,window_started_at)，scope=origin/login，按 expires_at 清理；不存登录名或来源原值 |
| `workspaces` | id, slug, name, created_at；slug 唯一 |
| `workspace_members` | workspace_id, user_id, role, created_at；组合 PK，角色 viewer/operator/admin；最后一个有效 admin 禁止移除或降级 |
| `datasets` | id, workspace_id, name, kind, description, created_by, created_at, archived_at?；替换为 UNIQUE(workspace_id,name)，kind=llm/agent，P1 公开创建 llm |
| `dataset_versions` | id, workspace_id, dataset_id, version_no, status, checksum?, item_count, created_at, published_at?；UNIQUE(dataset_id,version_no)，draft/published，发布必填 checksum 和 published_at |
| `dataset_items` | id, workspace_id, dataset_version_id, case_key, ordinal, input JSONB, expectation JSONB, tags text[], created_at；同版本 case_key 与 ordinal 各自唯一，ordinal 非负 |
| `model_configs` | id, workspace_id, config_key, revision, kind, adapter_key, provider, model_name, provider_endpoint_ref, credential_ref?, credential_id?（P2）, parameters, created_at, disabled_at?；UNIQUE(workspace_id,config_key,revision)，P1 仅 Fake |
| `audit_events` | id, workspace_id, actor_id, action, resource_type, resource_id, request_id, metadata, created_at；append-only，索引 (workspace_id,resource_type,resource_id,created_at,id) |

导入、发布和归档按 dataset → version 加锁。发布后样本及引用不可变；归档保留历史并阻止新运行。checksum 延用已有 canonical UTF-8 JSON 规则，以 ordinal 排列的 case_key、ordinal、input、expectation、tags，键有序且无多余空白，数组顺序保留，SHA-256 十六进制。模型新 revision 按工作空间与 config_key 加事务 advisory lock，禁用保留历史，审计与首次变更同事务。

## P2 LLM、运行和用量

| 表 | 字段与约束 |
| --- | --- |
| `model_credentials` | id, workspace_id, label, revision, ciphertext, nonce, key_version, revoked_at?, created_at, created_by；UNIQUE(workspace_id,label,revision)，每 key_version 的 nonce 唯一；密文含 AEAD tag，AAD 含 workspace_id、id、revision、用途 |
| `model_prices` | id, workspace_id, model_config_id, pricing_version, currency, input_per_million, output_per_million, created_at；同配置版本唯一，不覆写 |
| `prompt_versions` | id, workspace_id, prompt_key, revision, content, checksum, created_at；同 key revision 唯一、内容不可变 |
| `evaluation_profiles` | id, workspace_id, profile_key, revision, kind, evaluator_config JSONB, judge_model_config_id?（P3）, judge_prompt_version_id?（P3）, created_at, disabled_at?；同空间 key+revision 唯一，修订不可覆写 |
| `runs` | id, workspace_id, dataset_version_id, evaluation_profile_id, baseline_run_id?, created_by, idempotency_key, request_hash, status, repeat_count, total_items, budget_tokens?, budget_cost?, currency?, max_calls?, requested_concurrency, effective_concurrency, progress_seq, created_at, started_at?, finished_at?, cancel_requested_at?；UNIQUE(workspace_id,created_by,idempotency_key)。P3 加 purpose（evaluation/calibration），P4 加 agent_contract_version_id? |
| `run_targets` | id, workspace_id, run_id, model_config_id, prompt_version_id?, ordinal, execution_snapshot JSONB；同 Run ordinal 唯一，起步同一 Run 内模型配置唯一 |
| `run_items` | id, workspace_id, run_id, run_target_id, dataset_version_id, dataset_item_id, repeat_no, status, attempt_count, dispatch_seq, available_at, dispatched_at?, redispatch_count, lease_token?, lease_until?, updated_at；UNIQUE(run_target_id,dataset_item_id,repeat_no)，组 FK 对齐 Run、Target、DatasetVersion、Item |
| `execution_attempts` | id, workspace_id, run_item_id, attempt_no, stage, status, error_code?, started_at, ended_at?；同 Item attempt_no 唯一，复用工件的 attempt 仍独立 |
| `candidate_artifacts` | run_item_id PK, workspace_id, source_attempt_id, output JSONB, finish_reason, latency_ms, created_at；source_attempt 与 Item 同属 |
| `evaluation_results` | run_item_id PK, workspace_id, attempt_id?, outcome, rule_score?, final_score?, weight_coverage?, error_code?, evidence JSONB, created_at；P3 加 judge_score?，P4 加 task_completed?；失败和取消 final_score 为空 |
| `outbox_events` | id, workspace_id, run_item_id, dispatch_seq, available_at, publish_token?, publish_lease_until?, sent_at?, exhausted_at?, publish_attempts, last_error?；同 Item+dispatch_seq 唯一 |
| `usage_records` | id, workspace_id, run_item_id, attempt_id, stage, call_no, reserved_tokens, reserved_cost, input_tokens?, output_tokens?, total_tokens?, input_cost?, output_cost?, currency, pricing_version, cost_status, latency_ms?, error_code?, created_at, settled_at?；UNIQUE(attempt_id,stage,call_no)，stage=candidate/judge/agent（P2/P3/P4），cost_status=reserved/calculated/unknown |
| `experiment_manifests` | run_id PK, workspace_id, schema_version, sha256, manifest JSONB, created_at；固定版本和 snapshot，可导出，无凭据 |
| `run_summaries` | run_id PK, workspace_id, counts JSONB, targets JSONB, source_seq, computed_at, provisional；counts 事务增量，指标异步刷新 |
| `overview_daily` | workspace_id, utc_day, currency, run_counts, item_counts, usage_counters, quality_counters, computed_at；组合 PK；按 UTC 日投影，跨币种分开 |

锁顺序为 Run → Item → Attempt/Usage，预算预留在 Run 锁内。所有租约判定在锁后取一次数据库 `clock_timestamp()`；`lease_until <= db_now` 过期，旧 Worker 写回必须令牌和序号匹配且未到期。`run_items.available_at` 控制执行领取，`outbox_events.available_at` 控制独立发布重试。候选工件在 Judge 前提交。调用超时/进程丢失保留预留。实际用量超预留记录并阻止新调用，未知费用或 Token 保持 NULL。货币不同的用量分组展示，单 Run 硬预算仅支持同一币种。

## P3 校准、发布证明与来源

| 表 | 字段与约束 |
| --- | --- |
| `judge_calibrations` | id, workspace_id, source_run_id, source_target_id, evaluation_profile_id, execution_run_id?, status, trust_status?, thresholds JSONB, gold_hash?, metrics JSONB?, created_by, created_at；source 与 target 同属，唯一 execution_run |
| `judge_calibration_cases` | id, workspace_id, calibration_id, source_run_item_id, split, locked_labels?, judge_evidence?；同校准源项唯一，split=tune/holdout；冻结后锁定标签 |
| `calibration_labels` | id, workspace_id, calibration_case_id, actor_id, label_kind, decision, dimensions JSONB, reason, created_at；同 case/actor/kind 唯一，单 case 至多一条裁决，统计只用冻结时的标签 |
| `release_gate_policies` | id, workspace_id, policy_key, revision, config JSONB, created_by, disabled_at?, created_at；同 key revision 唯一 |
| `regression_reports` | id, workspace_id, baseline_run_id, baseline_target_id, candidate_run_id, candidate_target_id, policy_id, status, verdict?, report JSONB?, lease_token?, lease_until?, dispatch_after, attempt_count, created_by, created_at；同目标对及 policy_id 唯一，到期报告索引，ready 时固定摘要和配对证据 |
| `regression_report_pairs` | id, workspace_id, report_id, case_key, ordinal, repeat_no, baseline_item_id?, candidate_item_id?, score_delta?, verdict_change, reason_code；UNIQUE(report_id,case_key,repeat_no)，按 (workspace_id,report_id,ordinal,repeat_no,id) 游标查询，项引用约束到对应目标 |
| `report_reviews` | id, workspace_id, report_id, actor_id, decision, reason, request_id, created_at；append-only，decision=approved/rejected；不重写报告 |
| `regression_promotions` | id, workspace_id, source_run_item_id, dataset_version_id, dataset_item_id, actor_id, created_at；同源项和目标草稿唯一，目标 case 与来源在同一事务 |
| `workspace_api_tokens` | id, workspace_id, token_digest, name, scope, expires_at, revoked_at?, created_by；唯一摘要，P3 仅 reports:read |

校准的源输出来自已提交候选工件；只重跑 Judge。报告终态指标、结论、复核和证据引用有独立记录。CI 读取结论时从报告和已验证的复核导出 effective_decision。任一跨工作空间来源不得插入。

## P4 Agent

| 表 | 字段与约束 |
| --- | --- |
| `agent_contract_versions` | id, workspace_id, contract_key, revision, config JSONB, checksum, created_at, disabled_at?；版本化业务断言、路径、工具注册表和图引用 |
| `tool_calls` | id, workspace_id, attempt_id, ordinal, tool_name, argument_summary JSONB, output_summary JSONB?, status, latency_ms?, error_code?, created_at；同 Attempt ordinal 唯一；仅有效工件所属尝试用于评分，其他尝试可供排查 |

## 访问路径与留存

- 列表索引 `(workspace_id,created_at DESC,id DESC)`，常用 kind/状态过滤加复合索引，先以 EXPLAIN 验证选择性。Run Items 用 `(workspace_id,run_id,status,id)`、`(workspace_id,run_target_id,dataset_item_id,repeat_no)`；对比配对从同版本 item ordinal、repeat_no 和稳定 id 取游标。
- 执行和发布到期使用部分索引，分别覆盖 `(available_at,id)`、`(lease_until,id)` 和待发送的 Outbox。目标维度指标读取投影；证据只在详情按需读，`(attempt_id,ordinal)` 支持轨迹页。
- Credential 的密文密钥与备份分离。审计保存元数据与 Request ID，凭据值和原始候选内容不得进入审计。证据到期按 P5 确认策略脱敏或清理，报告证据缺失时显示过期事实，避免将历史记录伪装成可重新核验。
