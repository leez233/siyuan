# SiYuan · S3 User-Agent 定制版

[下载安装包](https://github.com/leez233/siyuan/releases) · [定制源码](https://github.com/leez233/siyuan/tree/custom) · [构建记录](https://github.com/leez233/siyuan/actions/workflows/ua.yml) · [思源上游](https://github.com/siyuan-note/siyuan)

非官方构建。打开思源的云端同步设置，选择 S3，在 Region ID 下方的 **User-Agent** 输入请求标识，如 `MyNotes/1.0`。点击测试连接，确认后保存。清空并保存可恢复思源默认值。此设置仅用于 S3 连接测试和同步，保留上游的功能授权要求。UA 会出现在服务端日志中，请勿填写密钥或其他敏感信息。

## 安装包

- macOS 提供 Apple Silicon 和 Intel 两种 DMG。Windows 提供 x64 EXE。
- Linux x64 提供 AppImage、tar.gz、deb 和 rpm。Android 提供 ARM64 APK。
- 桌面版没有官方签名或公证。Android 采用此 Fork 独立的持续签名，无法直接覆盖官方签名的应用。切换前请备份工作空间，避免卸载导致数据丢失。
- 每次发布附带 SHA256SUMS.txt 和对应源代码。请通过本仓库 Releases 更新。客户端内置更新路径未改动，安装官方版本会失去自定义 UA。

## 同步和发布

| 分支 | 用途 |
| --- | --- |
| main | 自动化脚本、审核基线和 [功能补丁](s3-ua.patch) |
| custom | 官方 dev 加补丁，移除上游工作流 |
| build/版本标签 | 对应上游标签的定制源码，供复现构建 |
| master | 创建 Fork 时的官方快照，不参与自动化 |

每小时第 8、23、38、53 分钟检查一次，GitHub 可能延迟调度。上游只读。控制脚本只向 leez233/siyuan 写入。构建期间同组任务排队，下一轮从最近 100 个标签中选择最早尚未发布的版本。起点为 v3.9.1-beta.9，匹配 Beta、RC 和正式版，忽略 Alpha 和普通提交。官方尚未发布时最多等待 45 分钟，后续轮次可补发。Beta 和 RC 标记为预发布。

工作流校验 S3 相关代码、补丁适用性、API 类型和模拟 S3 请求，核对上游发布状态、标签提交及八个安装包，再发布到此 Fork。Android 构建使用临时签名，最终密钥只传给单独的签名步骤。源码分支不携带上游工作流。

## 如何处理暂停

1. 在 Actions 打开失败运行。若 prepare 提示 S3 UA review required，按输出检查 [guard.py](guard.py) 覆盖的 S3 配置、请求入口、默认 UA 和 HTTP 依赖。未通过时不更新定制分支或发布新包。脚本还会拒绝覆盖 custom 上的手工提交。
2. 在本地审阅对应上游提交，必要时调整补丁。确认兼容后更新 guard.json 中受影响的指纹，勿直接跳过检查。可在本目录用 `GIT_DIR=/path/to/siyuan/.git BASE_REF=<上游提交> python3 -B -m unittest -v` 验证保护规则。
3. 仅向这个 Fork 的 main 提交修复，在 Actions 中选择 SiYuan S3 UA → Run workflow。确认成功后关闭本仓库的故障 Issue。定时任务会继续检查；若上游自行回退到已审核的代码，检查也会恢复通过。

本项目沿用上游 [AGPL-3.0](LICENSE) 许可。各版本完整源码见相应发布标签。
