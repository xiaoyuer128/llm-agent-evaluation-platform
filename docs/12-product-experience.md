# 12 产品体验与可视化

**v1.0 设计。** 原则为 **Simple by Default. Powerful When Needed.** 先给可继续的动作，再渐进展示证据和配置。路径为浏览器路由；接口均为 [API 契约](05-api-design.md) 内路径，业务 API 前缀为 `/api/v1`。

## 导航与首次流程

| 一级导航 | 内部页面 |
| --- | --- |
| Overview | Dashboard 与首次评测入口 |
| Datasets | 数据集、版本、JSONL 工作台 |
| Evaluation Runs | 运行列表、Quick、Advanced、运行详情、并排对比、失败检查和 Trace |
| Quality Reports | Judge Trust Center、Release Gate Report |
| Settings | 模型、凭据元数据、成员、Profile/Prompt、政策与 Agent 契约配置 |

工作空间选择器、账号和退出放在顶栏。首个 Quick 路径为 **数据集 → 模型 → 模板 → 检查并启动 → Run Detail**。可从已发布样本开始，也可下载仓库计划提供的小样本 JSONL，从向导进导入预览或数据集页发布后返回原草稿。默认单模型、一次重复，必须显示真模型或 Fake；无可用真实配置时提供 Setup 指引。Advanced 在同一草稿上展开，切回 Quick 前提示多选字段将被舍弃，未提交内容保存在浏览器会话内并按 workspace 隔离。

登录、会话、空间切换使用 `POST /auth/login`、`GET /auth/session`、`GET /workspaces` 与 `POST /auth/logout`。Settings 成员维护对接 `GET /workspace-members`、`PUT /workspace-members/{user_id}`、`DELETE /workspace-members/{user_id}`，仅 admin 可见。切换空间会取消旧请求并清除旧空间的详情缓存。

## 1. Overview Dashboard · P1 壳 / P2 指标

`/overview`。让用户找到第一步和最近的问题。时间切换 7/30/90 天、启动 Quick、进入最近运行。组件为成功／失败分布、运行计数、用量及币种、趋势、5 条最近运行和待配置入口。API `GET /overview`、`GET /runs`。Loading 保留卡片尺寸，独立加载图表。Empty 显示“创建数据集”“启动首个评测”，数值无证据时显示“—”。Error 保留授权范围内最近成功结果与 as_of，提供重试。viewer 可读，operator 可评测，P1 只呈现可用模块。

## 2. Dataset Management · P1

`/datasets`。创建数据集、查看版本、预览并导入 JSONL、发布和归档。组件为可筛选列表、版本侧栏、拖放上传、dry-run 错误表和发布确认；预览显示行号和字段，历史版本可选。API `GET/POST /datasets`、`GET/POST /datasets/{dataset_id}/versions`、`GET /datasets/{dataset_id}/versions/{version_id}/items`、对应 `items:import`、`:publish` 与 `:archive`。Loading 分区骨架与上传状态。Empty 区分没有数据集、没有版本和空草稿。Error 导入失败保留文件与错误位置，归档、并发发布冲突重新读版本。viewer 看元数据，operator 看原文、发布和归档。

## 3. Model Configuration · P1 Fake / P2 真实配置

`/settings/models`。管理员按适配器选择注册 Endpoint 与凭据 ID，设置模型参数、创建 revision 或禁用；管理员可查看凭据元数据并获得主机轮换指引。组件为 enabled 过滤、版本表、结构化编辑抽屉、禁用确认；详情显示修订号与是否 Fake。API `GET/POST /model-configs`、`POST /model-configs/{config_id}:disable`、`GET /model-credentials`、`GET /provider-endpoints`。Loading 阻止在初值缺失时误提交。Empty 提供 Fake 演示和接入真实模型路径。Error 显示 `ENDPOINT_NOT_ALLOWED` 或字段错误并保留表单。viewer 看配置摘要，仅 admin 维护配置；无密钥输入框。

## 4. Quick Evaluation Wizard · P2

`/runs/new`。选择已发布版本、单模型、可用规则模板，最终展示样本数、估算、预算和执行条件。组件为四步表单、短说明、文件预览、摘要和明确的“开始评测”。API `GET /datasets`、`GET /datasets/{dataset_id}/versions`、`GET /model-configs`、`GET /evaluation-profiles`、`POST /runs`，上传复用 Dataset Management。Loading 下拉独立拉取，提交只允许一次，显示提交中。Empty 显示无发布版本／无模型／无模板的定向引导。Error 保留草稿；网络超时重用原幂等键，修改请求新键。operator 可提交，viewer 可浏览公开模板摘要。202 后跳转 `/runs/{run_id}`。

## 5. Advanced Evaluation · P2–P4

`/runs/new?mode=advanced`。在同一草稿按需添加目标和 Prompt 版本、Repeat Count、Token/费用／调用次数预算及并发。P3 展开 Judge/Rubric、统计和基线选择，P4 展开 Agent Contract。组件为折叠分组、候选列表、修改影响提示、预算校验和提交摘要。API 复用 Quick，另有 `GET/POST /prompt-versions`、`GET /runs`、`GET /agent-contracts`，Profile 编辑使用 `POST /evaluation-profiles` 且仅管理员。Loading 未启用的能力不拉取。Empty 给出缺配置所需的下一步。Error 点击跳转失败字段并保留草稿，禁用配置提示换用新版。operator 提交，admin 发布配置。

## 6. Run Detail · P2

`/runs/{run_id}`；列表在 `/runs`。用户查看排队、执行中、终态或取消，按 target、状态和错误筛样本，下载 Manifest，打开对比。组件为运行摘要、进度、候选指标、可虚拟化表格、行内展开和按需详情。API `GET /runs`、`GET /runs/{run_id}`、`GET /runs/{run_id}/events`、`GET /runs/{run_id}/items`、`GET /runs/{run_id}/manifest`、`POST /runs/{run_id}:cancel`。Loading 先头部后表，保留布局。Empty 分开排队尚无结果和无匹配项。Error SSE 断开显示“刷新中”及最近时间，自动回查；404 返运行列表；样本页按块重试。viewer 读进度、指标和脱敏摘要，operator 可取消和读样本详情。

## 7. Side-by-side Comparison · P2 / P3

`/runs/{run_id}/compare`。同 Run 选择 2–5 目标，P3 从报告查看跨 Run 终态基线。固定 case_key、repeat_no 对齐，显示分数差值、缺失、执行失败和延迟覆盖。组件为粘性样本列、可横向滚动目标表、双列侧栏、异常筛选和可对照证据。API `GET /runs/{run_id}/comparison`、`GET /runs/{run_id}/items/{item_id}`、P3 `GET /regression-reports/{id}/pairs`。Loading 保留行数占位。Empty 区分未完成、没有候选差异和不可配对。Error 显示权限、资源用途或筛选原因并保持选中目标。viewer 看摘要，operator 查看输出与证据。

## 8. Failed Case Inspector · P2 / P3

Run Detail 或 Comparison 内侧栏，URL 保留 `?item=<uuid>`，可深链。用户先看失败类别、规则名、分数及证据数量，再打开齐显输入、期望、输出的侧栏，查看尝试、计费和证据位置；P3 支持脱敏编辑、新草稿及来源回链。组件含行内折叠、Tabs、证据定位、前一／后一失败样本、P3 提升确认。API `GET /runs/{run_id}/items`、`GET /runs/{run_id}/items/{item_id}`、`POST /runs/{run_id}/items/{item_id}:promote`，P4 Trace 独立加载。Loading 行内摘要即时，侧栏局部骨架。Empty 区分无失败、无证据及已过期。Error 详情失败不关闭列表，重试只重取本项。viewer 只看行内摘要，operator 查详情和提升。

行内展开默认一条，使用固定高度摘要区域，避免虚拟滚动跳动。打开侧栏保持列表筛选、分页、滚动锚点和触发元素。桌面侧栏约 480–640 px，窄屏可全宽，焦点进入侧栏，Esc 关闭并回到原按钮。URL 不存敏感字段。模型文本不直接渲染 HTML。键盘、触控均能打开摘要和详情。

## 9. Agent Trace Viewer · P4

Failed Case Inspector 的 Trace 标签。查看有效尝试或其他尝试、展开调用、跳转首个契约差异和参数位置。组件为按 ordinal 的时间线、期望／实际路径提示、耗时、受控参数摘要与契约版本链接。API `GET /runs/{run_id}/items/{item_id}/trace`、`GET /agent-contracts`、Run/Item 详情。Loading 单独按页加载。Empty 区分 LLM、未产生轨迹、轨迹过期。Error 显示尝试不存在、证据不完整或访问限制。operator 查看，viewer 只见是否完成等摘要。

## 10. Judge Trust Center · P3

`/quality/judges`。用户看模型、Prompt、Rubric 和有效校准，检查支持量、盲验覆盖、混淆矩阵和分歧。管理员建草稿、选冻结案例并启动校准，operator 独立标注和查看详情。API `GET/POST /judge-calibrations`、`GET /judge-calibrations/{id}`、`GET /judge-calibrations/{id}/cases`、`POST /judge-calibrations/{id}/labels`、`POST /judge-calibrations/{id}:start`。Loading 摘要优先；Empty 说明需先有持久候选和金标；Error 区分失败、证据不足和信任阈值未达，并显示安全诊断。viewer 读摘要，operator 标注，admin 冻结和裁决，独立标注前隐藏对方标签。

## 11. Release Gate Report · P3

`/quality/releases` 与 `/quality/releases/{id}`。选择基线、候选、政策生成报告，检查机器三态、实际放行状态、阈值、覆盖率、成本与样本证据。组件为结论和原因表、变更分布、回链、复核记录及批准／拒绝理由。API `GET/POST /regression-reports`、`GET /regression-reports/{id}`、`GET /regression-reports/{id}/pairs`、`POST /regression-reports/{id}/reviews`、`GET /release-gate-policies`。Loading 异步报告先显示状态。Empty 无终态配对时引导完成可比较运行。Error 失败报告展示 Request ID；证据不足按就绪报告显示原因及下一步。viewer 阅读，operator 创建和打开授权证据，admin 按政策复核；CI 只见最小决策字段。

## 全局状态规范

异步加载用有意义的局部骨架和读屏状态，避免大面积闪烁。空态用下一步动作，真实缺失显示“—”和原因。错误支持局部重试，包含 Request ID；凭据和内部异常不可展示。图表颜色之外提供文字与表格替代，筛选、表格、抽屉与回退支持键盘。前端权限决定入口展示，服务端作最终判定。性能目标与验证见 [测试计划](06-test-plan.md#性能预算与测量)。
