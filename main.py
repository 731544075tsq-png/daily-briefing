from __future__ import annotations

import html
import json
import os
import random
import re
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests

# ==================== 用户可自定义配置 ====================
CITY = "Changsha"  # 支持直接填写中文或拼音，如 "北京" 或 "Shanghai"

STEAM_GAME_NAME = "Apex Legends"
STEAM_APP_ID = 1172470

ACCESS_CODE = "6666"  # 访问暗号（留空 "" 则关闭锁屏）

MY_TODOS: list[str] = []
# ========================================================

REQUEST_TIMEOUT = 8
FALLBACK_ERROR_MSG = "⚠️ 暂时未能拉取到最新数据（可能触发了网络限制）"

QUOTES = [
    "“游戏可以重开，但今天的 bug 必须现在修完。”",
    "“人类最大的天赋，就是在 DDL 前十分钟爆发出光速。”",
    "“与其内耗自己，不如先打一把再说——当然，记得先把代码保存了。”",
    "“真相只有一个，但报错信息往往有十几个。” —— 某不愿透露姓名的柯南粉",
    "“只要我摸鱼的速度够快，焦虑就追不上我。”",
    "“今天也是为了成为更厉害的大人（或者更强的召唤师）而努力的一天。”",
    "“别慌，所有的难题在 Ctrl+S 之后都会变得温和一点。”",
    "“保持热爱，奔赴下一场山海；实在不行，先喝口水休息五分钟。”",
    "“能力越大，屏幕上的待办事项就越多。” —— 电子工程版蜘蛛侠",
    "“星光不问赶路人，但编译器会问你少没少分号。”",
]


def fetch_weather(city: str) -> dict[str, Any]:
    """抓取 wttr.in 天气信息并生成出行/穿衣提醒。"""
    url = f"https://wttr.in/{quote(city)}?format=j1&lang=zh"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    try:
        resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        current = data["current_condition"][0]
        today = data["weather"][0]

        temp_c = int(current["temp_C"])
        feels_like_c = int(current["FeelsLikeC"])
        max_c = int(today["maxtempC"])
        min_c = int(today["mintempC"])

        lang_zh = current.get("lang_zh")
        if lang_zh and isinstance(lang_zh, list) and lang_zh[0].get("value"):
            condition = lang_zh[0]["value"]
        else:
            condition = current["weatherDesc"][0]["value"]

        tip = build_weather_tip(temp_c, condition)
        return {
            "ok": True,
            "city": city,
            "temp_c": temp_c,
            "feels_like_c": feels_like_c,
            "max_c": max_c,
            "min_c": min_c,
            "condition": condition,
            "tip": tip,
        }
    except Exception:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}


def build_weather_tip(temp_c: int, condition: str) -> str:
    """根据温度和天气状况生成简短的穿衣或带伞提醒。"""
    cond_lower = condition.lower()
    rain_keywords = ("雨", "rain", "drizzle", "shower", "thunder", "雷")
    snow_keywords = ("雪", "snow", "sleet", "blizzard")

    tips = []
    if any(k in cond_lower for k in rain_keywords):
        tips.append("有降水，出门记得带伞")
    elif any(k in cond_lower for k in snow_keywords):
        tips.append("有降雪，注意防滑保暖")

    if temp_c <= 5:
        tips.append("气温偏低，建议穿羽绒服或厚外套")
    elif temp_c <= 15:
        tips.append("微凉舒适，适合卫衣配风衣或夹克")
    elif temp_c <= 24:
        tips.append("温度适宜，长袖或薄外套即可")
    else:
        tips.append("天气偏热，注意防晒与及时补水")

    return "；".join(tips) + "。"


def format_view_count(views: int) -> str:
    """将播放量转换为易读的“xx.x万”格式。"""
    if views >= 10000:
        return f"{views / 10000:.1f}万"
    return str(views)


def fetch_bilibili_hot(limit: int = 10) -> dict[str, Any]:
    """抓取 B 站全站热门排行榜前 N 条视频。"""
    url = "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.bilibili.com",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()

        if payload.get("code") != 0:
            return {"ok": False, "error": FALLBACK_ERROR_MSG}

        video_list = payload.get("data", {}).get("list", [])
        if not video_list:
            return {"ok": False, "error": FALLBACK_ERROR_MSG}

        items = []
        for idx, item in enumerate(video_list[:limit], start=1):
            bvid = item.get("bvid", "")
            link = item.get("short_link_v2") or (
                f"https://www.bilibili.com/video/{bvid}" if bvid else "https://www.bilibili.com"
            )
            views = int(item.get("stat", {}).get("view", 0))
            items.append(
                {
                    "rank": idx,
                    "title": item.get("title", "未知标题"),
                    "author": item.get("owner", {}).get("name", "未知UP主"),
                    "views_text": format_view_count(views),
                    "link": link,
                }
            )
        return {"ok": True, "items": items}
    except Exception:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}


def _normalize_https(url: str) -> str:
    """将 http:// 封面链接统一转换为 https://。"""
    if url.startswith("http://"):
        return "https://" + url[len("http://"):]
    return url


def fetch_douyin_hot(limit: int = 15) -> dict[str, Any]:
    """双源容错抓取抖音热搜榜 Top 15。"""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    label_map = {
        1: ("新", "dy-tag-new"),
        2: ("荐", "dy-tag-rec"),
        3: ("热", "dy-tag-hot"),
        4: ("爆", "dy-tag-boom"),
        5: ("首发", "dy-tag-first"),
    }

    # 1. 主力接口：抖音轻量热搜榜
    try:
        resp = requests.get(
            "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        word_list = resp.json().get("word_list", [])
        if word_list:
            items = []
            for idx, item in enumerate(word_list[:limit], start=1):
                word = str(item.get("word", "")).strip()
                if not word:
                    continue
                hot_val = int(item.get("hot_value", 0) or 0)
                label_code = int(item.get("label", 0) or 0)
                tag_text, tag_cls = label_map.get(label_code, ("", ""))
                items.append(
                    {
                        "rank": idx,
                        "word": word,
                        "hot_text": format_view_count(hot_val) if hot_val > 0 else "",
                        "tag_text": tag_text,
                        "tag_cls": tag_cls,
                        "link": f"https://so.toutiao.com/search?dvpf=pc&source=hotboard&keyword={quote(word)}",
                    }
                )
            if items:
                return {"ok": True, "items": items}
    except Exception:
        pass

    # 2. 备用接口：自动降级
    try:
        resp = requests.get(
            "https://v2.xxapi.cn/api/douyinhot",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data_list = resp.json().get("data", [])
        if data_list:
            items = []
            for idx, item in enumerate(data_list[:limit], start=1):
                word = str(item.get("word", "")).strip()
                if not word:
                    continue
                hot_val = int(item.get("hot_value", 0) or 0)
                items.append(
                    {
                        "rank": idx,
                        "word": word,
                        "hot_text": format_view_count(hot_val) if hot_val > 0 else "",
                        "tag_text": "",
                        "tag_cls": "",
                        "link": f"https://so.toutiao.com/search?dvpf=pc&source=hotboard&keyword={quote(word)}",
                    }
                )
            if items:
                return {"ok": True, "items": items}
    except Exception:
        pass

    return {
        "ok": False,
        "error": "⚠️ 暂时未能拉取到抖音热搜（可能触发了网络限制）",
    }


def fetch_bangumi_channel() -> dict[str, Any]:
    """抓取 B 站番剧时间表与索引榜，合并去重后返回 16:9 横版番剧列表。"""
    timeline_url = "https://api.bilibili.com/pgc/web/timeline?types=1&before=1&after=3"
    index_url = "https://api.bilibili.com/pgc/season/index/result?season_type=1&pagesize=18&type=1"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.bilibili.com",
    }

    merged: dict[str, dict[str, Any]] = {}

    # 1. 主接口：近期时间表
    try:
        resp = requests.get(timeline_url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") == 0:
            for day in payload.get("result", []):
                is_today = day.get("is_today") == 1
                date_label = day.get("date", "")
                for ep in day.get("episodes", []):
                    sid = str(ep.get("season_id", "")).strip()
                    if not sid:
                        continue
                    raw_cover = ep.get("cover") or ep.get("ep_cover") or ""
                    cover = _normalize_https(raw_cover)
                    pub_time = ep.get("pub_time", "")
                    time_text = (
                        f"今天 {pub_time}".strip()
                        if is_today
                        else f"{date_label} {pub_time}".strip()
                    )
                    merged[sid] = {
                        "season_id": sid,
                        "title": ep.get("title", "未知番剧"),
                        "cover": cover,
                        "pub_index": ep.get("pub_index", "更新中"),
                        "is_today": is_today,
                        "pub_time": time_text,
                        "pub_ts": int(ep.get("pub_ts", 0) or 0),
                        "order": "近期更新",
                        "score": 0.0,
                        "link": f"https://www.bilibili.com/bangumi/play/ss{sid}",
                    }
    except Exception:
        pass

    # 2. 补充接口：番剧索引榜
    try:
        resp = requests.get(index_url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") == 0:
            for item in payload.get("data", {}).get("list", []):
                sid = str(item.get("season_id", "")).strip()
                if not sid:
                    continue
                score_str = str(item.get("score", "") or "")
                try:
                    score_val = float(score_str) if score_str else 0.0
                except ValueError:
                    score_val = 0.0
                order_text = item.get("order") or (f"{score_str}分" if score_str else "热门番剧")

                if sid in merged:
                    if score_val > 0:
                        merged[sid]["score"] = score_val
                    if not merged[sid]["cover"]:
                        raw_cover = item.get("cover") or item.get("first_ep", {}).get("cover", "")
                        merged[sid]["cover"] = _normalize_https(raw_cover)
                else:
                    raw_cover = item.get("cover") or item.get("first_ep", {}).get("cover", "")
                    merged[sid] = {
                        "season_id": sid,
                        "title": item.get("title", "未知番剧"),
                        "cover": _normalize_https(raw_cover),
                        "pub_index": item.get("index_show", "更新中"),
                        "is_today": False,
                        "pub_time": order_text,
                        "pub_ts": 0,
                        "order": order_text,
                        "score": score_val,
                        "link": f"https://www.bilibili.com/bangumi/play/ss{sid}",
                    }
    except Exception:
        pass

    if not merged:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}

    return {"ok": True, "items": list(merged.values())}


def _clean_steam_summary(text: str, max_len: int = 90) -> str:
    """清理 Steam 公告摘要中的简单标记并截断。"""
    cleaned = re.sub(r"\[/?[^\]]+\]|<[^>]+>", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        return cleaned[:max_len].rstrip() + "..."
    return cleaned


def fetch_steam_news(appid: int, limit: int = 5) -> dict[str, Any]:
    """抓取指定 Steam 游戏的最新公告。"""
    url = (
        f"https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
        f"?appid={appid}&count={limit}&maxlength=160"
    )
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        news_items = payload.get("appnews", {}).get("newsitems", [])
        if not news_items:
            return {"ok": False, "error": FALLBACK_ERROR_MSG}

        items = []
        for item in news_items[:limit]:
            ts = int(item.get("date", 0))
            date_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else ""
            items.append(
                {
                    "title": item.get("title", "未知公告"),
                    "url": item.get("url", f"https://store.steampowered.com/app/{appid}"),
                    "date": date_str,
                    "label": item.get("feedlabel", "公告"),
                    "summary": _clean_steam_summary(item.get("contents", "")),
                }
            )
        return {"ok": True, "items": items}
    except Exception:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}


def _normalize_https(url: str) -> str:
    """将 http:// 封面链接统一转换为 https://。"""
    if url.startswith("http://"):
        return "https://" + url[len("http://"):]
    return url


def fetch_douyin_hot(limit: int = 15) -> dict[str, Any]:
    """双源容错抓取抖音热搜榜 Top 15。"""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    label_map = {
        1: ("新", "dy-tag-new"),
        2: ("荐", "dy-tag-rec"),
        3: ("热", "dy-tag-hot"),
        4: ("爆", "dy-tag-boom"),
        5: ("首发", "dy-tag-first"),
    }

    # 1. 主力接口：抖音轻量热搜榜
    try:
        resp = requests.get(
            "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        word_list = resp.json().get("word_list", [])
        if word_list:
            items = []
            for idx, item in enumerate(word_list[:limit], start=1):
                word = str(item.get("word", "")).strip()
                if not word:
                    continue
                hot_val = int(item.get("hot_value", 0) or 0)
                label_code = int(item.get("label", 0) or 0)
                tag_text, tag_cls = label_map.get(label_code, ("", ""))
                items.append(
                    {
                        "rank": idx,
                        "word": word,
                        "hot_text": format_view_count(hot_val) if hot_val > 0 else "",
                        "tag_text": tag_text,
                        "tag_cls": tag_cls,
                        "link": f"https://so.toutiao.com/search?dvpf=pc&source=hotboard&keyword={quote(word)}",
                    }
                )
            if items:
                return {"ok": True, "items": items}
    except Exception:
        pass

    # 2. 备用接口：自动降级
    try:
        resp = requests.get(
            "https://v2.xxapi.cn/api/douyinhot",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data_list = resp.json().get("data", [])
        if data_list:
            items = []
            for idx, item in enumerate(data_list[:limit], start=1):
                word = str(item.get("word", "")).strip()
                if not word:
                    continue
                hot_val = int(item.get("hot_value", 0) or 0)
                items.append(
                    {
                        "rank": idx,
                        "word": word,
                        "hot_text": format_view_count(hot_val) if hot_val > 0 else "",
                        "tag_text": "",
                        "tag_cls": "",
                        "link": f"https://so.toutiao.com/search?dvpf=pc&source=hotboard&keyword={quote(word)}",
                    }
                )
            if items:
                return {"ok": True, "items": items}
    except Exception:
        pass

    return {
        "ok": False,
        "error": "⚠️ 暂时未能拉取到抖音热搜（可能触发了网络限制）",
    }


def fetch_bangumi_channel() -> dict[str, Any]:
    """抓取 B 站番剧时间表与索引榜，合并去重后返回 16:9 横版番剧列表。"""
    timeline_url = "https://api.bilibili.com/pgc/web/timeline?types=1&before=1&after=3"
    index_url = "https://api.bilibili.com/pgc/season/index/result?season_type=1&pagesize=18&type=1"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.bilibili.com",
    }

    merged: dict[str, dict[str, Any]] = {}

    # 1. 主接口：近期时间表
    try:
        resp = requests.get(timeline_url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") == 0:
            for day in payload.get("result", []):
                is_today = day.get("is_today") == 1
                date_label = day.get("date", "")
                for ep in day.get("episodes", []):
                    sid = str(ep.get("season_id", "")).strip()
                    if not sid:
                        continue
                    raw_cover = ep.get("cover") or ep.get("ep_cover") or ""
                    cover = _normalize_https(raw_cover)
                    pub_time = ep.get("pub_time", "")
                    time_text = (
                        f"今天 {pub_time}".strip()
                        if is_today
                        else f"{date_label} {pub_time}".strip()
                    )
                    merged[sid] = {
                        "season_id": sid,
                        "title": ep.get("title", "未知番剧"),
                        "cover": cover,
                        "pub_index": ep.get("pub_index", "更新中"),
                        "is_today": is_today,
                        "pub_time": time_text,
                        "pub_ts": int(ep.get("pub_ts", 0) or 0),
                        "order": "近期更新",
                        "score": 0.0,
                        "link": f"https://www.bilibili.com/bangumi/play/ss{sid}",
                    }
    except Exception:
        pass

    # 2. 补充接口：番剧索引榜
    try:
        resp = requests.get(index_url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") == 0:
            for item in payload.get("data", {}).get("list", []):
                sid = str(item.get("season_id", "")).strip()
                if not sid:
                    continue
                score_str = str(item.get("score", "") or "")
                try:
                    score_val = float(score_str) if score_str else 0.0
                except ValueError:
                    score_val = 0.0
                order_text = item.get("order") or (f"{score_str}分" if score_str else "热门番剧")

                if sid in merged:
                    if score_val > 0:
                        merged[sid]["score"] = score_val
                    if not merged[sid]["cover"]:
                        raw_cover = item.get("cover") or item.get("first_ep", {}).get("cover", "")
                        merged[sid]["cover"] = _normalize_https(raw_cover)
                else:
                    raw_cover = item.get("cover") or item.get("first_ep", {}).get("cover", "")
                    merged[sid] = {
                        "season_id": sid,
                        "title": item.get("title", "未知番剧"),
                        "cover": _normalize_https(raw_cover),
                        "pub_index": item.get("index_show", "更新中"),
                        "is_today": False,
                        "pub_time": order_text,
                        "pub_ts": 0,
                        "order": order_text,
                        "score": score_val,
                        "link": f"https://www.bilibili.com/bangumi/play/ss{sid}",
                    }
    except Exception:
        pass

    if not merged:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}

    return {"ok": True, "items": list(merged.values())}


def fetch_steam_specials(limit: int = 5) -> dict[str, Any]:
    """抓取 Steam 国区热门特惠折扣信息。"""
    url = "https://store.steampowered.com/api/featuredcategories/?cc=cn&l=schinese"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    try:
        resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()

        raw_items = payload.get("specials", {}).get("items", [])
        if not raw_items:
            raw_items = payload.get("top_sellers", {}).get("items", [])
        if not raw_items:
            return {"ok": False, "error": FALLBACK_ERROR_MSG}

        items = []
        for item in raw_items[:limit]:
            app_id = item.get("id")
            discount = int(item.get("discount_percent", 0))
            final_price = item.get("final_price", 0) / 100
            price_text = "免费" if final_price == 0 else f"¥{final_price:.0f}"
            items.append(
                {
                    "name": item.get("name", "未知游戏"),
                    "discount": discount,
                    "price_text": price_text,
                    "url": f"https://store.steampowered.com/app/{app_id}" if app_id else "https://store.steampowered.com",
                }
            )
        return {"ok": True, "items": items}
    except Exception:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}


def _normalize_https(url: str) -> str:
    """将 http:// 封面链接统一转换为 https://。"""
    if url.startswith("http://"):
        return "https://" + url[len("http://"):]
    return url


def fetch_douyin_hot(limit: int = 15) -> dict[str, Any]:
    """双源容错抓取抖音热搜榜 Top 15。"""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }
    label_map = {
        1: ("新", "dy-tag-new"),
        2: ("荐", "dy-tag-rec"),
        3: ("热", "dy-tag-hot"),
        4: ("爆", "dy-tag-boom"),
        5: ("首发", "dy-tag-first"),
    }

    # 1. 主力接口：抖音轻量热搜榜
    try:
        resp = requests.get(
            "https://www.iesdouyin.com/web/api/v2/hotsearch/billboard/word/",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        word_list = resp.json().get("word_list", [])
        if word_list:
            items = []
            for idx, item in enumerate(word_list[:limit], start=1):
                word = str(item.get("word", "")).strip()
                if not word:
                    continue
                hot_val = int(item.get("hot_value", 0) or 0)
                label_code = int(item.get("label", 0) or 0)
                tag_text, tag_cls = label_map.get(label_code, ("", ""))
                items.append(
                    {
                        "rank": idx,
                        "word": word,
                        "hot_text": format_view_count(hot_val) if hot_val > 0 else "",
                        "tag_text": tag_text,
                        "tag_cls": tag_cls,
                        "link": f"https://so.toutiao.com/search?dvpf=pc&source=hotboard&keyword={quote(word)}",
                    }
                )
            if items:
                return {"ok": True, "items": items}
    except Exception:
        pass

    # 2. 备用接口：自动降级
    try:
        resp = requests.get(
            "https://v2.xxapi.cn/api/douyinhot",
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        data_list = resp.json().get("data", [])
        if data_list:
            items = []
            for idx, item in enumerate(data_list[:limit], start=1):
                word = str(item.get("word", "")).strip()
                if not word:
                    continue
                hot_val = int(item.get("hot_value", 0) or 0)
                items.append(
                    {
                        "rank": idx,
                        "word": word,
                        "hot_text": format_view_count(hot_val) if hot_val > 0 else "",
                        "tag_text": "",
                        "tag_cls": "",
                        "link": f"https://so.toutiao.com/search?dvpf=pc&source=hotboard&keyword={quote(word)}",
                    }
                )
            if items:
                return {"ok": True, "items": items}
    except Exception:
        pass

    return {
        "ok": False,
        "error": "⚠️ 暂时未能拉取到抖音热搜（可能触发了网络限制）",
    }


def fetch_bangumi_channel() -> dict[str, Any]:
    """抓取 B 站番剧时间表与索引榜，合并去重后返回 16:9 横版番剧列表。"""
    timeline_url = "https://api.bilibili.com/pgc/web/timeline?types=1&before=1&after=3"
    index_url = "https://api.bilibili.com/pgc/season/index/result?season_type=1&pagesize=18&type=1"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.bilibili.com",
    }

    merged: dict[str, dict[str, Any]] = {}

    # 1. 主接口：近期时间表
    try:
        resp = requests.get(timeline_url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") == 0:
            for day in payload.get("result", []):
                is_today = day.get("is_today") == 1
                date_label = day.get("date", "")
                for ep in day.get("episodes", []):
                    sid = str(ep.get("season_id", "")).strip()
                    if not sid:
                        continue
                    raw_cover = ep.get("cover") or ep.get("ep_cover") or ""
                    cover = _normalize_https(raw_cover)
                    pub_time = ep.get("pub_time", "")
                    time_text = (
                        f"今天 {pub_time}".strip()
                        if is_today
                        else f"{date_label} {pub_time}".strip()
                    )
                    merged[sid] = {
                        "season_id": sid,
                        "title": ep.get("title", "未知番剧"),
                        "cover": cover,
                        "pub_index": ep.get("pub_index", "更新中"),
                        "is_today": is_today,
                        "pub_time": time_text,
                        "pub_ts": int(ep.get("pub_ts", 0) or 0),
                        "order": "近期更新",
                        "score": 0.0,
                        "link": f"https://www.bilibili.com/bangumi/play/ss{sid}",
                    }
    except Exception:
        pass

    # 2. 补充接口：番剧索引榜
    try:
        resp = requests.get(index_url, headers=headers, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") == 0:
            for item in payload.get("data", {}).get("list", []):
                sid = str(item.get("season_id", "")).strip()
                if not sid:
                    continue
                score_str = str(item.get("score", "") or "")
                try:
                    score_val = float(score_str) if score_str else 0.0
                except ValueError:
                    score_val = 0.0
                order_text = item.get("order") or (f"{score_str}分" if score_str else "热门番剧")

                if sid in merged:
                    if score_val > 0:
                        merged[sid]["score"] = score_val
                    if not merged[sid]["cover"]:
                        raw_cover = item.get("cover") or item.get("first_ep", {}).get("cover", "")
                        merged[sid]["cover"] = _normalize_https(raw_cover)
                else:
                    raw_cover = item.get("cover") or item.get("first_ep", {}).get("cover", "")
                    merged[sid] = {
                        "season_id": sid,
                        "title": item.get("title", "未知番剧"),
                        "cover": _normalize_https(raw_cover),
                        "pub_index": item.get("index_show", "更新中"),
                        "is_today": False,
                        "pub_time": order_text,
                        "pub_ts": 0,
                        "order": order_text,
                        "score": score_val,
                        "link": f"https://www.bilibili.com/bangumi/play/ss{sid}",
                    }
    except Exception:
        pass

    if not merged:
        return {"ok": False, "error": FALLBACK_ERROR_MSG}

    return {"ok": True, "items": list(merged.values())}


def render_weather_card(weather: dict[str, Any]) -> str:
    """渲染天气卡片 HTML。"""
    if not weather.get("ok"):
        return (
            '<div class="error-box">'
            f"{html.escape(weather.get('error', FALLBACK_ERROR_MSG))}"
            "</div>"
        )

    return f"""
    <div class="weather-main">
        <div>
            <div class="weather-city">{html.escape(str(weather["city"]))}</div>
            <div class="weather-temp">{weather["temp_c"]}°C</div>
        </div>
        <div class="weather-badge">{html.escape(str(weather["condition"]))}</div>
    </div>
    <div class="weather-meta">
        <span>体感 {weather["feels_like_c"]}°C</span>
        <span>今日 {weather["min_c"]}°C ~ {weather["max_c"]}°C</span>
    </div>
    <div class="weather-tip">💡 {html.escape(str(weather["tip"]))}</div>
    """


def render_bilibili_card(bili: dict[str, Any]) -> str:
    """渲染 B 站热门 Top 10 卡片 HTML。"""
    if not bili.get("ok"):
        return (
            '<div class="error-box">'
            f"{html.escape(bili.get('error', FALLBACK_ERROR_MSG))}"
            "</div>"
        )

    rows = []
    for item in bili["items"]:
        rank = item["rank"]
        rank_cls = "rank-top" if rank <= 3 else "rank-normal"
        title = html.escape(str(item["title"]))
        author = html.escape(str(item["author"]))
        views = html.escape(str(item["views_text"]))
        link = html.escape(str(item["link"]))

        rows.append(
            f"""
            <a class="bili-item" href="{link}" target="_blank" rel="noopener noreferrer">
                <span class="bili-rank {rank_cls}">{rank}</span>
                <div class="bili-info">
                    <div class="bili-title">{title}</div>
                    <div class="bili-sub">UP: {author} · 播放 {views}</div>
                </div>
                <span class="bili-arrow">↗</span>
            </a>
            """
        )
    return f'<div class="bili-list">{"".join(rows)}</div>'


def render_todos_html(todos: list[str]) -> str:
    """渲染可点击勾选的待办事项列表。"""
    if not todos:
        return '<div class="empty-tip">今天暂无待办事项，好好放松一下吧。</div>'

    items_html = []
    for idx, todo in enumerate(todos):
        escaped = html.escape(todo)
        items_html.append(
            f"""
            <label class="todo-item">
                <input type="checkbox" class="todo-check" data-idx="{idx}">
                <span class="todo-text">{escaped}</span>
            </label>
            """
        )
    return f'<div class="todo-list">{"".join(items_html)}</div>'


def render_steam_news_html(news: dict[str, Any]) -> str:
    """渲染游戏公告列表 HTML。"""
    if not news.get("ok"):
        return (
            '<div class="error-box">'
            f"{html.escape(news.get('error', FALLBACK_ERROR_MSG))}"
            "</div>"
        )

    rows = []
    for item in news["items"]:
        title = html.escape(str(item["title"]))
        url = html.escape(str(item["url"]))
        date_str = html.escape(str(item["date"]))
        label = html.escape(str(item["label"]))
        summary = html.escape(str(item["summary"]))
        rows.append(
            f"""
            <a class="steam-item" href="{url}" target="_blank" rel="noopener noreferrer">
                <div class="steam-item-head">
                    <span class="steam-title">{title}</span>
                    <span class="steam-date">{date_str}</span>
                </div>
                <div class="steam-summary">{label} · {summary}</div>
            </a>
            """
        )
    return f'<div class="steam-list">{"".join(rows)}</div>'


def render_steam_specials_html(specials: dict[str, Any]) -> str:
    """渲染 Steam 折扣列表 HTML。"""
    if not specials.get("ok"):
        return (
            '<div class="error-box">'
            f"{html.escape(specials.get('error', FALLBACK_ERROR_MSG))}"
            "</div>"
        )

    rows = []
    for item in specials["items"]:
        name = html.escape(str(item["name"]))
        url = html.escape(str(item["url"]))
        price_text = html.escape(str(item["price_text"]))
        discount = item["discount"]
        badge = f'<span class="discount-badge">-{discount}%</span>' if discount > 0 else ""
        rows.append(
            f"""
            <a class="steam-deal" href="{url}" target="_blank" rel="noopener noreferrer">
                <span class="steam-deal-name">{name}</span>
                <span class="steam-deal-right">{badge}<span class="steam-price">{price_text}</span></span>
            </a>
            """
        )
    return f'<div class="steam-list">{"".join(rows)}</div>'


def render_douyin_card(douyin: dict[str, Any]) -> str:
    """渲染抖音热搜榜 Top 15 卡片 HTML。"""
    if not douyin.get("ok"):
        return (
            '<div class="error-box">'
            f"{html.escape(douyin.get('error', FALLBACK_ERROR_MSG))}"
            "</div>"
        )

    rows = []
    for item in douyin["items"]:
        rank = item["rank"]
        if rank == 1:
            rank_cls = "dy-rank-1"
        elif rank == 2:
            rank_cls = "dy-rank-2"
        elif rank == 3:
            rank_cls = "dy-rank-3"
        else:
            rank_cls = "dy-rank-normal"

        word = html.escape(str(item["word"]))
        hot_text = html.escape(str(item["hot_text"]))
        link = html.escape(str(item["link"]))
        tag_html = ""
        if item["tag_text"]:
            tag_html = (
                f'<span class="dy-tag {html.escape(item["tag_cls"])}">'
                f'{html.escape(item["tag_text"])}</span>'
            )

        rows.append(
            f"""
            <div class="dy-item">
                <a class="dy-link" href="{link}" target="_blank" rel="noopener">
                    <span class="dy-rank {rank_cls}">{rank}</span>
                    <span class="dy-word" title="{word}">{word}</span>
                    {tag_html}
                    <span class="dy-hot">{hot_text}</span>
                </a>
                <a class="dy-action-btn" href="https://www.douyin.com/hot" target="_blank" rel="noopener" title="打开抖音官方热榜">🎵</a>
                <button type="button" class="dy-copy-btn" data-word="{word}" title="复制热搜词">📋</button>
            </div>
            """
        )
    return f'<div class="dy-list">{"".join(rows)}</div>'


def render_bangumi_card(bangumi: dict[str, Any]) -> str:
    """渲染 B 站番剧频道首页样式（三色快捷索引卡片 + 16:9 横向滚动追番流）。"""
    if not bangumi.get("ok"):
        return (
            '<div class="error-box">'
            f"{html.escape(bangumi.get('error', FALLBACK_ERROR_MSG))}"
            "</div>"
        )

    return """
    <div class="anime-index-grid">
        <div class="anime-idx-card idx-pink">
            <a class="anime-idx-title" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">
                番剧索引 <span>&gt;</span>
            </a>
            <div class="anime-idx-tags cols-2">
                <button type="button" class="idx-tag active" data-sort="default">追番人数</button>
                <button type="button" class="idx-tag" data-sort="score">最高评分</button>
                <button type="button" class="idx-tag" data-sort="time">更新时间</button>
                <button type="button" class="idx-tag" data-sort="default">播放数量</button>
            </div>
            <svg class="idx-watermark" viewBox="0 0 24 24" fill="currentColor"><path d="M4 6h16v2H4zm0 5h16v2H4zm0 5h10v2H4z"/></svg>
        </div>

        <div class="anime-idx-card idx-mint">
            <a class="anime-idx-title" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">
                类型风格 <span>&gt;</span>
            </a>
            <div class="anime-idx-tags cols-5">
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">原创</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">小说改</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">特摄</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">热血</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">奇幻</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">漫画改</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">游戏改</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">布袋戏</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">穿越</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">战斗</a>
            </div>
            <svg class="idx-watermark" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l2.9 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l7.1-1.01z"/></svg>
        </div>

        <div class="anime-idx-card idx-blue">
            <a class="anime-idx-title" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">
                首播时间 <span>&gt;</span>
            </a>
            <div class="anime-idx-tags cols-4">
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2027</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2026</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2025</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2024</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2023</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2022</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2021</a>
                <a class="idx-tag" href="https://www.bilibili.com/anime/index/" target="_blank" rel="noopener noreferrer">2020</a>
            </div>
            <svg class="idx-watermark" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 100 20 10 10 0 000-20zm1 11H7v-2h4V6h2v7z"/></svg>
        </div>
    </div>

    <div class="anime-feed-header">
        <div class="anime-feed-left">
            <span class="anime-heart-icon">💗</span>
            <span class="anime-feed-title">正在追</span>
            <button type="button" class="anime-pill active" data-filter="all">全部新番</button>
            <button type="button" class="anime-pill" data-filter="today">今日更新</button>
        </div>
        <button type="button" id="myFollowBtn" class="my-follow-btn">♥ 我的追番</button>
    </div>

    <div class="anime-carousel-wrap">
        <button type="button" id="animeScrollLeft" class="carousel-arrow left" hidden aria-label="向左滚动">&lt;</button>
        <div id="animeTrack" class="anime-track"></div>
        <button type="button" id="animeScrollRight" class="carousel-arrow right" aria-label="向右滚动">&gt;</button>
    </div>
    """


def build_html(
    weather: dict[str, Any],
    bili: dict[str, Any],
    douyin: dict[str, Any],
    todos: list[str],
    quote: str,
    steam_news: dict[str, Any],
    steam_specials: dict[str, Any],
    bangumi: dict[str, Any],
) -> str:
    """组装完整的 Bento Grid 风格每日简报网页（使用占位符避免大括号转义问题）。"""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    weekday_map = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    weekday_str = weekday_map[datetime.now().weekday()]

    default_todos_json = json.dumps(
        [{"text": t, "done": False} for t in todos],
        ensure_ascii=False,
    ).replace("</", "<\\/")

    bangumi_items_json = json.dumps(
        bangumi.get("items", []) if bangumi.get("ok") else [],
        ensure_ascii=False,
    ).replace("</", "<\\/")

    access_code_json = json.dumps(ACCESS_CODE, ensure_ascii=False).replace("</", "<\\/")

    template = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <title>个人每日信息简报 · __DATE_STR__</title>
    <script>
        (function () {
            const savedTheme = localStorage.getItem("briefing_theme");
            if (savedTheme === "dark") {
                document.documentElement.setAttribute("data-theme", "dark");
            }
        })();
    </script>
    <style>
        :root {
            --bg: #f3f4f6;
            --card: #ffffff;
            --surface-sub: #f9fafb;
            --surface-hover: #f3f4f6;
            --text: #111827;
            --muted: #6b7280;
            --border: #e5e7eb;
            --accent: #2563eb;
            --accent-soft: #eff6ff;
            --bili: #fb7299;
            --bili-soft: #fff1f5;
            --bili-hover-text: #e11d48;
            --warn-bg: #fffbeb;
            --warn-text: #b45309;
            --shadow: 0 2px 10px rgba(17, 24, 39, 0.03);
            --shadow-hover: 0 8px 24px rgba(17, 24, 39, 0.06);
        }
        [data-theme="dark"] {
            --bg: #0f172a;
            --card: #1e293b;
            --surface-sub: #0f172a;
            --surface-hover: #334155;
            --text: #f1f5f9;
            --muted: #94a3b8;
            --border: #334155;
            --accent: #60a5fa;
            --accent-soft: rgba(96, 165, 250, 0.14);
            --bili: #fb7299;
            --bili-soft: rgba(251, 114, 153, 0.14);
            --bili-hover-text: #fda4af;
            --warn-bg: rgba(245, 158, 11, 0.14);
            --warn-text: #fbbf24;
            --shadow: 0 2px 12px rgba(0, 0, 0, 0.25);
            --shadow-hover: 0 8px 24px rgba(0, 0, 0, 0.35);
        }
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
                         "Microsoft YaHei", sans-serif;
            background: var(--bg);
            color: var(--text);
            line-height: 1.6;
            padding: 32px 20px 48px;
            transition: background 0.25s ease, color 0.25s ease;
        }
        .container {
            max-width: 1220px;
            margin: 0 auto;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 24px;
            flex-wrap: wrap;
            gap: 12px;
        }
        .header h1 {
            font-size: 26px;
            font-weight: 700;
            letter-spacing: -0.02em;
        }
        .header-right {
            display: flex;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
        }
        .header-meta {
            font-size: 14px;
            color: var(--muted);
        }
        .theme-btn {
            background: var(--card);
            color: var(--text);
            border: 1px solid var(--border);
            border-radius: 999px;
            padding: 6px 14px;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            transition: background 0.2s ease, border-color 0.2s ease, transform 0.15s ease;
        }
        .theme-btn:hover {
            background: var(--surface-hover);
            border-color: var(--accent);
        }
        .bento-grid {
            display: grid;
            grid-template-columns: repeat(12, 1fr);
            gap: 18px;
        }
        .card {
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 22px;
            box-shadow: var(--shadow);
            transition: transform 0.2s ease, box-shadow 0.2s ease, background 0.25s ease, border-color 0.25s ease;
        }
        .card:hover {
            transform: translateY(-2px);
            box-shadow: var(--shadow-hover);
        }
        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            margin-bottom: 16px;
        }
        .card-title {
            font-size: 15px;
            font-weight: 600;
            color: var(--muted);
            margin-bottom: 16px;
            display: flex;
            align-items: center;
            gap: 8px;
            transition: color 0.2s ease;
        }
        .card-header .card-title {
            margin-bottom: 0;
        }
        .card:hover .card-title {
            color: var(--text);
        }
        .col-left {
            grid-column: span 4;
            display: flex;
            flex-direction: column;
            gap: 18px;
        }
        .col-mid {
            grid-column: span 4;
        }
        .col-right {
            grid-column: span 4;
        }
        .col-full {
            grid-column: span 12;
        }
        /* 天气卡片 */
        .weather-switcher {
            display: flex;
            align-items: center;
            gap: 6px;
        }
        .city-input {
            width: 108px;
            padding: 4px 10px;
            border-radius: 8px;
            border: 1px solid var(--border);
            background: var(--surface-sub);
            color: var(--text);
            font-size: 12px;
            outline: none;
            transition: border-color 0.15s ease;
        }
        .city-input:focus {
            border-color: var(--accent);
        }
        .city-btn {
            padding: 4px 10px;
            border-radius: 8px;
            border: none;
            background: var(--accent-soft);
            color: var(--accent);
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            transition: opacity 0.15s ease;
        }
        .city-btn:hover {
            opacity: 0.85;
        }
        .weather-status {
            margin-top: 8px;
            font-size: 12px;
            color: var(--muted);
            min-height: 16px;
        }
        .weather-main {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
        }
        .weather-city {
            font-size: 14px;
            color: var(--muted);
            font-weight: 500;
        }
        .weather-temp {
            font-size: 40px;
            font-weight: 700;
            line-height: 1.15;
        }
        .weather-badge {
            background: var(--accent-soft);
            color: var(--accent);
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 14px;
            font-weight: 600;
        }
        .weather-meta {
            display: flex;
            gap: 16px;
            font-size: 14px;
            color: var(--muted);
            margin-bottom: 14px;
        }
        .weather-tip {
            background: var(--surface-sub);
            border-radius: 12px;
            padding: 12px 14px;
            font-size: 14px;
            color: var(--text);
        }
        /* 待办卡片 */
        .todo-actions-meta {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .todo-count {
            font-size: 12px;
            font-weight: 600;
            color: var(--accent);
            background: var(--accent-soft);
            padding: 2px 8px;
            border-radius: 999px;
        }
        .todo-reset-btn {
            background: transparent;
            border: none;
            color: var(--muted);
            font-size: 12px;
            cursor: pointer;
            padding: 2px 4px;
            border-radius: 6px;
            transition: color 0.15s ease, background 0.15s ease;
        }
        .todo-reset-btn:hover {
            color: var(--text);
            background: var(--surface-hover);
        }
        .todo-input-row {
            display: flex;
            gap: 8px;
            margin-bottom: 12px;
        }
        .todo-input {
            flex: 1;
            min-width: 0;
            padding: 8px 12px;
            border-radius: 10px;
            border: 1px solid var(--border);
            background: var(--surface-sub);
            color: var(--text);
            font-size: 14px;
            outline: none;
            transition: border-color 0.15s ease;
        }
        .todo-input:focus {
            border-color: var(--accent);
        }
        .todo-add-btn {
            padding: 8px 14px;
            border-radius: 10px;
            border: none;
            background: var(--accent);
            color: #ffffff;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            flex-shrink: 0;
            transition: opacity 0.15s ease;
        }
        .todo-add-btn:hover {
            opacity: 0.9;
        }
        .todo-list {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .todo-item {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 9px 12px;
            border-radius: 12px;
            background: var(--surface-sub);
            transition: background 0.15s ease;
        }
        .todo-item:hover {
            background: var(--surface-hover);
        }
        .todo-label {
            display: flex;
            align-items: center;
            gap: 10px;
            flex: 1;
            min-width: 0;
            cursor: pointer;
            user-select: none;
        }
        .todo-check {
            width: 17px;
            height: 17px;
            accent-color: var(--accent);
            cursor: pointer;
            flex-shrink: 0;
        }
        .todo-text {
            font-size: 14px;
            word-break: break-word;
            transition: color 0.15s ease;
        }
        .todo-item.done .todo-text {
            text-decoration: line-through;
            color: var(--muted);
        }
        .todo-del-btn {
            background: transparent;
            border: none;
            color: var(--muted);
            font-size: 16px;
            line-height: 1;
            width: 24px;
            height: 24px;
            border-radius: 6px;
            cursor: pointer;
            flex-shrink: 0;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            transition: color 0.15s ease, background 0.15s ease;
        }
        .todo-del-btn:hover {
            color: #ef4444;
            background: rgba(239, 68, 68, 0.12);
        }
        /* 每日一句 */
        .quote-box {
            font-size: 15px;
            color: var(--text);
            background: var(--surface-sub);
            border-left: 4px solid var(--accent);
            padding: 14px 16px;
            border-radius: 0 12px 12px 0;
        }
        /* B站热门 */
        .bili-list {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .bili-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px 12px;
            border-radius: 12px;
            text-decoration: none;
            color: inherit;
            transition: background 0.15s ease, color 0.15s ease;
        }
        .bili-item:hover {
            background: var(--bili-soft);
        }
        .bili-item:hover .bili-title {
            color: var(--bili-hover-text);
        }
        .bili-rank {
            width: 24px;
            height: 24px;
            border-radius: 8px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 13px;
            font-weight: 700;
            flex-shrink: 0;
        }
        .rank-top {
            background: var(--bili);
            color: #ffffff;
        }
        .rank-normal {
            background: var(--surface-sub);
            color: var(--muted);
        }
        .bili-info {
            flex: 1;
            min-width: 0;
        }
        .bili-title {
            font-size: 14px;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            transition: color 0.15s ease;
        }
        .bili-sub {
            font-size: 12px;
            color: var(--muted);
            margin-top: 2px;
        }
        .bili-arrow {
            font-size: 14px;
            color: var(--muted);
            flex-shrink: 0;
        }
        /* 抖音热搜榜 */
        .dy-top-badge {
            font-size: 12px;
            font-weight: 600;
            color: var(--muted);
        }
        .dy-list {
            display: flex;
            flex-direction: column;
            gap: 6px;
        }
        .dy-item {
            display: flex;
            align-items: center;
            gap: 6px;
            padding: 5px 8px;
            border-radius: 10px;
            transition: background 0.15s ease;
        }
        .dy-item:hover {
            background: rgba(254, 44, 85, 0.08);
        }
        .dy-link {
            display: flex;
            align-items: center;
            gap: 8px;
            flex: 1;
            min-width: 0;
            text-decoration: none;
            color: inherit;
            padding: 2px;
        }
        .dy-item:hover .dy-word {
            color: #FE2C55;
        }
        .dy-copy-btn, .dy-action-btn {
            background: transparent;
            border: none;
            cursor: pointer;
            font-size: 13px;
            line-height: 1;
            padding: 4px 5px;
            border-radius: 6px;
            opacity: 0.55;
            flex-shrink: 0;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            transition: opacity 0.15s ease, background 0.15s ease;
        }
        .dy-copy-btn:hover, .dy-action-btn:hover {
            opacity: 1;
            background: var(--surface-hover);
        }
        .copy-toast {
            position: fixed;
            bottom: 24px;
            left: 50%;
            transform: translateX(-50%) translateY(12px);
            background: rgba(17, 24, 39, 0.9);
            color: #ffffff;
            padding: 8px 16px;
            border-radius: 999px;
            font-size: 13px;
            font-weight: 500;
            opacity: 0;
            pointer-events: none;
            z-index: 999;
            transition: opacity 0.2s ease, transform 0.2s ease;
        }
        .copy-toast.show {
            opacity: 1;
            transform: translateX(-50%) translateY(0);
        }
        .dy-rank {
            width: 22px;
            height: 22px;
            border-radius: 6px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 700;
            flex-shrink: 0;
        }
        .dy-rank-1 {
            background: #FE2C55;
            color: #ffffff;
        }
        .dy-rank-2 {
            background: #FF6B00;
            color: #ffffff;
        }
        .dy-rank-3 {
            background: #F59E0B;
            color: #ffffff;
        }
        .dy-rank-normal {
            background: var(--surface-sub);
            color: var(--muted);
        }
        .dy-word {
            flex: 1;
            min-width: 0;
            font-size: 13.5px;
            font-weight: 500;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            transition: color 0.15s ease;
        }
        .dy-tag {
            font-size: 11px;
            font-weight: 700;
            padding: 1px 5px;
            border-radius: 4px;
            color: #ffffff;
            flex-shrink: 0;
        }
        .dy-tag-boom {
            background: #DC2626;
        }
        .dy-tag-hot {
            background: #FF6B00;
        }
        .dy-tag-new {
            background: #F59E0B;
        }
        .dy-tag-rec {
            background: #3B82F6;
        }
        .dy-tag-first {
            background: #8B5CF6;
        }
        .dy-hot {
            font-size: 12px;
            color: var(--muted);
            flex-shrink: 0;
            font-variant-numeric: tabular-nums;
        }
        /* Steam 卡片 */
        .steam-grid {
            display: grid;
            grid-template-columns: 1.3fr 1fr;
            gap: 20px;
        }
        .steam-sub-title {
            font-size: 13px;
            font-weight: 600;
            color: var(--muted);
            margin-bottom: 10px;
        }
        .steam-list {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .steam-item, .steam-deal {
            display: block;
            padding: 10px 12px;
            border-radius: 12px;
            background: var(--surface-sub);
            text-decoration: none;
            color: inherit;
            transition: background 0.15s ease, color 0.15s ease;
        }
        .steam-item:hover, .steam-deal:hover {
            background: var(--accent-soft);
        }
        .steam-item:hover .steam-title, .steam-deal:hover .steam-deal-name {
            color: var(--accent);
        }
        .steam-item-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
        }
        .steam-title {
            font-size: 14px;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            transition: color 0.15s ease;
        }
        .steam-date {
            font-size: 12px;
            color: var(--muted);
            flex-shrink: 0;
        }
        .steam-summary {
            font-size: 12px;
            color: var(--muted);
            margin-top: 3px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .steam-deal {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
        }
        .steam-deal-name {
            font-size: 14px;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            transition: color 0.15s ease;
        }
        .steam-deal-right {
            display: flex;
            align-items: center;
            gap: 6px;
            flex-shrink: 0;
        }
        .discount-badge {
            background: #16a34a;
            color: #ffffff;
            font-size: 12px;
            font-weight: 700;
            padding: 2px 6px;
            border-radius: 6px;
        }
        .steam-price {
            font-size: 13px;
            font-weight: 600;
            color: var(--text);
        }
        /* B站番剧频道样式 */
        .anime-index-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 14px;
            margin-bottom: 20px;
        }
        .anime-idx-card {
            position: relative;
            overflow: hidden;
            border-radius: 12px;
            padding: 14px 16px;
            color: #1e293b;
        }
        .idx-pink {
            background: linear-gradient(135deg, #FFF0F5 0%, #FFE4EE 100%);
        }
        .idx-mint {
            background: linear-gradient(135deg, #EFFAF3 0%, #E1F5E8 100%);
        }
        .idx-blue {
            background: linear-gradient(135deg, #F0F7FF 0%, #E2EFFF 100%);
        }
        [data-theme="dark"] .anime-idx-card {
            color: #e2e8f0;
        }
        [data-theme="dark"] .idx-pink {
            background: linear-gradient(135deg, #3b1d2a 0%, #2d1622 100%);
        }
        [data-theme="dark"] .idx-mint {
            background: linear-gradient(135deg, #163024 0%, #11261c 100%);
        }
        [data-theme="dark"] .idx-blue {
            background: linear-gradient(135deg, #17273b 0%, #121f30 100%);
        }
        .anime-idx-title {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            font-size: 15px;
            font-weight: 700;
            color: inherit;
            text-decoration: none;
            margin-bottom: 10px;
        }
        .anime-idx-title:hover {
            color: var(--bili);
        }
        .anime-idx-tags {
            display: grid;
            gap: 6px 8px;
            position: relative;
            z-index: 1;
        }
        .anime-idx-tags.cols-2 {
            grid-template-columns: repeat(2, 1fr);
        }
        .anime-idx-tags.cols-4 {
            grid-template-columns: repeat(4, 1fr);
        }
        .anime-idx-tags.cols-5 {
            grid-template-columns: repeat(5, 1fr);
        }
        .idx-tag {
            background: transparent;
            border: none;
            color: inherit;
            opacity: 0.82;
            font-size: 12px;
            text-align: left;
            text-decoration: none;
            cursor: pointer;
            padding: 2px 4px;
            border-radius: 6px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            transition: opacity 0.15s ease, color 0.15s ease, background 0.15s ease;
        }
        .idx-tag:hover, .idx-tag.active {
            opacity: 1;
            color: var(--bili);
            font-weight: 600;
            background: rgba(255, 255, 255, 0.45);
        }
        [data-theme="dark"] .idx-tag:hover, [data-theme="dark"] .idx-tag.active {
            background: rgba(255, 255, 255, 0.08);
        }
        .idx-watermark {
            position: absolute;
            right: 10px;
            bottom: 4px;
            width: 48px;
            height: 48px;
            opacity: 0.1;
            pointer-events: none;
        }
        .anime-feed-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
            flex-wrap: wrap;
            gap: 10px;
        }
        .anime-feed-left {
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;
        }
        .anime-heart-icon {
            font-size: 18px;
            line-height: 1;
        }
        .anime-feed-title {
            font-size: 18px;
            font-weight: 700;
            margin-right: 4px;
        }
        .anime-pill {
            padding: 4px 12px;
            border-radius: 999px;
            border: 1px solid var(--border);
            background: var(--surface-sub);
            color: var(--muted);
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.15s ease;
        }
        .anime-pill:hover {
            color: var(--text);
        }
        .anime-pill.active {
            background: var(--bili-soft);
            border-color: var(--bili);
            color: var(--bili);
        }
        .my-follow-btn {
            padding: 5px 14px;
            border-radius: 999px;
            border: 1px solid var(--border);
            background: var(--card);
            color: var(--text);
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.15s ease;
        }
        .my-follow-btn:hover, .my-follow-btn.active {
            border-color: var(--bili);
            color: var(--bili);
            background: var(--bili-soft);
        }
        .anime-carousel-wrap {
            position: relative;
        }
        .anime-track {
            display: flex;
            gap: 14px;
            overflow-x: auto;
            scroll-behavior: smooth;
            -webkit-overflow-scrolling: touch;
            touch-action: pan-x;
            scrollbar-width: none;
            padding: 2px 2px 4px;
        }
        .anime-track::-webkit-scrollbar {
            display: none;
        }
        .carousel-arrow {
            position: absolute;
            top: 40%;
            transform: translateY(-50%);
            width: 34px;
            height: 34px;
            border-radius: 50%;
            border: 1px solid var(--border);
            background: var(--card);
            color: var(--text);
            font-size: 16px;
            font-weight: 700;
            cursor: pointer;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.12);
            display: inline-flex;
            align-items: center;
            justify-content: center;
            z-index: 3;
            transition: transform 0.15s ease, color 0.15s ease;
        }
        .carousel-arrow:hover {
            color: var(--bili);
            transform: translateY(-50%) scale(1.06);
        }
        .carousel-arrow.left {
            left: -10px;
        }
        .carousel-arrow.right {
            right: -10px;
        }
        .carousel-arrow[hidden] {
            display: none;
        }
        .anime-card {
            width: 195px;
            flex-shrink: 0;
        }
        .anime-cover-wrap {
            position: relative;
            aspect-ratio: 16 / 9;
            border-radius: 8px;
            overflow: hidden;
            background: var(--surface-sub);
            margin-bottom: 8px;
        }
        .anime-cover-img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
            transition: transform 0.25s ease;
        }
        .anime-card:hover .anime-cover-img {
            transform: scale(1.05);
        }
        .anime-follow-badge {
            position: absolute;
            top: 6px;
            right: 6px;
            width: 26px;
            height: 26px;
            border-radius: 50%;
            border: none;
            background: rgba(17, 24, 39, 0.55);
            color: #ffffff;
            font-size: 13px;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            backdrop-filter: blur(4px);
            transition: background 0.15s ease, transform 0.15s ease;
        }
        .anime-follow-badge:hover {
            transform: scale(1.1);
        }
        .anime-follow-badge.followed {
            background: rgba(251, 114, 153, 0.92);
        }
        .anime-card-title {
            display: block;
            font-size: 14px;
            font-weight: 600;
            color: var(--text);
            text-decoration: none;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            transition: color 0.15s ease;
        }
        .anime-card-title:hover {
            color: var(--bili);
        }
        .anime-card-sub {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 4px;
            font-size: 12px;
            color: #9499A0;
            margin-top: 3px;
        }
        .anime-sub-text {
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .anime-prog-btn {
            background: transparent;
            border: none;
            color: #9499A0;
            font-size: 12px;
            cursor: pointer;
            padding: 0 3px;
            flex-shrink: 0;
            border-radius: 4px;
        }
        .anime-prog-btn:hover {
            color: var(--bili);
            background: var(--bili-soft);
        }
        .error-box {
            background: var(--warn-bg);
            color: var(--warn-text);
            padding: 16px;
            border-radius: 12px;
            font-size: 14px;
            font-weight: 500;
        }
        .empty-tip {
            color: var(--muted);
            font-size: 14px;
            padding: 8px 4px;
        }
        /* 暗号解锁遮罩 */
        .lock-overlay {
            position: fixed;
            inset: 0;
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            background: rgba(15, 23, 42, 0.45);
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
            transition: opacity 0.25s ease;
        }
        .lock-overlay[hidden] {
            display: none;
        }
        .lock-box {
            width: 100%;
            max-width: 340px;
            background: var(--card);
            border: 1px solid var(--border);
            border-radius: 20px;
            padding: 28px 24px;
            text-align: center;
            box-shadow: 0 20px 45px rgba(0, 0, 0, 0.2);
        }
        .lock-icon {
            font-size: 32px;
            margin-bottom: 10px;
        }
        .lock-title {
            font-size: 18px;
            font-weight: 700;
            margin-bottom: 6px;
        }
        .lock-desc {
            font-size: 13px;
            color: var(--muted);
            margin-bottom: 16px;
        }
        .lock-form {
            display: flex;
            gap: 8px;
        }
        .lock-input {
            flex: 1;
            min-width: 0;
            padding: 10px 12px;
            border-radius: 10px;
            border: 1px solid var(--border);
            background: var(--surface-sub);
            color: var(--text);
            font-size: 15px;
            text-align: center;
            letter-spacing: 0.12em;
            outline: none;
        }
        .lock-input:focus {
            border-color: var(--accent);
        }
        .lock-btn {
            padding: 10px 16px;
            border-radius: 10px;
            border: none;
            background: var(--accent);
            color: #ffffff;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
        }
        .lock-error {
            margin-top: 10px;
            font-size: 12px;
            color: #ef4444;
            min-height: 16px;
        }
        @media (max-width: 1024px) {
            .col-left {
                grid-column: span 12;
            }
            .col-mid, .col-right {
                grid-column: span 6;
            }
        }
        @media (max-width: 768px) {
            body {
                padding: 16px 12px 36px;
            }
            .card {
                padding: 16px;
                border-radius: 16px;
            }
            .col-left, .col-mid, .col-right, .col-full {
                grid-column: span 12;
            }
            .steam-grid, .anime-index-grid {
                grid-template-columns: 1fr;
            }
            .carousel-arrow.left {
                left: 4px;
            }
            .carousel-arrow.right {
                right: 4px;
            }
        }
    </style>
</head>
<body>
    <div id="lockOverlay" class="lock-overlay" hidden>
        <div class="lock-box">
            <div class="lock-icon">🔒</div>
            <div class="lock-title">每日简报已锁定</div>
            <div class="lock-desc">请输入访问暗号解锁查看</div>
            <div class="lock-form">
                <input type="password" id="lockInput" class="lock-input" placeholder="输入暗号..." autocomplete="off">
                <button type="button" id="lockBtn" class="lock-btn">解锁</button>
            </div>
            <div id="lockError" class="lock-error"></div>
        </div>
    </div>

    <div class="container">
        <header class="header">
            <div>
                <h1>☀️ 个人每日信息简报</h1>
            </div>
            <div class="header-right">
                <div class="header-meta">__WEEKDAY_STR__ · 更新于 __NOW_STR__</div>
                <button type="button" id="refreshBtn" class="theme-btn" title="强制刷新最新简报">🔄</button>
                <button type="button" id="themeToggle" class="theme-btn">🌙 深色模式</button>
            </div>
        </header>

        <main class="bento-grid">
            <div class="col-left">
                <section class="card">
                    <div class="card-header">
                        <div class="card-title">🌤️ 本地天气与出行提示</div>
                        <div class="weather-switcher">
                            <input type="text" id="cityInput" class="city-input" placeholder="输入城市...">
                            <button type="button" id="citySwitchBtn" class="city-btn">切换</button>
                        </div>
                    </div>
                    <div id="weatherBody">__WEATHER_HTML__</div>
                    <div id="weatherStatus" class="weather-status"></div>
                </section>

                <section class="card">
                    <div class="card-header">
                        <div class="card-title">✅ 今日待办清单</div>
                        <div class="todo-actions-meta">
                            <span id="todoCount" class="todo-count">待完成: 0</span>
                            <button type="button" id="todoResetBtn" class="todo-reset-btn" title="恢复为 Python 默认待办">恢复默认</button>
                        </div>
                    </div>
                    <div class="todo-input-row">
                        <input type="text" id="todoInput" class="todo-input" placeholder="输入新待办，按 Enter 添加...">
                        <button type="button" id="todoAddBtn" class="todo-add-btn">添加</button>
                    </div>
                    <div id="todoList" class="todo-list"></div>
                </section>

                <section class="card">
                    <div class="card-title">💬 每日随机一句</div>
                    <div class="quote-box">__QUOTE_HTML__</div>
                </section>
            </div>

            <section class="card col-mid">
                <div class="card-title">📺 B站全站热门 Top 10</div>
                __BILI_HTML__
            </section>

            <section class="card col-right">
                <div class="card-header">
                    <div class="card-title">🎵 抖音热搜</div>
                    <span class="dy-top-badge">Top 15</span>
                </div>
                __DOUYIN_HTML__
            </section>

            <section class="card col-full">
                <div class="card-title">🎬 B站番剧频道</div>
                __BANGUMI_HTML__
            </section>

            <section class="card col-full">
                <div class="card-title">🎮 游戏动态 · Steam 情报</div>
                <div class="steam-grid">
                    <div>
                        <div class="steam-sub-title">__GAME_NAME_HTML__ 最新公告</div>
                        __STEAM_NEWS_HTML__
                    </div>
                    <div>
                        <div class="steam-sub-title">Steam 热门特惠折扣</div>
                        __STEAM_SPECIALS_HTML__
                    </div>
                </div>
            </section>
        </main>
    </div>

    <script>
        (function () {
            // 1. 强制刷新与主题切换持久化
            const refreshBtn = document.getElementById("refreshBtn");
            if (refreshBtn) {
                refreshBtn.addEventListener("click", () => {
                    location.href = location.pathname + "?t=" + Date.now();
                });
            }

            const THEME_KEY = "briefing_theme";
            const themeBtn = document.getElementById("themeToggle");

            function applyTheme(theme) {
                if (theme === "dark") {
                    document.documentElement.setAttribute("data-theme", "dark");
                    themeBtn.textContent = "☀️ 浅色模式";
                } else {
                    document.documentElement.removeAttribute("data-theme");
                    themeBtn.textContent = "🌙 深色模式";
                }
            }

            const currentTheme = localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
            applyTheme(currentTheme);

            themeBtn.addEventListener("click", () => {
                const nextTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
                localStorage.setItem(THEME_KEY, nextTheme);
                applyTheme(nextTheme);
            });

            // 2. 可交互待办清单（localStorage 防覆盖）
            const TODOS_KEY = "briefing_todos";
            const DEFAULT_TODOS = __DEFAULT_TODOS_JSON__;

            const todoInput = document.getElementById("todoInput");
            const todoAddBtn = document.getElementById("todoAddBtn");
            const todoListEl = document.getElementById("todoList");
            const todoCountEl = document.getElementById("todoCount");
            const todoResetBtn = document.getElementById("todoResetBtn");

            function loadTodos() {
                const raw = localStorage.getItem(TODOS_KEY);
                if (raw === null) {
                    const initial = DEFAULT_TODOS.map((item) => ({ ...item }));
                    localStorage.setItem(TODOS_KEY, JSON.stringify(initial));
                    return initial;
                }
                try {
                    const parsed = JSON.parse(raw);
                    if (Array.isArray(parsed)) return parsed;
                } catch (e) {}
                const fallback = DEFAULT_TODOS.map((item) => ({ ...item }));
                localStorage.setItem(TODOS_KEY, JSON.stringify(fallback));
                return fallback;
            }

            let todos = loadTodos();

            function saveTodos() {
                localStorage.setItem(TODOS_KEY, JSON.stringify(todos));
            }

            function renderTodos() {
                const pendingCount = todos.filter((item) => !item.done).length;
                todoCountEl.textContent = `待完成: ${pendingCount}`;
                todoListEl.innerHTML = "";

                if (todos.length === 0) {
                    const empty = document.createElement("div");
                    empty.className = "empty-tip";
                    empty.textContent = "今天暂无待办事项，添加一条或好好放松一下吧。";
                    todoListEl.appendChild(empty);
                    return;
                }

                todos.forEach((item, idx) => {
                    const row = document.createElement("div");
                    row.className = "todo-item" + (item.done ? " done" : "");

                    const label = document.createElement("label");
                    label.className = "todo-label";

                    const checkbox = document.createElement("input");
                    checkbox.type = "checkbox";
                    checkbox.className = "todo-check";
                    checkbox.checked = Boolean(item.done);
                    checkbox.addEventListener("change", () => {
                        todos[idx].done = checkbox.checked;
                        saveTodos();
                        renderTodos();
                    });

                    const textSpan = document.createElement("span");
                    textSpan.className = "todo-text";
                    textSpan.textContent = item.text;

                    label.appendChild(checkbox);
                    label.appendChild(textSpan);

                    const delBtn = document.createElement("button");
                    delBtn.type = "button";
                    delBtn.className = "todo-del-btn";
                    delBtn.title = "删除";
                    delBtn.textContent = "×";
                    delBtn.addEventListener("click", () => {
                        todos.splice(idx, 1);
                        saveTodos();
                        renderTodos();
                    });

                    row.appendChild(label);
                    row.appendChild(delBtn);
                    todoListEl.appendChild(row);
                });
            }

            function addTodo() {
                const text = todoInput.value.trim();
                if (!text) return;
                todos.push({ text, done: false });
                todoInput.value = "";
                saveTodos();
                renderTodos();
            }

            todoAddBtn.addEventListener("click", addTodo);
            todoInput.addEventListener("keydown", (e) => {
                if (e.key === "Enter") addTodo();
            });
            todoResetBtn.addEventListener("click", () => {
                todos = DEFAULT_TODOS.map((item) => ({ ...item }));
                saveTodos();
                renderTodos();
            });

            renderTodos();

            // 3. B站番剧频道交互（排序 / 筛选 / 追番收藏 / 横向滚动 / 观看进度）
            const ANIME_DATA = __BANGUMI_ITEMS_JSON__;
            const FOLLOW_KEY = "briefing_followed_anime";
            const PROGRESS_KEY = "briefing_anime_progress";

            const animeTrack = document.getElementById("animeTrack");
            const scrollLeftBtn = document.getElementById("animeScrollLeft");
            const scrollRightBtn = document.getElementById("animeScrollRight");
            const myFollowBtn = document.getElementById("myFollowBtn");
            const filterPills = document.querySelectorAll(".anime-pill");
            const sortTags = document.querySelectorAll(".idx-tag[data-sort]");

            if (animeTrack) {
                let followedIds = [];
                try {
                    const parsed = JSON.parse(localStorage.getItem(FOLLOW_KEY) || "[]");
                    if (Array.isArray(parsed)) followedIds = parsed.map(String);
                } catch (e) {}

                let progressMap = {};
                try {
                    const parsed = JSON.parse(localStorage.getItem(PROGRESS_KEY) || "{}");
                    if (parsed && typeof parsed === "object") progressMap = parsed;
                } catch (e) {}

                let currentFilter = "all";
                let onlyFollowed = false;
                let currentSort = "default";

                function updateScrollArrows() {
                    if (!scrollLeftBtn || !scrollRightBtn) return;
                    scrollLeftBtn.hidden = animeTrack.scrollLeft <= 10;
                    const maxScroll = animeTrack.scrollWidth - animeTrack.clientWidth;
                    scrollRightBtn.hidden = maxScroll <= 10 || animeTrack.scrollLeft >= maxScroll - 10;
                }

                function renderAnimeFeed() {
                    let list = ANIME_DATA.slice();

                    if (currentFilter === "today") {
                        list = list.filter((item) => item.is_today);
                    }
                    if (onlyFollowed) {
                        list = list.filter((item) => followedIds.includes(String(item.season_id)));
                    }

                    if (currentSort === "time") {
                        list.sort((a, b) => (b.pub_ts || 0) - (a.pub_ts || 0));
                    } else if (currentSort === "score") {
                        list.sort((a, b) => (b.score || 0) - (a.score || 0));
                    }

                    // 已追番剧自动排在最前面
                    list.sort((a, b) => {
                        const fa = followedIds.includes(String(a.season_id)) ? 1 : 0;
                        const fb = followedIds.includes(String(b.season_id)) ? 1 : 0;
                        return fb - fa;
                    });

                    animeTrack.innerHTML = "";
                    if (list.length === 0) {
                        const empty = document.createElement("div");
                        empty.className = "empty-tip";
                        empty.textContent = onlyFollowed
                            ? "还没有收藏的追番，点击卡片右上角爱心即可加入追番。"
                            : "当前筛选条件下暂无番剧。";
                        animeTrack.appendChild(empty);
                        updateScrollArrows();
                        return;
                    }

                    list.forEach((item) => {
                        const sid = String(item.season_id);
                        const isFollowed = followedIds.includes(sid);

                        const card = document.createElement("div");
                        card.className = "anime-card";

                        const coverWrap = document.createElement("div");
                        coverWrap.className = "anime-cover-wrap";

                        const coverLink = document.createElement("a");
                        coverLink.href = item.link;
                        coverLink.target = "_blank";
                        coverLink.rel = "noopener noreferrer";

                        const img = document.createElement("img");
                        img.className = "anime-cover-img";
                        img.src = item.cover || "";
                        img.alt = item.title;
                        img.loading = "lazy";
                        img.referrerPolicy = "no-referrer";
                        coverLink.appendChild(img);

                        const followBtn = document.createElement("button");
                        followBtn.type = "button";
                        followBtn.className = "anime-follow-badge" + (isFollowed ? " followed" : "");
                        followBtn.title = isFollowed ? "取消追番" : "加入追番";
                        followBtn.textContent = isFollowed ? "♥" : "♡";
                        followBtn.addEventListener("click", (e) => {
                            e.preventDefault();
                            e.stopPropagation();
                            if (followedIds.includes(sid)) {
                                followedIds = followedIds.filter((id) => id !== sid);
                            } else {
                                followedIds.unshift(sid);
                            }
                            localStorage.setItem(FOLLOW_KEY, JSON.stringify(followedIds));
                            renderAnimeFeed();
                        });

                        coverWrap.appendChild(coverLink);
                        coverWrap.appendChild(followBtn);

                        const titleLink = document.createElement("a");
                        titleLink.className = "anime-card-title";
                        titleLink.href = item.link;
                        titleLink.target = "_blank";
                        titleLink.rel = "noopener noreferrer";
                        titleLink.title = item.title;
                        titleLink.textContent = item.title;

                        const subRow = document.createElement("div");
                        subRow.className = "anime-card-sub";

                        const subText = document.createElement("span");
                        subText.className = "anime-sub-text";
                        const savedProg = progressMap[sid];
                        if (savedProg) {
                            subText.textContent = `看到${savedProg}`;
                        } else {
                            const parts = [];
                            if (item.pub_index) parts.push(`更新至${item.pub_index}`);
                            if (item.pub_time) parts.push(item.pub_time);
                            subText.textContent = parts.join(" · ") || "更新中";
                        }

                        const editBtn = document.createElement("button");
                        editBtn.type = "button";
                        editBtn.className = "anime-prog-btn";
                        editBtn.title = "记录看到第几话";
                        editBtn.textContent = "✎";
                        editBtn.addEventListener("click", () => {
                            const val = prompt(`记录《${item.title}》看到第几话（留空恢复默认）：`, savedProg || "");
                            if (val === null) return;
                            const cleaned = val.trim();
                            if (cleaned) {
                                progressMap[sid] = cleaned;
                            } else {
                                delete progressMap[sid];
                            }
                            localStorage.setItem(PROGRESS_KEY, JSON.stringify(progressMap));
                            renderAnimeFeed();
                        });

                        subRow.appendChild(subText);
                        subRow.appendChild(editBtn);

                        card.appendChild(coverWrap);
                        card.appendChild(titleLink);
                        card.appendChild(subRow);
                        animeTrack.appendChild(card);
                    });

                    requestAnimationFrame(updateScrollArrows);
                }

                filterPills.forEach((pill) => {
                    pill.addEventListener("click", () => {
                        currentFilter = pill.dataset.filter || "all";
                        filterPills.forEach((p) => p.classList.toggle("active", p === pill));
                        renderAnimeFeed();
                    });
                });

                if (myFollowBtn) {
                    myFollowBtn.addEventListener("click", () => {
                        onlyFollowed = !onlyFollowed;
                        myFollowBtn.classList.toggle("active", onlyFollowed);
                        renderAnimeFeed();
                    });
                }

                sortTags.forEach((tag) => {
                    tag.addEventListener("click", () => {
                        currentSort = tag.dataset.sort || "default";
                        sortTags.forEach((t) => t.classList.toggle("active", t === tag));
                        renderAnimeFeed();
                    });
                });

                if (scrollRightBtn) {
                    scrollRightBtn.addEventListener("click", () => {
                        animeTrack.scrollBy({ left: 620, behavior: "smooth" });
                    });
                }
                if (scrollLeftBtn) {
                    scrollLeftBtn.addEventListener("click", () => {
                        animeTrack.scrollBy({ left: -620, behavior: "smooth" });
                    });
                }
                animeTrack.addEventListener("scroll", updateScrollArrows);
                window.addEventListener("resize", updateScrollArrows);

                renderAnimeFeed();
            }

            // 4. 天气城市实时切换与记忆
            const CITY_KEY = "briefing_city";
            const cityInput = document.getElementById("cityInput");
            const citySwitchBtn = document.getElementById("citySwitchBtn");
            const weatherBody = document.getElementById("weatherBody");
            const weatherStatus = document.getElementById("weatherStatus");

            function escapeHtml(str) {
                return String(str)
                    .replace(/&/g, "&amp;")
                    .replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;")
                    .replace(/"/g, "&quot;")
                    .replace(/'/g, "&#39;");
            }

            function buildWeatherTipClient(tempC, condition) {
                const condLower = String(condition).toLowerCase();
                const rainKeys = ["雨", "rain", "drizzle", "shower", "thunder", "雷"];
                const snowKeys = ["雪", "snow", "sleet", "blizzard"];
                const tips = [];
                if (rainKeys.some((k) => condLower.includes(k))) {
                    tips.push("有降水，出门记得带伞");
                } else if (snowKeys.some((k) => condLower.includes(k))) {
                    tips.push("有降雪，注意防滑保暖");
                }
                if (tempC <= 5) {
                    tips.push("气温偏低，建议穿羽绒服或厚外套");
                } else if (tempC <= 15) {
                    tips.push("微凉舒适，适合卫衣配风衣或夹克");
                } else if (tempC <= 24) {
                    tips.push("温度适宜，长袖或薄外套即可");
                } else {
                    tips.push("天气偏热，注意防晒与及时补水");
                }
                return tips.join("；") + "。";
            }

            async function updateWeatherForCity(city, saveOnSuccess) {
                const trimmed = city.trim();
                if (!trimmed) return;
                weatherStatus.textContent = `正在获取 ${trimmed} 天气...`;
                try {
                    const controller = new AbortController();
                    const timer = setTimeout(() => controller.abort(), 8000);
                    const resp = await fetch(
                        "https://wttr.in/" + encodeURIComponent(trimmed) + "?format=j1&lang=zh",
                        { signal: controller.signal }
                    );
                    clearTimeout(timer);
                    if (!resp.ok) throw new Error("HTTP " + resp.status);
                    const data = await resp.json();
                    const current = data.current_condition[0];
                    const today = data.weather[0];
                    const tempC = parseInt(current.temp_C, 10);
                    const feelsC = parseInt(current.FeelsLikeC, 10);
                    const maxC = parseInt(today.maxtempC, 10);
                    const minC = parseInt(today.mintempC, 10);
                    const cond = (current.lang_zh && current.lang_zh[0] && current.lang_zh[0].value)
                        ? current.lang_zh[0].value
                        : current.weatherDesc[0].value;
                    const tip = buildWeatherTipClient(tempC, cond);

                    weatherBody.innerHTML = `
                        <div class="weather-main">
                            <div>
                                <div class="weather-city">${escapeHtml(trimmed)}</div>
                                <div class="weather-temp">${tempC}°C</div>
                            </div>
                            <div class="weather-badge">${escapeHtml(cond)}</div>
                        </div>
                        <div class="weather-meta">
                            <span>体感 ${feelsC}°C</span>
                            <span>今日 ${minC}°C ~ ${maxC}°C</span>
                        </div>
                        <div class="weather-tip">💡 ${escapeHtml(tip)}</div>
                    `;
                    if (saveOnSuccess) {
                        localStorage.setItem(CITY_KEY, trimmed);
                    }
                    weatherStatus.textContent = "";
                } catch (err) {
                    weatherStatus.textContent = `⚠️ 获取 ${trimmed} 天气失败，已保留当前显示。`;
                }
            }

            const savedCity = localStorage.getItem(CITY_KEY);
            if (savedCity) {
                cityInput.value = savedCity;
                updateWeatherForCity(savedCity, false);
            }

            citySwitchBtn.addEventListener("click", () => {
                updateWeatherForCity(cityInput.value, true);
            });
            cityInput.addEventListener("keydown", (e) => {
                if (e.key === "Enter") {
                    updateWeatherForCity(cityInput.value, true);
                }
            });

            // 5. 抖音热搜一键复制兜底
            const copyToast = document.createElement("div");
            copyToast.className = "copy-toast";
            document.body.appendChild(copyToast);
            let toastTimer = null;

            function showToast(msg) {
                copyToast.textContent = msg;
                copyToast.classList.add("show");
                clearTimeout(toastTimer);
                toastTimer = setTimeout(() => {
                    copyToast.classList.remove("show");
                }, 1800);
            }

            async function copyText(text) {
                if (navigator.clipboard && navigator.clipboard.writeText) {
                    try {
                        await navigator.clipboard.writeText(text);
                        return true;
                    } catch (e) {}
                }
                const ta = document.createElement("textarea");
                ta.value = text;
                ta.style.position = "fixed";
                ta.style.opacity = "0";
                document.body.appendChild(ta);
                ta.select();
                let ok = false;
                try {
                    ok = document.execCommand("copy");
                } catch (e) {}
                document.body.removeChild(ta);
                return ok;
            }

            document.querySelectorAll(".dy-copy-btn").forEach((btn) => {
                btn.addEventListener("click", async (e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    const word = btn.dataset.word || "";
                    if (!word) return;
                    const ok = await copyText(word);
                    showToast(ok ? `已复制：${word}` : "复制失败，请手动选中复制");
                });
            });

            // 6. 暗号解锁遮罩层
            const ACCESS_CODE = __ACCESS_CODE_JSON__;
            const UNLOCK_KEY = "briefing_unlocked_code";
            const lockOverlay = document.getElementById("lockOverlay");
            const lockInput = document.getElementById("lockInput");
            const lockBtn = document.getElementById("lockBtn");
            const lockError = document.getElementById("lockError");

            if (ACCESS_CODE && lockOverlay) {
                if (localStorage.getItem(UNLOCK_KEY) !== ACCESS_CODE) {
                    lockOverlay.hidden = false;
                }
                function tryUnlock() {
                    if (lockInput.value === ACCESS_CODE) {
                        localStorage.setItem(UNLOCK_KEY, ACCESS_CODE);
                        lockOverlay.hidden = true;
                        lockError.textContent = "";
                    } else {
                        lockError.textContent = "暗号不正确，请重试";
                        lockInput.value = "";
                        lockInput.focus();
                    }
                }
                lockBtn.addEventListener("click", tryUnlock);
                lockInput.addEventListener("keydown", (e) => {
                    if (e.key === "Enter") tryUnlock();
                });
            }
        })();
    </script>
</body>
</html>
"""

    replacements = {
        "__DATE_STR__": now_str[:10],
        "__WEEKDAY_STR__": weekday_str,
        "__NOW_STR__": now_str,
        "__WEATHER_HTML__": render_weather_card(weather),
        "__BILI_HTML__": render_bilibili_card(bili),
        "__DOUYIN_HTML__": render_douyin_card(douyin),
        "__QUOTE_HTML__": html.escape(quote),
        "__STEAM_NEWS_HTML__": render_steam_news_html(steam_news),
        "__STEAM_SPECIALS_HTML__": render_steam_specials_html(steam_specials),
        "__BANGUMI_HTML__": render_bangumi_card(bangumi),
        "__BANGUMI_ITEMS_JSON__": bangumi_items_json,
        "__ACCESS_CODE_JSON__": access_code_json,
        "__GAME_NAME_HTML__": html.escape(STEAM_GAME_NAME),
        "__DEFAULT_TODOS_JSON__": default_todos_json,
    }
    for placeholder, value in replacements.items():
        template = template.replace(placeholder, value)
    return template


def main() -> None:
    print("正在生成每日信息简报...")
    weather = fetch_weather(CITY)
    bili = fetch_bilibili_hot(limit=10)
    douyin = fetch_douyin_hot(limit=15)
    bangumi = fetch_bangumi_channel()
    steam_news = fetch_steam_news(STEAM_APP_ID, limit=5)
    steam_specials = fetch_steam_specials(limit=5)
    quote = random.choice(QUOTES)

    html_content = build_html(
        weather, bili, douyin, MY_TODOS, quote, steam_news, steam_specials, bangumi
    )
    output_path = Path(__file__).resolve().parent / "index.html"
    output_path.write_text(html_content, encoding="utf-8")

    print(f"简报已生成：{output_path}")
    if not os.environ.get("GITHUB_ACTIONS"):
        webbrowser.open(output_path.as_uri())


if __name__ == "__main__":
    main()
