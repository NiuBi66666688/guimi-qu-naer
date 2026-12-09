"""推荐解释：规则模板（第一优先）与大模型接口（OpenAI 兼容协议，多厂商预设）。"""

from __future__ import annotations

import hashlib
import logging

import httpx
from sqlalchemy.orm import Session

from ..core.config import settings
from ..models import LlmExplanation

log = logging.getLogger(__name__)


def rule_reason(item: dict) -> str:
    """按分项得分挑主要依据，1 到 2 句，不超过 60 字。"""
    s = item.get("scores") or {}
    dist = item.get("distance_km")
    tag = item["tags"][0] if item.get("tags") else item["category"]
    primary = None
    if (s.get("type_match") or 0) >= 0.5:
        primary = f"你喜欢{item['category']}，{item['name']}的{tag}正对口"
    elif (s.get("ncf") or 0) >= 0.6 or (s.get("itemcf") or 0) >= 0.6:
        liked = item.get("liked_names") or []
        if liked:
            primary = f"喜欢{liked[0]}的人也给它打了高分"
        else:
            primary = "和你口味相近的人都给了它高分"
    elif dist is not None and dist <= 50:
        primary = f"离你只有{dist:g}公里（直线），说走就走"
    elif (s.get("popularity") or 0) >= 0.7:
        primary = "最近很热门，大家都在去"
    elif (s.get("season") or 0) >= 1:
        primary = "现在正是适游季节"
    else:
        primary = f"{item['category']}类景点，{tag}是它的亮点"

    parts = [primary]
    tail = f"评分{item['avg_rating']:g}"
    if dist is not None and not (dist <= 50 and primary.startswith("离你")):
        tail = f"距你约{dist:g}公里（直线），" + tail
    parts.append(tail)
    text = "；".join(parts)
    return text[:60]


def profile_summary(profile: dict) -> str:
    top = sorted(profile["preference_vector"].items(), key=lambda kv: -kv[1])[:3]
    cats = "、".join(c for c, v in top if v > 0) or "暂无明显偏好"
    return f"偏好：{cats}；年龄段：{profile.get('age_band') or '未知'}；标签：{'、'.join(profile.get('labels', [])[:3])}"


async def llm_explain(db: Session, profile: dict, item: dict, reason: str) -> str | None:
    """调用大模型生成解释；没配 Key、超时或出错时返回 None，由调用方回退规则模板。"""
    if not settings.llm_api_key:
        return None
    bucket = "|".join(sorted(profile.get("labels", []))[:3])
    key = hashlib.md5(f"{bucket}|{item['attraction_id']}|v1".encode()).hexdigest()
    cached = db.query(LlmExplanation).filter(LlmExplanation.cache_key == key).first()
    if cached:
        return cached.text

    preset = settings.llm_preset
    prompt = (
        "你是旅游推荐系统的解释助手。根据用户画像、景点信息和推荐依据，用中文写 1 到 2 句推荐理由，"
        "不超过 60 字，语气自然，不夸张，不编造景点没有的信息。\n"
        f"用户画像：{profile_summary(profile)}\n"
        f"景点：{item['name']}，{item['category']}，标签 {'、'.join(item.get('tags') or [])}，评分 {item['avg_rating']}\n"
        f"推荐依据：{reason}\n"
        "只输出推荐理由本身。"
    )
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.post(
                f"{preset['base_url'].rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": preset["model"],
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 120,
                    "temperature": 0.5,
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip().replace("\n", " ")
    except Exception as exc:
        log.warning("llm explain failed, fallback to rule: %s", exc)
        return None
    db.add(LlmExplanation(cache_key=key, text=text))
    db.commit()
    return text[:80]
