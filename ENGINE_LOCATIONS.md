# 当前 Godot 引擎入口

源码更新：2026-11-13。本文登记当前 MiDot 源码和已有交付包。绝对路径仅适用于本机；新环境按 [README](README.md) 初始化。

## 当前源码

- 引擎目录：[engine](engine)，独立仓库，分支 `personal/main`。
- 当前引擎提交以 [stack.lock.json](customizations/stack.lock.json) 的 `integration.commit` 为准。
- 锁定官方基线：Godot **4.8 beta 3**，`c51ff06e8836a70ea905701c081bf94124dcd6ce`，见[官方发布说明](https://godotengine.org/article/dev-snapshot-godot-4-8-beta-3/)。这是 beta 发布快照，不是 stable 版本。
- 当前补丁目录：[customizations](customizations)，补丁数量以锁文件的 `patchCount` 为准；注册 31 个主题，其中纹理流初始化顺序主题已被上游吸收，不再携带个人补丁。
- `master` 与 `origin/master` 保持一致；其提交与固定发布基线分别记录在 `stack.lock.json` 的 `upstream.mirrorCommit` 和 `upstream.commit` 中。
- `engine/bin/` 是上游标准的原始编译输出，保留其中的增量编译缓存。正式构建入口为 [build-release.ps1](customizations/scripts/build-release.ps1) / [build-release.py](customizations/scripts/build-release.py)，默认在本机 Release 外暂存和检查，再投放到本机 `Project/Release/MiDot`，见[构建流程](customizations/BUILD-RELEASE.md)。旧工作区 `export/` 已退役。

`customizations/personal-history.bundle` 与补丁、锁文件共同构成当前版本的初始化输入，不能按历史备份删除。

## 最新交付包

正式首发来源统一为 Windows 笔记本：Windows 包位于 `C:/Users/Public/Project/Release/MiDot`，Linux 包的发布源为 `C:/Users/Public/Project/Release/.publish/linux-x64/MiDot`。台式机和 Linux PC 的 MiDot 已配置为只接收。笔记本 Linux 构建入口为 [build-linux-laptop.ps1](customizations/scripts/build-linux-laptop.ps1)，目前环境安装后需要重启 Windows，尚未完成笔记本 Linux 重编译。下述 PC2 的旧 Linux 交付仍可保留，但其构建来源为台式机，不能作为新流程的完成证据。

本机默认投放目录：`C:/Users/Public/Project/Release/MiDot`；Linux 对应 `~/Project/Release/MiDot`。
目录中只放当前平台的一套完整包，具体身份与 SHA-256 以 `midot-artifacts.json` 为准。

- `MiDot.exe`：Windows 编辑器主程序。
- `MiDot-export-templates.tpz`：同版本 Windows x86_64 Debug / Release 导出模板，通过编辑器模板管理器安装。
- `SpoutLibrary.dll`：Spout 运行依赖；使用 Spout 的导出游戏也须在 EXE 同目录放置此 DLL。
- `BUILD-INFO.txt`、`licenses/`、`midot-artifacts.json`：运行说明、许可证与完整文件清单。

服务提供的 `Launch-latest.cmd` / `Open-latest.cmd` 用于访问已接收版本。投放成功不代表后台接收完成，也不替代目标机器 GUI/GPU 验收。

Linux PC2 已投放 `4.8.beta3.custom_build.919f0283e` 完整包：编辑器为 `/home/mjc/Project/Release/MiDot/MiDot`，同目录提供 Linux x86_64 Debug / Release 模板 `MiDot-export-templates.tpz`。后台接收入口为 `launch-latest.sh` / `open-latest.sh`。实机 headless 导入、补丁 API 和两种模板检查通过；新版 GUI 启动检查超时，尚未通过图形验收。详见 [Linux 构建与实机记录](customizations/audits/linux-release-2026-11-13.md)。

历史记录：`C:/Users/Public/nas_home/godot/export/MiDot-20261002-pr1` 曾对应 `4.8.dev.custom_build.38b6ddee7`，不作为当前版本入口。本次清理只涉及当前 MiDot 工作区的 `export/`，不删除该外部历史路径。

## 维护边界

当前仓库不再包含 `archive/`，已有克隆中的本地遗留归档可以删除，不作为源码、测试或运行入口。正式测试输入和脚本在 `customizations/tests/` 或各主题的 `verification/`，运行产物写入独立临时目录。

构建与目录清理不修改系统文件关联或其他项目的引擎路径与版本 pin。其他项目是否切换到新引擎，应在该项目内单独验证；本文不宣称完成了 RoleNPR 等项目的业务验收。
