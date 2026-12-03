# Codex Accounts GUI

[English](README.en.md) | 中文

给 [`codex-accounts`](https://github.com/wikty/codex-accounts) 套一个 macOS 图形界面：
查看多个 OpenAI 账号的 5 小时 / 每周额度、一键切换、统计用量。

`codex-accounts` 只提供命令行，这个项目只负责界面，所有账号逻辑仍然由它完成。

![screenshot](screenshot.png)

## 功能

- **账号列表**：邮箱、套餐、token 到期时间
- **实时额度**：5 小时窗口 + 每周窗口，进度条按压力变色（绿 / 黄 / 红）
- **一键切换**：切换 `~/.codex` 登录态
- **切到最充裕**：自动挑 5 小时用量最少的账号并切换
- **用量统计**：会话数、累计 tokens、按模型分布、最近会话
- **保存当前登录**：给当前登录的账号拍快照，便于来回切换

## 前置依赖

1. **codex-accounts**（必须）

   ```bash
   pipx install codex-accounts
   # 或：pip install --user codex-accounts
   ```

2. **Python 3.9+ 与 pywebview**

   本项目用 pywebview 的 WKWebView 渲染界面，不需要 Electron。

## 安装

**一键安装**（克隆 + 建虚拟环境 + 生成 `~/Applications/Codex Accounts.app`）：

```bash
curl -fsSL https://raw.githubusercontent.com/chendaawng/codex-accounts-gui/main/scripts/install.sh | bash
```

**手动安装**：

```bash
git clone https://github.com/chendaawng/codex-accounts-gui.git
cd codex-accounts-gui
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt

# 直接运行
./.venv/bin/python app.py

# 或者打成 .app 放进 ~/Applications
./scripts/build-app.sh
```

## 用法

1. 在 Codex 桌面版里登录账号 A → 打开 App → 「保存当前登录」→ 命名 `work`
2. 登录账号 B → 「保存当前登录」→ 命名 `personal`
3. 之后在卡片上点「切换」即可来回换

> ⚠️ 切换会替换 `~/.codex` 的登录态。切换前请确认 Codex 没有正在运行的任务。

## 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `CODEX_ACCOUNTS_BIN` | `codex-accounts`（PATH 查找） | CLI 路径 |
| `CODEX_ACCOUNTS_HOME` | `~/.codex-accounts` | 账号快照目录 |

## 说明

- 本项目和 OpenAI、Anthropic 无关，也不隶属于 `codex-accounts` 作者。
- 账号数据完全在本地：读取 `~/.codex-accounts/<name>/auth.json`，只解析 JWT 里的邮箱和套餐字段，**不上传任何内容**。
- 额度查询走 `codex-accounts quota`，需要联网。

## License

MIT
