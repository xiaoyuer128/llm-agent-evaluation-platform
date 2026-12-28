# 05 API 接口契约

**v1.1 路线细化 · 待审查。** 主线已合入 P1-02，包含健康检查、账号 Session、Workspace 成员管理、数据集与 Fake 模型配置。正式资源访问使用 Session 和 Workspace 授权，详见 [开发进度](09-development-progress.md) 与 [页面映射](12-product-experience.md)。

## 交付边界

下表定义各批可依赖的 API。以下 P2–P4 均未实现，先冻结 OpenAPI 样例与错误，再做对应 UI。首轮沿用正式路径，未支持的选项报 422 VALIDATION_ERROR，不能静默忽略。

| 任务 | 可用范围 |
| --- | --- |
| P1-03 / P1-05 | 首轮用会话、空间和数据集元数据、导入与发布。历史样本分页 GET 待 P1-05 |
| P2-01 | 已批准模型、凭据元数据、Prompt 与规则 Profile。先由 CLI 和配置 API 准备数据 |
| P2-02a / P2-02b | 创建 Run、取消、Fake 执行。调度验收前仅用于隔离测试 |
| P2-03 / P2-04 / P2-05 | 估算和受控模型执行，随后开放列表、详情、样本、Manifest，接入 Quick 与 5 秒轮询 |
| P2-07 | 复用冻结配置，仅换模型或 Prompt，跨 Run 诊断 |
| P3-03a / P3-03b / P3-04 | 规则政策与报告、独立复核与 CI 只读、失败提升，各自交付 |
| P2-08 / P3-01 / P3-02 | 补同 Run 多目标、重复、SSE、Overview 和统计选项，再启 Judge、校准和相应政策 |
| P4 | Agent 契约与 Trace |

## 通用协议

- 业务前缀 `/api/v1`。JSON UTF-8，示例写相对路径。UUID 使用字符串，时间 RFC 3339 UTC，计数用整数，评分和金额用十进制字符串。`?` 表示可省略，`|null` 表示可用 null；缺省规则在表中标出。JSON 对象拒绝额外字段。含源码的模型、工具输出只作不可信纯文本。
- 工作空间路由必带 `X-Workspace-ID: UUID`。Web 会话 `eval_session` 为 HttpOnly、SameSite=Lax，HTTPS 使用 Secure；`eval_csrf` 为同源可读 Cookie，写请求检查 Exact Origin、`X-CSRF-Token` 与服务端摘要。登录检查 Origin 与 JSON Content-Type。P3 CI 专用 Bearer 只可读本空间报告。跨空间资源、无成员关系返回 404，空间内角色不足返回 403。
- List 默认为 `limit=50`、范围 1–200，`cursor?:string`，返回 `Page<T>={items:T[],next_cursor:string|null}`。经签名游标绑定主体、工作空间、资源、筛选、排序；篡改或口径变化为 400。默认 `(created_at,id) DESC`，版本按 `version_no DESC`，样本按 `(ordinal,repeat_no,id) ASC`，Trace 按 `ordinal ASC`。修改筛选重置游标。
- 错误 `{"error":{"code":"...","message":"...","request_id":"...","details":[]}}`，校验详情仅安全 `{loc:(string|integer)[],type:string}`。导入详情为 `{line:integer,field:string,reason:string}[]`。所有响应回传 `X-Request-ID`。创建返回 201，异步受理返回 202 并带 `Location`，注销／撤销等空成功为 204。

## P1 账号与工作空间

| 路由 | 输入／校验 | 响应与权限 |
| --- | --- | --- |
| POST /auth/login | `{login_name: string(1–64), password:string(1–1024)}`；失败限流不区分账户 | 200 `{user_id,login_name,expires_at}`，设置两个 Cookie。401 INVALID_CREDENTIALS、403 CSRF_INVALID、415 UNSUPPORTED_MEDIA_TYPE、429 RATE_LIMITED |
| GET /auth/session | 无 | 已登录 200 `{user_id,login_name,expires_at}`；401；无需工作空间 |
| POST /auth/logout | 空 Body，已登录且 CSRF 有效 | 204 撤销当前会话并清 Cookie；无需工作空间 |
| GET /workspaces | Page，无工作空间头 | 已登录 200 `Page<{id,slug,name,role}>`，只返回有成员资格的空间 |
| GET /workspace-members | Page，`role?:Role` | admin 200 `Page<{user_id,login_name,role,created_at}>` |
| PUT /workspace-members/{user_id} | `{role:viewer\|operator\|admin}`，账户由主机管理入口预建 | admin 200 `{user_id,login_name,role,created_at}`，404 无用户，409 `LAST_ADMIN` |
| DELETE /workspace-members/{user_id} | 无 | admin 204，409 `LAST_ADMIN`，404 无成员 |
| POST /accounts/{user_id}:disable | 当前成员空间头、Origin、CSRF | 204 禁用目标并撤销全部 Session，403 跨空间授权不足，404 无当前空间成员关系，409 LAST_ADMIN |
| POST /accounts/{user_id}:enable | 当前成员空间头、Origin、CSRF | 204 启用目标，403 跨空间授权不足，404 无当前空间成员关系 |
| DELETE /accounts/{user_id}/sessions | 当前成员空间头、Origin、CSRF | 204 撤销全部 Session，403 跨空间授权不足，404 无当前空间成员关系 |
| GET /health/live、GET /health/ready（根路径） | 无 | 探针 200 `{status:ok}` 或 `{status:ready}`；未就绪 503。保留当前根路径 |

登录会话固定 12 小时。客户端从 Cookie 接收 Session 和 CSRF，认证 JSON 不含这两个值。两枚 Cookie 均为 host-only、Path=/、SameSite=Lax，HTTPS 和 staging/production 加 Secure。会话接口带 Cache-Control: no-store。登录要求唯一 Exact Origin 和 application/json。正式 Session 的 POST、PUT、PATCH、DELETE 还要求唯一 X-CSRF-Token，匹配 CSRF Cookie 和数据库摘要。注销、禁用、撤销对随后的会话认证即时生效。

登录限流每 UTC 15 分钟最多每来源 30 次、每规范化登录名 5 次。达到上限返回 RATE_LIMITED 和 Retry-After 秒数。来源取 ASGI 的连接端，直接启动使用 `--no-proxy-headers`。可信代理配置留给部署阶段。

Viewer 可读业务数据，Operator 还可写数据集，Admin 还可管理模型配置和 Workspace 成员。跨空间的账号级操作要求在目标账号的全部当前成员空间具备有效 Admin 权限，使用当前成员空间作为入口。无成员账号的禁用、启用和全部 Session 撤销仅通过受控主机 CLI 执行。成员添加为已预建账号赋予当前空间角色。正式成员关系撤销后，原空间和游标不可访问。

local/test 的开发 Bearer 使用显式配置的唯一 Workspace，只兼容数据集与模型配置路径。正式账号、Workspace 列表与成员接口使用 Session；在认证接口同时传入 Session 和 Bearer 返回 401 INVALID_TOKEN。staging/production 要求 HTTPS Origin 与专用限流密钥，认证未配置时 readiness 返回 503。

## P1 数据集与模型配置

通用资源

| 类型 | 字段 |
| --- | --- |
| Dataset | `{id,name,kind,description,created_at,archived_at:datetime\|null}` |
| DatasetVersion | `{id,dataset_id,version_no:int,status:draft\|published,item_count:int,checksum:string\|null,published_at:datetime\|null}` |
| DatasetItem | `{id,case_key,ordinal,input:object,expectation:object,tags:string[]}` |
| ModelConfig | `{id,config_key,revision:int,kind,provider,model_name,disabled_at:datetime\|null}`；列表过滤枚举 kind 为 llm/agent，Agent 开启于 P4 |

| 路由 | 输入／校验 | 响应与权限 |
| --- | --- | --- |
| GET /datasets | Page，`kind?:llm\|agent,archived?:bool` | viewer 200 `Page<Dataset>` |
| POST /datasets | `{name:string(1–120),kind:llm\|agent,description?:string(0–2000)=""}` | operator 201 Dataset，409 `DATASET_NAME_CONFLICT` |
| GET /datasets/{dataset_id}/versions | Page | viewer 200 `Page<DatasetVersion>` |
| POST /datasets/{dataset_id}/versions | 无或 `{}` | operator 201 DatasetVersion，409 `DATASET_ARCHIVED` |
| GET /datasets/{dataset_id}/versions/{version_id}/items | P1-05 计划，Page，`case_key?:string(1–128)` 精确过滤 | operator 200 `Page<DatasetItem>`，404 检查父子归属 |
| POST /datasets/{dataset_id}/versions/{version_id}/items:import | Query `dry_run:bool=false`，`application/x-ndjson`；UTF-8，最多 5 MiB / 1,000 行 | operator 200 `{version_id,dry_run,valid_count,inserted_count,item_count}`，409 不可变／已归档，413、415、422 导入错误 |
| POST /datasets/{dataset_id}/versions/{version_id}:publish | 无或 `{}`，草稿非空 | operator 200 DatasetVersion，409 已归档，422 `DATASET_VERSION_EMPTY`；重放已发布版本返原摘要 |
| POST /datasets/{dataset_id}:archive | 无或 `{}` | operator 200 Dataset；重复归档保留原时间，历史可读 |
| GET /model-configs | Page，`kind?,enabled?:bool`；省略 enabled 时返回所有状态 | viewer 200 `Page<ModelConfig>` |
| POST /model-configs | `{config_key:string(1–64),kind:llm,adapter_key,provider,model_name,provider_endpoint_ref,parameters?:object={},credential_id?:UUID}`；P1 Fake 固定适配器、provider 和端点引用为 `fake`，P2-01 真实配置须使用 openai_compatible 适配器、已注册端点 key、匹配的 provider 和同空间有效 credential_id，parameters 限经注册的参数及有界最大输出 Token，P4 扩 kind | admin 201 ModelConfig，422 `ENDPOINT_NOT_ALLOWED` 或 `CONFIG_KIND_MISMATCH` |
| POST /model-configs/{config_id}:disable | 无或 `{}` | admin 200 ModelConfig；锁行并记录首次禁用，重复返回同一时间 |

已有 DatasetCreate 和导入 schema 兼容 llm/agent。P1-03 页面仅提供 llm，Agent 模型及运行待 P4。

导入行 `{case_key:string(1–128),input:object,expectation:object,tags?:string[]=[]}`，至多 20 个标签、每个 1–64 字符，拒绝空行及无效 UTF-8，可用 LF/CRLF。LLM input 为 `{question:string}`，expectation 至少一项 `{accepted_answers?:string[],numeric?:{value:decimal,abs_tol?:decimal="0",rel_tol?:decimal="0"},json?:{value:JSON}}`，不接受显式空期望。dry run 校验相同且 inserted_count=0。P4 沿用 Agent 样本顶层 `{task,fixture_key}`、`{completion_assertions,allowed_tool_paths}`，再在评测阶段按版本化 DSL 验证。

## P2 配置、预算与运行

| 路由 | 输入／校验 | 响应与权限 |
| --- | --- | --- |
| GET /model-credentials | Page，`enabled?:bool` | admin 200 `Page<{id,label,revision,created_at,revoked_at:datetime\|null}>`，仅元数据；创建轮换由 CLI |
| GET /provider-endpoints | 无 | admin 200 `{items:{key,provider,display_name}[]}`，响应不含 URL |
| GET /prompt-versions、POST /prompt-versions | GET Page、`prompt_key?:string`；POST `{prompt_key,content:string(1–20000)}` | operator 200 Page 或 201 `{id,prompt_key,revision,content,checksum,created_at}`；只新建 revision |
| GET /evaluation-profiles、POST /evaluation-profiles | GET Page、`kind?,enabled?:bool`；POST `{profile_key,kind,rules:RuleConfig[],template_label?:string(1–64),default_prompt_version_id?:UUID,judge?:JudgeConfig}`；P2 仅规则，P3 可配置 Judge | GET viewer 200 Page，POST admin 201 `{id,profile_key,revision,kind,rules,default_prompt_version_id:UUID\|null,judge?:JudgeConfig,template_label:string\|null,disabled_at:datetime\|null}` |
| POST /evaluation-profiles/{profile_id}:disable | 无或 `{}` | admin 200 Profile，重复幂等 |
| POST /runs:estimate | P2-03，Body 为 RunCreate，无幂等键；只读估算，仍校验 Origin 和 CSRF | operator 200 `{effective_budget:RunBudget,estimated_tokens:int,estimated_cost:decimal,estimated_calls:int,currency:string,as_of:datetime}`；无法估算或首轮超限 422 RUN_BUDGET_INVALID |
| POST /runs | 下文 `RunCreate`，必填 `Idempotency-Key` | operator 202 `{id,status:queued}`；重放返回原响应，GET 取当前状态 |
| GET /runs | Page，`status?:RunStatus,dataset_version_id?:UUID` | viewer 200 `Page<RunRow>` |
| GET /runs/{run_id} | 无 | viewer 200 `RunDetail`，按权限隐藏敏感列 |
| POST /runs/{run_id}:cancel | 无或 `{}` | operator 202 `{id,status:cancel_requested}`；已取消 200 `{id,status:cancelled}`；其它终态 409 |
| GET /runs/{run_id}/items | Page，`target_id?:UUID,status?:ItemStatus,error_code?:string` | viewer 200 `Page<ItemRow>`，仅摘要 |
| GET /runs/{run_id}/items/{item_id} | 无 | operator 200 ItemDetail；跨 Run 或空间 404 |
| GET /runs/{run_id}/comparison | Page；下文两种互斥 Query 模式，`status?:ItemStatus` | viewer 200 `Page<{case_key,repeat_no,cells:(ItemRow\|null)[]}>`，跨 Run 基线在前，同 Run 按 target_ids 顺序，缺失为 null |
| GET /runs/{run_id}/manifest | Accept: application/json | viewer 200 `{schema_version:int,sha256,manifest:object}`，无秘密 |
| GET /runs/{run_id}/events | Accept: text/event-stream，`Last-Event-ID?:int≥0` | viewer 200 SSE；返回进度快照；无资源 404，编号非法 422 |
| GET /overview | `days:7\|30\|90=7`，按 UTC 日窗口 | viewer 200 `{as_of,stale,provisional,run_counts,quality,timeline:[{day,run_counts,item_counts,quality,usage}],recent_runs:RunRow[]}`，最近最多 5 项 |

### Quick、估算与诊断

- P2-01 延用 ModelConfig 摘要。服务端保留 `provider="fake"` 专指 Fake 适配器，真实端点注册时禁止占用该值。Quick 按这个约定标注模型，字段缺失停止提交。执行依据服务端冻结的适配器与授权，结果用 TargetRow.is_fake 复核。无真实配置不得自动降级。
- P2-02a/b 仅受理 Fake。P2-03 加入真实协议，默认关闭外发，使用受控 stub 验证。P2-06 按批准范围启用。stub 是验收环境的传输替身，使用真实适配器也不能单凭 `is_fake=false` 证明外发。
- P2-01 的 Quick 模板为有展示名的规则 Profile。管理员配置默认 Prompt 版本，首批分类模板指向 A。省略或 null 的目标 Prompt 采用模板默认值；若两者均无则只发 question。请求摘要保留原始选择，Manifest 和 Target 保存解析后的实际版本。更换 Prompt 只替换目标引用，评分 Profile 保持不变。
- P2-03 预估不创建 Run、不写 Outbox、不调用模型、不预留。首轮上界不含重试，详见 [计费](07-evaluation-design.md)。Fake 显式标记、零费用，禁止用其估算真实调用。提交带上用户确认的预算上限，重验权限、启用状态、价格与预算，超出上限要求重新估算。执行前仍逐次预留。P2-06 首轮只允许单目标、单次；真实外发还需主机配置和授权。
- P2-07 跨 Run 模式以路径 run_id 为候选，必传三个 UUID 查询参数 `baseline_run_id`、`baseline_target_id`、`candidate_target_id`。仅比较同空间两个不同的终态评测 Run。校验两侧目标归属，越权或关联错误 404，未终态 409 RUN_NOT_TERMINAL，取消或数据、范围、评分、重复及统计口径不一致 409 RUN_NOT_COMPARABLE。按计划样本对齐，`cells=[baseline,candidate]`，由所属 Run 取详情。比较不写报告、不触发调用。摘要展示 `hard_gate_failed` 的变化和有效分差，不提供政策判定。状态筛选、分页与游标规则同下一条，两个模式都适用。
- P2-08 同 Run 模式只传重复键 `target_ids`（2–5 个互异 UUID）。两模式混用、缺参数或格式错误返回 422。筛选状态匹配任一侧即保留整行，分页在配对后进行。游标绑定双方 Run、目标顺序和过滤条件，切换基线须清空。无筛选时缺项仍保留；不依据单页计算整批发布指标。

`RuleConfig={name,weight?:decimal="1",required?:bool=true,hard_gate?:bool=false,normalize_nfkc?:bool=true,strip_whitespace?:bool=true,casefold?:bool=true,allow_extra_fields?:bool=false}`。规则名沿用 exact_match/numeric_comparison/json_comparison；规则列表非空，权重有限且 >0，同名拒绝，门禁必需。`JudgeConfig={model_config_id,prompt_version_id,rubric:[{name,description,weight:decimal,required:bool}],rule_weight:decimal,judge_weight:decimal,pass_raw?:int=3}`。Rubric 名称唯一、至少一个必需维度、权重为正，pass_raw 范围 0–4，用于 Judge 的二分类信任评估。评分口径与验证见 [AI 评测](07-evaluation-design.md#judge-trust-center-p3)。

```json
{
  "dataset_version_id": "<uuid>",
  "targets": [{"model_config_id": "<uuid>", "prompt_version_id": null}],
  "evaluation_profile_id": "<uuid>",
  "repeat_count": 1,
  "budget": {"tokens": 30000, "cost": "1.00", "currency": "USD", "max_calls": 100},
  "concurrency": 2
}
```

`RunBudget={tokens?:int,cost?:decimal,currency?:string,max_calls?:int}`，省略字段由工作空间上限补齐。`RunStatus=queued|running|cancel_requested|succeeded|partial_failed|failed|cancelled`，`ItemStatus=queued|running|retry_wait|succeeded|failed|cancelled`。

`RunCreate` 从 P2-07 起支持 `baseline_run_id?:UUID`（同空间终态引用，用于定位，报告仍需显式指定两侧目标）、P2-08 `statistics?:{confidence:"0.95",resamples:int=2000,seed:int=0}`（resamples 1,000–10,000，seed uint32）、P4 `agent_contract_version_id?:UUID`。P2-08 前，targets 长度必须为 1，repeat_count 仅允许 1，超出返回 422 VALIDATION_ERROR。自 P2-08 起，targets 长度 1–5，配置 ID 互异，repeat_count 1–3。repeat_count 默认 1，prompt_version_id 可缺省或 null。concurrency 1–8 默认 2 并有效受限。budget 可省略或指定子字段，只能降低工作空间上限，金额 >0、最多八位小数，Token、调用次数为正，币种须与候选和 Judge 价格一致。Fake 独立展示，无真实费用。数据版本须已发布、未归档且与配置 kind 相容。全目标×样本×重复最多 1,000。Quick 用同一请求形态，最多一个目标、一次重复。

`Idempotency-Key` 1–128 个 ASCII 字母、数字、点、下划线、冒号或连字符。按 workspace、用户和键唯一；保留候选顺序及默认值的规范化摘要。同键同请求返回原 202 与 Location，须重验权限，已受理请求的配置可用性与预算不重验；异体 409 `IDEMPOTENCY_CONFLICT`。网络超时和 5xx 用原键重试，编辑后用新键。状态及取消见 [系统架构](03-architecture.md#执行与事实源)。

- `RunRow={id,status,dataset_version_id,evaluation_profile_id,total_items,created_at,finished_at:datetime|null}`。`RunDetail` 追加 `{counts,targets:TargetRow[],effective_budget:RunBudget,effective_concurrency:int,as_of,provisional,progress_seq:int,blocking_reason:string|null,agent_contract_version_id?:UUID|null（P4）}`；TargetRow 含 `target_id,model_config_id,prompt_version_id,is_fake:bool,counts,metrics,usage`。counts 固定 `queued,running,retry_wait,succeeded,failed,cancelled` 六项，总计等于 total_items。常规列表和 Overview 默认只含评测用途，不含校准 Run。
- `ItemRow={id,target_id,case_key,ordinal,repeat_no,status,final_score:decimal|null,error_code:string|null,evidence_count:int,rule_names:string[],hard_gate_failed:bool|null}`。ItemDetail 追加 `{input:JSON,expectation:JSON,output:JSON|null,output_sha256:string|null,provider_model:string|null,provider_request_ref:string|null,calls:CallUsage[],rule_score:decimal|null,judge_score:decimal|null（P3）,weight_coverage:decimal|null,evidence:object[],attempts:[{id,attempt_no,status,stage,error_code,started_at,ended_at}],usage,latency_ms:int|null}`，按数据权限脱敏。hard_gate_failed 取自规则证据，未评分为 null。正式关键违规由报告结合样本标签和政策计算。
- P2-04 的 `CallUsage={attempt_id:UUID,stage,call_no:int,pricing_version,currency,reserved_tokens:int,reserved_cost:decimal,input_tokens:int|null,output_tokens:int|null,total_tokens:int|null,input_cost:decimal|null,output_cost:decimal|null,cost_status:reserved|calculated|unknown,latency_ms:int|null,error_code:string|null,settled_at:datetime|null}`。仅 operator 详情返回，按 attempt_no、stage、call_no 排列，含未结算项。Fake 没有供应商用量行。Manifest 中每个目标附用于复算的币种、单价和价格版本。供应商未返回实际模型或允许留存的关联号时对应值为 null，禁止暴露原始请求头。
- Overview 的 `quality={mean_score:decimal|null,scored_count:int,eligible_count:int}`，候选/Judge 费用分列币种。`metrics` 的比例为 `{value:decimal|null,numerator:int,denominator:int}`，分位数为 `{value:int|null,sample_count:int,eligible_count:int}`。`usage` 按 stage/currency 聚合，含 `input_tokens,output_tokens,total_tokens:integer|null,cost:decimal|null,known_count,eligible_count,reserved_cost,unknown_count`，跨币种分列。空值不填零。
- SSE `event: progress`、`id: progress_seq`、`data: {run_id,status,total_items,counts,as_of}`，初次返回快照，重连只发送超出游标的最新快照。终态发送最后快照后结束。服务端 15 秒心跳；401/403/404 终止重连。指标与证据用 GET，流只承载运行进度。

## P3 规则门禁、复核与 Judge

P3-03a 先交付规则政策、报告与配对查询。首批拒绝 `require_trusted_judge=true`（422），未接入复核前有复核要求的通过项保持 review_required。P3-03b 接复核与 CI 令牌，P3-04 支持提升。P3-01 开放 Judge 配置，P3-02 才开放校准与可信 Judge 政策；缺校准不得回退为纯规则批准。

| 路由 | 输入／校验 | 响应与权限 |
| --- | --- | --- |
| GET /judge-calibrations、GET /judge-calibrations/{id} | 列表 Page、`profile_id?:UUID,status?:CalibrationStatus` | viewer 200 Page/Calibration，显示摘要与信任状态 |
| POST /judge-calibrations | `{source_run_id,source_target_id,evaluation_profile_id,cases:[{item_id,split:tune\|holdout}],thresholds:{min_holdout:int,min_agreement:decimal}}`；同源且冻结前去重 | admin 201 Calibration (draft) |
| GET /judge-calibrations/{id}/cases | Page，`split?:tune\|holdout` | operator 200 `Page<{id,source_run_item_id,split,labels_count,locked_labels:object\|null,judge_evidence:object\|null}>`；独立标注提交前隐藏他人标签 |
| POST /judge-calibrations/{id}/labels | `{case_id,label_kind?:annotation\|adjudication="annotation",decision:accept\|reject,dimensions:object,reason:string(1–1000)}`，草稿，维度严格校验 | operator 201 `{id,case_id,actor_id,created_at}`；仅 admin 可提交 adjudication，重复标注或冻结后 409 |
| POST /judge-calibrations/{id}:start | `{budget?:RunBudget}`；金标冻结，仅重跑 Judge | admin 202 `{id,status:queued,execution_run_id}`；重复返回原启动项，缺金标 422 |
| GET /release-gate-policies、POST /release-gate-policies | GET Page、`enabled?:bool`；POST `{policy_key,config:GatePolicy}` | viewer 200 Page，admin 201 `{id,policy_key,revision,config,disabled_at,created_at}` |
| POST /release-gate-policies/{policy_id}:disable | 无或 `{}` | admin 200 Policy，重复幂等 |
| GET /regression-reports、GET /regression-reports/{id} | 列表 Page，`status?,verdict?,candidate_run_id?` | viewer 200 Page/Report；`reports:read` Token 仅 GET 详情的决策字段 |
| POST /regression-reports | `{baseline_run_id,baseline_target_id,candidate_run_id,candidate_target_id,policy_id}`；均是终态且目标属于对应 Run | operator 202 `{id,status:queued}` 与 Location；源 Run 非终态返回 409 RUN_NOT_TERMINAL。同一有序目标对与 policy_id 重放原 202 和 Location，报告已排队或计算中也不重复创建 |
| GET /regression-reports/{id}/pairs | Page，`verdict_change?:regression\|improvement\|unchanged\|missing` | viewer 200 `Page<{case_key,repeat_no,baseline_item_id:UUID\|null,candidate_item_id:UUID\|null,score_delta:decimal\|null,verdict_change,reason_code}>`，敏感内容经详情授权 |
| POST /regression-reports/{id}/reviews | `{decision:approved\|rejected,reason:string(1–1000)}`；仅 ready 且 passed，非报告创建者且非候选提交者，违反独立性 403，状态不符 409 REPORT_NOT_REVIEWABLE | admin 201 `{id,actor_id,decision,created_at,effective_decision}`，不重写机器结论 |
| POST /runs/{run_id}/items/{item_id}:promote | `{dataset_version_id,case:{case_key,input,expectation,tags?}}`，已脱敏编辑、目标为同类草稿 | operator 201 `{promotion_id,dataset_item_id,dataset_version_id}`，同源同草稿重放 200，已发布或异体 409 |
| POST /workspace-api-tokens、DELETE /workspace-api-tokens/{id} | 创建 `{name:string(1–64),expires_in_days:int(1–30)}` | admin 201 `{id,token,scope:"reports:read",expires_at}`（仅创建时显示），撤销 204 |

建报告时校验同空间、合法目标和启用的政策。重放先验权限，按 Location 查询当前状态。浏览器按 policy_id 从 `GET /release-gate-policies` 匹配原修订，省略 enabled 时包含已停用修订，按游标取页，不用最新版本代替。跨空间/目标不属该 Run 为 404，同一目标自比 422。合法终态但口径不一致时报告仍为 ready，verdict=insufficient_evidence，reason_codes 指明原因，不能生成有效配对时 metrics 为 null、pairs 为空。关键样本缺失可定位时保留对应行。机器结论只在 ready 时存在，旧报告保留原政策和两侧 Manifest 摘要。

登记报告的受保护流程使用有权读取报告和两份 Manifest 的正式身份。核对报告两侧 Run/Target、数据、配置、摘要和政策，固定后才可交由 CI 检查。CI 不承担首次登记。

CI 使用独立 `reports:read` 令牌、空间头和受保护流程提供的报告 ID，仅 GET 详情。无效或撤销 401，无权限 403，空间不符 404。不信任 PR 提供的报告 ID，使用前核实[发布清单与独立复核](07-evaluation-design.md#p3-03b-独立复核和-ci)。令牌不可创建 Run、报告、复核或读取原文。只有受控绑定匹配且 `ready + passed + allowed` 才成功。

`Calibration={id,status:draft|queued|running|ready|error,trust_status:trusted|untrusted|insufficient_evidence|null,evaluation_profile_id,execution_run_id:UUID|null,gold_hash:string|null,metrics:object|null,created_at}`。`Report={id,status:queued|running|ready|error,verdict:passed|failed|insufficient_evidence|null,effective_decision:allowed|blocked|review_required,policy_id,baseline_run_id,baseline_target_id,candidate_run_id,candidate_target_id,metrics:GateMetrics|null,reason_codes:string[],review:ReviewSummary|null,created_at}`。`GateMetrics={paired_count:int,eligible_count:int,pair_coverage:decimal|null,quality_delta:decimal|null,p95_latency_ratio:decimal|null,critical_regressions:int,confidence_interval:{low:decimal,high:decimal}|null,judge_calibration_id:UUID|null}`；`ReviewSummary={id,actor_id,decision,reason,created_at}`；CI 详情仅 `{id,status,verdict,effective_decision,policy_id,reason_codes}`。报告证据按样本配对与 policy_id 持久化；证据不足不返回资源不存在。`GatePolicy={min_pair_coverage:decimal,min_pairs:int,min_quality_delta:decimal,max_p95_latency_ratio:decimal,critical_tags:string[],require_independent_review:bool,require_trusted_judge:bool,judge_calibration_id?:UUID}`。范围见 [发布门禁设计](07-evaluation-design.md#evidence-based-release-gate-p3)。

`judge_calibration_id` 仅在 P3-02 启用。要求可信 Judge 的政策必须指定同空间已冻结的校准 ID，缺字段 422，跨空间 404。纯规则政策禁止传该字段。生成报告时若校准不可用、版本错配或不可信，机器结论为 `insufficient_evidence`。含 Judge 的评分不能借纯规则政策绕开校准。更换校准需新政策修订和新报告。

校准来源须为已终止 Run 的同一目标，1–1,000 个互异且有候选工件的样本（同案例仅采用 repeat_no=1）。标注的 dimensions 键来自冻结 Rubric，值为 0–4 整数。校准阈值 min_holdout 范围 1–1,000、min_agreement 范围 [0,1]，指标含有效 holdout 数、同意率、混淆计数与分组覆盖。

GatePolicy 的 min_pair_coverage 范围 [0,1]、min_pairs 1–1,000、min_quality_delta 范围 [−1,1]、max_p95_latency_ratio >0。critical_tags 最多 20 个，各 1–64 字符，去重后按精确标签匹配。非空列表中任一指定标签无样本或无适用硬规则时，报告为 insufficient_evidence。

## P4 Agent

| 路由 | 输入／校验 | 响应与权限 |
| --- | --- | --- |
| GET /agent-contracts、POST /agent-contracts | GET Page、`enabled?:bool`；POST `{contract_key,graph_ref,tool_registry_version,config:AgentContractSpec}`；只收注册引用 | viewer 200 Page，admin 201 `{id,contract_key,revision,checksum,config,created_at,disabled_at}` |
| POST /agent-contracts/{id}:disable | 无或 `{}` | admin 200 Contract，保留历史 |
| GET /runs/{run_id}/items/{item_id}/trace | Page，`attempt_no?:int≥1`，默认有效候选工件尝试 | operator 200 `Page<{ordinal,tool_name,args_summary,output_summary:object\|null,status,latency_ms,error_code}>` |
| POST /runs（扩展） | `agent_contract_version_id` 在 Agent 模式必填，运行版本必须匹配 | 同 P2 202；Result 增加 `task_completed:bool\|null,contract_violations:string[]` |

## 错误与状态验收

| HTTP | 常见错误码／策略 |
| --- | --- |
| 400 | INVALID_CURSOR、INVALID_IDEMPOTENCY_KEY |
| 401 / 403 / 404 | AUTH_REQUIRED、INVALID_CREDENTIALS、INVALID_TOKEN / FORBIDDEN、CSRF_INVALID / RESOURCE_NOT_FOUND |
| 409 | DATASET_NAME_CONFLICT、DATASET_ARCHIVED、VERSION_IMMUTABLE、CONFIG_DISABLED、IDEMPOTENCY_CONFLICT、RUN_TERMINAL、RUN_NOT_TERMINAL、RUN_NOT_COMPARABLE、REPORT_NOT_REVIEWABLE、LAST_ADMIN、CALIBRATION_LOCKED、LABEL_CONFLICT、PROMOTION_CONFLICT |
| 413 / 415 | PAYLOAD_TOO_LARGE / UNSUPPORTED_MEDIA_TYPE |
| 422 | VALIDATION_ERROR、DATASET_IMPORT_INVALID、DATASET_VERSION_EMPTY、ENDPOINT_NOT_ALLOWED、CONFIG_KIND_MISMATCH、RUN_LIMIT_EXCEEDED、RUN_BUDGET_INVALID、INVALID_CALIBRATION_DATA |
| 429 / 503 / 504 | RATE_LIMITED 带 Retry-After / SERVICE_NOT_READY、DATABASE_UNAVAILABLE / GATEWAY_TIMEOUT；带幂等键的请求可安全重试 |

Worker 的 PROVIDER_TIMEOUT、RUN_BUDGET_EXCEEDED 等是 Item 结果错误码，GET 仍返回 200。Report 的 `blocked` 默认涵盖未就绪、报错、机器失败、证据不足及人工拒绝。OpenAPI、错误示例、每个页面的实端依赖与 P1–P4 验收逐阶段交付。
