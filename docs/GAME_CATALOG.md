# 武将与战法配置维护

## 现在应该改哪里

从率土官网资料页补录武将/战法，可使用新增的 [官网资料导入页面与接口](OFFICIAL_CATALOG_IMPORT.md)。它自动解析、保存图片、更新源表并同步派生资源，不需要手工修改多份文件。

唯一需要维护的配置目录：`battle-engine/src/main/resources/battle-config/`。

| 文件 | 内容 |
|---|---|
| `hero_table.csv` | 武将 ID、名字、阵营、品质、图标、属性、自带战法等核心字段 |
| `skill_table.csv` | 战法 ID、名字、类型、品质、描述、概率及效果关联 |
| `skill_detail_table.csv` | 战法细节和效果关联 |
| `skill_effect_table.csv` | 效果定义 |
| `hero_extra.json`、`skill_extra.json` | 引擎仍使用的补充资料；字段结构与核心表不同，不能当成重复名单删除 |
| `official_imports.json` | 官网导入记录、资料完整性和图片来源；由导入接口维护 |

四张 CSV 和两份补充 JSON 属于同一目录下的不同数据模型，不是六份可以相互替代的名单。

PC 的 `game_catalog.py` 统一读取源表。`sim_data.py`、实时入库、建库和历史导入都使用这个入口；前端 `/api/catalog.js` 同步生成 `HERO_CFG`、`SKILL_CFG` 和兼容查询函数。页面不再维护自己的武将/战法名单。

### 修改后的操作

在项目根目录运行：

```powershell
# 校验并同步派生资源
python scripts/sync_game_catalog.py --sync

# 只检查，不修改文件；无偏差时退出码为 0
python scripts/sync_game_catalog.py --check
```

然后重启 PC 服务。资料在进程内缓存，单纯刷新网页不会重新读取源表。Android 使用打包资源，资源更新后需要重新构建并安装 APK。

添加战法涉及效果、明细、引擎执行规则和支持范围；只补一行名称不会自动实现战法效果。添加武将也需要补齐自带战法等关联字段。同步命令不从名称猜测属性或补造规则。

## 各目录的责任

| 位置 | 定位 | 维护方式 |
|---|---|---|
| `battle-engine/src/main/resources/battle-config/` | 唯一配置源目录 | 在这里更新，或从已确认的上游同步 |
| `game_catalog.py` | PC 资料加载及展示格式转换 | 维护转换规则，不在代码中另存名单 |
| `/api/catalog.js` | 动态生成的浏览器数据 | 无磁盘副本，不手改 |
| `data/intelligence/client-9.2.2/` 的四张 CSV | 有版本和校验清单的情报快照 | 同步命令生成，连同 manifest 和校验和一起更新 |
| `astzb/battle-engine-android/src/main/resources/battle-config/` | Android 引擎需要独立打包的配置副本 | 同步命令生成 |
| `astzb/app/src/main/assets/herocfg.json`、`skillcfg.json` | Android 旧数据层的名称/图标查询格式 | 从源表生成，不能当成另一处维护入口 |
| `astzb/app/src/main/assets/simulator_hero_extra.json`、`simulator_skill_extra.json` | Android 兼容模拟器读取的补充资源 | 从源目录的对应 extra 文件复制 |
| `hero_scraper/` | 早期官方网页及抓取输出存档 | 保留追溯用途；PC 不再读取，也不再打包 |
| `stzbBattleSimulator-main/` | 旧版独立 Vue 模拟器工程 | 有自己的旧数据模型；不参与当前 Flask 页面，不用它修改当前平台资料 |

Android 和情报快照的物理副本仍有构建/版本用途；精简的是维护入口。`--check` 会检测副本偏差，防止以后某一端单独改名、改 ID 或漏同步。

`.gitattributes` 固定生成 JSON 的 LF 换行，并按原始字节保存 CSV，避免 Windows 检出时自动转换换行，导致清单校验失效。同步命令会同时检查快照文件及清单/校验和。

`hero_extra.json`、`skill_extra.json` 的上游同步工具仍是 `scripts/sync_battle_engine.py`。该工具同步整个引擎，使用前需核对上游目录和版本；完成后再运行本页的统一同步命令。

## 本次移除的 PC 配置

- `static/hero_data.js`
- `static/herocfg.js`
- `static/herocfg.json`
- `static/skillcfg.json`

迁移前核对了旧 `herocfg.json` 的 392 个武将 ID、旧 `skillcfg.json` 的 629 个战法 ID，统一入口均覆盖。旧 `getHero`、`getSkill` 的调用方式保留，未知 ID 继续显示兜底名称。

需要注意的字段转换：源表的 `quality` 是从零开始的品质枚举，页面/Android 旧查询配置的 `quality` 表示星数，生成时加一。模拟器自己的接口保持原有品质编码，避免改变其业务契约。历史战报显示包含未发布武将，模拟器则继续按 `is_release` 筛选。

## 验证

```powershell
python -m unittest test.test_game_catalog test.test_sim_data test.test_intelligence_config_repository
python scripts/sync_game_catalog.py --check
python scripts/sync_intelligence_snapshot.py --output-root data/intelligence/client-9.2.2 --check
```

`test_game_catalog` 在临时目录验证副本偏差、快照清单修复、Android 投影和未知 ID 兜底，并通过 Node 执行实际生成的浏览器脚本；不修改业务数据库。

本轮验证：94 项相关 Python 测试中 93 项通过，1 项因缺少引擎 `installDist` 产物跳过；79 项相关 JavaScript 测试通过。未重新构建 Android APK。

扩大检查还发现 6 项既有测试错误，暂不纳入本轮配置整理：`test_battles_all_api` 在 Windows 清理临时库时遇到句柄未释放；`test_battle_fact_compat_api` 的 4 项测试在准备阶段缺少 `Asia/Shanghai` 时区数据；`test_team_user_protocol_fields` 期待的 `head_id` 字段缺失。前两条业务函数及成员解析函数与整理前提交比对未改动，相关错误保留在 `logs/catalog-regression-tests.log`，需要另行排查。
