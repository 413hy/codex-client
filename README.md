# Codex Client

这个仓库发布一个固定版本的 Linux Codex CLI，方便在多台 VPS 上使用同一套操作。当前固定为 **0.173.0**，该版的终端选择器支持 `/q` 后直接回车退出。支持 Linux x86-64 和 ARM64。

安装包来自 [OpenAI 官方发布](https://github.com/openai/codex/releases/tag/rust-v0.173.0)，以原始压缩包发布到 [本仓库的 Releases](https://github.com/413hy/codex-client/releases)。安装器用 `release.json` 中的官方 SHA-256 校验文件。镜像不可用时会从官方发布下载同一份包。

## 安装

需要 Python 3、Git、curl、GNU tar。以日常运行 Codex 的 Linux 用户执行：

```bash
git clone https://github.com/413hy/codex-client.git
cd codex-client
git checkout v0.173.0
python3 install.py --link ~/.local/bin/codex-pinned
~/.local/bin/codex-pinned --version
```

正常使用 `~/.local/bin/codex-pinned`，包括 `~/.local/bin/codex-pinned resume`。它使用本机既有的 Codex 配置、登录和历史。启动时跳过更新提示，版本由本仓库的发布版本决定。安装器遇到已有入口会停止覆盖。空闲的 `~/.local/bin/codex` 也可用作显式安装目标。若机器已经有会话桥接或 shell 包装器，请将包装器调用的交互客户端改为 `~/.local/share/codex-client/codex`，并继续使用原有桥接路由和 daemon 启动命令。先核对 shell 的实际入口，再用新终端验证。

已有下载包可以通过 `python3 install.py --archive /path/to/package.tar.gz` 安装。用完可删除自己添加的入口软链接，原有安装和 ~/.codex 数据仍可使用。要回到本仓库上一版，检出对应 Git 标签并重新运行安装器。

## 给其他 VPS 上的 Codex

> 请按 https://github.com/413hy/codex-client 的 README 安装当前固定版。先检查 uname -m、type -a codex、现有的会话桥接和启动脚本。用仓库安装器安装到当前用户目录并校验 SHA-256。有桥接时只替换它调用的交互客户端，保留现有 daemon 和会话路径。验证新入口的版本、原目录 resume 和 /q 回车退出。最后告诉我启动命令和回退方法。保留既有登录、配置和历史数据。

## 开发与发布

- `release.json` 是默认版本、上游标签、支持架构和校验和的来源。使用 GitHub 上对应的官方发布资产摘要，勿沿用旧摘要。
- `install.py` 管理安装和当前版本链接，`scripts/release_assets.py` 下载并校验发布包。修改安装器可以用 `--prefix /tmp/codex-client-test` 测试。
- 要改 CLI 行为，从 [上游源代码](https://github.com/openai/codex/tree/rust-v0.173.0) 创建工作分支，按上游的构建要求编译和测试。斜杠命令相关代码在 `codex-rs/tui/src/bottom_pane/command_popup.rs`，上游提供 [Rust 工作区说明](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/README.md)。自行编译的版本需使用单独的版本及校验清单，并调整发布工作流选择构建产物。
- 更新官方版本时，改清单和发布说明，在两个架构验证 `--version`，用真实终端试 `/q` 和 `/resume`，再推送同名 Git 标签。GitHub Actions 校验并上传两套安装包到 Releases。
- 发布依据是上游官方包及 SHA-256 元数据。本机 ARM64 上验证了 0.173.0 的 `/q` 回车以及与现有 Unix 会话桥接的连接。x86-64 发布包由工作流校验，终端行为仍需在该架构上实测。

上游源代码使用 Apache-2.0，参见 [LICENSE](LICENSE)。镜像保留上游包内随附的第三方声明。
