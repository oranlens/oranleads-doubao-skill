# 橙客豆包 Skill

让支持本地 Skill 和 MCP 的豆包客户端使用橙客，在抖音、快手和小红书执行获客及监控，并通过会话查询结果。

## 安装与使用

通过 `npx skills` 安装：

```bash
npx skills add oranlens/oranleads-doubao-skill
```

也可将 `skills/oranleads-doubao-skill/` 目录复制到客户端的 Skill 目录，然后在支持本地电脑和 MCP 的会话中使用。具体安装入口以所用豆包客户端版本为准。

启动寻客或监控前，技能会检查目标平台的登录状态。未登录时会提醒你并打开对应浏览器窗口。请在窗口内完成登录，多平台会依次处理。此流程需要插件提供 `oranleads_platform_login_status` 和 `oranleads_add_account`。

首次使用时，Skill 会按 [环境准备说明](skills/oranleads-doubao-skill/references/environment-setup.md) 检查 DeepSeek Harness、橙客插件（最低版本 1.1.7）、采集浏览器和 MCP 连接；低版本会尝试升级到 npm 最新正式版。安装助手需要 Python 3，支持 macOS Apple 芯片和 Windows x64；它会下载和运行软件。用户可选择 DeepSeek 或豆包账号作为橙客业务模型；对应账号登录、系统权限以及豆包 MCP 配置可能需要用户完成。

安装助手依赖橙客插件支持自动生成 `mcp-config.json` 和浏览器准备 MCP 工具。如果 npm 发布版本尚不支持这些功能，助手会说明未完成，需要升级到支持的版本；安装完成不代表平台账号、DeepSeek 模型和 MCP 已经全部连通。

## 会员激活

需要橙客连接提供 `oranleads_get_license_status` 和 `oranleads_activate_license`。遇到试用或会员到期时，豆包可提供商城链接。购买后可在橙客本地输入授权码，也可在豆包中明确要求激活本机并发送完整授权码。聊天记录可能保留授权码，请勿在共享会话发送。激活后仅继续仍获授权且尚未执行的请求。旧版或权限不足时使用本地激活。

## 文件

- [SKILL.md](skills/oranleads-doubao-skill/SKILL.md)：触发条件和业务流程。
- [环境准备说明](skills/oranleads-doubao-skill/references/environment-setup.md)：安装、接入和验证步骤。
- [安装助手](skills/oranleads-doubao-skill/scripts/setup.py)：后台准备 DSH、橙客和采集浏览器。
- [MCP 调用脚本](skills/oranleads-doubao-skill/scripts/call.py)：直接调用本机橙客 MCP 工具。

配置文件中包含本机 MCP 令牌，请勿分享或提交。使用时应遵守所用平台的相关规则，并妥善保护客户数据。
