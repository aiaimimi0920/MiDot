# Linux x86_64 完整构建与实机投放

后续修正：用户要求正式版本必须在 Windows 笔记本编译并首发。本文如实保留此前台式机 WSL 构建和 PC2 首发的历史证据，不代表满足该来源要求。新发布规则与笔记本环境准备见 [迁移记录](laptop-publisher-2026-11-13.md)。

日期：2026-11-13。目标机器为 Linux PC2（Debian 13，x86_64）。

## 版本与构建环境

- 官方基线：Godot 4.8 beta 3，`c51ff06e8836a70ea905701c081bf94124dcd6ce`；这是 beta 快照，不是 stable。
- 个人集成提交：`919f0283ee110fa66c31f468c1a8112a0cbd7bf7`，66 个补丁。
- 二进制版本：`4.8.beta3.custom_build.919f0283e`。
- 构建机器：Windows 台式机的 WSL Ubuntu 22.04，源码和编译缓存位于 WSL 本地 ext4。
- 工具链：GCC 11.4、Python 3.10、SCons 4.8.1、zstandard 0.25.0；并行度 4。
- 构建入口：`customizations/scripts/build-release.py --stage-only --jobs 4`。
- 构建参数与包内 SHA-256 以交付包的 `midot-artifacts.json` 为准；本轮实际编译 editor、template_debug、template_release，没有使用 `--skip-build`。

Linux PC2 未安装完整编译工具链，且现有应用造成较高内存和 I/O 压力，因此在 WSL 构建，再在 PC2 验证后投放。没有关闭用户现有应用，也没有重启机器。

## 编译兼容修复

首轮 Linux Debug 模板编译发现 Spine 的 `SpineAnimationTrack.cpp` 使用 `FLT_MAX`，却未显式包含 `<cfloat>`。个人提交 `919f0283e` 添加该头文件，topic 为 `animation.spine-runtime`，并更新主题验证说明。

修复遵循个人提交栈流程：提交后运行 `export-patches.ps1 -Replace`、`verify-stack.ps1` 和 `verify-stack.ps1 -RunTests`。补丁目录、series、锁文件和历史 bundle 一致。现有 Windows 发布包仍为 `8ae4b7dd2`，没有因本轮 Linux 构建替换它。

## 已通过的检查

- Linux 环境下，产物投放测试 10 项、暂存管理测试 6 项通过。
- WSL 中 editor 和两种模板均构建成功，完整构建进程退出码为 0。
- WSL 中 Spine 的 import、class、invalid、atlas 四项运行检查通过。
- 构建器完成版本、API、headless 导入、PCK 导出，以及从 TPZ 解出的 Debug / Release 模板运行检查。
- PC2 上检查包清单、精确提交、版本和 SHA-256；`ldd` 无缺失依赖。
- PC2 上编辑器 headless 导入与补丁 API 检查通过；两种模板均输出 `MIDOT_TEMPLATE_OK`。
- PC2 验证前后包内容不变，投放器完成整包校验，保留服务启动入口，移除本轮 `publish.lock`。

## 图形界面验收限制

新 `919f0283e` 编辑器在 PC2 的图形启动检查超时，尚未完成 GUI 可用性验收。包清单保持 `gui_verified=false`，目标验证记录保持 `gui_startup_passed=false`。

检查期间 PC2 的 8 GiB swap 曾耗尽，观察到较高内存/I/O pressure 和进程等待磁盘页；这说明测试环境存在压力，但不足以排除代码或图形驱动问题。旧 `8ae4b7dd2` Linux 编辑器曾在 Intel HD Graphics 4600 / Mesa 25.0.7 上完成 OpenGL 启动并退出 0，该结果不能替代新版本验收。后续应在资源充足时验证新版本图形启动和实际项目；Haswell 核显优先使用 Compatibility 渲染器。

## 产物与证据位置

- WSL 构建工作区：`/home/mimi/BuildStaging/MiDotLinux-20261113`。
- WSL 完整暂存：`/home/mimi/.cache/MiDot/build-staging/919f0283e-ppd67sjw`。
- PC2 验证暂存：`/home/mjc/.cache/MiDot/build-staging/919f0283e-linux-pc-20261113`。
- PC2 验证结论：上述目录中的 `target-verification.json`，以及 `target-*.log`；构建日志一并保留。
- PC2 正式自产物：`/home/mjc/Project/Release/MiDot/MiDot`。
- Linux Debug / Release 模板：同目录 `MiDot-export-templates.tpz`，通过编辑器模板管理器安装。
- 后台接收后的入口：同目录 `launch-latest.sh`；它读取服务维护的 `.current.json`，不是直接启动自产物。

编辑器 SHA-256：`b624c8c9044dcfcdcb990ccd12b7b8ca2581e5c12cd78d93fd2f96bb3623379a`。

模板包 SHA-256：`2d25090dac343725b155a86341a607669e781ff484c4fc8c2d6dffaf426e25ee`。

## 自动发布与接收结果

2026-11-13 05:08:40（UTC+08:00），后台 `last-result.json` 同时记录 published 和 received，errors 为空。版本 ID 为 `20261112T210807104989Z-44115157de35cd2f`，平台 `linux-x64`。

`.current.json` 已指向 `/home/mjc/Project/Release/MiDot/.received/linux-x64/20261112T210807104989Z-44115157de35cd2f`。调用服务启动器的 `verified()` 校验通过，接收包的 MiDot 清单与自产物完整一致，版本为 `4.8.beta3.custom_build.919f0283e`。这证明启动入口的数据和文件校验链已就绪，不表示 GUI 验收通过。本轮未再次通过启动入口拉起图形进程。
