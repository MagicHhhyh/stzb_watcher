# 从官网补录武将和战法

适用于 PC 源码运行模式。启动更新后的服务，访问：

```text
http://127.0.0.1:8080/catalog-import
```

指挥台顶部也有“官网资料导入”入口。

粘贴资料地址，点击“解析预览”，核对后点击“加入配置”。已有 ID 默认不覆盖；确认差异并勾选更新后，才会合并官网明确提供的字段。未提供的成长、初始战法 ID、细节/效果关联等字段保留原值，不按空值覆盖。

支持地址：

- 武将：`https://stzb.163.com/herolist/100841.html`
- 战法：`https://stzb.163.com/jinenglist/200301.html`

## 接口

### 解析预览

`POST /api/catalog/import/preview`

```json
{"url":"https://stzb.163.com/herolist/100841.html"}
```

返回 `kind`、`id`、`name`、`fields`、`details`、`imageUrl`、`sourceUrl`、`sourceSha256`、`exists`、`changes` 和 `warnings`，不修改配置。

`fields` 使用配置表的存储单位：武将 `cost` 为页面统率值的 10 倍，基础属性为页面值的 100 倍，品质枚举比星数小一。导入页面会转换成可读数值展示。

### 确认写入

`POST /api/catalog/import`

```json
{
  "url":"https://stzb.163.com/herolist/100841.html",
  "sourceSha256":"替换为预览返回的64位SHA-256",
  "overwrite":false
}
```

创建新条目也可直接只传 `url`。更新已有条目必须显式传 `overwrite:true` 和预览校验值。服务重新读取官网，若内容已变化返回 409，需重新预览。已有 ID 未显式更新也返回 409。

写接口沿用 `STZB_API_TOKEN` 校验；配置了该环境变量时，在 `X-STZB-Token` 请求头中传令牌，或使用 `Authorization: Bearer ...`。网页可在“访问令牌”处填写，不保存在浏览器本地存储中。

成功返回 `action`（`created` / `updated`）、`imageLocalUrl` 和 `displayOnly` 等信息。URL 不合法返回 400，页面结构/图片内容无法识别返回 422，读取官网失败返回 502，源码模式以外暂返回 503。

## 写入位置与生效方式

- 名称和明确属性写入唯一源目录的 `hero_table.csv` / `skill_table.csv`。
- 原文 URL、校验值、导入时间、已采集字段、图片来源和资料完整性写入同目录的 `official_imports.json`。它是导入记录，不是另一份手工维护名单。
- 图片按实际 JPEG/PNG/WebP 格式保存到 `static/catalog-images/heroes/` 或 `skills/`。
- 自动同步情报快照、清单/校验和与 Android 派生资源。
- 刷新 PC 名称映射、资料仓库和页面数据缓存，向已连接页面推送资料变更事件；无需每次补录后重启。首次安装接口代码仍需重启服务。
- 不修改业务数据库或历史战报事实。Android 更新需要重新构建 APK。

多个导入写入串行处理；单个文件使用替换写入。同步/刷新失败时，恢复本次涉及的源表、记录、图片及派生文件，避免只写入半套配置。

## 资料完整性

官网 HTML 没有完整的成长值、执行规则和全部内部关联 ID。新武将先以 `is_release=0` 加入，用于识别、历史战报和资料展示；新战法标记 `displayOnly`，不自动进入模拟器可选名单。已有完整配置不会因为补录被清空。官网展示图标有时是通用兵种图，不代表每个战法都有独立图标。

详情接口对补录条目标记 `evidenceClass: OFFICIAL_WEB`，在 `officialSource` 中返回来源和完整性信息，区别于原始客户端配置。补录不表示已经实现该战法的模拟效果。

HTTP 下载仅接受指定的官网资料路径及已知图片 CDN，每次重定向重新校验目标。HTML 上限 2 MiB，图片上限 8 MiB，单次读取超时 15 秒；不执行页面中的脚本。

## 验证

```powershell
python -m unittest test.test_official_catalog test.test_game_catalog test.test_sim_data
node --test test/js/catalog-import.test.mjs
python scripts/sync_game_catalog.py --check
```

已通过接口实际补录刘秀（100841）、未雨绸缪（200301），验证了本地图片 HTTP 读取、PC 名称热刷新及资料详情来源标记。

本轮 78 项相关 Python 测试、11 项 JavaScript 测试通过；CSV 编码和换行修正后，15 项导入/统一资料测试及 4 项解析测试再次通过。未构建 Android APK；EXE 模式的持久化导入尚未实现。

补录属于本地配置增量；`battle-engine/SOURCE.json` 继续记录原始上游引擎来源，不代表补录后的 CSV 仍与上游逐字节相同。以后重新执行整个引擎的上游同步前，需要保留并合并本地补录，避免覆盖这些条目。
