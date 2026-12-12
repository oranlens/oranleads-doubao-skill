# 橙客豆包 Skill

让支持本地 Skill 和 MCP 的豆包客户端使用橙客，在抖音、快手和小红书执行获客及监控，并通过会话查询结果。

## 使用

将本仓库作为一个 Skill 安装到豆包客户端，或将仓库目录复制到客户端的 Skill 目录，然后在支持本地电脑和 MCP 的会话中使用。具体安装入口以所用豆包客户端版本为准。

首次使用时，Skill 会按 [环境准备说明](references/environment-setup.md) 检查 DeepSeek Harness、橙客插件、采集浏览器和 MCP 连接。安装助手需要 Python 3，支持 macOS Apple 芯片和 Windows x64；它会下载和运行软件。DeepSeek 账号登录、系统权限以及豆包 MCP 配置可能需要用户完成。

安装助手依赖橙客插件支持自动生成 `mcp-config.json` 和浏览器准备 MCP 工具。如果 npm 发布版本尚不支持这些功能，助手会说明未完成，需要升级到支持的版本；安装完成不代表平台账号、DeepSeek 模型和 MCP 已经全部连通。

## 文件

- [SKILL.md](SKILL.md)：触发条件和业务流程。
- [环境准备说明](references/environment-setup.md)：安装、接入和验证步骤。
- [安装助手](scripts/setup.py)：后台准备 DSH、橙客和采集浏览器。

配置文件中包含本机 MCP 令牌，请勿分享或提交。使用时应遵守所用平台的相关规则，并妥善保护客户数据。
