# 12 产品体验与可视化

**v1.1 路线细化，待人工审查。** 沿用 **Simple by Default. Powerful When Needed.** P1-03 工作台已有分支实现，待验收合并。其余页面为目标体验。浏览器路由与 [API 契约](05-api-design.md) 分列，业务 API 使用 `/api/v1` 前缀。

## 导航与首次流程

首个目标是让 operator 在已配置的工作空间用真实模型完成一次小样本评测，再判断改动影响了哪些案例。下表按交付顺序解锁入口。五个导航是完整布局，未启用的页面不显示，也不发数据请求。

| 交付节点 | 进入工作空间后 | 用户可验证的结果 |
| --- | --- | --- |
| P1-03 | 进入 Datasets | 校验、导入并发布 JSONL，看到版本号、样本数和 checksum |
| P2-05 / P2-06 | 进入 Evaluation Runs，空态突出“开始首次评测” | 先用 stub 验证交互，另在获批真实端点上完成 Quick，从样本查回输出、评分依据和调用记录 |
| P2-07 | 从候选运行进入“与基线比较” | 对齐两次运行，看到退化、改善、缺失和执行错误，可返回原位置 |
| P3-03a / P3-03b | 从比较页生成报告，在 Quality Reports 复查 | 依据版本化政策判断能否发布，独立复核与 CI 读取同一份报告 |
| P3-04 | 从失败侧栏进入“加入回归集” | 确认脱敏内容后写入草稿，发布新版本并重跑两侧，保留原报告 |

| 一级导航 | 内部页面 |
| --- | --- |
| Overview | Dashboard 与首次评测入口 |
| Datasets | 数据集、版本、JSONL 工作台 |
| Evaluation Runs | 运行列表、Quick、Advanced、运行详情、并排对比、失败检查和 Trace |
| Quality Reports | Judge Trust Center、Release Gate Report |
| Settings | 模型、凭据元数据、成员、Profile/Prompt、政策与 Agent 契约配置 |

**Quick 路径为数据集 → 模型 → 模板 → 检查并启动 → Run Detail。** 管理员先通过受控主机和配置 API 准备真实模型、价格、预算和规则模板（P2-01 起）。首次用户可选择已发布版本，也可用[合成 JSONL 样例](07-evaluation-design.md#首次评测场景) 从向导进入导入预览，发布后返回原草稿。首访试验从进入已配置空间计时，到启动并找到结果入口为止，另记供应商等待及查看真实结果的时间。目标与验收见 [需求](01-requirements.md) 和 [测试计划](06-test-plan.md)。

工作空间选择器、账号和退出放在顶栏。登录、恢复、选空间和退出使用 `POST /auth/login`、`GET /auth/session`、`GET /workspaces` 与 `POST /auth/logout`。无成员关系时提示联系管理员。空间请求携带 `X-Workspace-ID`，按契约使用 Session、同源和 CSRF 校验。切换空间取消请求与订阅，忽略迟到响应，清除旧空间草稿、游标及详情。P1-05 的成员维护对接 `GET /workspace-members`、`PUT /workspace-members/{user_id}`、`DELETE /workspace-members/{user_id}`，仅 admin 可见。

## 1. Overview Dashboard · P2-08

`/overview`。启用后作为空间首页，首屏提供 Quick、最近运行和异常入口。时间切换 7/30/90 天，展示执行状态分布、运行计数、分币种用量、质量趋势、最近 5 条运行和待配置入口。API `GET /overview`、`GET /runs`。Loading 保留卡片尺寸，独立加载图表。Empty 显示“创建数据集”“启动首个评测”，数值无证据时显示“—”。Error 保留授权范围内最近成功结果与 as_of，提供重试。viewer 可读，operator 可评测。

## 2. Dataset Management · P1-03 / P1-05

`/datasets`。P1-03 分支用列表、版本侧栏和上传区完成创建、校验、导入与发布。API `GET/POST /datasets`、`GET/POST /datasets/{dataset_id}/versions`、对应 `items:import?dry_run=true`、确认后 `items:import?dry_run=false` 和 `:publish`。校验显示通过行数或错误行号与字段，文件变更须重验。发布前确认草稿项数，发布后展示不可变版本并可带回 Quick（P2-05）。P1-05 补齐 `GET /datasets/{dataset_id}/versions/{version_id}/items` 历史原文分页和 `:archive` 管理入口。

Loading 分区骨架与上传状态。Empty 区分没有数据集、没有版本和空草稿。Error 导入失败保留文件与错误位置，归档、并发发布冲突重新读版本。viewer 看元数据，operator 看原文、发布和归档。

## 3. Model Configuration · P1-05 管理页 / P2-01 真实配置契约

`/settings/models`。管理员按适配器选择注册 Endpoint 与凭据 ID，设置模型参数、创建 revision 或禁用；管理员可查看凭据元数据并获得主机轮换指引。组件为 enabled 过滤、版本表、结构化编辑抽屉、禁用确认；详情显示修订号与是否 Fake。API `GET/POST /model-configs`、`POST /model-configs/{config_id}:disable`、`GET /model-credentials`、`GET /provider-endpoints`。Loading 阻止在初值缺失时误提交。Empty 提供 Fake 演示和接入真实模型路径。Error 显示 `ENDPOINT_NOT_ALLOWED` 或字段错误并保留表单。viewer 看配置摘要，仅 admin 维护配置；无密钥输入框。

## 4. Quick Evaluation Wizard · P2-05 / P2-06

`/runs/new`。四步表单只收集三个选择，最后一步确认费用与执行条件。operator 可提交，viewer 仅浏览公开模板摘要。

1. `GET /datasets` 和 `GET /datasets/{dataset_id}/versions` 只允许选未归档数据集的已发布版本。无版本时进入导入流程。
2. `GET /model-configs` 选择一个启用的模型版本。`provider="fake"` 专标“Fake 演示”，受控真实配置提示外发与预算。离线 stub 环境须显著标记，执行后按目标快照核对。缺少真实配置时提示联系管理员，无自动回退。
3. `GET /evaluation-profiles` 选择可用规则模板，显示规则名、默认 Prompt 版本及所需期望。无匹配模板时提示修正数据或联系管理员。
4. 以一次重复的 `RunCreate` 请求 `POST /runs:estimate`，展示样本数、首轮 Token／调用次数／费用上界、币种和有效预算。说明估算不含重试且不预留费用。修改选择后重新估算，估算失败禁用提交。点击“开始评测”后携带 `Idempotency-Key` 调用 `POST /runs`，202 后进入 `/runs/{run_id}`，状态显示“已受理”。

Loading 下拉独立拉取，提交中禁用重复点击。Error 保留草稿，网络超时或 5xx 重用原请求和原幂等键，修改请求后换键。禁止将受理成功、Fake 输出或预算估算标记为真实评测完成。

## 5. Advanced Evaluation · P2-08 起

`/runs/new?mode=advanced`。在同一草稿按需添加目标和 Prompt 版本、Repeat Count、Token/费用／调用次数预算及并发。统计和基线选择随对应契约开放，P3-01 起支持 Judge/Rubric，P4 展开 Agent Contract。切回 Quick 前提示多选字段将被舍弃，草稿在浏览器会话内按空间隔离。组件为折叠分组、候选列表、修改影响提示、预算校验和提交摘要。API 复用 Quick，另有 `GET/POST /prompt-versions`、`GET /runs`、`GET /agent-contracts`，Profile 编辑使用 `POST /evaluation-profiles` 且仅管理员。Loading 未启用的能力不拉取。Empty 给出缺配置所需的下一步。Error 点击跳转失败字段并保留草稿，禁用配置提示换用新版。operator 提交，admin 发布配置。

## 6. Run Detail · P2-04 读取 / P2-05 页面 / P2-08 SSE

`/runs/{run_id}`，列表在 `/runs`。先显示执行进度、评分覆盖和真实／Fake 标识，再看候选指标、用量、可分页的样本表和按需详情。按 target、状态和错误筛选，支持下载 Manifest。API `GET /runs`、`GET /runs/{run_id}`、`GET /runs/{run_id}/items`、`GET /runs/{run_id}/manifest`、`POST /runs/{run_id}:cancel`。viewer 读进度、指标和脱敏摘要，operator 可取消和读样本详情。

- 首版每 5 秒轮询详情，避免并发轮询，按进度刷新当前页。取消申请后继续显示处理中，收到终态回查最终摘要和样本后停止。统计仍为 provisional 时有限重查并提供手动刷新。离页、切换空间或失去授权即停止。P2-08 才接入 `GET /runs/{run_id}/events`，断流时回查并降级轮询。
- Loading 先头部后表，保留布局。Empty 分开排队尚无结果和无匹配项。Error 显示最近刷新时间、重试入口和 Request ID，404 返回列表，样本页按块重试。得分 0 展示规则未命中，技术失败显示原因且分数为“—”，未知费用显示“未知”。
- P2-06 验收用获批真实模型对 10 条合成售后工单做分类，单目标、一次重复、`exact_match`。检查使用的版本、样本去向、模型实际输出、评分证据和费用覆盖。小样本只验证真实流程，无法据此宣称发布安全。

## 7. Side-by-side Comparison · P2-07 起

`/runs/{run_id}/compare` 以候选 Run 为入口。先验证真实模型或 Prompt 改动对同一批样本的影响，比较页只提供诊断。

1. 从一次已完成的 Quick 选择“复用配置”，保留数据版本和评分模板，仅替换模型或已冻结的 Prompt（`GET /prompt-versions`）。重新估算，由用户确认后以新键提交。也可从 `GET /runs` 选取两次已有终态运行，显式确认基线和候选。
2. `GET /runs/{run_id}/comparison` 传 `baseline_run_id`、`baseline_target_id`、`candidate_target_id`。按 `case_key × repeat_no` 对齐，左列基线、右列候选。分差为候选减基线，缺失或技术失败单独标示，同时展示两侧状态、分数与 `hard_gate_failed`。缺一侧有效分时不计算分差，比较页不判定政策违规。点击单元格用所属 Run 的 `GET /runs/{run_id}/items/{item_id}` 取证。P2-08 多目标场景沿用同 Run 的 `target_ids` 模式。
3. P3-03a 提供“生成发布报告”，带入两侧 Run 和 Target，要求用户核对评测前固定的政策版本。口径不符返回 409 `RUN_NOT_COMPARABLE` 时列出需核对的数据、评分和重复设置，引导以相同口径重跑。若通过报告页记录该组合，展示服务端的证据不足原因。

组件为固定样本列、可横向滚动的目标表、状态筛选和双列证据侧栏。Loading 保留行数占位。Empty 区分未完成、没有候选差异和不可配对。Error 对无权资源只提示不可访问。viewer 看摘要，operator 查看输出与证据并可发起重跑。

## 8. Failed Case Inspector · P2-05 / P2-07 / P3-04

Run Detail 或 Comparison 内侧栏，URL 保留 `?item=<uuid>`，可深链。用户先看失败类别、规则名、分数及证据数量，再打开齐显输入、期望、输出的侧栏，查看尝试、计费和证据位置；P3 支持脱敏编辑、新草稿及来源回链。组件含行内折叠、Tabs、证据定位、前一／后一失败样本、P3 提升确认。API `GET /runs/{run_id}/items`、`GET /runs/{run_id}/items/{item_id}`、`POST /runs/{run_id}/items/{item_id}:promote`，P4 Trace 独立加载。Loading 行内摘要即时，侧栏局部骨架。Empty 区分无失败、无证据及已过期。Error 详情失败不关闭列表，重试只重取本项。viewer 只看行内摘要，operator 查详情和提升。

行内展开默认一条，使用固定高度摘要区域，避免虚拟滚动跳动。打开侧栏保持列表筛选、分页、滚动锚点和触发元素。桌面侧栏约 480–640 px，窄屏可全宽，焦点进入侧栏，Esc 关闭并回到原按钮。URL 不存敏感字段。模型文本不直接渲染 HTML。键盘、触控均能打开摘要和详情。

P3-04 “加入回归集”要求选择同空间、同类草稿，检查脱敏后的输入、正确期望、标签和 case_key。预览确认后才写入，重复提交显示原目标，冲突保留编辑内容。成功页提供来源链接和“查看草稿”。扩充原回归集时提示先在新草稿导入原集合，再用新 case_key 添加变体。发布需另行确认，新版本 checksum 改变后提示在新版本上分别重跑基线和候选，再生成新报告。旧报告和旧版本保持原样，审批不继承。

## 9. Agent Trace Viewer · P4

Failed Case Inspector 的 Trace 标签。优先展示只读夹具中的业务终态断言、实际可核验结果及证据来源。缺少终态证据标为无法验证，禁止从模型自述推定成功。再查看有效尝试或其他尝试、展开调用、跳转首个契约差异和参数位置。组件为按 ordinal 的时间线、期望／实际路径提示、耗时、受控参数摘要与契约版本链接。API `GET /runs/{run_id}/items/{item_id}/trace`、`GET /agent-contracts`、Run/Item 详情。Loading 单独按页加载。Empty 区分 LLM、未产生轨迹、轨迹过期。Error 显示尝试不存在、证据不完整或访问限制。operator 查看，viewer 只见是否完成等摘要。

## 10. Judge Trust Center · P3-02

`/quality/judges`。用户看模型、Prompt、Rubric 和有效校准，检查支持量、盲验覆盖、混淆矩阵和分歧。管理员建草稿、选冻结案例并启动校准，在新政策中明确绑定校准 ID，operator 独立标注和查看详情。API `GET/POST /judge-calibrations`、`GET /judge-calibrations/{id}`、`GET /judge-calibrations/{id}/cases`、`POST /judge-calibrations/{id}/labels`、`POST /judge-calibrations/{id}:start`。Loading 摘要优先；Empty 说明需先有持久候选和金标；Error 区分失败、证据不足和信任阈值未达，并显示安全诊断。viewer 读摘要，operator 标注，admin 冻结和裁决，独立标注前隐藏对方标签。

## 11. Release Gate Report · P3-03a / P3-03b

`/quality/releases` 与 `/quality/releases/{id}`。P3-03a 先用确定性规则生成报告，无需等待 Judge。先由 admin 创建政策修订，发布负责人在候选执行前固定变更、基线与政策。operator 核对后提交报告。报告页按 policy_id 取历史修订，禁用的旧政策仍可查。API `GET/POST /release-gate-policies`、`POST /release-gate-policies/{policy_id}:disable`、`GET/POST /regression-reports`、`GET /regression-reports/{id}` 和 `GET /regression-reports/{id}/pairs`。首屏并列展示机器结论、有效发布决定和原因，再展示政策阈值、实际值、有效配对数／应配对数、关键退化及逐项证据。成本回链至两侧 Run。viewer 可读摘要，operator 可查看授权样本。

| 页面状态 | 下一步 |
| --- | --- |
| `queued` / `running` | 显示生成进度，无放行操作。无终态候选时先完成两侧运行 |
| `error` | 显示安全原因、Request ID 与重查入口，禁止放行 |
| `ready` + `insufficient_evidence` | 标明不可比、缺失或样本不足，引导补齐证据并重跑 |
| `ready` + `failed` | 优先展示违反政策的样本，点击打开失败侧栏。即使均分提高，关键退化仍须处理 |
| `ready` + `passed` | 单独显示 `effective_decision`，待复核或已拒绝均禁止放行 |

P3-03b 接入 `POST /regression-reports/{id}/reviews`。按政策由独立 admin 复核，必须填写理由。提交后重读服务端决定，保留机器结论，人工不能覆盖失败或证据不足。登记人员核对两侧版本与 Manifest 后，CI 仅见最小决策字段，核对受控清单中的工作空间、报告与政策后仅接受 `ready + passed + allowed`。页面不触发实际部署。

## 全局状态规范

异步加载用有意义的局部骨架和读屏状态，避免大面积闪烁。空态用下一步动作，真实缺失显示“—”和原因。错误支持局部重试，包含 Request ID；凭据和内部异常不可展示。图表颜色之外提供文字与表格替代，筛选、表格、抽屉与回退支持键盘。前端权限决定入口展示，服务端作最终判定。性能目标与验证见 [测试计划](06-test-plan.md#性能预算与测量)。
