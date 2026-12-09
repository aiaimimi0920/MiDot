# 本机构建产物接入记录

本文保留首次接入时的验证状态。后续已完成 Windows 三目标生产构建、本机投放和旧目录退役，最新结果见 [旧 export 退役与暂存清理](export-retirement-2026-11-13.md)。

## 依据与范围

按 `Auto/ReleaseDistribution/BUILD-ARTIFACT-INTEGRATION.md`（核对日期 2026-11-12）调整。
当前机器没有本地 Auto 目录，本次从
`C:/Users/Public/Project/_Remote/windows-desktop/Auto/ReleaseDistribution/BUILD-ARTIFACT-INTEGRATION.md`
读取规范，没有修改分发服务配置或远端文件。

新增默认构建入口 `customizations/scripts/build-release.ps1` / `build-release.py`，本机暂存后投放至本机 `Project/Release/MiDot`。
SCons 原始输出仍在 engine 的标准目录；旧 export 和 CI/诊断归档流程保持兼容。正式使用说明见 [BUILD-RELEASE.md](../BUILD-RELEASE.md)。

## 验证结果

- 10 个隔离 Python 回归通过：文件清单与哈希、服务入口/接收历史保留、重复投放、移除旧清单中的过期文件、未知/修改过的自产物拒绝、屏障互斥、写入失败与显式恢复、首次投放恢复、路径/链接/混合平台拒绝，以及完整三目标构建和模板检查编排。
- 真实当前 Windows 编辑器 `4.8.beta3.custom_build.8ae4b7dd2` 使用 `-SkipBuild -EditorOnly -StageOnly` 完成打包，复制后的编辑器通过版本、API、headless 导入及运行包不被修改检查。
- 真实检查包：`C:/Users/Public/BuildStaging/MiDot/8ae4b7dd2-7rkydyf7/package`。包含单一 MiDot.exe、SpoutLibrary.dll、许可证、说明与 SHA-256 清单，不包含源码、缓存或测试项目。
- 将该真实包投放到 **BuildStaging 下的隔离验证目录**，验证 CLI 投放成功、服务入口及接收历史保留、屏障成功移除。没有投放到监听的 Project/Release。
- 实际旧模板 `4.8.beta.custom_build.aa99fb9b9` 被 `--skip-build --stage-only` 正确拒绝，没有与当前编辑器混装。
- Python 语法编译、PowerShell 语法、UTF-8 无 BOM 与 diff 检查通过；引擎提交、补丁目录及锁文件没有因本任务改变。

本次日志：`.validation/release-integration-stage.log`、`release-integration-delivery.log`、`release-integration-stale-template.log`；真实运行检查日志位于上述暂存包的父目录。

## 未宣称完成的验证

本次没有实际执行完整生产重编译，没有生成当前提交的新 debug/release 模板；完整三目标流程采用隔离编排回归覆盖。
Linux 路径、ELF 检查和编排已实现，但本次没有在 Linux 机器实际编译或启动。
没有触发后台发布，也没有宣称 NAS 接收、目标机 GUI/GPU 及具体应用功能验收通过。
当前监听目录 `C:/Users/Public/Project/Release/MiDot` 仍只含原有 Launch/Open 服务入口，保持原状。
