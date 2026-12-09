# MiDot 本机构建与自动分发接入

## 发布来源约定（2026-11-13 修正）

MiDot 的正式首发构建统一在 Windows 笔记本完成。Windows 包继续投放到
`C:/Users/Public/Project/Release/MiDot`；Linux 包在笔记本 WSL 内编译和运行检查后，投放到
`C:/Users/Public/Project/Release/.publish/linux-x64/MiDot`。
笔记本的 ReleaseDistribution 通过 `publish_roots.linux-x64` 发布后者；接收平台仍为 Windows。
台式机和 Linux PC 的 `apps.MiDot` 已设置 `publish=false, receive=true`。
它们保留各自 `Project/Release/MiDot/.received/<平台>/<版本>` 和原有启动入口。

笔记本 Linux 构建入口：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File customizations/scripts/build-linux-laptop.ps1
```

此入口检查笔记本发布配置，通过 initializer 准备独立引擎，导入已校验的 Ubuntu 22.04 镜像到
`MiDotBuild` WSL 2，安装编译依赖，并在 WSL 本地文件系统编译 editor 和两种模板。
默认并行度 2；只有完整编译及 headless 检查通过才向笔记本的 Linux 发布目录投放。
没有复用台式机的二进制；`build_host` / `build_system` 记录真实执行构建的主机和系统。
`-PrepareOnly` 只准备和验证源码，不代表完成编译。

当前 WSL 系统功能和 WSL 3.0.5 已安装，Ubuntu 镜像与独立源码已准备，但 Windows 尚待重启。
实际 WSL 2 导入返回 `HCS_E_SERVICE_NOT_AVAILABLE`，因此笔记本 Linux 完整重编译尚未完成。
之前在台式机编译并由 PC2 首发的包保留为历史交付，不能称为笔记本构建。
安装、测试和续跑信息见 [笔记本构建与发布迁移记录](audits/laptop-publisher-2026-11-13.md)。

2026-11-13 已完成 Linux x86_64 编辑器与两种模板构建，并在 PC2 通过 headless 检查后投放。构建环境、编译兼容修复及尚未通过的 GUI 验收见 [Linux 实机记录](audits/linux-release-2026-11-13.md)。

Windows 正式构建使用笔记本上的 `scripts/build-release.ps1`，Linux 正式构建使用上面的
`scripts/build-linux-laptop.ps1`。底层通用构建器 `scripts/build-release.py` 仍可用于本地验证；
它的原生 Linux 默认目的地是 `~/Project/Release/MiDot`，笔记本包装入口会显式覆盖为
Windows 磁盘上的 Linux 发布源。构建器不上传 NAS、不编号版本，也不修改分发服务。

依据：2026-11-12 的 `Auto/ReleaseDistribution/BUILD-ARTIFACT-INTEGRATION.md`。
本次从台式机挂载路径
`C:/Users/Public/Project/_Remote/windows-desktop/Auto/ReleaseDistribution/BUILD-ARTIFACT-INTEGRATION.md`
读取该文档。这里的 `_Remote` 仅用于读文档，不作为构建输出或投放目录。

## 默认位置与职责

| 内容 | Windows | Linux |
| --- | --- | --- |
| 临时构建检查、日志、打包 | `C:/Users/Public/BuildStaging/MiDot/<提交前缀>-<随机目录>/` | `~/.cache/MiDot/build-staging/<提交前缀>-<随机目录>/` |
| 完成后的本机自产物 | `C:/Users/Public/Project/Release/MiDot/` | `~/Project/Release/MiDot/` |
| 旧自产物恢复副本 | 暂存根下 `delivery-backups/` | 暂存根下 `delivery-backups/` |

SCons 原始二进制和编译中间文件仍在本地 `engine/bin/` 等上游标准位置；它们不作为分发输入。
旧 `export/` 已退役，维护验证脚本直接读取 `engine/bin/`；不要删除该目录及其增量编译缓存。新产物目录只有一份当前平台整包，不并排堆放版本。
默认路径根据执行机器计算，不根据源码所在的远程共享路径计算。脚本拒绝 `_Remote`、符号链接和 Windows junction 路径；在其他机器构建时传入本机干净且匹配锁文件的 `--engine` checkout。

## 构建命令

Windows，工作区根目录：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File customizations/scripts/build-release.ps1
```

Linux 底层构建器命令（用于验证；正式首发使用上面的笔记本入口）：

```sh
python3 customizations/scripts/build-release.py
```

需要当前 Godot 基线支持的编译器、SDK、Python 3.10+、SCons 4.8.1+ 及 zstandard。
脚本会使用已有 PYTHONPATH，并在本工作区存在 `.tools/scons-4.8.1`、`.tools/godot-beta3-python` 时将它们作为子进程模块搜索路径；编译前检查 SCons 和 zstandard。其他环境应自行安装所需依赖，脚本不会修改系统工具链。
Windows 默认 `accesskit=no d3d12=no angle=no`，Linux 默认 `accesskit=no wayland=no x11=yes`。
两平台均使用 x86_64、`dev_build=no tests=no debug_symbols=no`，构建 editor、template_debug、template_release。
不支持混入 x86/ARM64 或其他平台产物。基线与版本后缀绑定于 `release-build.json`，升级基线时应一起审查，不能沿用旧后缀。

常用参数：

| PowerShell | Python | 用途 |
| --- | --- | --- |
| `-StageOnly` | `--stage-only` | 构建和检查完整包，但不投放、不触发后台分发 |
| `-EditorOnly` | `--editor-only` | 明确只生成编辑器包，不携带模板 |
| `-SkipBuild` | `--skip-build` | 复用已编译二进制；仍校验提交、版本、平台和运行检查，拒绝旧模板混入 |
| `-Jobs 4` | `--jobs 4` | 设置编译并行度 |
| `-EnginePath` | `--engine` | 指定本机源码 checkout |
| `-StagingRoot` | `--staging-root` | 指定 Release 外的本机暂存根 |
| `-Destination` | `--destination` | 指定本机投放位置；常规使用保持默认 |

`SkipBuild` 不证明已有二进制使用了默认生产编译参数，清单将 `reused_binaries` 标为 true、`build_flags` 标为 null。
旧 Linux `build-linux-editor.py --output ...` 保留为 CI 证据/归档入口，已有 CI 调用不改变；diagnostic 脚本仍仅生成诊断包，不能替代本入口投放。

## 包内容与检查

Windows 包根只有 `MiDot.exe` 一个 EXE，附带 `SpoutLibrary.dll`；Linux 包根只有 `MiDot` 一个 ELF 主程序。
另有引擎和相关模块许可证、`BUILD-INFO.txt`、完整 SHA-256 清单 `midot-artifacts.json`。
默认还提供 `MiDot-export-templates.tpz`，通过 Godot 模板管理器安装；模板不以多个 EXE 并排放在包根。
Windows 使用 Spout 的导出项目需要在导出 EXE 旁部署 `SpoutLibrary.dll`，模板归档也包含该 DLL。

投放前检查锁定提交、干净个人分支、基线版本后缀、PE/ELF x64、编辑器与模板版本一致、复制后的编辑器 API/headless 导入；完整构建还导出最小 PCK 并分别用 debug/release 模板运行。
模板从生成的 TPZ 解出，使用程序旁的同名 PCK 启动，兼容上游默认禁用路径覆盖的模板；检查不依赖 `--main-pack`，也不为测试放宽模板编译选项。
Linux 另外执行本机 `ldd` 缺失依赖检查。运行检查使用包外临时项目，并检查包内文件没有被运行过程修改。
这不替代真实 GUI/GPU、目标机动态库兼容性和应用项目验收，清单明确记录 `gui_verified=false`。

## 投放、重试与恢复

默认命令检查成功后自动投放。也可以先 StageOnly，审查暂存包后执行：

```powershell
python customizations/scripts/deliver-release.py C:/Users/Public/BuildStaging/MiDot/<构建目录>/package
```

投放器独占创建 `publish.lock`，只更新自产物清单中的文件。已存在的未知自产物或被改动的旧包会被拒绝，不能盲目收编旧 `export/` 或镜像删除整个项目目录。
服务管理的 `.received`、`.current.json`、`.release-state`、Launch/Open 入口和 `.git` 不会被写入、覆盖或清理。
更新前在监听目录外备份旧自产物并验证哈希；删除仅限旧清单确认拥有且新包不再包含的文件。成功完成整包校验后才移除屏障。

中途失败时保留暂存包、旧包备份和屏障。**不要直接删除屏障让后台发布半包。** 若已进入写入阶段，可显式恢复：

```powershell
python customizations/scripts/deliver-release.py --rollback
```

使用自定义目标时给恢复命令传入同一 `--destination`。恢复会读取屏障记录，检查备份及文件归属，恢复旧自产物、移除本次新增文件，校验成功后解除屏障。
若在初始校验阶段就失败，脚本尚未写入自产物；此时没有可恢复备份。应先检查错误、现有文件和屏障内容，确认没有其他写入者，再手工撤销该次屏障。
已有未知文件需要人工明确迁移归属，脚本不会通过自动删除来解决。恢复备份不自动清理；完成构建的暂存日志随对应暂存目录一起参与下面的显式清理。

后台每两分钟轮询并要求至少 300 秒内容稳定，投放完成不等于已经分发或目标机验收通过。
启动已接收版本仍使用服务提供的 `Launch-latest.cmd` / `launch-latest.sh`，本脚本不创建或替换这些入口。

## 暂存清理

```powershell
python customizations/scripts/clean-build-staging.py
python customizations/scripts/clean-build-staging.py --apply
```

默认只预览；`--apply` 才删除。`--keep 2 --days 7` 默认保留最新两份完成构建以及七天内的完成构建；`--keep` 至少为 1。可用 `--staging-root` 指定本机暂存根。

只处理本入口生成且具有有效 `midot-stage.json`、完整有效包清单的直接子目录。
构建中或中断的目录、未知旧目录、`delivery-backups/`、链接和含有链接的目录均保留。
投放与清理共用 `.stage-use` 独占锁，避免清理正在投放的包；投放失败将状态保留为 `pending`，即使随后回滚，也不会自动清理其证据。
目标目录仍有 `publish.lock` 时同样保留。进程被强制终止留下的锁必须检查确认没有活动操作后再人工处理，清理器不依据 PID 猜测是否安全。
旧版本未标记的暂存目录不会自动认领。需要清理时逐一核实；不要给未知目录补写完成标记来绕过保护。

## 回归验证

```powershell
python customizations/tests/test_release_artifacts.py
python customizations/tests/test_build_staging.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File customizations/scripts/build-release.ps1 -SkipBuild -EditorOnly -StageOnly
```

自动回归在独立临时目录检查完整投放、重复投放、旧文件清理、服务文件保留、故障屏障与显式恢复、清单篡改、混合架构、路径越界和链接拒绝。
真实仅暂存检查不会修改 Release，不会触发后台发布。
