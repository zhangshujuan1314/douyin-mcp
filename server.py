#!/usr/bin/env python3
"""
抖音 MCP Server - 创作者视频数据获取与分析工具

提供以下能力:
1. 获取创作者主页信息
2. 获取创作者视频列表
3. 获取视频详细数据（播放/点赞/评论/分享）
4. 按条件筛选视频（时间范围、关键词、排序）
5. 批量视频数据对比分析
"""

import os
import json
import time
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from enum import Enum

import httpx
from pydantic import BaseModel, Field, field_validator, ConfigDict
from mcp.server.fastmcp import FastMCP

# 初始化 MCP 服务器
mcp = FastMCP("douyin_mcp")

# 抖音开放平台 API 基础地址
DOUYIN_API_BASE = "https://open.douyin.com/api/douyin/v1"

# OAuth2 配置（通过环境变量注入）
CLIENT_KEY = os.environ.get("DOUYIN_CLIENT_KEY", "")
CLIENT_SECRET = os.environ.get("DOUYIN_CLIENT_SECRET", "")
ACCESS_TOKEN = os.environ.get("DOUYIN_ACCESS_TOKEN", "")


# ==================== 枚举类型 ====================

class SortOrder(str, Enum):
    """视频列表排序方式"""
    LATEST = "latest"       # 最新发布
    OLDEST = "oldest"       # 最早发布
    MOST_LIKED = "liked"    # 点赞最多
    MOST_VIEWED = "viewed"  # 播放最多


class OutputFormat(str, Enum):
    """输出格式"""
    MARKDOWN = "markdown"
    JSON = "json"


# ==================== 输入模型 ====================

class CreatorInfoInput(BaseModel):
    """获取创作者信息的输入参数"""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')

    open_id: Optional[str] = Field(
        default=None,
        description="用户的 open_id（与 sec_uid 二选一）",
        min_length=1
    )
    sec_uid: Optional[str] = Field(
        default=None,
        description="用户的 sec_uid（与 open_id 二选一）",
        min_length=1
    )
    output_format: OutputFormat = Field(
        default=OutputFormat.MARKDOWN,
        description="输出格式: markdown 或 json"
    )

    @field_validator("sec_uid")
    @classmethod
    def validate_ids(cls, v, info):
        open_id = info.data.get("open_id")
        if not open_id and not v:
            raise ValueError("open_id 和 sec_uid 必须至少提供一个")
        return v


class VideoListInput(BaseModel):
    """获取视频列表的输入参数"""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')

    open_id: str = Field(
        ...,
        description="创作者的 open_id",
        min_length=1
    )
    cursor: Optional[int] = Field(
        default=0,
        description="分页游标，首次传 0，后续传返回的 cursor",
        ge=0
    )
    count: Optional[int] = Field(
        default=20,
        description="每页数量，最大 20",
        ge=1, le=20
    )
    sort_by: SortOrder = Field(
        default=SortOrder.LATEST,
        description="排序方式: latest/oldest/liked/viewed"
    )
    output_format: OutputFormat = Field(
        default=OutputFormat.MARKDOWN,
        description="输出格式: markdown 或 json"
    )


class VideoDetailInput(BaseModel):
    """获取视频详情的输入参数"""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')

    item_ids: List[str] = Field(
        ...,
        description="视频 item_id 列表，最多 20 个",
        min_length=1, max_length=20
    )
    output_format: OutputFormat = Field(
        default=OutputFormat.MARKDOWN,
        description="输出格式: markdown 或 json"
    )


class VideoAnalysisInput(BaseModel):
    """视频数据对比分析的输入参数"""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')

    item_ids: List[str] = Field(
        ...,
        description="要分析的视频 item_id 列表，最多 50 个",
        min_length=2, max_length=50
    )
    metrics: Optional[List[str]] = Field(
        default=None,
        description="要分析的指标，默认全部: play_count, digg_count, comment_count, share_count, download_count"
    )
    output_format: OutputFormat = Field(
        default=OutputFormat.MARKDOWN,
        description="输出格式: markdown 或 json"
    )


class CreatorOverviewInput(BaseModel):
    """创作者数据概览输入参数"""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')

    open_id: str = Field(
        ...,
        description="创作者的 open_id",
        min_length=1
    )
    days: Optional[int] = Field(
        default=30,
        description="统计天数，默认 30 天",
        ge=1, le=365
    )
    output_format: OutputFormat = Field(
        default=OutputFormat.MARKDOWN,
        description="输出格式: markdown 或 json"
    )


# ==================== 工具函数 ====================

def _get_headers() -> Dict[str, str]:
    """构建请求头"""
    token = ACCESS_TOKEN
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }


async def _api_request(
    endpoint: str,
    method: str = "GET",
    params: Optional[Dict] = None,
    json_body: Optional[Dict] = None
) -> Dict[str, Any]:
    """抖音 API 通用请求函数"""
    url = f"{DOUYIN_API_BASE}/{endpoint.lstrip('/')}"
    headers = _get_headers()

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(
            method, url,
            headers=headers,
            params=params,
            json=json_body
        )
        response.raise_for_status()
        data = response.json()

    # 抖音 API 返回结构: { "data": { ... }, "err_no": 0, "err_msg": "success" }
    err_no = data.get("err_no", 0)
    if err_no != 0:
        err_msg = data.get("err_msg", "未知错误")
        raise ValueError(f"抖音 API 错误 [{err_no}]: {err_msg}")

    return data.get("data", data)


def _format_number(n: int) -> str:
    """格式化数字，易读"""
    if n >= 100_000_000:
        return f"{n / 100_000_000:.1f}亿"
    if n >= 10_000:
        return f"{n / 10_000:.1f}万"
    return str(n)


def _format_timestamp(ts: int) -> str:
    """时间戳转可读日期"""
    if ts <= 0:
        return "未知"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def _handle_error(e: Exception) -> str:
    """统一错误处理"""
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        if code == 401:
            return "Error: 认证失败，请检查 ACCESS_TOKEN 是否过期"
        if code == 403:
            return "Error: 权限不足，请检查应用权限配置"
        if code == 429:
            return "Error: 请求频率超限，请稍后重试"
        return f"Error: HTTP {code} - {e.response.text[:200]}"
    if isinstance(e, ValueError):
        return f"Error: {e}"
    if isinstance(e, httpx.TimeoutException):
        return "Error: 请求超时，请稍后重试"
    return f"Error: {type(e).__name__} - {e}"


# ==================== MCP 工具 ====================

@mcp.tool(
    name="douyin_get_creator_info",
    annotations={
        "title": "获取抖音创作者信息",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def douyin_get_creator_info(params: CreatorInfoInput) -> str:
    """获取抖音创作者主页信息

    通过 open_id 或 sec_uid 获取创作者的昵称、头像、粉丝数、关注数、
    作品数等基本信息。

    Args:
        params: 包含 open_id 或 sec_uid 的参数

    Returns:
        创作者基本信息（markdown 或 json 格式）
    """
    try:
        query_params = {}
        if params.open_id:
            query_params["open_id"] = params.open_id
        if params.sec_uid:
            query_params["sec_uid"] = params.sec_uid

        data = await _api_request("user/info/", params=query_params)

        user_info = data.get("user_info", data)
        nickname = user_info.get("nickname", "未知")
        avatar = user_info.get("avatar", "")
        follower_count = user_info.get("follower_count", 0)
        following_count = user_info.get("following_count", 0)
        total_favorited = user_info.get("total_favorited", 0)
        aweme_count = user_info.get("aweme_count", 0)
        signature = user_info.get("signature", "")
        unique_id = user_info.get("unique_id", "")

        if params.output_format == OutputFormat.JSON:
            return json.dumps({
                "nickname": nickname,
                "unique_id": unique_id,
                "avatar": avatar,
                "signature": signature,
                "follower_count": follower_count,
                "following_count": following_count,
                "total_favorited": total_favorited,
                "aweme_count": aweme_count,
            }, ensure_ascii=False, indent=2)

        lines = [
            f"# 创作者信息: {nickname}",
            "",
            f"- **抖音号**: {unique_id or '未设置'}",
            f"- **签名**: {signature or '无'}",
            f"- **粉丝数**: {_format_number(follower_count)}",
            f"- **关注数**: {_format_number(following_count)}",
            f"- **获赞总数**: {_format_number(total_favorited)}",
            f"- **作品数**: {_format_number(aweme_count)}",
            f"- **头像**: {avatar}",
        ]
        return "\n".join(lines)

    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="douyin_list_videos",
    annotations={
        "title": "获取创作者视频列表",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def douyin_list_videos(params: VideoListInput) -> str:
    """获取指定创作者的视频列表

    分页获取创作者发布的视频，支持排序和数量控制。返回视频标题、
    封面、发布时间、基础互动数据等。

    Args:
        params: 包含 open_id、分页参数和排序方式

    Returns:
        视频列表（markdown 或 json 格式）
    """
    try:
        data = await _api_request(
            "video/list/",
            params={
                "open_id": params.open_id,
                "cursor": params.cursor,
                "count": params.count,
            }
        )

        videos = data.get("list", [])
        cursor = data.get("cursor", 0)
        has_more = data.get("has_more", False)

        if not videos:
            return "该创作者暂无视频作品"

        # 排序处理
        if params.sort_by == SortOrder.MOST_LIKED:
            videos.sort(key=lambda v: v.get("statistics", {}).get("digg_count", 0), reverse=True)
        elif params.sort_by == SortOrder.MOST_VIEWED:
            videos.sort(key=lambda v: v.get("statistics", {}).get("play_count", 0), reverse=True)
        elif params.sort_by == SortOrder.OLDEST:
            videos.sort(key=lambda v: v.get("create_time", 0))

        if params.output_format == OutputFormat.JSON:
            result = {
                "count": len(videos),
                "cursor": cursor,
                "has_more": has_more,
                "videos": []
            }
            for v in videos:
                stats = v.get("statistics", {})
                result["videos"].append({
                    "item_id": v.get("item_id", ""),
                    "title": v.get("title", ""),
                    "create_time": v.get("create_time", 0),
                    "duration": v.get("duration", 0),
                    "play_count": stats.get("play_count", 0),
                    "digg_count": stats.get("digg_count", 0),
                    "comment_count": stats.get("comment_count", 0),
                    "share_count": stats.get("share_count", 0),
                    "download_count": stats.get("download_count", 0),
                    "cover": v.get("cover", {}).get("url_list", [""])[0],
                    "share_url": v.get("share_url", ""),
                })
            return json.dumps(result, ensure_ascii=False, indent=2)

        lines = [f"# 视频列表（共 {len(videos)} 条）", ""]
        for i, v in enumerate(videos, 1):
            stats = v.get("statistics", {})
            title = v.get("title", "无标题")
            create_time = v.get("create_time", 0)
            duration = v.get("duration", 0)
            item_id = v.get("item_id", "")

            lines.append(f"## {i}. {title}")
            lines.append(f"- **视频ID**: `{item_id}`")
            lines.append(f"- **发布时间**: {_format_timestamp(create_time)}")
            if duration > 0:
                lines.append(f"- **时长**: {duration // 60}:{duration % 60:02d}")
            lines.append(f"- **播放**: {_format_number(stats.get('play_count', 0))}")
            lines.append(f"- **点赞**: {_format_number(stats.get('digg_count', 0))}")
            lines.append(f"- **评论**: {_format_number(stats.get('comment_count', 0))}")
            lines.append(f"- **分享**: {_format_number(stats.get('share_count', 0))}")
            lines.append("")

        if has_more:
            lines.append(f"> 下一页: cursor={cursor}")

        return "\n".join(lines)

    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="douyin_get_video_detail",
    annotations={
        "title": "获取视频详细数据",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def douyin_get_video_detail(params: VideoDetailInput) -> str:
    """批量获取视频的详细数据

    通过 item_id 列表获取视频的完整数据，包括播放量、互动数据、
    视频描述、标签、时长等详细信息。

    Args:
        params: 包含 item_ids 列表

    Returns:
        视频详细数据（markdown 或 json 格式）
    """
    try:
        data = await _api_request(
            "video/query/",
            method="POST",
            json_body={"item_ids": params.item_ids}
        )

        videos = data.get("list", [])
        if not videos:
            return f"未找到指定视频，请检查 item_id 是否正确: {params.item_ids}"

        if params.output_format == OutputFormat.JSON:
            result = []
            for v in videos:
                stats = v.get("statistics", {})
                result.append({
                    "item_id": v.get("item_id", ""),
                    "title": v.get("title", ""),
                    "desc": v.get("desc", ""),
                    "create_time": v.get("create_time", 0),
                    "duration": v.get("duration", 0),
                    "is_top": v.get("is_top", False),
                    "statistics": {
                        "play_count": stats.get("play_count", 0),
                        "digg_count": stats.get("digg_count", 0),
                        "comment_count": stats.get("comment_count", 0),
                        "share_count": stats.get("share_count", 0),
                        "download_count": stats.get("download_count", 0),
                        "collect_count": stats.get("collect_count", 0),
                    },
                    "cover": v.get("cover", {}).get("url_list", []),
                    "share_url": v.get("share_url", ""),
                    "video_url": v.get("play_addr", {}).get("url_list", []),
                })
            return json.dumps(result, ensure_ascii=False, indent=2)

        lines = [f"# 视频详情（{len(videos)} 条）", ""]
        for v in videos:
            stats = v.get("statistics", {})
            title = v.get("title", "无标题")
            desc = v.get("desc", "")
            create_time = v.get("create_time", 0)
            duration = v.get("duration", 0)
            is_top = v.get("is_top", False)

            lines.append(f"## {title}")
            if is_top:
                lines.append("📌 **置顶视频**")
            lines.append(f"- **视频ID**: `{v.get('item_id', '')}`")
            lines.append(f"- **发布时间**: {_format_timestamp(create_time)}")
            if duration > 0:
                lines.append(f"- **时长**: {duration // 60}:{duration % 60:02d}")
            if desc:
                lines.append(f"- **描述**: {desc}")
            lines.append("")
            lines.append("### 数据指标")
            lines.append(f"| 指标 | 数值 |")
            lines.append(f"|------|------|")
            lines.append(f"| 播放量 | {_format_number(stats.get('play_count', 0))} |")
            lines.append(f"| 点赞数 | {_format_number(stats.get('digg_count', 0))} |")
            lines.append(f"| 评论数 | {_format_number(stats.get('comment_count', 0))} |")
            lines.append(f"| 分享数 | {_format_number(stats.get('share_count', 0))} |")
            lines.append(f"| 下载数 | {_format_number(stats.get('download_count', 0))} |")
            lines.append(f"| 收藏数 | {_format_number(stats.get('collect_count', 0))} |")
            lines.append("")

        return "\n".join(lines)

    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="douyin_analyze_videos",
    annotations={
        "title": "视频数据对比分析",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def douyin_analyze_videos(params: VideoAnalysisInput) -> str:
    """对多个视频进行数据对比分析

    获取指定视频的各项指标，计算均值、极值、互动率等统计量，
    适合用于内容策略分析和选题参考。

    Args:
        params: 包含 item_ids 列表和可选的 metrics 筛选

    Returns:
        视频数据对比分析报告（markdown 或 json 格式）
    """
    try:
        data = await _api_request(
            "video/query/",
            method="POST",
            json_body={"item_ids": params.item_ids}
        )

        videos = data.get("list", [])
        if not videos:
            return "未找到指定视频"

        # 默认分析的指标
        all_metrics = [
            "play_count", "digg_count", "comment_count",
            "share_count", "download_count"
        ]
        target_metrics = params.metrics or all_metrics

        # 提取每条视频的数据
        rows = []
        for v in videos:
            stats = v.get("statistics", {})
            row = {
                "item_id": v.get("item_id", ""),
                "title": v.get("title", "无标题"),
                "duration": v.get("duration", 0),
            }
            for m in target_metrics:
                row[m] = stats.get(m, 0)
            # 计算互动率
            play = stats.get("play_count", 0)
            interact = sum(stats.get(m, 0) for m in ["digg_count", "comment_count", "share_count"])
            row["interaction_rate"] = round(interact / play * 100, 2) if play > 0 else 0
            rows.append(row)

        if params.output_format == OutputFormat.JSON:
            return json.dumps({
                "video_count": len(rows),
                "metrics": target_metrics,
                "videos": rows,
                "summary": _compute_summary(rows, target_metrics),
            }, ensure_ascii=False, indent=2)

        # Markdown 报告
        lines = [f"# 视频数据对比分析（{len(rows)} 条视频）", ""]

        # 汇总表
        metric_labels = {
            "play_count": "播放量", "digg_count": "点赞数",
            "comment_count": "评论数", "share_count": "分享数",
            "download_count": "下载数",
        }
        header_metrics = [metric_labels.get(m, m) for m in target_metrics]
        lines.append("| 视频 | " + " | ".join(header_metrics) + " | 互动率 |")
        lines.append("|------|" + "|".join(["------"] * (len(header_metrics) + 1)) + "|")

        for row in rows:
            title_short = row["title"][:20] + ("..." if len(row["title"]) > 20 else "")
            vals = [_format_number(row.get(m, 0)) for m in target_metrics]
            lines.append(
                f"| {title_short} | " + " | ".join(vals) + f" | {row['interaction_rate']}% |"
            )

        # 统计摘要
        lines.append("")
        lines.append("## 统计摘要")
        summary = _compute_summary(rows, target_metrics)
        for m in target_metrics:
            label = metric_labels.get(m, m)
            s = summary.get(m, {})
            lines.append(f"### {label}")
            lines.append(f"- 均值: {_format_number(int(s.get('avg', 0)))}")
            lines.append(f"- 最高: {_format_number(s.get('max', 0))}")
            lines.append(f"- 最低: {_format_number(s.get('min', 0))}")

        # 互动率排名
        lines.append("")
        lines.append("## 互动率 Top 5")
        sorted_rows = sorted(rows, key=lambda r: r["interaction_rate"], reverse=True)[:5]
        for i, row in enumerate(sorted_rows, 1):
            title_short = row["title"][:25]
            lines.append(f"{i}. {title_short} — **{row['interaction_rate']}%**")

        return "\n".join(lines)

    except Exception as e:
        return _handle_error(e)


@mcp.tool(
    name="douyin_creator_overview",
    annotations={
        "title": "创作者数据概览",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def douyin_creator_overview(params: CreatorOverviewInput) -> str:
    """获取创作者近期数据概览

    拉取创作者最近 N 天的视频数据，汇总播放量趋势、互动表现、
    最佳内容等，适合用于运营复盘。

    Args:
        params: 包含 open_id 和统计天数

    Returns:
        创作者数据概览报告（markdown 或 json 格式）
    """
    try:
        # 拉取视频列表（最多 200 条用于分析）
        all_videos = []
        cursor = 0
        cutoff = int((datetime.now() - timedelta(days=params.days)).timestamp())

        for _ in range(10):  # 最多翻 10 页
            data = await _api_request(
                "video/list/",
                params={
                    "open_id": params.open_id,
                    "cursor": cursor,
                    "count": 20,
                }
            )
            videos = data.get("list", [])
            if not videos:
                break

            for v in videos:
                if v.get("create_time", 0) >= cutoff:
                    all_videos.append(v)

            if not data.get("has_more", False):
                break
            cursor = data.get("cursor", 0)

        if not all_videos:
            return f"最近 {params.days} 天内暂无视频发布"

        # 计算汇总数据
        total_play = sum(v.get("statistics", {}).get("play_count", 0) for v in all_videos)
        total_digg = sum(v.get("statistics", {}).get("digg_count", 0) for v in all_videos)
        total_comment = sum(v.get("statistics", {}).get("comment_count", 0) for v in all_videos)
        total_share = sum(v.get("statistics", {}).get("share_count", 0) for v in all_videos)
        count = len(all_videos)

        # 最佳视频
        best_video = max(all_videos, key=lambda v: v.get("statistics", {}).get("play_count", 0))
        best_title = best_video.get("title", "无标题")
        best_play = best_video.get("statistics", {}).get("play_count", 0)

        # 按周统计发布频率
        weeks = {}
        for v in all_videos:
            dt = datetime.fromtimestamp(v.get("create_time", 0))
            week_key = dt.strftime("%Y-W%W")
            weeks[week_key] = weeks.get(week_key, 0) + 1

        if params.output_format == OutputFormat.JSON:
            return json.dumps({
                "period_days": params.days,
                "video_count": count,
                "total_play_count": total_play,
                "total_digg_count": total_digg,
                "total_comment_count": total_comment,
                "total_share_count": total_share,
                "avg_play_count": round(total_play / count) if count else 0,
                "avg_digg_count": round(total_digg / count) if count else 0,
                "best_video": {
                    "title": best_title,
                    "play_count": best_play,
                    "item_id": best_video.get("item_id", ""),
                },
                "weekly_post_count": weeks,
            }, ensure_ascii=False, indent=2)

        lines = [
            f"# 创作者数据概览（近 {params.days} 天）",
            "",
            f"## 基本数据",
            f"- 发布视频数: **{count}** 条",
            f"- 周均发布: **{count / max(len(weeks), 1):.1f}** 条",
            "",
            "## 流量数据",
            f"| 指标 | 总计 | 单条均值 |",
            f"|------|------|----------|",
            f"| 播放量 | {_format_number(total_play)} | {_format_number(round(total_play / count)) if count else '0'} |",
            f"| 点赞数 | {_format_number(total_digg)} | {_format_number(round(total_digg / count)) if count else '0'} |",
            f"| 评论数 | {_format_number(total_comment)} | {_format_number(round(total_comment / count)) if count else '0'} |",
            f"| 分享数 | {_format_number(total_share)} | {_format_number(round(total_share / count)) if count else '0'} |",
            "",
            "## 最佳内容",
            f"- **{best_title}**",
            f"  - 播放量: {_format_number(best_play)}",
            f"  - 视频ID: `{best_video.get('item_id', '')}`",
            "",
            "## 发布节奏",
        ]
        for week, cnt in sorted(weeks.items()):
            lines.append(f"- {week}: {cnt} 条")

        return "\n".join(lines)

    except Exception as e:
        return _handle_error(e)


def _compute_summary(rows: List[Dict], metrics: List[str]) -> Dict:
    """计算统计摘要"""
    summary = {}
    for m in metrics:
        values = [r.get(m, 0) for r in rows]
        if values:
            summary[m] = {
                "avg": round(sum(values) / len(values), 2),
                "max": max(values),
                "min": min(values),
                "sum": sum(values),
            }
    return summary


if __name__ == "__main__":
    mcp.run()
