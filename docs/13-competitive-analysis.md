# 13 竞品研究

**P0 调研 · 2026-12-01。** 以官方文档、产品页、仓库许可证及公开界面示意为证据。对照各产品的典型路径与机制。没有在相同环境部署运行，没有实测首页速度、P95、吞吐、资源消耗或实际操作耗时。凡版本归属、商业功能或行为无直接官方证据均标“未知”，不从演示图推断性能。

## 能力矩阵

| 产品 | 定位与用户典型路径 | 首页／Dashboard | 数据集、评测配置与对比 | Trace 与人工评测 |
| --- | --- | --- | --- | --- |
| Langfuse | LLM 应用可观测、Prompt 管理与评测。接入 Trace → 组织数据集 → SDK/UI 运行实验 → 选基线看回归 | 项目及自定义 Dashboard，实验比较先读汇总再查样本；部署后的默认首屏未知 | 数据版本可固定，选择 Prompt/模型/评分器，支持 LLM Judge，支持按运行对比和差异回链 | Trace/Observation/Session 下钻和人工标注队列，文档明确人机一致性与校准入口。[实验比较](https://langfuse.com/docs/evaluation/experiments/compare-experiments) · [人工队列](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues) · [功能说明](https://langfuse.com/pricing-self-host) |
| Opik | Trace、LLM 评测和提示优化。接入项目 → 从 Trace/SDK/UI 建集 → 配指标跑实验 → 比较 | 项目 Overview、跨项目 Dashboard、实验 Insights 和 Leaderboards | 项目数据集可链接实验使用的版本。测试集、规则与 Judge 可配置，实验并排与指标图支持筛选 | Trace、span、thread 查看；Annotation Queues 提供领域专家标注，Cloud 额外提供 Ollie 编辑工作流。[概览](https://www.comet.com/docs/opik/evaluation/overview/) · [数据集](https://www.comet.com/docs/opik/evaluation/advanced/manage_datasets) · [Dashboard](https://www.comet.com/docs/opik/tracing/dashboards/dashboards) · [标注](https://www.comet.com/docs/opik/evaluation/annotation_queues) |
| Arize Phoenix | 面向 Agent 开发的 Trace 与实验。OTel 观测 → 标注 → 从 span 建集 → 实验 → 评估 | 项目 Tracing、Prompt UI 与实验视图；可定制业务 Dashboard 的 Phoenix 自托管边界未知 | 数据行写入产生版本，可固定版本。Prompt UI 可试多个变体并保存实验，代码/模型评分可附评估；专用比较页面的版本边界未知 | 显示 span、工具调用与结果；人工/模型标注可带入数据集。勿将 Arize AX 的 UI 归给 Phoenix。[产品流程](https://arize.com/phoenix) · [数据集](https://arize.com/docs/phoenix/learn/datasets-and-experiments/datasets-concepts) · [Prompt UI](https://arize.com/docs/phoenix/prompt-engineering/quickstart-prompts/quickstart-prompts-ui) · [标注](https://arize.com/docs/phoenix/tracing/concepts-tracing/concepts-annotations) |
| Promptfoo | 开发者 CLI/CI 和测试。声明 prompts/providers/tests/assertions → 执行 eval → 本地查看器或 CI | Web Viewer 以结果矩阵为主，历史、过滤和差异比较用于调试；开源团队 Dashboard 边界未知 | 文件式测试输入与断言，规则与模型评分，比较运行和单元格差异；长期 UI 资产生命周期未知 | 官方支持评测 Trace、JSON 导出；开源人工队列或审批流程未知。[配置](https://www.promptfoo.dev/docs/configuration/reference/) · [Web Viewer](https://www.promptfoo.dev/docs/usage/web-ui/) · [Tracing](https://www.promptfoo.dev/docs/tracing/) · [CI](https://www.promptfoo.dev/docs/integrations/ci-cd/) |
| DeepEval | Python/pytest 评测库。加载 goldens → 定义 test case/metrics → 本地或 CI 执行 → 可选将结果发到 Confident AI | 开源有终端结果和 TUI Trace；Confident AI 提供评测与部署观察的 Web 产品 | 支持 JSON/JSONL/CSV/Hugging Face 输入，golden 与模型输出分离。库产出测试运行结果；开源专门跨运行比较 Dashboard 未知 | DeepEval 有 instrumented Trace；Confident AI 的标注历史、队列、对齐矩阵属托管工作流，不能视为库自带。[数据集](https://deepeval.com/docs/evaluation-datasets) · [CLI 与 TUI](https://deepeval.com/docs/command-line-interface) · [Confident AI](https://www.confident-ai.com/docs) · [人工对齐](https://www.confident-ai.com/docs/human-in-the-loop/eval-alignment) |
| Inspect AI | 可组合模型/Agent 评测框架。Python 配置 Task/Dataset/Agent/Tools/Scorers → CLI → 日志 → View/DataFrame | Inspect View 监控运行并查看样本、分数、历史；通用团队工作台未知 | 代码或文件定义数据、评分器和重复次数。日志保留 Git、模型和配置，程序对比支持 DataFrame；专门团队比较工作流未知 | 消息、工具和评分时间线；Human Agent 基线和工具审批已公开，人工标注队列未知。[框架](https://inspect.aisi.org.uk/) · [Log Viewer](https://inspect.aisi.org.uk/log-viewer.html) · [DataFrame](https://inspect.aisi.org.uk/dataframe.html) · [Human Agent](https://inspect.aisi.org.uk/human-agent.html) · [审批](https://inspect.aisi.org.uk/approval.html) |
| MLflow | ML/GenAI 实验追踪与评估。连接 Tracking Server → 跟踪 Trace → 固定数据和 scorers → Evaluation UI 对比 | Experiment/Evaluation UI 汇总可下钻，支持版本并排；部署后的默认首屏未知 | Evaluation Dataset、Prompt Registry、内置与自定义 Judge/Scorer，逐记录比较模型、Prompt 或代码版本 | OSS UI 对 Trace 加人工反馈；Databricks Managed 提供 Review App 和专家 labeling sessions。[评测 UI](https://mlflow.org/genai/evaluations) · [Trace](https://mlflow.org/docs/latest/genai/tracing/) · [反馈](https://www.mlflow.org/docs/latest/genai/assessments/feedback/) · [Managed](https://docs.databricks.com/aws/en/generative-ai/guide/gen-ai-capabilities) |

## 性能机制、部署及版本边界

部署复杂度为按公开的组件和维护责任作出的定性判断，未比较安装时间。所有产品在本项目 4 vCPU／8 GB、10 万评测样本同口径下的实际性能均 **未知**。

| 产品 | 可核验的性能机制与自托管复杂度 | 许可证与商业边界 |
| --- | --- | --- |
| Langfuse | Web 和 Worker 分离，批量入口、对象存储、Redis/Valkey 队列和缓存、ClickHouse 读分析、PostgreSQL 事务，组件较多。Compose 用于起步，生产扩展有官方部署拓扑。 [架构](https://langfuse.com/handbook/product-engineering/architecture) · [自托管](https://langfuse.com/self-hosting) | 核心 MIT Expat，许可证列出的企业目录适用单独条款。自托管核心包含追踪、实验、Judge、人工队列；Enterprise 增加细粒度治理、审计和留存等，Cloud 托管。 [许可证](https://github.com/langfuse/langfuse/blob/main/LICENSE) · [自托管商业说明](https://langfuse.com/resources/engineering/clarifications) |
| Opik | Java REST、Python 执行服务、React、事务 MySQL、分析 ClickHouse、Redis、对象存储。批量 SDK 摄取与异步优化，服务较多，官方提供 Docker/Helm 入口。 [架构](https://www.comet.com/docs/opik/self-host/architecture) | Apache-2.0 核心，官方称开源/Cloud 共享追踪、评测和队列等核心，厂商托管与企业部署服务不同，精确治理权益视合同、未核验。 [许可证](https://github.com/comet-ml/opik/blob/main/LICENSE) · [产品版本](https://www.comet.com/site/products/opik/) |
| Arize Phoenix | 官方可本地 Python 或 Docker，默认 SQLite、可接 PostgreSQL；依部署规模调整持久化。公开的同口径加速数字未知。 [部署](https://arize.com/docs/phoenix/self-hosting/deploying-phoenix) | 仓库 Elastic License 2.0（可见源代码、自托管，限制提供有实质功能的第三方托管服务）。Phoenix Cloud 与 Arize AX 的能力单独列，不能推导两者功能等同；SDK 子包许可证未核验。 [许可证](https://github.com/Arize-ai/phoenix/blob/main/LICENSE) · [产品与商业版](https://arize.com/pricing) |
| Promptfoo | CLI 按评测并发配置运行，本地缓存、Web Viewer 可本地运行；团队平台的实际基础设施占用未知。 [配置](https://www.promptfoo.dev/docs/configuration/reference/) · [Web Viewer](https://www.promptfoo.dev/docs/usage/web-ui/) | 仓库 MIT，CLI 和本地查看器可单独使用；Enterprise 有托管与 On-Prem 产品，企业细项按公开说明，套餐阈值未知。 [许可证](https://github.com/promptfoo/promptfoo/blob/main/LICENSE) · [Enterprise](https://www.promptfoo.dev/docs/enterprise/) |
| DeepEval | Python 运行时可配置异步评测、限并发和缓存，主要开销受模型与指标影响；库可本地运行，商业服务完整自托管拓扑未知。 [并发配置](https://deepeval.com/docs/evaluation-flags-and-configs) | DeepEval Apache-2.0。Confident AI 的 QA/协作、人工标注、托管观察按商业安排提供，开源库可独立评测；商业私有部署条款未知。 [许可证](https://github.com/confident-ai/deepeval/blob/main/LICENSE.md) · [商业计划](https://www.confident-ai.com/pricing) |
| Inspect AI | 异步样本并行、分模型连接规则、断点与按样本读取格式。可本地 CLI/Viewer；静态 Viewer 依赖支持 Range 的存储，使用执行沙箱时增加部署负担。 [并行](https://inspect.aisi.org.uk/parallelism.html) · [日志](https://inspect.aisi.org.uk/eval-logs.html) | 主仓 MIT。所核验官方框架的商业对应版本或套餐边界未知。 [许可证](https://github.com/UKGovernmentBEIS/inspect_ai/blob/main/LICENSE) · [项目首页](https://inspect.aisi.org.uk/) |
| MLflow | 本地可 SQLite、Tracking Server 生产可接 PostgreSQL 与单独 Artifact Store；后台任务可接 Redis，按部署形态决定复杂度。 [自托管](https://mlflow.org/docs/latest/self-hosting) · [Server](https://mlflow.org/docs/latest/tracking/server/) | 主仓 Apache-2.0。OSS 有评测/Trace/人工反馈，Managed Databricks 增加平台治理、Review App 及 labeling sessions，套餐和托管边界以各产品说明为准。 [许可证](https://github.com/mlflow/mlflow/blob/master/LICENSE.txt) · [Managed](https://docs.databricks.com/aws/en/generative-ai/guide/gen-ai-capabilities) |

## 采纳到本项目的决策

| 参考观察 | 本项目落点 |
| --- | --- |
| Langfuse、Opik、MLflow 从主指标进入差异样本；Promptfoo 固定样本列 | 用固定行、双列差异、行内摘要和侧栏证据，支持筛选恢复 |
| Phoenix 与 DeepEval 将生产失败变成可重跑输入 | 把失例提升到可审查草稿，保留源项、脱敏内容和发布不可变 |
| Langfuse、Opik 与 Confident AI 的人工标注及一致性分析 | Judge Trust Center 按 Judge 版本冻结独立 holdout，报告明确显示信任失败原因 |
| Inspect AI 的任务、评分和记录拆分，以及 Promptfoo 的 CI 入口 | Agent 契约与 Trace 分开持久化，CI 只读有证据的政策结论 |
| Langfuse、Opik 的异步处理及查询投影，Inspect 的按需读取 | PostgreSQL 承担初始业务和投影，Redis 可降级，先以 10 万测试验证；本版不增加 OLAP 或通用 Trace 摄取 |

发布门禁、Judge 校准和 Agent 契约作为本项目的组合与验收重心。上列产品不少已有局部或相近能力，未验证其具体版本是否有同样的组合。产品设计见 [需求](01-requirements.md) 与 [体验](12-product-experience.md)。
