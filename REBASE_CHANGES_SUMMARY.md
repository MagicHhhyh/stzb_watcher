# Debug-Version 分支修改总结

## 一、已提交的修改（需要保留的提交）

### 1. e0f4c87 - tmp 提交（重要功能增强）

**核心功能：优化玩家队伍统计和实时部队阵容推测**

#### api_server.py
- 新增数据库索引优化查询性能：
  - `idx_bv2_atk_team_id` on battles_v2(atk_team_id)
  - `idx_bv2_def_team_id` on battles_v2(def_team_id)
  - `idx_world_state_versions_version` on world_state_versions(version)
- 导入 `battle_lineup_index` 模块并初始化 schema
- 数据库连接超时设置：`timeout=10.0`
- 新增 `_read_materialized_player_teams()` 函数（读取物化视图 player_team_summaries）
- 优化 `/api/player_battle_teams` 接口：
  - 优先使用物化视图提升性能
  - 优化 SQL 查询，只选择必要字段避免加载大型扩展字段
  - 缓存键增加版本前缀 `v2|`
  - 支持调试模式返回详细统计信息

#### intelligence/live_army_service.py  
- **重大重构：实时部队阵容推测系统**
- 新增成员变量：`_hero_meta` 和 `_skill_meta`
- 修改 `_lineups()` 方法签名：从 `army_ids` 改为 `army_rows`（传入完整行数据）
- 新增推测阵容（inferred lineups）支持：
  - 优先使用 `latest_complete_lineups` 索引表（精确匹配）
  - 回退到 `battles_v2` 全表扫描
  - 按玩家名 + 时间窗口推测阵容（48小时窗口）
  - 返回多个候选阵容并排序
- 快照统计增加 `inferredLineups` 字段
- 阵容推测逻辑：基于玩家名一致性 + 时间接近度

#### realtime_writer.py
- 新增 `latest_complete_lineups` 索引表的实时维护
- 在战报解析时（0a/5c）同步更新索引表
- 优化入库性能

#### static/live-army-command.mjs + css
- 前端显示推测阵容的置信度和证据
- 支持多候选阵容展示
- UI 优化：增加视觉反馈

#### test/ 目录
- 新增测试用例覆盖推测阵容功能

---

### 2. a4e3bca - 修复实时部队详情面板滚动问题

**修复内容**：前端 UI 滚动优化

---

### 3. 991ec6e - 合并 feature/season-hero-id-normalization

**功能**：支持赛季武将ID自动识别（13xxxx/14xxxx → 10xxxx）

---

### 4. 42fec3f - 修复队伍统计和筛选问题，新增实时部队同盟筛选功能

**功能**：增强筛选功能

---

### 5. da8bd3c - feat:玩家队伍弹窗+全部战报功能恢复

**功能**：恢复全部战报功能

---

### 6. bfab163 - feat: 支持赛季武将ID自动识别

**功能**：赛季武将ID规范化

---

### 7. 27caf51 - Merge pull request #2 from MagicHhhyh/main

**合并提交**

---

### 8. b393155 - Add npcap download instruction for Windows users

**文档**：Windows 用户添加 Npcap 下载说明

---

### 9. d00cae8 - fix: 修复守方队伍战法位置显示错误

**修复**：守方战法位置映射

---

## 二、暂存的修改（Stash）

### 1. api_server.py
```python
# 修改启动参数
open_browser=False → open_browser=True
```

### 2. intelligence/live_army_service.py
**删除了大量调试代码和兵种匹配逻辑**（约 300 行删除）：
- 删除 `_parse_army_hero_types()` 函数
- 删除 `_parse_battle_hero_type()` 函数  
- 删除 `_match_hero_types()` 函数
- 删除兵种匹配的调试日志
- 简化攻守方技能位置映射（从镜像反转改为简单 +3）

### 3. realtime_writer.py
```python
# 删除调试日志导入
- from debug_parsing_logger import log_battle_parsing, log_army_parsing
- DEBUG_PARSING_ENABLED = True
```

### 4. static/live-army-command.mjs
```javascript
// 删除前端调试信息显示
- [DEBUG] 实时部队兵种
- [DEBUG] 置信度
- [DEBUG] 战报ID
```

### 5. world_scene/parser.py
```python
# 删除调试日志导入
- from debug_parsing_logger import log_army_parsing
```

### 6. 新增文件
- `current_profile.json` - 数据库配置文件
- `battle_lineup_index.py` - 阵容索引模块
- `debug_army_parsing.py` - 调试脚本
- `debug_battle_parsing.py` - 调试脚本
- `debug_parsing_logger.py` - 调试日志工具
- `test_hero_type_matching.py` - 测试脚本

---

## 三、Rebase 后需要重新应用的修改

### 必须保留的修改：
1. **current_profile.json** - 配置文件（解决战报读取问题）
```json
{
  "profile_id": "45.253.243.241",
  "db_path": "c:\\workflow\\stzb_watcher\\stzb_45.253.243.241.db",
  "cap_dir": "c:\\workflow\\stzb_watcher\\capture_new",
  "role_name": "主账号",
  "server_name": "45.253.243.241",
  "server_ip": "45.253.243.241",
  "bound_at": "2026-08-22"
}
```

2. **api_server.py** - 启动参数调整（如需要）
```python
open_browser=True  # 根据需求决定
```

### 可以丢弃的修改（调试代码清理）：
- 所有 `debug_parsing_logger` 相关删除
- 兵种匹配逻辑删除（这是别人的功能实现，不应删除）
- 前端调试信息删除

---

## 四、Rebase 操作计划

1. **保存重要文件**
   - 备份 `current_profile.json`
   - 备份 `battle_lineup_index.py` 等新增文件

2. **执行 Rebase**
   ```bash
   git fetch origin
   git rebase origin/main
   ```

3. **解决冲突**（预计 100+ 个文件冲突）
   - 大部分选择保留 debug-version 的修改
   - 仔细检查核心文件的冲突

4. **Rebase 后恢复**
   - 重新创建 `current_profile.json`
   - 确认所有功能正常

---

## 五、关键问题诊断

**战报读取问题（已解决）**：
- **原因**：`current_profile.json` 缺失，系统读取错误的数据库
- **表现**：前端显示"未知账号"，战报为空
- **解决**：创建正确的配置文件指向 `stzb_45.253.243.241.db`

**抓包无效问题（环境问题）**：
- **原因**：缺少 `scapy` 依赖库
- **表现**：`capture_new/` 目录为空，无抓包文件
- **解决**：`pip install scapy` 后重启服务
