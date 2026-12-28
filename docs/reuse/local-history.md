# 本地历史与账号切换

2026-12-28 复查。目标是让个人 Linux 用户在更换 ChatGPT 登录后，仍能在原工作目录找到并继续本机已有的会话。项目只分发客户端和启动逻辑。会话留在本机。

## 复用依据

- [Codex 官方协议](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/app-server/README.md#local-history-by-account) 和[固定版选择器](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/tui/src/resume_picker.rs#L2623-L2658) 说明了创建身份与列表过滤的关系。复用官方 app-server 的列表、搜索、分页和按 ID 恢复。既有的本地桥接思路移植到 `scripts/local_history.py`，仅在发现请求上把显式为真的 `currentAccountOnly` 设为假。保留目录、归档和来源等条件，不修改响应、数据库、账号身份或权限。
- [启动策略](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/tui/src/daemon_startup.rs#L62-L118) 与[入口选择逻辑](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/tui/src/startup_orchestration.rs#L363-L381) 解释了旧启动器注入 `-c check_for_update_on_startup=false` 后为何不再发现本地服务。交互入口保留原生自动发现，把更新设置留在用户配置。直接指定其他 `--remote` 路径的对照试验会失去默认目录筛选，因此用私有挂载命名空间保留原生本地模式。Codex 的 [Apache-2.0 授权](https://github.com/openai/codex/blob/rust-v0.173.0/LICENSE) 和发布清单沿用本项目原有记录。
- 复用 [websockets 15.0.1](https://github.com/python-websockets/websockets/tree/15.0.1) 的 [Unix WebSocket 实现](https://github.com/python-websockets/websockets/blob/15.0.1/src/websockets/asyncio/server.py) 和 [BSD 许可](https://github.com/python-websockets/websockets/blob/15.0.1/LICENSE)。`scripts/install_history.py` 从 PyPI 下载带许可的纯 Python wheel，按固定 SHA-256 校验后独立加载。没有修改系统 Python 或对外开放端口。

## 实现与边界

旧安装器只安装二进制和简单启动脚本，依赖目标机已有的桥接。现场对比还发现常驻 daemon 与新进程读到的账号不同。新入口每次在终端外启动一个独立的同版本原生 app-server，沿用默认数据目录的登录和历史。仅 TUI 进程的私有挂载空间看到临时控制目录。转发器校验两端 Linux UID，临时目录权限为 0700，入口套接字为 0600。通过 pidfd 观察终端进程退出，关闭后端并清理临时目录。既有共享服务和 IDE 保持原状。

登录数据、历史和数据库始终由官方服务处理。适用于个人专用的 Linux 用户，换号后需要新开终端客户端。使用新账号继续旧会话时，后续请求可能包含原会话上下文。不要在不应共享历史的身份之间使用该模式。

## 验证记录

- Linux ARM64，固定版 CLI 0.173.0。旧交互入口和同版本新进程的原生筛选为 8 条，旧常驻服务为 11 条。新入口返回 13 条，分页 ID 与本机索引中的 13 个未归档交互会话一致。新入口的账号查询结果与全新原生进程一致。
- 4 个目录的真实伪终端选择器各显示 2、2、4、5 条，原来空白的目录显示 2 条。用隐藏会话的正文片段搜索由 0 条变为 1 条。验证了 `/resume`、`resume --last -C`、`resume --all` 跨项目按保存目录恢复及 `/q` 回车退出。
- 核对了所有原始会话 ID、创建标记、目录与原正文的哈希，SQLite 状态库 quick_check 正常。测试期间保留当前登录，实际打开了其他创建身份的记录。未执行登出再登录或付费模型请求。没有在 x86-64 上实测交互。
- 安装器在独立前缀验证了首次安装、升级保留模式、显式恢复原生和重新启用。运行 `python3 -m unittest discover -s tests -v` 验证请求范围、原样透传、命令分流和重装策略。升级客户端后需重新验证上述终端交互与服务协议。

## 个人 VPS 配置合并

2026-12-28 复查。现有安装器继续负责客户端和本地历史。根目录 README 和 AGENTS.md 提供从仓库地址开始的部署流程。配置工具读取 `personal-vps.toml`，对照固定版 [Codex 配置定义](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/core/config.schema.json) 合并指定键。

`configure.py` 复用 [TOML Kit 0.13.3](https://github.com/python-poetry/tomlkit/tree/0.13.3) 的[解析、表格与序列化接口](https://github.com/python-poetry/tomlkit/blob/0.13.3/tomlkit/api.py)，保留原有注释和项目表。该版本使用 [MIT 许可](https://github.com/python-poetry/tomlkit/blob/0.13.3/LICENSE)，支持 Python 3.8 及以上。标准库 tomllib 只读，手工拼接容易重复表头，因此沿用仓库已有的独立 wheel 加载方式。首次使用会下载并校验 PyPI wheel，缓存在当前用户目录，不安装到系统 Python。配置工具测试覆盖合并、备份、重复运行、无权限变动模式、语法错误和软链接保护。完整测试集 8 项通过。

## 旧会话恢复权限

2026-12-28 在 ARM64 VPS 上复查。旧会话的实际回合记录是 workspace-write 且 network_access 为 false。合并个人权限后，新建会话的 `/status` 显示 Full Access，同一入口恢复旧会话仍显示 Workspace (granular)。对照固定版 [TUI 原生启动参数](https://github.com/openai/codex/blob/rust-v0.173.0/codex-rs/tui/src/startup_orchestration.rs#L51-L62)，显式传入审批和沙箱参数后原会话显示 Full Access。

`configure.py --apply --full-access` 标记个人完整配置，`scripts/local_history.py` 在本地交互启动时核对用户配置并提供原生默认参数。Python 3.11 及以上使用 tomllib，较早版本复用配置工具已校验的 TOML Kit wheel。该功能不调整历史查询协议，也不批量编辑数据库。原生客户端可能在恢复时保存新权限并更新最近打开顺序。

验证了新会话、原先受限的旧会话、按 ID、--last、选择器和 /resume，以及显式只读覆盖。通过已恢复会话所属本地 app-server 的 command/exec 只读检查了本机 SSH 握手、Telegram API 的 HTTPS 连接和 systemd 服务状态。没有测试具体业务目标的远程登录、发送 Telegram 消息、重启服务或请求模型。11 项单元测试通过。
