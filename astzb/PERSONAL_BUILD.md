# 个人免登录版本

个人版本使用独立 `personal` 构建类型，不改变正式版的认证行为。

- 应用名称：率土助手个人版。
- 包名：`com.local.stzb.random.personal`，与原版并存，不覆盖原版数据。
- 当前版本：`1.0.5-personal`，使用本地 debug 签名安装；包含 [自动抓包恢复](AUTO_CAPTURE.md)、[完整战报 PC 口径对齐](PC_BATTLE_PARITY.md) 和 [战场空数据修复](BATTLEFIELD_EMPTY_FIX.md)。
- 直接初始化本机功能，不创建认证 ViewModel，不访问远程登录或会话校验接口。
- 兼容页、VPN 和悬浮窗的认证入口允许个人版本进入，但 Android VPN/通知/悬浮窗权限仍由系统正常申请。
- 个人版隐藏“退出登录”；“账号与区服”仍是本地游戏档案管理，与网站登录无关。

## 启动显示

个人版 Application 不再同步加载数据库和多份配置。Activity 先显示加载页面，在 `Dispatchers.IO` 上初始化资料及数据库，初始化成功后进入主界面。初始化失败时显示异常类型和信息，并提供重试按钮。相同进程只初始化一次，Activity 重建不会重复加载。

数据库初始化失败会释放半初始化的 helper，允许下次重试真正重新打开。首次安装后仍需在游戏产生数据，应用不会自行提供战报。

这改善了源码中明确存在的首屏阻塞路径，但没有取得红米 K80 Ultra / 澎湃 3.0.305.0 的设备日志，不能认定已证实原 APK 黑屏的具体原因。

## 构建

需要 JDK 17、Android SDK 35、Build Tools 35.0.1、NDK 26.3.11579264，以及完整 native 子模块。

```powershell
git submodule update --init --recursive
cd astzb
.\gradlew.bat :app:assemblePersonal :app:testPersonalUnitTest
```

输出：`app/build/outputs/apk/personal/app-personal.apk`。

Windows 如果没有创建符号链接的权限，Git 会把 native 头文件链接检出成文本，NDK 会出现 `unknown type name` 等编译错误。可在仓库根目录准备独立构建副本：

```powershell
python scripts/prepare_android_native.py
cd astzb
.\gradlew.bat :app:assemblePersonal :app:testPersonalUnitTest "-PstzbNativeJniRoot=C:\workflow\stzb_watcher\.local-android-tools\prepared-native"
```

该脚本不修改上游子模块，不需要开启 Windows 开发者模式或管理员权限。构建副本只在忽略目录中，路径按实际仓库位置调整。

请勿把缺少 native 库的包作为抓包功能可用的正式产物。链接参数启用 16 KiB ELF 页对齐；仍需在实际设备验证启动、VPN 授权、抓包和停止恢复网络。

电脑上的 SDK、JDK、构建缓存和安装包位于忽略目录，不纳入源码提交。

## 本次构建验证（2026-12-09）

- `assemblePersonal` 成功，安装包已签名（APK v2），约 74 MiB。
- 包名 `com.local.stzb.random.personal`、名称“率土助手个人版”、`PERSONAL_USE=true` 已检查。
- ARM64 / ARMv7 均包含 `libhev-socks5-tunnel.so`；APK zipalign 16 KiB 检查通过，所有打包 native 库的 ELF LOAD 段对齐均为 16384。
- 个人初始化、认证、档案共 30 项 Kotlin 单元测试通过；Windows native 准备工具 2 项 Python 测试通过。
- 全量 Android 单元测试 137 项中 134 项通过、3 项模拟器测试失败；其中完整引擎测试找不到客户端兵种特性配置表，另一个模拟器默认 ViewModel 测试列表为空。未扩大修复模拟器。
- 无连接设备，未在红米 K80 Ultra / 澎湃 3.0.305.0 上安装、启动或抓包实测。

交付文件：仓库根目录 `artifacts/STZB-personal-1.0.2.apk`。

SHA-256：`5c4c6ed62ae89a33352721b3507313c41103dc3caddc08510af26a909cb75a36`。

个人版与原版数据隔离。首次打开无需登录网站账号，但需要重新选择游戏 App 并按系统提示授权 VPN；不应为了安装而卸载原版或清除原版数据。若仍黑屏，请保留 APK 版本和启动现象，连接 ADB 后采集 `adb logcat -d` 中 `AndroidRuntime`、`StzbStartup`、`ActivityManager` 相关日志继续定位。
