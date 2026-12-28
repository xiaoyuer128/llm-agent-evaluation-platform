# 04 数据库设计

**v1.1 路线细化 · PostgreSQL 17 · 待审查。** P1-01 迁移 0002_p1_workspaces 建立空间隔离。主线 P1-02 迁移 0003_p1_authentication 增加账号、Session、成员、登录限流和历史 Actor 映射。P2–P4 表按所属阶段交付。

## 分批迁移与读取

以下是目标结构。按任务交付最小变更，每次核对唯一 head、空库升级、前一版本带数据升级、组合外键反例和 schema readiness。禁止修改 0001–0003 历史迁移。

| 任务 | 增量范围 | 验收重点 |
| --- | --- | --- |
| P2-01 | model_credentials、model_prices、prompt_versions、evaluation_profiles 及 model_configs 的凭据引用 | 旧 Fake 无凭据仍有效。模板默认 Prompt 与模型凭据必须同空间 |
| P2-02a | runs、run_targets、run_items、experiment_manifests、run_summaries、outbox_events | 按幂等键一次提交，固定已解析版本，失败整批回滚 |
| P2-02b | execution_attempts、candidate_artifacts、evaluation_results | Fake 全链可核对，过期写回不影响终态 |
| P2-03 | usage_records 与 candidate_artifacts 的供应商元数据 | 估算不写库，预留与结算可按调用追溯 |
| P2-04 至 P2-07 | 复用运行表和汇总索引 | 比较按预期样本全集连接两侧，防止错配目标或跨空间取数，避免逐样本查询 |
| P3-03a | release_gate_policies、regression_reports、regression_report_pairs | 无 Judge 表也能生成规则报告，冻结政策与两侧证据 |
| P3-03b / P3-04 | report_reviews、workspace_api_tokens / regression_promotions | 独立复核只追加，失败来源与草稿样本同事务 |
| P2-08 / P3-01 / P3-02 | overview_daily 与统计选项（Manifest） / Judge 配置与评分字段 / 校准三表、政策的校准引用和 runs.purpose | 旧 Run 回填 evaluation，旧规则报告不变，校准不进入常规统计 |
| P4-01 / P4-02 | agent_contract_versions 与 Run/Result 扩展 / tool_calls | 旧运行兼容，工具轨迹与尝试绑定 |

## 数据库 ER 图

```mermaid
erDiagram
    AUTH_LOGIN_BUCKETS {
        string scope PK
        string key_digest PK
        timestamp window_started_at PK
    }
    USERS ||--o{ USER_SESSIONS : authenticates
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : authorizes
    WORKSPACES ||--o{ WORKSPACE_API_TOKENS : scopes
    WORKSPACES ||--o{ AUDIT_EVENTS : records
    WORKSPACES ||--o{ LEGACY_ACTOR_MAPPINGS : attributes
    WORKSPACES ||--o{ DATASETS : owns
    DATASETS ||--o{ DATASET_VERSIONS : versions
    DATASET_VERSIONS ||--o{ DATASET_ITEMS : contains
    WORKSPACES ||--o{ MODEL_CREDENTIALS : owns
    WORKSPACES ||--o{ MODEL_CONFIGS : owns
    MODEL_CREDENTIALS o|--o{ MODEL_CONFIGS : referenced_by
    MODEL_CONFIGS ||--o{ MODEL_PRICES : priced_by
    WORKSPACES ||--o{ PROMPT_VERSIONS : owns
    WORKSPACES ||--o{ EVALUATION_PROFILES : owns
    PROMPT_VERSIONS o|--o{ EVALUATION_PROFILES : defaults_candidate_prompt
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
    JUDGE_CALIBRATIONS o|--o{ RELEASE_GATE_POLICIES : pinned_by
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

P1-01 将既有五张业务表回填到 legacy Workspace，保留主键、校验和及引用，增加 Workspace 范围的唯一约束和组合外键。P1-02 从审计 actor_id 与数据集 created_by 的并集，按 Workspace 和 UUID 生成历史映射。映射保存来源、迁移版本和映射时间，可追溯至原表。PostgreSQL 常量列默认值为存量审计提供 legacy 来源，添加后移除默认值。原始 UUID、时间和审计行保留，append-only trigger 持续启用。普通审计写入显式指定 user 或 dev_bearer。从空库、0001 和 0002 升级均有迁移测试。存在正式账号、限流记录或新来源审计时禁止降级，恢复采用备份或前向修复。现有 Fake 的 credential_ref=NULL，P2 增加 credential_id，旧列用于兼容。

## P1 身份与数据集

| 表 | 字段与约束 |
| --- | --- |
| `users` | id, login_name, password_hash, disabled_at?, created_at；login_name 去空白、小写唯一，禁用账户的会话全部撤销 |
| `user_sessions` | id, user_id, token_digest, csrf_digest, expires_at, revoked_at?, created_at；token_digest 唯一，按 (user_id,expires_at) 清理 |
| `auth_login_buckets` | scope, key_digest, window_started_at, attempt_count, expires_at；组合 PK (scope,key_digest,window_started_at)，scope=origin/login，按 expires_at 清理；不存登录名或来源原值 |
| `workspaces` | id, slug, name, created_at；slug 唯一 |
| `workspace_members` | workspace_id, user_id, role, created_at；组合 PK，角色 viewer/operator/admin；最后一个有效 admin 禁止移除、降级或禁用 |
| `legacy_actor_mappings` | workspace_id, original_actor_id, source, migration_revision, mapped_at。组合主键为 (workspace_id,original_actor_id)，无 User 外键 |
| `datasets` | id, workspace_id, name, kind, description, created_by, created_at, archived_at?；替换为 UNIQUE(workspace_id,name)，kind=llm/agent，现有 API 支持两类，首版 UI 只建 llm |
| `dataset_versions` | id, workspace_id, dataset_id, version_no, status, checksum?, item_count, created_at, published_at?；UNIQUE(dataset_id,version_no)，draft/published，发布必填 checksum 和 published_at |
| `dataset_items` | id, workspace_id, dataset_version_id, case_key, ordinal, input JSONB, expectation JSONB, tags text[], created_at；同版本 case_key 与 ordinal 各自唯一，ordinal 非负 |
| `model_configs` | id, workspace_id, config_key, revision, kind, adapter_key, provider, model_name, provider_endpoint_ref, credential_ref?, credential_id?（P2）, parameters, created_at, disabled_at?；UNIQUE(workspace_id,config_key,revision)，P1 仅 Fake |
| `audit_events` | id, workspace_id, actor_id, actor_kind（legacy/user/dev_bearer）, action, resource_type, resource_id, request_id, metadata, created_at；append-only，索引 (workspace_id,resource_type,resource_id,created_at,id) |

身份变更按 User UUID 升序锁行，再按 Workspace UUID 升序锁行。成员变更锁定发起者与目标账号。跨空间账号变更锁定目标的全部当前成员空间和发起空间，在同一事务复核有效 Admin、最后管理员、账号变更、Session 撤销及审计。Workspace 首次初始化仅锁定目标空间，随后建立新 User 和 Admin 成员关系。历史审计支持来源追溯。动态授权以 User、Session 和当前成员关系为准。

会话保存 32 字节 SHA-256 摘要，使用数据库时钟判定 12 小时绝对过期；用户禁用、管理员全量撤销和主动注销更新 revoked_at。登录限流使用 UTC 15 分钟固定窗口与 PostgreSQL UPSERT，上限由 CHECK 保护。HMAC 密钥与 Cursor 密钥分开配置。按 expires_at 索引清理过期记录，主机命令 `uv run --locked python -m scripts.accounts prune-login-buckets` 每次最多处理 1,000 条。

导入、发布和归档按 dataset → version 加锁。发布后样本及引用不可变；归档保留历史并阻止新运行。checksum 延用已有 canonical UTF-8 JSON 规则，以 ordinal 排列的 case_key、ordinal、input、expectation、tags，键有序且无多余空白，数组顺序保留，SHA-256 十六进制。模型新 revision 按工作空间与 config_key 加事务 advisory lock，禁用保留历史，审计与首次变更同事务。

## P2 LLM、运行和用量

| 表 | 字段与约束 |
| --- | --- |
| `model_credentials` | id, workspace_id, label, revision, ciphertext, nonce, key_version, revoked_at?, created_at, created_by；UNIQUE(workspace_id,label,revision)，每 key_version 的 nonce 唯一；密文含 AEAD tag，AAD 含 workspace_id、id、revision、用途 |
| `model_prices` | id, workspace_id, model_config_id, pricing_version, currency, input_per_million, output_per_million, created_at；同配置版本唯一，不覆写 |
| `prompt_versions` | id, workspace_id, prompt_key, revision, content, checksum, created_at；同 key revision 唯一、内容不可变 |
| `evaluation_profiles` | id, workspace_id, profile_key, revision, kind, evaluator_config JSONB, template_label?, default_prompt_version_id?, judge_model_config_id?（P3）, judge_prompt_version_id?（P3）, created_at, disabled_at?；同空间 key+revision 唯一，修订不可覆写 |
| `runs` | id, workspace_id, dataset_version_id, evaluation_profile_id, baseline_run_id?, created_by, idempotency_key, request_hash, status, repeat_count, total_items, budget_tokens?, budget_cost?, currency?, max_calls?, requested_concurrency, effective_concurrency, progress_seq, created_at, started_at?, finished_at?, cancel_requested_at?；UNIQUE(workspace_id,created_by,idempotency_key)。P3-02 加 purpose（evaluation/calibration），P4 加 agent_contract_version_id? |
| `run_targets` | id, workspace_id, run_id, model_config_id, prompt_version_id?, ordinal, execution_snapshot JSONB；同 Run ordinal 和模型配置各自唯一。P2-02a 建 UNIQUE(workspace_id,run_id,id) 供 Item 及后续报告引用 |
| `run_items` | id, workspace_id, run_id, run_target_id, dataset_version_id, dataset_item_id, repeat_no, status, attempt_count, dispatch_seq, available_at, dispatched_at?, redispatch_count, lease_token?, lease_until?, updated_at；UNIQUE(run_target_id,dataset_item_id,repeat_no)，组合 FK 对齐 Run、Target、DatasetVersion、Item |
| `execution_attempts` | id, workspace_id, run_item_id, attempt_no, stage, status, error_code?, started_at, ended_at?；同 Item attempt_no 唯一，复用工件的 attempt 仍独立 |
| `candidate_artifacts` | run_item_id PK, workspace_id, source_attempt_id, output JSONB, output_sha256, finish_reason, latency_ms, created_at；source_attempt 与 Item 同属。P2-03 加 provider_model?、seed_supported?、provider_request_ref?，后者仅存允许留存的脱敏关联标识 |
| `evaluation_results` | run_item_id PK, workspace_id, attempt_id?, outcome, rule_score?, final_score?, weight_coverage?, error_code?, evidence JSONB, created_at；P3 加 judge_score?，P4 加 task_completed?；失败和取消 final_score 为空 |
| `outbox_events` | id, workspace_id, run_item_id, dispatch_seq, available_at, publish_token?, publish_lease_until?, sent_at?, exhausted_at?, publish_attempts, last_error?；同 Item+dispatch_seq 唯一 |
| `usage_records` | id, workspace_id, run_item_id, attempt_id, stage, call_no, reserved_tokens, reserved_cost, input_tokens?, output_tokens?, total_tokens?, input_cost?, output_cost?, currency, pricing_version, cost_status, latency_ms?, error_code?, created_at, settled_at?；UNIQUE(attempt_id,stage,call_no)，stage=candidate/judge/agent（P2/P3/P4），cost_status=reserved/calculated/unknown |
| `experiment_manifests` | run_id PK, workspace_id, schema_version, sha256, manifest JSONB, created_at；固定版本和 snapshot，可导出，无凭据 |
| `run_summaries` | run_id PK, workspace_id, counts JSONB, targets JSONB, source_seq, computed_at, provisional；counts 事务增量，指标异步刷新 |
| `overview_daily` | workspace_id, utc_day, currency, run_counts, item_counts, usage_counters, quality_counters, computed_at；组合 PK；按 UTC 日投影，跨币种分开 |

P2-02a 先建父表唯一键，再建 `run_items` 的三组组合外键。每组都以 workspace_id 开头。用 (run_id,run_target_id) 引用 run_targets 的 (run_id,id)，用 (run_id,dataset_version_id) 引用 runs 的 (id,dataset_version_id)，用 (dataset_version_id,dataset_item_id) 引用 dataset_items 的 (dataset_version_id,id)。缺少对应唯一键时在本次增量迁移补齐。同空间内错配目标或样本版本也必须被数据库拒绝。

锁顺序为 Run → Item → Attempt/Usage，预算预留在 Run 锁内。所有租约判定在锁后取一次数据库 `clock_timestamp()`；`lease_until <= db_now` 过期，旧 Worker 写回必须令牌和序号匹配且未到期。`run_items.available_at` 控制执行领取，`outbox_events.available_at` 控制独立发布重试。候选工件在 Judge 前提交。调用超时/进程丢失保留预留。实际用量超预留记录并阻止新调用，未知费用或 Token 保持 NULL。货币不同的用量分组展示，单 Run 硬预算仅支持同一币种。

## P3 校准、发布证明与来源

| 表 | 字段与约束 |
| --- | --- |
| `judge_calibrations` | id, workspace_id, source_run_id, source_target_id, evaluation_profile_id, execution_run_id?, status, trust_status?, thresholds JSONB, gold_hash?, metrics JSONB?, created_by, created_at；source 与 target 同属，唯一 execution_run |
| `judge_calibration_cases` | id, workspace_id, calibration_id, source_run_item_id, split, locked_labels?, judge_evidence?；同校准源项唯一，split=tune/holdout；冻结后锁定标签 |
| `calibration_labels` | id, workspace_id, calibration_case_id, actor_id, label_kind, decision, dimensions JSONB, reason, created_at；同 case/actor/kind 唯一，单 case 至多一条裁决，统计只用冻结时的标签 |
| `release_gate_policies` | id, workspace_id, policy_key, revision, config JSONB, created_by, disabled_at?, created_at；同 key revision 唯一。P3-02 再加 judge_calibration_id?，同空间引用冻结校准，规则政策为空 |
| `regression_reports` | id, workspace_id, baseline_run_id, baseline_target_id, candidate_run_id, candidate_target_id, policy_id, status, verdict?, report JSONB?, lease_token?, lease_until?, dispatch_after, attempt_count, created_by, created_at；同目标对及 policy_id 唯一，到期报告索引，ready 时固定摘要和配对证据 |
| `regression_report_pairs` | id, workspace_id, report_id, baseline_target_id, candidate_target_id, case_key, ordinal, repeat_no, baseline_item_id?, candidate_item_id?, score_delta?, verdict_change, reason_code；UNIQUE(report_id,case_key,repeat_no)，按 (workspace_id,report_id,ordinal,repeat_no,id) 游标查询，项引用约束到对应目标 |
| `report_reviews` | id, workspace_id, report_id, actor_id, decision, reason, request_id, created_at；append-only，decision=approved/rejected；不重写报告 |
| `regression_promotions` | id, workspace_id, source_run_item_id, dataset_version_id, dataset_item_id, actor_id, created_at；同源项和目标草稿唯一，目标 case 与来源在同一事务 |
| `workspace_api_tokens` | id, workspace_id, token_digest, name, scope, expires_at, revoked_at?, created_by；唯一摘要，P3 仅 reports:read |

规则阶段用两组 `(workspace_id,run_id,target_id)` 组合外键锁定报告来源，复用 P2-02a 的 run_targets 唯一键。P3-03a 的配对行用 `(workspace_id,report_id,baseline_target_id,candidate_target_id)` 引用报告的 `(workspace_id,id,baseline_target_id,candidate_target_id)`，两侧各用 `(workspace_id,对应 target_id,对应 item_id,repeat_no)` 引用 run_items 的 `(workspace_id,run_target_id,id,repeat_no)`。同次迁移补齐被引用的唯一键。缺失一侧仅该侧 item_id 可空，配对时按已发布数据复核 case_key 与 ordinal。

report JSONB 固定政策修订、两份 Manifest 摘要、版本差异、指标、原因和可用证据引用。CI 的待发变更与报告 ID 绑定由受保护发布流程维护，CI Token 无写权限。新增校准或修订政策不得重算覆盖原报告。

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
