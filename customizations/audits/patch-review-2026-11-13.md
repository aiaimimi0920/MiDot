# 个人补丁与维护文档审阅

## 修复状态（2026-11-13）

下方原始审阅保留问题发现时的证据与提交编号；本节记录后续获授权实施的修复，原始“本轮未修改源码”等表述仅指审阅阶段。

当前集成提交为 `8ae4b7dd215b987993dfa2d3aaa4caf12eaf6cee`，官方基线保持不变；目录现有 65 个补丁、30 个活动主题，另保留 1 个已吸收主题的历史文档与验证入口。

| 项目 | 修复结果 |
| --- | --- |
| R1 | setter 遍历目标链，拒绝间接循环且不改变原有连接；增加两节点、三节点和引用计数回归。 |
| R2 | pending state 分别记录锁定基线与镜像；回归直接 Finalize，不再先手工 export；另外拒绝向旧基线降级，以免普通 rebase 将上游提交混入个人栈。 |
| R3 | 五个 runner 共用直接进程执行器，保留本次启动的进程句柄，超时只结束该进程；传入 console 包装器路径时直接启动旁边的实际引擎，避免遗留子进程；删除按 exe 扫描清理和用户目录外置清理依赖。 |
| R4 | 逐块保留原始字节，完整行再解码，跨块保留 CRLF 状态；增加 stdout/stderr 中文、emoji 和无末尾换行测试。行队列改用读取游标，定期压缩已消费前缀，避免逐行头删和长期保留已读取内容；增加双流各 4096 行顺序回归。 |
| R5 | 在图像副本上移除 mipmaps；拒绝空的准备结果，检查帧追加成功；回归导出、读回及输入不被修改。GIF 两种 importer 在解码前限制帧数。 |
| R6 | runner 设置 engine 工作目录并提供 EnginePath 参数；直接启动引擎，不再依赖 rtk；实际从 MiDot 根目录验证成功。 |
| R7 | 在本地个人分支安全备份后 rebase 移除注释提交；统一重新导出，没有手改生成补丁。主题 README 标记 absorbed，说明 CORE 注册路径。 |
| R8 | 原 24 个主题的当前来源段改为按 topic 查询 stack.lock.json；主入口不再硬编码易过期的个人提交和补丁数量；post-light 跟进说明也改为锁文件来源。 |

额外修复：Script 文档 API 的 method/signal 参数字典加入 enumeration 元数据，并增加真实枚举参数回归；GifExporter 文档明确全部帧缓存及内存增长关系。

验证证据：

- `patch-fixes-build-final.log`：Windows editor，tests=yes，编译成功，版本 `4.8.beta3.custom_build.8ae4b7dd2`，与锁定集成提交一致；构建设置 accesskit=no、d3d12=no，与本地已安装依赖对应；未发布新模板。
- `patch-fixes-cpp.log`：87 个选定用例、10873 个断言通过，包括新增边界和双流各 4096 行队列回归。较宽的 GUI 用例集合仍打印既有 draw 上下文诊断，不宣称日志零错误。
- `patch-fixes-theme/cpp.log`：通过正式动态主题 runner 从工作区根执行，57 个用例、2371 个断言通过，runner 的错误日志门禁通过。
- `patch-fixes-process-probe.log`：原失败输入现返回 `["中","line"]`。
- `patch-fixes-verify-stack.log`：65 个补丁的一致性和活动主题检查通过；已吸收主题另外显式运行 verifier 通过。
- Spout、Spine、legacy main-screen dock、headless failed-export 四个修改过的 runner 均通过实际 smoke。
- `verification-process.ps1`：参数引号/空格/尾反斜杠、退出码、超时以及无关同 exe 进程保留通过；额外传入真实 Godot console 路径，确认超时后没有遗留实际引擎。

GUI 限制：动态主题 Runtime/Editor 两次尝试均在当前会话创建 OpenGL 上下文时失败，未进入主题验收逻辑；日志在 `patch-fixes-theme-runtime/` 与 `patch-fixes-theme-editor/`。已按本次启动的父子进程身份清理失败尝试，不能将 headless 通过解释为 GUI 通过。后续直接启动真实 EXE 的 C++ runner 已通过，证据为 `patch-fixes-theme-direct/cpp.log`。

所有日志位于工作区 `.validation/`。维护脚本集成测试已全部通过，最终结果见 `patch-fixes-stack-tests-final.log`；后续执行器包装器修复与日志后缀调整也通过了独立进程回归及正式 C++ runner。最终检查没有本次测试遗留的 Godot 进程。源提交保留每项一个主题 trailer；移除已吸收提交前的恢复引用为 `refs/patch-stack/backups/review-fixes-before-retirement`。

性能候选中，本次落实了行队列和导入帧数上限的局部改进；文字塑形缓存、ColorScheme 采样和真正流式 GIF 编码没有作为已确认缺陷改写。它们需要各自的性能基线及兼容性设计，原审阅没有承诺其加速收益。外部 GPU 项目的全场景验收也不由此次局部回归替代。

## 修复后复查补充

再次复查确认并修复了两项维护脚本遗漏，没有修改引擎源码或个人提交栈：

1. stdout 输出 `DONE` 且末尾不换行，stderr 输出 `ERROR: probe` 时，原合并日志成为 `DONEERROR: probe`，行首错误检测漏报。现在在两路非空内容之间按需补换行，独立日志不变；新增回归已通过。
2. Template 模式传入 console 包装器时，原流程先改名复制为 `godot.dynamic-theme-template.exe`，实际启动返回 `Invalid wrapper executable name.`（退出码 -1）。现在在复制前解析旁边的实际引擎，同时覆盖官方支持的四种 console 命名形式；新增复制来源和命名回归已通过。

复查验证：真实引擎 console 路径超时清理继续通过；正式动态主题 C++ runner 通过（57 用例、2371 断言），日志为 `.validation/patch-followup-theme/cpp.log`。维护脚本完整集成回归全部通过，日志为 `.validation/patch-followup-stack-tests.log`；Spout、Spine、旧主屏 dock 和 headless 导出失败退出四个 smoke runner 也再次通过。脚本语法、UTF-8 无 BOM 与 diff 检查通过。原有 GUI OpenGL 会话限制仍然存在，本轮不修改 Godot 原生渲染代码来绕过它。

## 原始审阅记录

审阅日期：2026-11-13。范围为 31 个主题、61 个个人补丁及其维护脚本和文档；不开展 Godot 原生代码或第三方 vendor 的全面审计。本轮未修改引擎源码、个人提交栈或生成补丁。以下源码位置均用于定位个人补丁引入的实现。

审阅基线：`c51ff06e8836a70ea905701c081bf94124dcd6ce`；个人集成提交：`66f2ed7bbb8b614b6244f5964142db7d0d4cc37c`。上游镜像提交为 `798e627baf40842d483cd5b11f05958bd059fda2`，与发布基线不同。

## 优先处理项

### R1：P1，ColorRoleTransform 间接循环导致进程崩溃

位置：`engine/modules/color_scheme/color_role_transform.cpp:220`，主题 `ui.color-role-transform`，补丁 0014。

`set_lerp_transform` 只排除直接引用自身，允许 A→B→A。子资源 changed 信号通过 `_on_lerp_transform_changed` 再次发射 changed，产生同步递归；resolve 阶段的 visited 检查无法阻止 setter 阶段崩溃。间接强引用环也存在释放问题。

隔离子进程探针执行 `a.lerp_transform = b; b.lerp_transform = a`，仅打印 BEFORE_CYCLE，未到达 AFTER_CYCLE，退出码为 3221225477（0xC0000005）。证据：`.validation/patch-review-color-cycle.log`；探针：`.tools/patch-review-20261113/color_cycle.gd`。

建议在赋值和断开旧连接前遍历目标链，拒绝循环并保持原状态；增加两节点、三节点循环、changed 通知与释放测试。不能仅加强 resolve 的防环。

### R2：P1，固定发布基线后的冲突恢复校验错误

位置：`customizations/scripts/update-engine.ps1:76`、`:146`。

这是本次升级新增固定基线支持中的遗漏：pending state 将 `originalBase` 保存为上游镜像 `$mirror`，Finalize 却用它比较目录锁的 `upstream.commit`。固定发布基线后这两个提交可以合法不同。

独立仓库复现：基线 A、镜像 B、个人分支 A+patch；更新至 C 发生冲突，人工解决并完成 rebase 后，直接 `-Finalize` 返回退出码 3：`Catalog changed outside the pending update.`。当前真实引擎未用于制造冲突。证据：`.validation/patch-review-recovery.log`；探针：`.tools/patch-review-20261113/recovery_probe.py`。

建议分别保存锁定基线与镜像身份，分别校验。新增“固定基线与镜像不同→冲突→解决→直接 Finalize”的集成用例；先手工 export 再 Finalize 会掩盖问题。

### R3：P1，验证脚本可能误终止其他项目编辑器

动态主题 runner 的 `Get-VerificationProcesses` 使用“命令行含项目路径 OR 可执行文件路径相同”筛选，finally 终止所有不在初始 PID 集合中的匹配进程。测试期间新开的其他项目编辑器也会命中。

同类实现还存在于以下主题的 `verification/run.ps1`：`media/spout`、`animation/spine-runtime`、`editor/headless-export-teardown`、`editor/legacy-main-screen-dock-cleanup`；它们主要按 exe 路径筛选。

建议跟踪本次启动的 PID、进程创建时间与子进程关系；项目路径只作为附加校验。不能把同一可执行文件的所有新进程视为测试产物。本项由代码路径确认，未通过实际终止用户编辑器验证。

### R4：P2，Process 跨读取块破坏 UTF-8 和 CRLF

位置：`engine/core/io/process.cpp:67`，主题 `runtime.process-api`。

每个管道块单独 UTF-8 解码，并在块内转换 CRLF。探针将“中”的字节拆开写入，再将 CR 和 LF 拆开写入，实际结果为 `["���","line",""]`，预期为 `["中","line"]`。这是流解码状态问题，与字体无关。

建议缓存未完成的原始字节和换行状态，完整行再解码；覆盖 stdout/stderr、中文、emoji、跨块 CRLF 与 EOF。证据：`.validation/patch-review-process.log`；探针：`.tools/patch-review-20261113/process_split.gd` 和 `split_output.py`。

### R5：P2，GIF mipmap 图像导出失败且 write_frame 虚报成功

位置：`engine/modules/gif/image_frames.cpp:94`、`gif_exporter.cpp:57`、`:183`；主题 `media.gif-support` 和 `media.gif-streaming-exporter`。

4×4 RGBA8 图像生成 mipmaps 后数据长 84 字节，代码按无 mipmaps 的 64 字节解释。`ImageFrames.save_gif` 返回 30；GifExporter 创建空图像后只检查引用是否为空，add_frame 拒绝该图像，write_frame 仍返回 true。

建议在副本上清除 mipmaps 或只读取基础层，检查 prepared image 是否为空图像，并确保实际追加成功才返回 true。补充含 mipmaps、压缩图像和失败后帧计数测试。证据：`.validation/patch-review-gif.log`；探针：`.tools/patch-review-20261113/gif_mipmap.gd`。

### R6：P2，动态主题 C++ runner 未设置正确工作目录

`customizations/tests/verify-dynamic-color-theme.ps1:74` 的 Start-Process 未设置 WorkingDirectory。Godot 测试入口在 `engine/main/main.cpp:739` 按进程 cwd 查找 `tests/data`，`--path` 不替代进程 cwd。按文档从 MiDot 根目录运行会找不到数据；应明确设置为 engine 根。

该 runner 还强依赖个人工具 `rtk.exe`，并可调用用户目录外置清理脚本，影响可移植性与清理行为的可审计性。建议直接启动引擎，或显式声明并验证工具前提。

### R7：P2，已被上游吸收的主题仍被描述为必要修复

`runtime.texture-streaming-init-order` 的补丁 0022 只剩一行注释变更。锁定基线已经在 CORE module initialization 注册设置，但 README 仍写由 RenderingServer::init 注册且锁定基线存在缺陷。

建议先纠正文档中的实际生命周期与 upstream status；后续维护提交栈时将此主题标记为 absorbed，移除无行为价值的个人提交并统一导出。不要手工删除生成 patch 或修改 lock。

### R8：P2，24 个主题的当前来源哈希已过期

对所有主题 README 的 `Consolidated source` 段进行匹配，有 24 个主题所列 40 位 source hash 不在当前锁定主题提交集合中。这不包括 Legacy history 中有意保留的历史身份。

建议当前来源统一指向 `stack.lock.json` 中按 topic 查询的 sourceCommit；历史哈希明确标注历史用途，避免每次 rebase 人工维护多份当前身份。

## 逐主题结论

“未发现新增确定问题”仅表示本轮审阅未识别出问题，不代表覆盖所有平台、GPU 或资源输入。编号为 series 中的顺序。

| 主题 | 补丁 | 审阅结论与建议 |
| --- | --- | --- |
| runtime.process-api | 1、23、28 | 修复 R4；大输出读取时 Vector 头删的开销可后续测量。 |
| scripting.gdscript-helper | 2、57、60 | 未发现新增确定问题；保留语言初始化、编辑器与运行时边界验证。 |
| media.gif-support | 3 | 修复 R5；导入帧数上限宜在解码前生效，避免先全量解码再截断。 |
| media.spout | 4 | 清理脚本存在 R3；真实发送/接收及 GPU 互操作仍需独立验证。 |
| animation.spine-runtime | 5、24 | 清理脚本存在 R3；本轮审阅集成边界，不声称审计完整第三方 runtime。 |
| ui.dynamic-color-theme | 6、39–56、59、61 | 修复 R3/R6；维持静态编辑器颜色隔离与缓存失效测试。 |
| branding.windows-icons | 7 | 未发现新增确定问题；发行产物图标验证与源码审阅分开记录。 |
| ui.texture-button-hit-test-api | 8 | 未发现新增确定问题。 |
| security.encrypted-key-reversal | 9 | 保留其文件格式兼容性说明，不将字节反转描述为额外加密安全性。 |
| scripting.script-documentation-api | 10 | README 对参数 enumeration 元数据的描述与参数字典实现不完全一致；增加枚举参数用例并校正文档。 |
| media.gif-streaming-exporter | 11 | 修复 R5；API 目前缓存全部帧，文档应突出内存随帧数增长。 |
| branding.main-icon | 12、25 | 未发现新增确定问题；保持资源变更与 PCK 尺寸断言联动。 |
| build.profiles.fortune-wheel | 13 | 未发现新增确定问题；模板/profile 构建结果不能由 editor 测试替代。 |
| ui.color-role-transform | 14 | 优先修复 R1。 |
| ui.button-state-layers | 15 | 未发现新增确定问题；保留禁用、hover、pressed 与焦点组合检查。 |
| ui.stylebox-elevation | 16 | 未发现新增确定问题；动态复制与静态复用边界继续受测试保护。 |
| ui.texture-button-state-text | 17 | 未发现新增确定问题；文字塑形缓存属于待基准验证的优化候选。 |
| ui.theme-string-items | 18、58 | 未发现新增确定问题；保留与新增原生 sound theme 类型共存测试。 |
| ui.button-text-icon | 19 | draw 路径会重新塑形，可评估按文字、字体、尺寸和语言缓存。 |
| ui.custom-icon-font | 20 | 未发现新增确定问题；字体切换应与文字图标缓存失效一起验证。 |
| ui.checkbox-state-text | 21 | 未发现新增确定问题；和其他文字图标统一评估塑形开销。 |
| runtime.texture-streaming-init-order | 22 | 已无行为变更，见 R7。 |
| editor.headless-export-teardown | 26 | 清理脚本存在 R3；保留真实 headless 导出退出回归。 |
| editor.legacy-main-screen-dock-cleanup | 27 | 清理脚本存在 R3；保留旧接口 dock 生命周期回归。 |
| geometry.triangle-mesh-refit | 32、33、36 | 未发现新增确定问题；需要仓内可运行的 refit 与重建结果等价测试。 |
| geometry.triangle-mesh-build | 31 | 未发现新增确定问题；性能结论需固定数据集与构建基线。 |
| geometry.surface-decode | 35 | 未发现新增确定问题；建议加入压缩、索引与格式组合的解码对照。 |
| rendering.unjittered-projection | 34 | 未发现新增确定问题；需要 GPU 与不同渲染路径证据。 |
| rendering.viewport-parent-order | 37 | 未发现新增确定问题；建议自包含父子变更/移除回归。 |
| rendering.ssr-reprojection-boundary | 38 | 未发现新增确定问题；边界和画面结果需 GPU 验证。 |
| rendering.material-post-light | 29、30 | 保留 headless 解析检查；历史外部项目结果不等同于当前基线 GPU 验证。 |

## 性能与验证改进的边界

文字图标重复塑形、Process 行队列头删、GIF 全帧缓存与先解码后限帧，均有明确优化候选位置，但本轮没有量化加速收益。ColorScheme 取色采样会改变结果，TriangleMesh 数据路径调整涉及正确性，不宜仅为减少代码或分配而直接改动。

部分主题 verifier 主要检查源码字符串是否存在；这只能证明接口或实现标记存在，不能代替运行行为验证。geometry/rendering 文档引用外部项目，应将最小回归移入本仓库并记录渲染后端、硬件、命令和基线。

## 本轮验证与修改范围

- 使用当前 `4.8.beta3.custom_build.66f2ed7bb` 编译体，从 engine 根运行选定补丁相关 C++ 用例：52 个用例、1213 个断言通过，1439 个用例未选中。日志：`.validation/patch-review-existing-tests.log`。日志仍有 draw 上下文 ERROR，不能将 doctest SUCCESS 解读为日志零错误或所有 GUI 行为通过。
- R1、R2、R4、R5 有独立边界复现；既有用例通过并不覆盖这些失败输入。
- R3 为静态确认，未实施误杀实验；R6 的 cwd 前提由测试入口与 runner 对照确认。
- 本轮未重编译、未重发模板、未重跑所有 GPU/GUI 场景，未宣称第三方组件完整审计。
- 本轮新增此报告；探针与日志保存在 ignored `.tools/`、`.validation/`。保留上一轮升级已有修改，不修改源码、生成补丁、lock 或 bundle。

建议处理顺序：先修更新恢复与验证清理，确保维护流程可靠；随后修资源环、流解码与 GIF 返回值；再处理文档、已吸收主题和自包含回归；最后依据基准决定性能改动。
