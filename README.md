# 知屿 · AI 个性化学习知识工作台

知屿把课程资料、分栏阅读、学习笔记、AI 伴学、练习批改和学习计划放在同一个工作台中。前后端共用一套业务接口和 PostgreSQL 数据库。实现记录与验收结果见 [开发进度](开发进度.md)，答辩时可按 [演示流程](演示流程.md) 操作。

## 在当前电脑上使用

1. 确保本机 PostgreSQL 服务处于运行状态。已有配置、数据库和本地检索权重，无需重新初始化。
2. 双击 [start.cmd](start.cmd)。启动器检查依赖、数据库及端口，启动后端和前端，验证代理健康检查后自动打开 [学习工作台](http://127.0.0.1:5173/)。运行期间保留窗口。
3. 首次点击“创建账号”，填写自己的用户名和密码。在“个人设置”保存目标、考试日期、科目、讲解偏好与每日可用时长。系统不提供共享体验账号。
4. 在“资料库”上传一份 PDF、DOCX 或 UTF-8 Markdown。后台显示“已就绪”后，可用“搜索正文”检查命中段落，再到工作台边读边记。
5. 关闭项目时双击 [stop.cmd](stop.cmd)，或在启动器窗口按 Ctrl+C。停止操作只针对本目录的启动器，保留数据库、模型和学习文件。

入口包括 [前端](http://127.0.0.1:5173/)、[代理健康检查](http://127.0.0.1:5173/api/health)、[FastAPI 接口文档](http://127.0.0.1:8000/api/docs) 和 [OpenAPI 定义](http://127.0.0.1:8000/api/openapi.json)。后端和前端默认只监听本机回环地址。请始终使用同一个主机名访问，以便复用登录态。

## 功能与入口

| 模块 | 页面 | 操作与结果 |
| --- | --- | --- |
| M1 | /register、/login、/settings | 注册、登录、退出、修改密码，维护学习目标、时长、回答方式与个人记忆 |
| M2 | /library | 整个目录或批量上传，按名称搜索，多级目录、重命名、移动、删除及逐文件索引开关 |
| M3 | /workspace | 拖动分栏，折叠目录或伴学栏。翻页、查找、大纲、划词高亮、摘录和框选截图，并排编辑、下载 Markdown / PDF |
| M4 | 资料库中的“搜索正文” | 跟踪解析和索引状态，重试失败任务，在全文和向量混合检索结果中打开原文 |
| M5 | 工作台的“AI 伴学” | 切换资料模式与通用 AI、流式回答、引用跳页、历史会话、工具记录、回答写入笔记 |
| M6 | /reviews | 选择目录、文档、笔记或会话生成复习资料，或盘点全部已就绪资料。支持后台进度和停止整理，结果可编辑、打印及导出 |
| M7 | /knowledge | 手动建树或从资料提取大纲并确认导入，关联资料、查看练习统计和薄弱点 |
| M8 | /practice | 单选、多选、判断、简答、计算，逐题或整卷作答，查看评分、重练、按时间和错因等筛选并归纳错题 |
| M9 | /grading | 上传 JPG、PNG、PDF，逐页批改，在原图点击 SVG 标记查看解析，复核后导入错题本 |
| M10 | /planning | 生成与调整日、周或阶段计划，管理每日任务，绑定 25 / 50 分钟专注，查看今日及本周统计 |
| M11 | /exams | 查看考试批次、时间线、倒计时和官方链接，按院校、专业、年份核对招生与录取信息 |
| M12 | /insights、个人设置及伴学栏 | 管理用户记忆，查阅 7 / 30 / 90 天统计、阶段评价及生成依据。通过 23 个工具调用业务服务 |

小屏可在底部“全部”进入所有页面。工作台把目录、阅读、笔记和伴学切换到独立视图。桌面支持拖动分隔条，Ctrl+S 保存当前笔记。聊天使用 Enter 发送、Shift+Enter 换行。切换页面后回答可继续生成，停止会恢复原问题，已执行的工具操作会保留。

### 切换外观

默认浅色采用白色工作区、浅灰侧栏和深灰按钮。深色使用炭灰背景，湖绿保留原有配色，跟随系统会随设备的明暗设置实时切换。

- 桌面端点击左侧栏底部的“主题”。侧栏折叠后点击同一位置的图标。登录和注册页的入口在右上角，手机端登录后在底部“全部”中切换。
- 在“个人设置 → 外观主题”可预览四个选项。选中即生效，无需保存学习设置。偏好保存在当前浏览器，同一访问地址的其他标签页会同步。更换设备或清除站点数据后需要重新选择。
- 切换外观会保留当前页面、笔记编辑状态和未发送的提问。PDF、Word 原文和作业图片保留原来的颜色，打印与导出的笔记 PDF 使用白纸排版。

### 生成与继续学习

- **复习资料**　在页面提交后可以切换模块或刷新。系统显示正在处理的资料数、轮次与组数、撰写和保存阶段。停留在提交页会自动打开新笔记，离开后可从资料库或复习历史打开。每个账号同时运行一份页面整理任务，写入前可停止。结果经过资料版本检查后才保存，已发送的模型请求即使停止也可能计费。笔记末尾的“本次整理范围”根据真实来源生成。同名文档附带编号，连续页合并，未提取到正文的页码不会补入。
- **大资料库**　全库整理会分组处理所有已就绪文档，包含已加入索引的个人笔记与以前的总结。资料越多，耗时和模型用量越大。只需复习一门课时，建议选课程目录。任务状态只保留到本次服务结束，已结束任务的提示保留一小时或直到下次提交。服务重启后先看历史，未生成的笔记需要重新提交。已保存的笔记始终按普通资料管理。
- **合并笔记**　打开目标笔记，在工具栏点“插入笔记内容”。可以按“复习总结”“错题归纳”过滤，并用标题和目录定位来源。选中后将标题与已保存正文追加到当前笔记末尾，保留来源文件。正文也可在 Markdown 源码模式下修改。
- **多份资料**　提取大纲、出题和排计划时，模型输入有篇幅上限。系统优先保留检索命中，再把剩余空间分给不同文件，范围特别大时分散取样。计划的“生成依据”会列出实际参考的文件。希望覆盖全部内容时可先用“复习资料”生成导读，再按章节选取资料练习。
- **判分恢复**　交卷或提交单题后，当前标签页暂存答案。等待期间返回答题页会查询判分状态。若其他窗口已交卷，页面会保留本页不同的草稿答案，核对后可手动清除。浏览器存储受限时请留在当前页等待。模型失败时不写入部分成绩。

## 工程结构

| 目录 | 维护内容 |
| --- | --- |
| [frontend/src](frontend/src/) | React 19、TypeScript、Vite 7、React Router。Zustand 管理工作台，TanStack Query 管理服务端数据，Axios 与 Fetch SSE 负责请求 |
| [components](frontend/src/components/) 与 [styles](frontend/src/styles/) | Tailwind CSS 4、Radix 与 shadcn/ui 风格的本地组件。base.css 定义颜色、字体和通用表单。react-resizable-panels、PDF.js、docx-preview、Milkdown、KaTeX 与 SVG 图层按功能拆分 |
| [backend/app](backend/app/) | FastAPI 生命周期、Pydantic v2 校验、SQLAlchemy 2 异步会话。api 处理 HTTP，services 由页面和 Agent 复用 |
| [rag](backend/app/rag/) | 解析、OCR、切片、本地或远程向量化、混合检索、重排及可恢复的后台索引队列 |
| [ai](backend/app/ai/) | LangChain v1 主伴学、中间件、带参数校验的工具、LangGraph 工作流与 PostgreSQL 检查点 |
| [models](backend/app/models/)、[alembic](backend/alembic/) 与 [sql](backend/sql/) | 业务表、增量迁移、[完整结构 SQL](backend/sql/schema.sql) 和 [混合召回 SQL](backend/sql/hybrid_search.sql) |
| [backend/scripts](backend/scripts/) | 新库初始化、数据库检查、权重准备、目录导入、启动器和独立测试服务 |
| storage/ | 按用户划分的原文件、转换页、解析文本、笔记、作业与问答截图。共享模型位于 storage/models/ |

## 复制与交付源码

在 backend 目录运行以下命令重新生成并核对源码压缩包。打包脚本只使用 Python 标准库，不连接数据库。

~~~powershell
python -m scripts.package_source
python -m scripts.package_source --check
~~~

输出路径为 `交付/知屿-源码.zip`。解压后进入 knowledge-workspace 目录，按下一节完成初始化。压缩包含前后端源码、测试、迁移、独立 SQL、官方考试目录、启动器、说明和依赖锁文件。不会包含 .env、用户上传、数据库备份、模型权重、运行记录和本机安装的依赖。生成前请确认源码和示例配置未写入私人信息。

## 在新电脑上初始化

使用 Python 3.11、uv、Node.js 24、npm、PostgreSQL 16 或更高版本及 pgvector。Windows 的 PDF 直接下载和浏览器测试默认使用 Edge。安装 LibreOffice 并使 soffice 可从 PATH 启动，可让 Word 与 PDF 共用分页、截图和标注。前后端依赖分别锁定在 package-lock.json 和 uv.lock。

下方命令以 PowerShell 为例，每个代码块都从 knowledge-workspace 目录开始，除非另有说明。

~~~powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
Push-Location frontend
npm ci
Pop-Location
Push-Location backend
uv sync --locked
Pop-Location
~~~

按 [.env.example](.env.example) 设置 DB_HOST、DB_PORT、DB_NAME、DB_USER、DB_PASSWORD，以及至少 32 个字符的独立随机 JWT_SECRET。仅本机开发使用 COOKIE_SECURE=false，部署到 HTTPS 时设为 true。不要将真实 .env、数据库备份、storage 或 .runtime 随源代码分发。

- **本机 PostgreSQL** 需先安装 pgvector 扩展文件。本机使用 127.0.0.1 的 5432 端口，库名 knowledge_workspace，应用角色 knowledge_app。管理员默认 postgres，可用 PGUSER 指定，通过 libpq 密码文件或当前进程的 PGPASSWORD 提供凭据。
- **Docker Compose** 可用 [docker-compose.yml](docker-compose.yml) 启动带 pgvector 的 PostgreSQL 16 实例。选择空闲端口，示例为 55432，在 .env 设置独立的 POSTGRES_PASSWORD 后执行 `docker compose up -d --wait db`。容器使用命名卷保存数据库，前后端仍在主机运行。

在新实例运行以下命令。create_db 只用于空环境，检查到同名用户或库就会停止。完成首次初始化后日常启动只需要应用账号。

~~~powershell
Set-Location backend
uv run python -m scripts.create_db
uv run alembic upgrade head
uv run python -m scripts.setup_checkpoints
uv run python -m scripts.import_exams --check
uv run python -m scripts.import_exams
uv run python -m scripts.prepare_models
uv run python -m scripts.workspace --check
~~~

已有库按需执行 `uv run alembic upgrade head`，检查点依赖升级后再运行 setup_checkpoints。若使用 pgAdmin，可在全新、已启用 vector 的空库运行 schema.sql 代替 Alembic 首次迁移，再初始化检查点和考试信息。迁移文件是结构变更的依据，每次新增迁移后从 backend 运行 `uv run python -m scripts.export_schema` 更新 SQL。

本版迁移到 [0010](backend/alembic/versions/0010_chat_scope.py)。该迁移保留会话排序，并给仍有关联资料的旧会话补上范围标记。升级前已经被删除且关联已置空的历史资料无法据此反推原范围。升级后再删除资料，系统会明确提示重新选择。

## 运行与配置

在后端目录可用 `uv run --locked python -m scripts.workspace` 同时启动前后端，加 --open 自动打开浏览器，加 --check 只做环境检查，加 --stop 请求现有启动器退出。单独调试时用两个终端分别执行以下命令。

~~~powershell
Set-Location backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

~~~powershell
Set-Location frontend
npm run dev
~~~

按本地单进程方式运行后端。索引、批改、专注结算随服务生命周期运行，启动时会恢复中断的解析和批改任务。Vite 同源代理 /api，写操作携带 `X-Requested-With: KnowledgeWorkspace`。生产构建用 `npm run build`。若另配静态服务器，需支持前端路由回退至 index.html，将 /api 转发到 FastAPI，并关闭 SSE 代理缓冲。

### 本地与联网边界

| 场景 | 配置与行为 |
| --- | --- |
| 阅读、手动笔记、目标、待办、计时、考试浏览 | 这些功能可在本机运行。单文件默认上限 100 MB，每批 512 MB，可通过 FILE_LIMIT_MB、BATCH_LIMIT_MB 修改。上传目录按支持的文件还原，空目录不会上传 |
| 文档解析 | 普通 PDF 用 PyMuPDF4LLM。Word 优先用 LibreOffice 转 PDF，无转换环境时使用 python-docx 提取及 docx-preview 原文预览。Markdown 直接读取。扫描页本地使用 RapidOCR |
| 可选外部 OCR | MINERU_URL 与 MINERU_TOKEN 同时留空时关闭外部 OCR。填入官方服务根地址或自建服务完整 /file_parse 地址后，扫描、复杂布局或无文字的单页可能发给该服务。单独配置令牌会启用官方带令牌接口。失败时回到本地提取 |
| 语义检索 | prepare_models 下载并逐个校验 BGE-M3 与 BGE-Reranker 的 INT8 ONNX 权重和分词器，默认本机 CPU 推理，INFERENCE_THREADS 默认 4。EMBEDDING_URL、RERANKER_URL 接受完整接口地址，启用后会将待处理文本发往对应服务。可通过 RERANK=false 关闭重排 |
| AI 功能 | 配置 LLM_BASE_URL、LLM_MODEL、LLM_VISION_MODEL 和 LLM_API_KEY，需支持流式文本、工具调用与图像输入。未设置独立视觉模型时沿用主模型。对话、总结、出题、判分、批改和计划等可能将相关问题、学习状态、正文片段、截图或作业发送给服务商，可能产生费用 |
| PDF 导出 | 直接下载由 Node.js 24、前端依赖和本机无头浏览器离线排版，禁用脚本与网络加载。PDF_BROWSER_CHANNEL 可选择已安装的浏览器通道。也可以使用编辑器“打印 / 另存为 PDF” |
| 作业与日期 | GRADING_REVIEW_THRESHOLD 默认 0.8，低于阈值需复核。默认每批最多 50 页。STUDY_TIMEZONE 默认 Asia/Shanghai，按服务端日期统计，每周从周一开始 |

请只上传有权处理的文件。关闭某份资料的索引会使其退出后续检索并清理切片。此前保存的笔记、已生成内容、对话引用和检查点仍然保留。通用 AI 不调用资料检索，显式选中的文字、截图及一般业务操作仍会交给模型。作业批改独立使用 grading 线程，仅接收作业、科目、匹配用知识点词表和本批次计算结果。拍照模糊、复杂手写、跨页题目和公式可能影响判断，请核对后再导入。

## 数据与一致性

账号、资料等 22 张业务表和向量位于同一数据库，public 下另有 alembic_version 和 LangGraph 管理的 checkpoints、checkpoint_blobs、checkpoint_writes、checkpoint_migrations。使用 pgAdmin 时可展开 knowledge_workspace → Schemas → public → Tables 查看中文表注释。备份时应同时保留数据库和 storage 中的用户文件。

| 业务域 | 表 |
| --- | --- |
| 用户与画像 | users、user_profiles |
| 知识库与笔记 | folders、documents、notes、document_chunks、pdf_highlights |
| 伴学对话 | chat_sessions、chat_messages |
| 知识点 | knowledge_points、user_knowledge_states |
| 练习与错题 | questions、exam_papers、question_attempts、wrong_questions |
| 作业批改 | homework_submissions、homework_grading_items |
| 学习计划 | study_plans、study_tasks、focus_sessions |
| 考试与院校 | exam_infos、grad_school_infos |

- **账号隔离** 由 bcrypt、JWT 和 HttpOnly Cookie 管理登录，按身份与复合外键约束数据归属。修改密码使旧登录失效，主动退出撤销该账号的全部会话。草稿保存在当前标签页的 sessionStorage，按账号隔离，退出前会保存或提示处理。
- **资料检索** LlamaIndex 按标题、语句及页码切片。混合 SQL 绑定 user_id、folder_id、document_id、document_ids、query_text、query_embedding。范围为空时取本人已就绪且允许检索的所有资料。目录范围包含子目录。1024 维向量和 PostgreSQL 全文各召回 20 条，按 1 / (60 + 排名) 累加融合，重排后默认返回 5 条。引用使用数据库记录的文件名和页码。
- **数据写入** 切换索引、修改笔记或删除资料时，会清理旧片段。笔记校验时间戳，冲突时支持另存。生成复习笔记、试题、计划和提取知识点前后复核资料版本。后台保存逐页批改进度，失败可以从未完成页继续。导入作业错题时按题去重。
- **掌握度** 首次记录取实际得分率，以后按原掌握度的 70% 与本次得分率的 30% 合成。未评估与零分分开展示。非满分进入错题本，确认导入的作业失分题按一次错误更新关联知识点。专注时长和任务完成率单独统计。
- **检索范围** 资料模式保留最近一次成功提问的范围。通用模式不读取资料，也不清除这个选择。删除原文档或目录后，重开历史会话可回看已有引用，继续检索前需重新选范围。接口从限定范围改为全库时显式传入 `all_library: true`。
- **工作流** 主伴学按账号、会话、模式及范围分隔上下文。23 个工具均有输入约束，通用模式对其中 8 项资料工具执行隐藏和调用拦截。LangGraph 编排出卷、排期、独立批改，结构或坐标不合格时最多再生成两次。

## 维护考试目录

[考试日程](backend/data/exams.json) 和 [院校目录](backend/data/schools/) 采用人工核对的官方资料，附公告链接、核对日期与统计口径。首批覆盖 7 类考试，杭州电子科技大学、北京交通大学、中山大学共 18 条专业年度记录。地区安排仅适用于标注的考区。未公布的分数、报录比、日期等保留空值，以对应官网为准。

修改目录后运行以下命令。检查会验证字段、来源格式、日期和重复记录，不核验网页是否仍在线。导入使用事务，更新同键变化记录，旧核对日期不会覆盖较新的数据，不删除目录中已移除的历史记录。

~~~powershell
Set-Location backend
uv run python -m scripts.import_exams --check
uv run python -m scripts.import_exams
~~~

## 验证与常见问题

检查应用数据库和迁移无需管理员凭据。pytest 和浏览器集成测试使用本机 PostgreSQL 管理员连接，每次创建独立的 kw_test_* 数据库，使用临时文件目录，结束时清理。执行前按首次初始化的方式提供管理员连接，保留项目应用账号和本地模型。前端测试使用 5219 端口，请串行运行各组浏览器测试。

~~~powershell
Set-Location backend
uv lock --check
uv run ruff check .
uv run ruff format --check .
uv run alembic current --check-heads
uv run alembic check
uv run python -m scripts.check_db
uv run pytest -q
~~~

~~~powershell
Set-Location frontend
npm run typecheck
npm test
npm run build
$env:KW_E2E_BUILD='1'
npm run e2e
~~~

- 生产构建回归需先运行 npm run build。未设置 KW_E2E_BUILD 时，浏览器用例启动开发服务器。PW_CHANNEL 可覆盖浏览器通道。PW_SHOTS=1 会把阶段截图放在 .runtime 中。
- 只验证主题、阅读和原文预览时可执行 `npm run e2e -- tests/theme.spec.ts tests/reading.spec.ts tests/word.spec.ts`。这组测试不需要外部模型服务。
- 需验证真实模型时，在 frontend 运行 `$env:KW_LIVE_AI='1'` 后执行 `npm run e2e`。此选项会把测试用的资料与图像发给已配置的模型服务，可能产生调用费用。完成后执行 `Remove-Item Env:KW_LIVE_AI`。
- 长资料分组测试单独开启。在 KW_LIVE_AI 为 1 时再设置 `$env:KW_LONG_REVIEW='1'`，执行 `npm run e2e -- tests/long-review.spec.ts`。该用例会向模型发送多组合成实验记录，检查首尾独有的结论和来源。结束后执行 `Remove-Item Env:KW_LONG_REVIEW`。
- 真实倒计时用例单独启用。在 backend 设置 `$env:KW_REAL_TIMER='1'`，再执行 `uv run pytest -q tests/test_focus_realtime.py`，耗时约 25 分钟。结束后执行 `Remove-Item Env:KW_REAL_TIMER`。

| 现象 | 排查路径 |
| --- | --- |
| 启动器提示端口占用 | 查看 5173 和 8000 的现有服务。若知屿已经启动可直接打开页面，需重启可用 stop.cmd 等待窗口退出 |
| 无法连接数据库或版本落后 | 核实 PostgreSQL、.env 端口与角色，先运行 scripts.check_db，再检查 Alembic 版本。已有数据库不要重复运行 create_db |
| 资料长时间未就绪 | 查看“文件信息”中的错误。检查是否启用索引、笔记是否有正文、INDEX_WORKER 是否开启、本地模型是否齐全。修复后从文件菜单重新解析 |
| 阅读正常但生成失败 | 检查模型地址、文本和视觉能力、访问额度以及网络。可先用“搜索正文”单独验证向量检索，再分别测试两种问答模式 |
| 回答途中中断 | 看提示区分超时、额度、权限和上下文过长。问题会恢复，不保存半截回答。工具可能已完成操作，先打开已有结果，再决定是否重新提问 |
| 整理进度暂时不可用 | 恢复网络并重试状态查询。打开复习历史确认是否已保存，避免重复提交。生成过程中请保持后端运行 |
| Word 缺少页码或 PDF 无法下载 | 检查 soffice、Node.js 24、前端依赖和 Edge。Word 可选原文预览，笔记可从打印入口另存 |
| 版本冲突 | 保留本地内容并选择“另存草稿”，再打开原笔记对照。生成过程中若参考资料变化，请待新索引就绪后重新选择 |
