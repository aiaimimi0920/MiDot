# 笔记本统一构建与多平台发布迁移

日期：2026-11-13。用户明确要求 Windows 笔记本负责初始编译和产物存储，台式机与 Linux PC 通过同步取得本地版本，并授权安装环境及修改 Auto/ReleaseDistribution。

## 当前结论

发布规则修改、三机部署、单元测试和隔离的真实 NAS 跨机分发验证已完成。
笔记本 Linux 构建的重启前准备已完成，实际完整编译尚未完成：Windows 新启用的虚拟化功能要求重启，WSL 2 导入返回 `Wsl/Service/RegisterDistro/CreateVm/HCS/HCS_E_SERVICE_NOT_AVAILABLE`。未自动重启或关闭用户应用。

## Windows 笔记本环境

- 当前机器：`CODE`，发布身份 `windows-laptop`，约 16 GiB RAM。
- `Microsoft-Windows-Subsystem-Linux` 和 `VirtualMachinePlatform` 原先均为 Disabled，已用 `-NoRestart` 启用；两者均返回 `RestartNeeded=True`。
- 固件虚拟化和二级地址转换支持均为 True；当前尚未启动 Hypervisor。
- 官方 WSL 3.0.5 x64 MSI 的 Authenticode 签名为 Valid，签名者 Microsoft Corporation；安装退出码为 0。
- `wsl --version` 已返回 WSL 3.0.5.0、内核 6.18.58.1-1。
- Ubuntu 22.04 WSL amd64 rootfs 来自 Canonical 官方目录，SHA-256 与同目录 SHA256SUMS 一致：`1483cc5c1dce13064f774834cbffdff226559fd522a67a381a8ea77d63fb4109`。
- 安装和镜像暂存：`C:/Users/Public/BuildStaging/MiDotLinuxLaptop`；WSL MSI 与安装日志位于其上级 `BuildStaging`。
- 独立引擎：`MiDotLinuxLaptop/919f0283ee110fa66c31f468c1a8112a0cbd7bf7/source/engine`，由 `initialize-engine.ps1` 创建，官方 origin 已恢复；66 补丁、锁定提交及干净工作区验证通过。

官方参考：<https://learn.microsoft.com/en-us/windows/wsl/install-manual>、<https://github.com/microsoft/WSL/releases/tag/3.0.5>、<https://cloud-images.ubuntu.com/wsl/jammy/current/>。

## 发布目录与读写责任

| 机器 | MiDot 写入/发布来源 | 接收 |
| --- | --- | --- |
| Windows 笔记本 | `C:/Users/Public/Project/Release/MiDot`：Windows；`C:/Users/Public/Project/Release/.publish/linux-x64/MiDot`：Linux | windows-x64 |
| Windows 台式机 | `apps.MiDot.publish=false` | windows-x64，原有本地入口 |
| Linux PC | `apps.MiDot.publish=false` | linux-x64，原有本地入口 |

新增 `publish_roots` 仅扩展发布源，不修改 NAS 的 `<app>/<platform>/versions` 协议、不更改接收目录或启动器指针语义。普通扫描跳过 `.publish`；额外发布根必须为受支持的非本机平台、独立绝对目录且配置 NAS 锁。包内二进制仍必须属于单一指定平台。完整包稳定窗口、锁屏障、清单最后提交、校验和历史保留规则保持原行为。

旧 Linux 包仍保留，其构建来源仍如实记录为台式机；没有复制回笔记本并伪装为新的笔记本构建。笔记本 Linux 发布目录目前没有正式 MiDot 产物。

## 修改与部署

- 服务权威源码仍位于台式机 `C:/Users/Public/Project/Auto/ReleaseDistribution`，本机通过 `_Remote/windows-desktop/Auto/ReleaseDistribution` 维护。
- 修改 `release_agent.py`、增加 `test_publish_roots.py`，更新 `configure.py`、`deploy-atomic.py`、三机配置样例和接入文档。
- 运行时部署位置为各机 `~/ReleaseDistribution`。部署持有原有 `state/agent.lock`，逐个原子替换脚本并保存配置；未清空 state、manifest 或已有接收目录。
- 三机 `release_agent.py` SHA-256 均为 `894c8b6f2933ebd4aa78debf4a80b3a620a6dea817adcb6c114e1c1a0e77c343`。
- 旧脚本与配置备份在各机 `~/ReleaseDistribution/migration-backups/<UTC时间>/`；权威源码备份在笔记本 `BuildStaging/MiDotLinuxLaptop/distribution-source-backup/`。
- 回退时暂停重叠调度、持有服务锁并成套恢复对应脚本/配置，保留所有 state 与产物。恢复旧配置会恢复旧的发布责任，需要明确核对。

MiDot 新增 `build-linux-laptop.ps1` / `.sh`。PowerShell 入口验证笔记本配置、准备独立引擎、校验镜像后导入专用 `MiDotBuild`；Bash 入口安装依赖、使用普通 `midot` 用户在 WSL 本地文件系统编译，完整检查后直接投放到笔记本 Windows 磁盘的 Linux 发布根。默认 jobs=2。通用构建清单新增实际 `build_host`、`build_system`；复用二进制时两者为 null，避免虚构构建来源。

## 验证证据与限制

- 三台设备分别运行服务 20 项单元测试，均通过，包含原有 14 项和新增 6 项。
- MiDot 产物投放 10 项、暂存管理 6 项测试通过；新 PowerShell 入口语法解析与 Bash `-n` 检查通过。
- 笔记本 `build-linux-laptop.ps1 -PrepareOnly` 实际运行成功，initializer 两次验证通过。
- 完整入口也实际运行到 WSL 导入步骤，并按预期保留源码后停止于上述 HCS 错误。WSL 管理输出使用 `WSL_UTF8=1`，退出时恢复原环境和控制台编码。
- 部署后的三机正式调度在 07:12–07:14（UTC+08:00）均记录 errors=[]，没有误发布旧 MiDot 包。
- 隔离真实 NAS 测试使用 `nas-release:Acceptance-MultiPublish-20261113`、独立输出和状态目录，仅使用 ELF 头测试夹具，不冒充可运行引擎。
- 笔记本发布与 Linux PC 接收 ID：`20261112T230833996987Z-6c75606eceb71eee`；接收器完整性与重复轮询幂等检查通过。两机生产 MiDot 的 `.current.json` 前后字节一致。
- 证明文件：笔记本 `~/ReleaseDistribution/qa-multipublish-20261113/publish-proof.json`，Linux PC 同目录 `receive-proof.json`。
- 尚未验证：重启后的 WSL 2 导入、Ubuntu 内工具链安装、新入口完整编译、笔记本正式 Linux 包发布，以及新包在 PC2 的 GUI 验收。

## 重启后的继续入口

在笔记本保存工作并重启 Windows 后，在 MiDot 根目录执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File customizations/scripts/build-linux-laptop.ps1
```

无需再从台式机取得二进制。完成后核对笔记本生成的 `midot-artifacts.json`、后台 published 记录、Linux PC received 记录及其启动器完整性，再执行目标机运行验证。原 Linux 图形启动超时问题仍须单独确认。
