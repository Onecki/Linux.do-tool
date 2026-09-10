![Linux.do 自动阅读助手——深色宣传图](docs/images/banner-dark.png)

![Linux.do 自动阅读助手——工作流程](docs/images/banner-light.png)

# Linux.do 自动阅读助手

一个面向 Linux 服务器的低频阅读与人工审核发布工具。程序按计划浏览 Linux.do 帖子，调用 Gemini 或 OpenRouter 生成多份回复草稿，将草稿发送到飞书群，由同事人工选择、跳过或批准后再发布。

> 本项目不会绕过 Cloudflare 或其他安全机制。自动化操作可能触发平台风控，请遵守 Linux.do 社区规则、低频使用，并始终保留人工审核环节。

## 核心能力

- 定时执行每日阅读任务，阅读数量、停留时间和帖子间隔均可配置。
- 通过 CloakBrowser + Playwright 使用持久化浏览器会话。
- 支持 Gemini 与 OpenRouter 两种 AI 草稿生成渠道。
- 每篇候选帖子生成多份草稿，并发送飞书交互卡片供人工审核。
- 支持飞书长连接回调，无需公开暴露回调地址。
- 草稿发布前检查有效期、重复发布状态与截止时间。
- 登录失效时可通过 VNC/noVNC 进入服务器浏览器重新登录。
- 提供 systemd 服务、每日定时器、草稿过期定时器和运维脚本。
- SQLite 保存任务、帖子、草稿及发布记录。

## 工作流程

```text
systemd 定时触发
       ↓
抓取候选帖子 → 模拟阅读与停留 → 保存阅读记录
       ↓
AI 生成多份草稿 → 飞书审核卡片
       ↓
人工选择发布 / 跳过
       ↓
复用服务器浏览器登录态发布 → 飞书通知结果
```

默认每日任务在 `Asia/Shanghai` 时区 12:00 执行，草稿过期任务每 15 分钟执行一次。实际时间以 `deploy/*.timer` 为准。

## 技术栈

- Python 3.10+
- CloakBrowser、Playwright
- SQLite
- Gemini API / OpenRouter API
- 飞书开放平台（机器人、交互卡片、长连接）
- systemd、Xvfb、x11vnc、noVNC、websockify、Openbox

## 目录结构

```text
Linux.do-tool/
├── src/linuxdo_reader/
│   ├── ai/               # Gemini/OpenRouter 与草稿校验
│   ├── browser/          # 浏览器启动、连接与登录检查
│   ├── integrations/     # Linux.do 与飞书集成
│   ├── scheduler/        # 每日任务与过期任务
│   ├── services/         # 阅读、草稿、发布等业务逻辑
│   ├── storage/          # SQLite 与数据仓库
│   ├── cli.py            # 命令行入口
│   └── app.py            # 应用入口
├── deploy/               # systemd 服务和定时器模板
├── scripts/              # 安装、部署、状态及测试脚本
├── docs/                 # 飞书、VNC、迁移文档与宣传图
├── .env.example          # 无密钥配置模板
└── pyproject.toml        # Python 包与依赖
```

生产环境中的 `.env`、`data/`、浏览器 profile、Cookie、数据库、日志、虚拟环境和缓存均不在仓库中。

## 运行环境

推荐：

- Ubuntu 22.04/24.04 或其他支持 systemd 的 Linux 发行版
- Python 3.10 或更高版本
- `python3-venv`、`python3-pip`
- 至少 2 GB 内存；小内存服务器建议启用 Swap
- 能正常访问 Linux.do、所选 AI 服务及飞书开放平台

安装浏览器登录辅助组件：

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip xvfb x11vnc novnc websockify openbox xauth
```

## 快速开始

### 1. 克隆源码

```bash
git clone https://github.com/Onecki/Linux.do-tool.git linuxdo-reader
cd linuxdo-reader
```

私有仓库需要使用已获授权的 GitHub 账号、SSH Key 或 Personal Access Token。

### 2. 安装 Python 环境

```bash
bash scripts/install.sh
```

脚本会创建 `.venv`、安装项目依赖，并在缺少 `.env` 时从 `.env.example` 复制一份模板。

### 3. 配置环境变量

```bash
cp -n .env.example .env
nano .env
chmod 600 .env
```

至少配置以下项目：

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=请填写自己的密钥
GEMINI_MODEL=gemini-3.1-flash-lite

FEISHU_APP_ID=请填写
FEISHU_APP_SECRET=请填写
FEISHU_VERIFICATION_TOKEN=请填写
FEISHU_ENCRYPT_KEY=请填写
FEISHU_CHAT_ID=请填写
FEISHU_USE_WEBSOCKET=true

LINUXDO_SOURCE_URL=https://linux.do/tag/1436-tag/1436/l/hot
LINUXDO_IDLE_URL=https://linux.do/latest
DATABASE_URL=file:data/app.db
```

如果使用 OpenRouter：

```env
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=请填写自己的密钥
OPENROUTER_MODEL=请填写模型名称
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
```

不要把真实 `.env` 发给他人或提交到 Git。

## 主要配置说明

| 变量 | 用途 | 示例/默认值 |
|---|---|---|
| `LINUXDO_SOURCE_URL` | 帖子来源页 | Linux.do 标签或分类页 |
| `LINUXDO_FALLBACK_TOPIC_URLS` | 备用帖子 URL | 空 |
| `LINUXDO_BROWSER_PROFILE_DIR` | 持久化浏览器资料目录 | `/var/lib/linuxdo-reader/browser-profile` |
| `RUYI_BROWSER_PORT` | 浏览器 CDP 端口 | `9222` |
| `READ_MIN_COUNT` / `READ_MAX_COUNT` | 每日阅读篇数范围 | `3` / `3` |
| `READ_MIN_SECONDS` / `READ_MAX_SECONDS` | 单篇停留秒数范围 | `45` / `75` |
| `GAP_MIN_SECONDS` / `GAP_MAX_SECONDS` | 帖子间隔秒数范围 | `120` / `240` |
| `DAILY_DRAFT_LIMIT` | 每日生成草稿的帖子数 | `3` |
| `DRAFT_EXPIRE_HOURS` | 草稿有效期 | `12` |
| `PUBLISH_CUTOFF_TIME` | 当日最晚发布时间（北京时间） | `22:59` |
| `FEISHU_CALLBACK_PORT` | 本地 HTTP 健康检查/回调端口 | `3000` |
| `DATABASE_URL` | SQLite 数据库路径 | `file:data/app.db` |

完整字段见 `.env.example`。

## 配置飞书审核

1. 在飞书开放平台创建企业自建应用并启用机器人能力。
2. 为应用开通发送消息、群消息和交互卡片所需权限。
3. 将机器人加入目标群聊，取得目标群 `chat_id`。
4. 在“事件与回调”中选择长连接方式。
5. 订阅卡片交互回调 `card.action.trigger`。
6. 保存配置并发布新的应用版本。
7. 将应用 ID、密钥、校验信息及群 ID 写入服务器 `.env`。

详细说明见 [飞书配置](docs/feishu-setup.md)。修改飞书权限或事件配置后，通常需要重新发布应用版本才会生效。

## 首次登录 Linux.do

服务器使用持久化浏览器 profile 保存登录态。推荐只通过 SSH 隧道访问 noVNC，不要把 VNC/noVNC 端口直接暴露到公网。

```bash
ssh -N -L 6080:127.0.0.1:6080 -p <SSH端口> <用户>@<服务器IP>
```

本地浏览器打开：

```text
http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale
```

在服务器浏览器中手动完成 Linux.do 登录。确认登录成功后，只关闭本地 noVNC 页面，不要退出或关闭服务器端浏览器。详见 [VNC 登录指南](docs/login-vnc.md)。

## systemd 部署

配置 `.env` 后执行：

```bash
sudo bash scripts/setup-systemd.sh

sudo systemctl enable --now linuxdo-browser.service
sudo systemctl enable --now linuxdo-reader.service
sudo systemctl enable --now linuxdo-reader-daily.timer
sudo systemctl enable --now linuxdo-reader-expire.timer
```

登录辅助需要时再启动：

```bash
sudo systemctl enable --now linuxdo-vnc.service
sudo systemctl enable --now linuxdo-novnc.service
```

| 服务 | 作用 |
|---|---|
| `linuxdo-browser` | 常驻 CloakBrowser，保存并复用登录态 |
| `linuxdo-reader` | 飞书长连接、健康检查和审核发布服务 |
| `linuxdo-reader-daily.timer` | 每日触发阅读及草稿任务 |
| `linuxdo-reader-expire.timer` | 定期将超时草稿标记为过期 |
| `linuxdo-vnc` | 提供仅本机监听的 VNC 会话 |
| `linuxdo-novnc` | 将 VNC 转为本地 WebSocket/noVNC 页面 |

## 常用命令

```bash
# 汇总服务状态
bash scripts/status.sh

# 检查登录态
bash scripts/test-login.sh

# 测试飞书连接
bash scripts/test-feishu.sh

# 手动执行一次每日任务（后台）
bash scripts/run-daily-detached.sh

# 查看服务日志
sudo journalctl -u linuxdo-reader -n 100 --no-pager
sudo journalctl -u linuxdo-browser -n 100 --no-pager

# 查看定时器
systemctl list-timers 'linuxdo-reader-*' --all
```

命令行入口：

```bash
./.venv/bin/python -m linuxdo_reader serve
./.venv/bin/python -m linuxdo_reader daily
./.venv/bin/python -m linuxdo_reader expire
./.venv/bin/python -m linuxdo_reader browser
./.venv/bin/python -m linuxdo_reader check-login
```

## 数据与备份

生产迁移时需要单独、安全地备份：

```text
.env                                      # 密钥和运行配置
data/app.db                               # 阅读、草稿和发布记录
/var/lib/linuxdo-reader/browser-profile/  # 登录态
```

这些文件不得进入源码仓库。建议使用加密备份，并限制只有服务账号和管理员可读。

## 安全原则

- 仓库只保存 `.env.example`，真实 `.env` 已被 `.gitignore` 排除。
- 不上传 Cookie、浏览器 profile、数据库、日志、缓存、VNC 密码或 SSH 密钥。
- 浏览器调试端口 `9222`、VNC `5901`、noVNC `6080` 应仅监听 `127.0.0.1`。
- `.env` 建议设置为 `chmod 600`，运行目录和浏览器 profile 使用最小权限。
- 飞书卡片必须由人工确认后才发布，避免无人审核的自动发帖。
- 定期轮换 AI、飞书等第三方凭据；怀疑泄露时立即吊销旧凭据。
- 正式使用前先在低频、小范围环境测试，并遵守相关服务条款与公司合规要求。

## 故障排查

### Linux.do 登录失效

```bash
./.venv/bin/python -m linuxdo_reader check-login
sudo systemctl status linuxdo-browser --no-pager
```

通过 SSH 隧道进入 noVNC，手动重新登录，再重启阅读服务。

### 浏览器调试端口不可用

```bash
ss -lntp | grep 9222
sudo journalctl -u linuxdo-browser -n 200 --no-pager
```

确认 `LINUXDO_BROWSER_PROFILE_DIR` 所属用户与 `BROWSER_RUN_USER` 一致，并检查服务器内存和磁盘空间。

### 飞书卡片无响应

- 确认应用版本已发布，机器人已进群。
- 确认已订阅 `card.action.trigger`。
- 检查 `FEISHU_USE_WEBSOCKET=true` 及所有飞书配置项。
- 查看 `linuxdo-reader` 日志中的长连接和回调错误。

### 定时任务没有执行

```bash
systemctl status linuxdo-reader-daily.timer --no-pager
systemctl list-timers 'linuxdo-reader-*' --all
journalctl -u linuxdo-reader-daily.service -n 100 --no-pager
```

## 开发说明

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m linuxdo_reader --help
```

新增功能应放在 `src/linuxdo_reader/` 对应模块中。提交前至少执行语法检查，并再次确认未暂存 `.env`、数据库、Cookie 或浏览器 profile。

## 许可证

本项目按 [MIT License](LICENSE) 发布。使用者仍需自行遵守 Linux.do、飞书、所选 AI 服务及所在组织的相关规则。
