# stzb_watcher 项目理解与排错索引

整理日期：2026-11-27。代码位置：`C:\workflow\stzb_watcher`。
基准：当前工作区（HEAD `d41d3eb`，包含尚未提交的修改）。

本文依据当前源码梳理结构，为后续定位用户反馈的 bug 提供共同上下文；不是功能验收报告。尚未启动服务、抓包、操作游戏、执行数据库迁移或运行全量测试。历史设计文档、README 和测试表达的预期，均需要与当前实现区别看待。

> 武将/战法配置已收敛：PC 名称解析、模拟器和页面展示统一通过 `game_catalog.py` 读取引擎源表，旧的四份 `static/hero_data.js`、`herocfg.js`、`herocfg.json`、`skillcfg.json` 已移除。Android 资源和情报快照由统一命令同步。维护位置及流程见 [武将与战法配置维护](GAME_CATALOG.md)。

> 官网补录：新增 `/catalog-import` 页面、`POST /api/catalog/import/preview` 和 `POST /api/catalog/import`，解析官网 HTML 后保存源表、图片和来源记录，自动同步并刷新 PC 查询缓存。刘秀（100841）、未雨绸缪（200301）已补录。仅有官网展示资料的新条目不自动进入模拟器；详见 [官网导入说明](OFFICIAL_CATALOG_IMPORT.md)。现有图片为本地与外链混用，本轮不改变所有旧页面的图片加载策略。

> 当前数据库默认行为（2026-11-27 更新）：服务启动时自动恢复 `current_profile.json` 中上次选择的有效数据库，在 writer 和抓包启动前同步启用读写目标；前端下拉框默认选中该档案。无需每次重选。首次启动、配置损坏或上次数据库已删除时保持采集暂停并提示重新选择，不重建已删除的数据库、不自动切换到其他库入库。切换数据库后保存新的默认选择；“暂停入库”仍在当前运行中生效，服务重启后恢复上次选择。该规则替代下文早期修复记录中“重启后必须再次选择”的要求。

> 后续修复记录（2026-11-27）：下文为首次梳理时的快照。PC 采集现已改为本次服务启动后必须在前端明确选择数据库，才允许业务入库；重启后再次选择，单纯刷新网页不暂停。历史档案可以保留用于查看，抓包识别不再自动创建/切换写入库。前端切换、手动绑定统一激活 API 与 writer 的目标，采集目录由后端生成；“清空账号”改为“暂停入库”并保留档案。未选择时原始包保存在 `capture_new/_unselected/`，不自动补导到之后选择的库。writer 已统一为单实例，实时处理与切换通过锁互斥；刷新操作只处理选定目录。世界状态表初始化顺序也已修正。首次梳理中对此的观察应结合本记录阅读。

## 1. 项目定位

这是《率土之滨》的本地数据采集和分析平台，包含三条主要产品/运行链路：

| 部分 | 技术与职责 | 与其他部分的关系 |
|---|---|---|
| PC / Web | Python、Scapy、SQLite、Flask、原生 JS；采集游戏响应并展示战场、战报、队伍、同盟、积分等 | Flask 提供页面、REST API 和 SSE；模拟功能调用 JVM 引擎 |
| Android | Kotlin、Compose、VpnService、本地 SOCKS 桥接、SQLite | 本机采集和展示，有自己的解析及存储代码；不是必须连接 PC 的远程客户端 |
| 战斗引擎 | Kotlin/JVM CLI，以及 Android library 工程 | Web 通过子进程和 JSON 调用 CLI；Android 使用自己的引擎模块 |

项目同时保留旧代码、兼容接口、新业务模块和迁移文档。两端功能相似不代表共享同一个解析器、数据库或所有业务实现，也不能仅凭 README 认定结果完全一致。

## 2. 目录导航

| 路径 | 当前理解 |
|---|---|
| `api_server.py` | Web 后端总入口，承担大量旧业务接口、数据库初始化、档案监控，并注册新的模块接口 |
| `run_web_exe.py` | Web 启动器、命令行参数、自动打开浏览器；也是 Windows EXE 入口 |
| `scrapy_v2.py` | PC 抓包、TCP 载荷缓冲与应用包拆分、解码、落盘、账号绑定、实时推入 writer |
| `realtime_writer.py` | 业务解析、SQLite 写入、文件扫描和实时分发、SSE 事件队列 |
| `profile_manager.py` | 区服与角色档案，生成数据库/采集目录路径，切换当前档案 |
| `db_build.py`、`db_extend.py` | 基础及扩展建表逻辑；不是唯一的 schema 来源 |
| `db_import.py`、`db_import_ext.py`、`db_schema_v2.py` | 历史导入/迁移工具，运行前需核对路径和副作用 |
| `battle_lineup_index.py` | 完整战报阵容的持久化索引，支持历史阵容和最近完整阵容查询 |
| `world_scene/` | 世界场景协议模型、解析、分包组装、实体存储、状态版本及 API |
| `intelligence/` | 世界情报、实时部队、阵容统计、武将战法配置与研究资料服务 |
| `score_center/` | 积分规则、指标汇总、计算、预览、重算及手工调整 |
| `query_agent/` | 战术检索、页面上下文、只读查询工具及可选 LLM 接入 |
| `static/` | Flask 实际使用的 Web 页面、JS、CSS、第三方库和头像资源 |
| `astzb/` | 实际 Android 工程，包含 Compose 新界面和旧 Activity/数据层 |
| `battle-engine/` | Web 使用的 Kotlin 战斗引擎源码、配置、测试和 CLI |
| `stzbBattleSimulator-main/` | 独立 Vue/Vite 模拟器源码；当前 Flask 页面从 `static/` 提供，不以此目录作为 Web 入口 |
| `protocol_evidence/`、`protocol_registry.py` | 协议证据生成、目录/字段注册、校验及业务字段准入查询 |
| `protocol/` | 已生成或维护的协议证据资料 |
| `data/intelligence/client-9.2.2/` | 离线客户端配置与研究快照，与实时采集数据不同 |
| `hero_scraper/` | 早期官方资料存档；当前 PC 不再作为运行时名称来源 |
| `capture_new/` | 采集包落盘，按档案对应目录和十六进制消息 ID 分类 |
| `test/` | Python 单测、接口测试、静态契约测试及 JS/浏览器测试入口 |
| `scripts/` | 配置快照、头像、引擎、协议证据等同步/生成工具 |
| `packaging/`、`.github/workflows/` | PyInstaller 配置、Windows 打包脚本与 CI |
| `docs/` | 用户手册、设计、计划、审计与验收资料；不能代替运行验证 |
| `auto_scroll_stzb.py` | 独立 Windows 后台拖拽辅助脚本，用于滚动游戏界面 |
| `main.py` | 十六进制文件解压调试示例，**不是项目服务主入口** |

## 3. PC 数据如何到达页面

```text
游戏收到的 TCP 流量（源端口 8001）
  → scrapy_v2.run_sniff / process_packet
  → 按流缓冲、提取应用包、明文 / zlib / XOR 解码
  ├─→ capture_new/<档案目录>/<消息ID>/cap_*.json 或 .txt
  └─→ get_writer_instance().process_data(...)
        → RealtimeWriter._dispatch
        → 各协议解析函数 / 世界场景解析组装
        → 当前档案对应 SQLite
        → push_event
              ├─→ /api/stream → 页面事件处理和局部刷新
              └─→ 最近事件回放缓存

SQLite → Flask REST API → static/dashboard.html 及各 JS 模块

另一条路径：RealtimeWriter.run → scan_once → process_file → 解析/写库/事件
```

几个关键事实：

- 自动滚动脚本只向窗口发送拖拽消息，不直接抓包、写库或更新网页。它能否带来新数据，取决于游戏操作是否产生目标响应。
- 抓包不等于业务入库成功：解码、协议结构、当前档案、表结构和解析分支都会影响结果。
- 原始文件、数据库记录、内存事件和页面缓存是不同层。某一层出现数据，不保证其他层同步成功。
- 文件扫描并不保证补导历史包：writer 初始化会将现存 JSON 文件标记为已见，扫描路径也按文件名去重。
- 实时推入与文件扫描的处理代码分别位于 `_dispatch` 和 `process_file`，后续修复解析问题要确认实际走哪条路径。

## 4. 启动方式及其差异

在项目根目录执行以下命令（用于说明入口，本次未启动）：

```powershell
# 推荐的可配置 Web 启动入口，默认 127.0.0.1:8080
python run_web_exe.py

# 仅查看已有数据，关闭抓包和自动打开浏览器
python run_web_exe.py --no-sniffer --no-browser

# 后端直接入口，代码中指定 0.0.0.0:8080
python api_server.py

# 独立自动滚动脚本
python auto_scroll_stzb.py
python auto_scroll_stzb.py list
```

自动滚动脚本已针对大神桌面版修正：优先选择 `subWin` / `GLEmulator` 渲染子窗口，启用进程 DPI 感知，将拖动限制在内容区中间 70%，并在每次操作前重新读取尺寸和渲染句柄。`python auto_scroll_stzb.py --dry-run` 只诊断窗口和坐标；`--count 1` 只拖动一次；`--root-window` 可兼容需要向外层窗口发送消息的旧客户端。窗口列表输出遇到 GBK 无法编码的标题字符会转义显示。关闭窗口时退出；最小化时继续向启用的内容窗口发送后台消息。实际游戏是否响应后台消息仍需在目标界面确认。

后续窗口诊断发现：当前 `subWin` 是另一进程中带 `WS_DISABLED` 的显示窗口，不能按最深子窗口优先作为输入目标。选择器现排除被禁用的子窗口，实际选中启用的 `GLEmulator`（本次句柄 67956，句柄会随程序重启变化）。主窗口被禁用时停止并提示检查模态窗口。此修改仍只发送后台窗口消息，不移动真实鼠标、不激活窗口。已在最小化状态下试发 3 次拖拽，消息发送未报错，窗口保持最小化且前台窗口未改变；期间出现的实时增量包不足以证明地图发生滑动，实际画面变化仍需恢复窗口后核对。

`api_server.run_app()` 函数自身的默认端口是 8765，但上述两个脚本入口实际都传入 8080。直接执行 `api_server.py` 不自动打开浏览器。

启动时会初始化表结构、启动档案监控及 writer；还会尝试初始化根目录的 `stzb*.db`。因此正式启动不是纯只读检查。`--no-sniffer` 只关闭抓包，仍会启动初始化及 writer。

依赖入口是 `requirements.txt`，目前仅列 Flask、flask-cors、Scapy。滚动脚本另需 `pywin32`；Web 模拟另需可用 JVM 和构建产物；抓包还依赖操作系统侧的抓包环境。

Web 引擎构建入口：`./gradlew -p battle-engine test installDist`（Windows 使用 `gradlew.bat`）。Android 应进入 `astzb/` 使用该工程的 wrapper，不能将根目录 Gradle 配置直接视为实际 Android 构建配置。

## 5. 档案与数据库边界

`profile_manager.py` 表达的规则：

- `profile_id = server_ip + ':' + role_id`。
- 不同服务器 IP 使用不同数据库，默认生成 `stzb_<server_ip>.db`。
- 同服务器的不同角色共享数据库中的战报；团队类数据设计上通过 `profile_id` 区分，具体接口仍需逐一核对。
- `profiles.json` 记录历史档案，`current_profile.json` 记录当前选中档案。
- 对应采集目录默认生成在 `capture_new/stzb_<server_ip>/`。

抓包端有服务器/连接候选绑定和角色识别；API 端监控当前档案变化；writer 自己也读取当前档案。切换时涉及多个模块，排查“串号、切换后没刷新、数据丢失”必须一起检查。

当前根目录还有自定义名称的 `stzb*.db`，不能仅凭文件名推断当前选中数据库；应核对档案中的 `db_path`、`cap_dir` 和接口返回。

主要数据对象：

| 对象 | 用途与注意点 |
|---|---|
| `battles` 与 `battles_v2` | 旧战报结构与新战报主表并存，不同接口可能使用不同查询路径 |
| `battle_heroes`、`battle_skills` | 战报武将/战法细节，关联和补全影响展示与统计 |
| `complete_battle_lineups`、`latest_complete_lineups` | 完整战报阵容索引；索引更新是否跟上主表值得检查 |
| `team_users` 等团队数据 | 成员、分组和档案隔离相关 |
| `world_tiles`、`world_armies`、`world_real_marches` | 地图格子、部队、真实行军实体 |
| `world_state_versions`、各类 block 表、`world_state_events` | 世界状态版本、覆盖范围和增量/删除等状态管理 |
| `map_cells`、`battle_monitor_moves` | 部分旧地图/监控接口使用的兼容数据 |
| `score_rule_versions`、`score_adjustments` 等 | 积分规则版本及手工调整，需区分预览与确认写入 |

表结构分布在 `db_build.py`、`db_extend.py`、API 初始化、writer 和各业务 repository/store 中。仅改一个建表文件不能保证旧库补齐字段。

## 6. 协议与业务语义

以下为当前代码中的处理入口，不代表每个字段都已经验证正确。目录使用十六进制 ID；文档也常用十进制命令号。

| 十六进制 ID / 十进制 | 相关功能与入口 |
|---|---|
| `0000000a` / 10 | 完整战报：`parse_battle_0a` → `upsert_battle_0a` |
| `0000005c` / 92 | 同盟战报：`parse_battle_5c`，复用战报写入逻辑 |
| `00000834` / 2100 | 聊天或战报通知；834 通知分支推送事件，不直接作为完整战报写库 |
| `00000067` / 103 | 团队成员；文件处理分支刻意跳过，走实时路径 |
| `000001fe` / 510 | 玩家统计 |
| `000013a2` / 5026 | 世界场景/地图基线相关数据 |
| `000013a4` / 5028 | 世界场景增量及监控事件相关数据 |
| `00015f95` / 90005 | 数据同步，`parse_db_sync` / `upsert_db_sync` |
| `000018aa`、`000018ae` | 战场事件、队列相关数据 |
| `000002bc` | 同盟列表/排行相关数据，需结合载荷结构判断 |

世界场景主链为 `WorldSceneAssembler` / `parse_world_scene_packet` → `WorldSceneStore` / `WorldStateStore`。这里不只是展示坐标，还要维护分包完成、基线、增量、实体删除与新鲜度。

协议证据体系位于 `protocol_evidence/` 和 `protocol_registry.py`；`ProtocolRegistry` 会验证目录文件摘要，并提供 `require_business_field`。不能因此推断所有历史解析分支已经统一使用该体系。

## 7. 功能到代码的定位表

| 用户看到的功能 | 前端主要位置 | 后端主要位置/接口 |
|---|---|---|
| 总览、导航、档案切换 | `dashboard.html`、`app1.js`、`dashboard-command-center.js` | `api_server.py`、`profile_manager.py`；`/api/profile*`、`/api/command-center/overview` |
| 实时事件和连接状态 | `app1.js`、`dashboard-runtime.mjs`、`dashboard-hud.mjs` | `push_event`、`/api/stream`、`/api/recent_events`、`/api/writer_stats` |
| 战报列表和详情 | `app1.js`、`app2.js` | `/api/battles_all`、`/api/battles_v2`、`/api/battles_v2/<bid>` 等 |
| 玩家队伍、阵容详情 | `app2.js` | `/api/player_teams_stats`、`/api/player_battle_teams`、`/api/team_battle_details`；阵容索引 |
| 实时部队和地图 | `live-army-command.mjs`、`live-army-map.mjs` | `intelligence/live_army_service.py`；`/api/intelligence/live-armies` |
| 战场情报、地图视野 | `intelligence-center.js`、`intelligence-map*.mjs`、`world_scene.js` | `intelligence/world_service.py`、`world_scene/`；`/api/intelligence/world/*`、`/api/world/*` |
| 同盟、考勤、团队报表 | `app2.js`、组织界面样式 | `api_server.py` 的团队、考勤、任务、报表相关接口 |
| 阵容研究和资料查询 | `intelligence-research*`、`research-*.mjs` | `intelligence/lineup_service.py`、配置/研究 repository 和 API |
| 自定义积分 | `score-center.js` | `score_center/`；`/api/custom_scores*` |
| 战斗模拟 | `sim.js`、`simulator-workbench.js`、`simulator-analysis.mjs` | `/api/simulate` → `BattleEngineAdapter` → Kotlin CLI |
| 战术检索 | `app1.js` 中 query-agent 交互 | `/api/query-agent/messages` → `query_agent/` |

前端同时使用普通全局脚本和 ES module，并依赖页面 DOM、加载顺序与共享函数。修复前应先定位实际页面使用的代码，避免只修改名称类似的旧模块。

实时部队不是完整战报的直接映射：`LiveArmyService` 从世界部队/行军构建状态，关联历史阵容并区分 `exact`、`inferred` 等结果，同时计算离线、新鲜度和覆盖信息。排查武将错配时，应追踪玩家/部队/队伍 ID、武将类型、阵容索引和匹配分支。

检索 Agent 有只读工具、规则处理和可选兼容 LLM 客户端；它不负责执行游戏动作。静态配置快照用于资料研究，不代表当前服务器实时状态。

## 8. Android 结构

实际 launcher 是 `astzb/app/src/main/java/com/local/stzb/StzbAppActivity.kt`，Application 为 `StzbApplication`。Manifest 中保留 `MainActivity`、`DashboardActivity`、`BattleDetailActivity` 和 VPN/悬浮窗服务。

- `com/local/stzb/core/`：导航、主题和通用 UI。
- `com/local/stzb/feature/`：战场、战报、同盟、队伍、实时部队、研究、积分、抓包控制台、模拟、悬浮窗等界面。
- `com/local/stzb/domain/`、`data/`：业务契约和数据适配，其中多处通过 `Legacy*Repository` 复用旧数据层。
- `com/example/myapplication/`：旧 Activity 与关键底层组件，包括 `StzbStreamParser`、`LocalStzbCaptureWriter`、`LocalStzbDatabase`、`LocalSocksCaptureServer`、`Tun2SocksBridge` 等。
- `com/local/stzb/auth/` 与 `feature/auth/`：Android 认证和启动入口相关逻辑。
- `astzb/battle-engine-android/`：Android 引擎 library；不能假设改动 JVM 引擎后这里自动同步。
- `astzb/third_party/`：隧道相关子模块和 native 依赖。

`astzb/app/build.gradle.kts` 当前声明 minSdk 33、target/compileSdk 35，版本名 1.0.2；native 构建会判断 NDK 是否可用。以上是代码配置，并不表示当前机器具备构建环境或 APK 已验证。

## 9. 已发现的代码现状与待验证点

以下分开记录确定存在的结构问题和可能影响运行的线索；不抢先将它们认定为用户尚未描述的 bug。

| 状态 | 观察与后续影响 |
|---|---|
| 已确认 | README 第 3、7、40 行留有 Git 合并冲突标记，不能把全文当作一致的当前说明 |
| 已确认 | 工作区已有较多未提交修改，涉及抓包、writer、API、世界解析、实时部队和页面；还有未跟踪的阵容索引、调试脚本等。本次仅增加本文 |
| 已确认 | `start_writer_thread()` 创建的实例与 `get_writer_instance()` 维护的全局实例分别构造；抓包实时写入和 API 持有的 writer 统计可能来自不同实例，需按实际启动路径核实 |
| 已确认 | 文件扫描和实时分发是两份处理路径；`scan_once` 有 `_scan_disabled` 判断，不能仅凭注释认定扫描已在所有启动场景关闭 |
| 已确认 | `profile_manager.switch_profile_by_db` 的未找到档案分支向 `register_profile` 传了其签名不接受的 `db_path` 关键字；该分支具备抛出 TypeError 的条件，尚未执行复现 |
| 待验证 | writer 当前按数据库路径变化触发部分切换处理；同库不同角色切换时，是否充分更新目录、事件及团队视图需要结合反馈检查 |
| 待验证 | Web 引擎适配器默认命令指向无扩展名安装脚本，且有 macOS JDK 路径逻辑；Windows 启动与 EXE 资源定位需要单独验证 |
| 已确认 | `db_schema_v2.py` 保留 `d:/nettest/stzb.db` 路径；历史工具不能直接按当前运行库使用 |
| 已确认 | `test/test_dashboard_e2e.py` 保留 macOS 的 Node 依赖目录；本机运行浏览器测试前需检查环境 |
| 已确认 | 存在 `static/local-auth.js` 和登录代理测试，但当前 `api_server.py` 未检索到其预期的 local-auth 路由；是否应接回该能力需根据当前产品预期确认。当前可见的是部分写接口的可选 `STZB_API_TOKEN` 校验 |
| 待验证 | 多处捕获异常后仅打印或忽略；“页面没数据”可能需要结合终端和协议样本判断，不能只依赖前端提示 |

## 10. 后续 bug 的排查顺序

2026-11-27 实时部队修复记录：当前 PC 的 5026/5028 实包为 34 槽位，原解析器仅接受 31 槽位，导致 `world scene payload must be a 31-slot array`，部队无法入库。已支持明确的 31/34 两种布局；实包中的公共字段仍位于原位置，新版关键槽位增加类型检查，扩展槽位保留在完整原始数据中，不赋予未经验证的含义。测试覆盖旧版兼容、新版分包合并、更新、删除、过期序号过滤和实时部队投影。实际抓包仅在内存数据库回放验证，没有补导到运行中的业务库。进程需重启以加载修复，再在前端选择数据库、在游戏中重新打开或移动地图，以取得完整基线；单独的早期增量包不足以初始化世界状态。

1. 确认端和入口：PC 源码、Windows EXE、Android；实际页面与操作步骤。
2. 确认数据范围：当前区服/角色、选择的数据库、相关玩家/部队/战报 ID、发生时间。
3. 检查源数据：有没有对应响应、解码结果和落盘文件；确定十进制/十六进制 ID 没混淆。
4. 检查解析与写库：走实时还是扫描路径，字段如何映射，数据是否入正确库，是否完整或被后续包覆盖。
5. 检查查询与推断：SQL 关联、档案条件、阵容索引、缓存、新鲜度和统计口径。
6. 检查页面：API 原始返回是否正确，SSE/轮询是否刷新，是否命中旧状态或格式化逻辑。
7. 选取相关回归测试；涉及双端协议语义时再核对 Android 对应解析器，而非假定会自动跟随 PC 修复。

现有验证资源：Python `unittest` 测试位于 `test/`，包括战报兼容、完整战报、世界解析/状态、writer 集成、实时部队、积分、Agent 和打包等；Node 测试位于 `test/js/`；JVM 引擎测试位于 `battle-engine/src/test/`；Android 自有测试在 `astzb/` 工程内。

本轮为文档梳理，尚未执行这些测试，不宣称当前版本可正常运行或已有测试全部通过。用户反馈具体 bug 后，将以可复现现象和对应输入/输出为准确认根因。
