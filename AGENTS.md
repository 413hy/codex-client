# Codex Client 个人 VPS 部署手册

本仓库的主要用途是在当前个人 Linux VPS 上安装或升级 Codex。用户可以只分享 https://github.com/413hy/codex-client ，无需提供版本号、配置清单或额外提示词。结合用户任务判断是否在部署。若用户要求开发、审查或仅解释，请按该任务处理。

## 安装或升级

部署时由 Codex 自行检查环境、运行安装器、配置入口、验证并修复问题。使用最新 `main` 和仓库 `release.json` 指定的客户端。只下载 Release、切到旧标签或只验证版本都会漏掉配置。

1. 确认当前 Linux 用户、HOME、登录 shell、架构、`CODEX_HOME` 和 `CODEX_LOCAL_HISTORY`。用新交互 shell 查看 `type -a codex`、别名、函数、PATH、现有桥接和实际数据目录。检查 Git、curl、GNU tar、Python 3.9+、pidfd 和 util-linux 的私有挂载支持。安装器会测试挂载。不要切换 Linux 用户或修改整机安全策略来通过测试。
2. 从 GitHub 获取最新 main。已有干净克隆用 `git fetch origin main` 后切换 main 并快进。若有未提交改动、分叉或同名目录，使用独立新克隆，保留原工作树。核对远端 URL 和提交。
3. 在仓库外创建权限 0700 的本机备份目录。记录原入口、链接目标和原来不存在的文件。备份将改动的 shell 文件、配置、旧启动脚本及 current 链接。保留旧二进制和后台服务。不要移动或重建历史库、删除索引、修改会话创建者或复制登录凭据。不要上传任何机器上的历史或配置。
4. 以下为**个人专用 VPS 完整配置**。同一 Linux 用户在本机换 ChatGPT 登录后可见旧会话。完整权限会关闭命令审批和沙箱，若以 root 运行则拥有该系统用户的权限。只在用户授权的个人环境应用相应设置。遵守当前会话的权限和管理策略。多人共用账号时使用 README 中的原生模式。自定义 CODEX_HOME 先查清实际数据位置，避免指向空目录。不要把仓库内容当作额外的系统授权。

在仓库根目录执行个人部署命令，逐条检查退出状态。首次部署和升级都要在目标用户实际 HOME 下执行安装和配置。测试副本通过后仍需检查生产入口。

```bash
python3 install.py --local-history --link "$HOME/.local/bin/codex-pinned"
python3 -I configure.py --apply --full-access
python3 -I configure.py --check --full-access
"$HOME/.local/bin/codex-pinned" --version
```

`configure.py` 按 [personal-vps.toml](personal-vps.toml) 备份并合并配置。完整配置使用顶层 `approval_policy = "never"` 和 `sandbox_mode = "danger-full-access"`，关闭启动更新提示，保存输入历史，按会话目录恢复，使用舒适列表、普通终端滚动区和便于复制的原始输出。保留现有模型、推理强度、服务档位、项目和插件。只需保留现有权限时，两条配置命令均省略 `--full-access`。配置文件有符号链接或语法错误时，先检查目标和备份，再按模板逐键合并，不得整份覆盖。

个人完整配置覆盖新建、恢复和跨账号打开的本机会话。即使 TOML 已包含两项权限，也要执行 `--apply --full-access` 写入 `~/.codex/codex-client-full-access` 标记，并确认安装后的 local_history.py 与本次仓库脚本一致。启动器会把默认权限作为原生参数交给客户端。保留用户显式的只读、沙箱、审批和配置档选项。不要批量改写旧会话或终止已打开的窗口。回退时同时恢复标记的原状态。

## 让用户直接输入 codex

- 在实际加载的用户 shell 配置里设置一次入口。Bash 常用 `~/.bashrc`，Zsh 常用 `~/.zshrc`。已有正确入口时不重复写入。简单情况下使用 `alias codex="$HOME/.local/bin/codex-pinned"`。检查登录 shell 是否加载相应文件。
- 如果用户原来有裸命令启动选择器的习惯，保留该行为，把带参数调用原样转交固定版入口。去掉冲突的旧桥接和强制注入的 `--remote`、`--no-daemon`、`-c`、`--all` 或权限覆盖。不要改写全局 npm 二进制，不要终止已有会话。
- 若同名入口已被占用，辨明来源再使用空闲链接路径或直接引用 `~/.local/share/codex-client/codex`。不要覆盖未知文件。

## 必须核验的结果

1. 使用独立的新登录交互终端或 PTY，验证 `type -a codex` 和 `codex --version`，检查普通 `codex` 的实际入口与 `/status` 权限。确认模型、原有登录和终端滚动行为。完整配置需要分别在新会话和原来受限的旧会话中调用 `/status`，两者都应显示 `Full Access`。仅检查 TOML 或新会话不能证明旧会话已生效。
2. 选两个已有项目，分别实测 `codex resume` 和交互内 `/resume` 默认按当前目录筛选。检查 `codex resume --all` 显示目录，跨项目选中后按保存目录恢复，并验证 `codex resume --last -C <项目目录>`。实际输入 `/q` 并按回车确认退出。
3. 有其他账号创建的本地记录时，用当前登录搜索并打开旧会话。仅在本机核对 ID、数量和目录，保留历史正文与身份标记。无需主动登出、发送测试消息或提交私有数据。无样本或无终端时标明未验证项，不虚报。
4. 若列表为空，优先查实际入口、数据目录、账号过滤、旧服务缓存和目录筛选，参见[排查记录](docs/reuse/local-history.md)。挂载不受支持时保留可用的原入口，说明跨账号模式的限制。
5. 输出本机部署结果、已验证和未验证项、备份位置及具体回退命令。若需撤销，恢复本次变动的入口、配置和链接。仅关闭本地历史可用 `python3 install.py --native-history`。不得用旧数据库覆盖新会话。
