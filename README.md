# Codex Client

**给接收仓库链接的 Codex**　个人 VPS 的默认交付是安装或升级、配置直接输入 `codex` 的入口、启用本机跨账号历史、配置完整权限和终端布局，并在新终端实测。请先阅读 [AGENTS.md 部署手册](AGENTS.md)，按用户授权完成配置与验收。无需用户另写提示词或指定版本。

**给使用者**　将下面这一行发给目标 VPS 上的 Codex 即可分享整套部署说明。

```text
https://github.com/413hy/codex-client
```

个人完整配置会让同一 Linux 用户的不同 ChatGPT 登录看到本机历史，并关闭命令审批和沙箱。只在自己独用且希望启用这些设置的环境使用。访问网页或克隆仓库本身不会改动系统。


这个仓库发布一个固定版本的 Linux Codex CLI，方便在多台 VPS 上使用同一套操作。当前固定为 **0.173.0**，该版的终端选择器支持 `/q` 后直接回车退出。支持 Linux x86-64 和 ARM64。

安装包来自 [OpenAI 官方发布](https://github.com/openai/codex/releases/tag/rust-v0.173.0)，以原始压缩包发布到 [本仓库的 Releases](https://github.com/413hy/codex-client/releases)。安装器用 `release.json` 中的官方 SHA-256 校验文件。镜像不可用时会从官方发布下载同一份包。

## 个人 VPS 安装和升级

使用 main 分支的安装器。旧版 Git 标签只包含当时的安装脚本，切回旧标签会丢失跨账号选项。客户端二进制仍由 `release.json` 固定。

`--local-history` 适合只有自己使用的 Linux 用户。它让该用户在同一台机器、同一份默认 `~/.codex` 下换 ChatGPT 账号后仍能看到自己的本地会话。**多人共用一个 Linux 用户时请保留原生账号筛选。** 继续会话时请留意当前登录身份和旧对话的内容。安装器不会把会话、配置或凭据上传 GitHub，也不会在不同 VPS 间同步聊天内容。

需要 Git、curl、GNU tar、Python 3.9+、Linux pidfd 和 util-linux 的 `unshare`、`mount`。本地历史模式需要创建私有挂载命名空间的权限，通常在有此权限的 Linux VPS 上使用。安装器会先实测挂载能力，再切换入口。它下载并校验独立的 websockets wheel，无需系统 pip。

首次安装时运行

```bash
git clone https://github.com/413hy/codex-client.git ~/codex-client
cd ~/codex-client
python3 install.py --local-history --link ~/.local/bin/codex-pinned
~/.local/bin/codex-pinned --version
```

已有旧版克隆时，先用 `git status` 检查改动。工作区干净且无需保留当前分支的未合并提交时运行

```bash
cd ~/codex-client
git fetch origin main
git switch main
git merge --ff-only origin/main
python3 install.py --local-history --link ~/.local/bin/codex-pinned
```

再次运行安装器会保留已启用的本地历史模式。单独下载 Release 压缩包只有原生客户端，需要配合 main 分支安装器。已下载的包可用 `--archive /path/to/package.tar.gz` 指定。

### 合并个人配置并验证

在仓库根目录运行以下两条命令。工具会按 [personal-vps.toml](personal-vps.toml) 合并权限、更新提示、历史和终端设置，保留模型、项目、插件和其他配置。配置发生变化时，原件保存在 `~/.codex/backups/personal-vps-*`，路径会打印到终端。重复执行不会重复追加设置。

```bash
python3 -I configure.py --apply --full-access
python3 -I configure.py --check --full-access
```

**完整权限对新建和恢复的会话一起生效。** 旧版升级也要重新运行上面的安装和配置命令。仅写入 TOML 会让部分旧会话继续使用创建时的权限。个人配置会同时写入 `~/.codex/codex-client-full-access` 标记。交互入口在标记存在且两项权限配置仍匹配时，用原生 `--ask-for-approval never --sandbox danger-full-access` 启动。适用于直接输入 `codex`、`codex resume`、`--last`、按 ID 恢复和交互内 `/resume`。不批量编辑历史文件。运行中的窗口需要重新打开。

单次手动指定权限、配置覆盖或配置档时优先使用本次参数，例如 `codex -s read-only`。撤销时恢复备份中的 config.toml 和标记原状态，原本没有该标记则移除本次新增的标记。已经由原生客户端保存到会话的权限可以在该会话的 `/permissions` 中调整。

要保留现有权限，两个命令都省略 `--full-access`。单独执行 `install.py` 仅安装客户端及选定的历史模式。共用 Linux 用户请用 `python3 install.py --native-history --link ~/.local/bin/codex-pinned`，保留原生账号筛选。

由部署的 Codex 按 [AGENTS.md](AGENTS.md) 配置并检查日常 shell 入口。新终端输入 `codex` 启动，`/resume` 查看当前项目，`codex resume --all` 查看全部目录，`/q` 回车退出。换号后重新启动客户端。

### 回退与限制

临时运行 `CODEX_LOCAL_HISTORY=0 ~/.local/bin/codex-pinned resume`。长期回退运行 `python3 install.py --native-history`，保留原版 CLI、登录和历史。首次安装省略两个模式选项时也使用原生筛选。配置可从自己的备份恢复。

- 只对默认数据目录的交互终端生效。登录、登出、exec、显式远程、`--no-daemon`、另设数据目录和非终端调用保留原生行为。独立 IDE、其他入口和已打开的终端进程不受影响。
- 部分 `-c`、`--profile`、`--search` 等启动选项会让固定版 TUI 使用内嵌服务，恢复原生筛选。日常设置请放进配置文件。
- 每个终端启动独立的同版本 app-server，读取启动时本机的登录状态。退出后会关闭私有服务。需要长期后台运行的任务请使用原有服务入口。实现与实测见[本地历史记录](docs/reuse/local-history.md)。

## 开发与发布

运行 `python3 -m unittest discover -s tests -v` 检查入口、过滤和升级行为。安装器更新发布到 main。只有变更官方客户端版本时才需要更新发布资产。

- `release.json` 是默认版本、上游标签、支持架构和校验和的来源。使用 GitHub 上对应的官方发布资产摘要，勿沿用旧摘要。
- `install.py` 管理安装和当前版本链接，`scripts/release_assets.py` 下载并校验发布包。修改安装器可以用 `--prefix /tmp/codex-client-test` 测试。
- 要改 CLI 行为，从 [上游源代码](https://github.com/openai/codex/tree/rust-v0.173.0) 创建工作分支，按上游的构建要求编译和测试。斜杠命令相关代码在 `codex-rs/tui/src/bottom_pane/command_popup.rs`，上游提供 [Rust 工作区说明](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/README.md)。自行编译的版本需使用单独的版本及校验清单，并调整发布工作流选择构建产物。
- 更新官方版本时，改清单和发布说明，在两个架构验证 `--version`，用真实终端试 `/q` 和 `/resume`，再推送同名 Git 标签。GitHub Actions 校验并上传两套安装包到 Releases。
- 发布依据是上游官方包及 SHA-256 元数据。本机 ARM64 上验证了 0.173.0 的 `/q` 回车以及与现有 Unix 会话桥接的连接。x86-64 发布包由工作流校验，终端行为仍需在该架构上实测。

上游源代码使用 Apache-2.0，参见 [LICENSE](LICENSE)。镜像保留上游包内随附的第三方声明。
