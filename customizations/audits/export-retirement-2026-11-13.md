# 旧 export 退役与暂存清理

## 实施结果

- 保留 `engine/bin/` 及 `bin/obj/` 编译缓存；未修改 Godot 源码、个人提交栈或生成补丁。
- 维护脚本 `topics/editor/headless-export-teardown/verification/run.ps1` 默认从 `engine/bin/` 读取当前编辑器与 Release 模板，不再依赖旧 `export/`。
- 当前工作区 `C:/Users/Public/Project/midot/export` 的 68 个文件，共 869,017,130 字节，已移入 Windows 回收站；工作区目录已不存在。永久删除命令被自动审批策略以 `blocked by policy` 拒绝，因此采用可恢复方式。没有清空回收站，不将这些字节计为已释放磁盘空间。
- 外部 NAS 历史交付路径没有删除；现行入口文档已改为本机 `Release/MiDot`。

## 真实构建与投放

- Windows x64 editor、template_debug、template_release 均以生产参数实际构建成功，版本一致为 `4.8.beta3.custom_build.8ae4b7dd2`。这是 beta 3，不是 stable。
- 初次完整构建日志位于 `C:/Users/Public/BuildStaging/MiDot/8ae4b7dd2-dux6org4/`。模板运行检查发现上游默认禁用路径覆盖，拒绝 `--main-pack`；已在构建脚本中改为从 TPZ 解出模板，使用同目录同名 PCK 启动。
- 修复后经增量构建与完整检查的包：`C:/Users/Public/BuildStaging/MiDot/8ae4b7dd2-p02txyjz/package/`。其父目录保留构建、API、导入、导出及两个模板运行日志。
- 两个 TPZ 模板均成功运行最小导出 PCK，输出 `MIDOT_TEMPLATE_OK`；复制后的编辑器 API、headless 导入、包内容不被运行修改检查通过。
- 已投放到 `C:/Users/Public/Project/Release/MiDot`，并重新校验完整包清单；`publish.lock` 正常解除。
- `Launch-latest.cmd` SHA-256 保持 `52930FF3E2EB8F0799E196017051EA3C8AAC0898E0076D8409D02291547AD750`，`Open-latest.cmd` 保持 `127CDDA34ED336922F5BF235247724C1A4DA8CD6428C56CD2DEC59241FB44C36`。
- 原目标仅含服务入口，没有旧自产物；投放保留的空恢复备份为 `C:/Users/Public/BuildStaging/MiDot/delivery-backups/previous-xpu_axtj`。

本记录补充并更新之前的 [接入验证记录](release-artifact-integration-2026-11-13.md)：目前已完成 Windows 完整生产构建与本机投放。仍未宣称后台接收、Linux 构建、目标机器 GUI/GPU 或业务项目验收通过。

## 暂存清理与回归

- 新增 `scripts/clean-build-staging.py`，默认预览，显式 `--apply` 才删除。默认保留最新两份完成构建和七天内构建。
- 只管理具有完成状态标记且包清单有效的直接子目录；保留活动/中断构建、失败投放、未知旧目录、链接以及所有恢复备份。
- 投放与清理共用独占目录锁。失败投放保持 `pending`，即使回滚也不自动清理证据。
- 在实际暂存根执行清理，按规则保留当前包、未标记旧目录、初次检查失败目录与恢复备份，没有认领未知目录。
- 10 项投放/构建隔离测试和 6 项暂存清理测试通过。真实 failed-export teardown 测试使用新默认路径通过。
- 相关文本 UTF-8 无 BOM、Python 编译及 PowerShell 语法检查通过。
