# 抖音 MCP Server

为 AI Agent 提供抖音创作者视频数据获取与分析能力。

## 功能

| 工具 | 说明 |
|------|------|
| `douyin_get_creator_info` | 获取创作者主页信息（粉丝、关注、获赞、作品数） |
| `douyin_list_videos` | 分页获取视频列表，支持排序（最新/最热/播放最多） |
| `douyin_get_video_detail` | 批量获取视频详细数据（播放/点赞/评论/分享/收藏） |
| `douyin_analyze_videos` | 多视频数据对比分析，含互动率计算和统计摘要 |
| `douyin_creator_overview` | 创作者近期数据概览，含发布节奏和最佳内容 |

## 安装

```bash
pip install mcp httpx
```

## 配置

设置环境变量（从[抖音开放平台](https://developer.open-douyin.com/)获取）：

```bash
# 必填 - 访问令牌
export DOUYIN_ACCESS_TOKEN="your_access_token"

# 可选 - 用于自动刷新 token
export DOUYIN_CLIENT_KEY="your_client_key"
export DOUYIN_CLIENT_SECRET="your_client_secret"
```

### 获取 Access Token

1. 在[抖音开放平台](https://developer.open-douyin.com/)创建应用
2. 获取 Client Key 和 Client Secret
3. 完成 OAuth2 授权流程，获取 access_token
4. 需要的权限: `user.info`, `video.list`, `video.data`

## 使用方式

### Claude Code 配置

在 `~/.claude/settings.json` 中添加:

```json
{
  "mcpServers": {
    "douyin": {
      "command": "python",
      "args": ["C:/Users/Administrator/douyin-mcp/server.py"],
      "env": {
        "DOUYIN_ACCESS_TOKEN": "your_access_token"
      }
    }
  }
}
```

### 直接运行

```bash
python server.py
```

## 输出格式

每个工具都支持 `output_format` 参数:
- `markdown` (默认) — 人类可读的格式化输出
- `json` — 结构化数据，便于程序处理

## 使用示例

```
# 获取创作者信息
帮我看看 open_id 为 xxx 的抖音创作者基本信息

# 查看视频列表
获取这个创作者最近的视频，按播放量排序

# 分析视频数据
对比这几个视频的数据: item_id_1, item_id_2, item_id_3

# 运营复盘
分析这个创作者近 30 天的数据表现
```

## API 限制

- 视频列表: 每页最多 20 条
- 视频详情: 每次最多查询 20 个视频
- 视频分析: 每次最多分析 50 个视频
- 请遵守抖音开放平台的频率限制
