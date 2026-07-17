# 抖音 MCP Server

基于 [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) 的抖音创作者数据工具，让 AI Agent 能直接获取和分析抖音视频数据。

## 简介

本项目是一个 MCP Server，为 Claude Code、Cursor 等支持 MCP 协议的 AI 工具提供抖音数据获取能力。Agent 可以通过自然语言调用工具，完成创作者分析、视频数据对比、运营复盘等任务。

## 功能列表

| 工具 | 说明 | 典型场景 |
|------|------|----------|
| `douyin_get_creator_info` | 获取创作者主页信息 | 查看粉丝数、获赞总数、作品数量 |
| `douyin_list_videos` | 分页获取视频列表 | 按最新/最热/播放量排序浏览作品 |
| `douyin_get_video_detail` | 批量获取视频详细数据 | 一次查 20 条视频的播放/点赞/评论/分享/收藏 |
| `douyin_analyze_videos` | 多视频数据对比分析 | 计算互动率、均值极值、生成对比报告 |
| `douyin_creator_overview` | 创作者数据概览 | 近 N 天运营复盘、发布节奏分析、最佳内容 |

## 安装

### 依赖

- Python 3.10+
- pip 包: `mcp`, `httpx`

```bash
pip install mcp httpx
```

### 配置 Access Token

在 [抖音开放平台](https://developer.open-douyin.com/) 创建应用并完成 OAuth2 授权，获取 access_token。

需要的应用权限:
- `user.info` — 读取用户信息
- `video.list` — 读取视频列表
- `video.data` — 读取视频数据

设置环境变量:

```bash
# 必填
export DOUYIN_ACCESS_TOKEN="your_access_token"

# 可选（用于 token 自动刷新）
export DOUYIN_CLIENT_KEY="your_client_key"
export DOUYIN_CLIENT_SECRET="your_client_secret"
```

## 使用方式

### 方式一: Claude Code 集成（推荐）

在项目根目录创建 `.mcp.json`:

```json
{
  "mcpServers": {
    "douyin": {
      "command": "python",
      "args": ["/path/to/douyin-mcp/server.py"],
      "env": {
        "DOUYIN_ACCESS_TOKEN": "your_access_token"
      }
    }
  }
}
```

或通过命令行添加:

```bash
claude mcp add douyin -- python /path/to/douyin-mcp/server.py
```

添加后重启 Claude Code，即可通过自然语言调用:

```
帮我看看 open_id 为 xxx 的抖音创作者基本信息
获取这个创作者最近的视频，按播放量排序
对比这几个视频的数据: item_id_1, item_id_2, item_id_3
分析这个创作者近 30 天的数据表现
```

### 方式二: 直接运行

```bash
python server.py
```

以 stdio 模式启动，可被任何 MCP 客户端连接。

## 输出格式

每个工具都支持 `output_format` 参数:

| 格式 | 说明 |
|------|------|
| `markdown` (默认) | 人类可读的格式化输出，带表格和标题 |
| `json` | 结构化数据，便于程序处理和二次分析 |

## 项目结构

```
douyin-mcp/
├── server.py      # MCP 服务器主程序
├── .mcp.json      # Claude Code MCP 配置示例
├── .gitignore
└── README.md
```

## API 限制

| 项目 | 限制 |
|------|------|
| 视频列表 | 每页最多 20 条 |
| 视频详情 | 每次最多查询 20 个视频 |
| 视频分析 | 每次最多分析 50 个视频 |
| 请求频率 | 请遵守抖音开放平台的频率限制 |

## License

MIT
