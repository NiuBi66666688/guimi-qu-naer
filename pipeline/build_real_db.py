"""真实数据管线：去哪儿城市 CSV（349 城）→ 清洗、分类、补坐标 → data/app.db。

用法（在 backend 目录下）：
    .venv\\Scripts\\python.exe ..\\pipeline\\build_real_db.py [--per-city 20] [--users 1200]

数据来源与许可：
* 景点主数据：data/raw/citydata/*.csv（去哪儿景点页采集，课程研究用，不对外分发）
* 坐标与城市中心：旧项目的 poi_real.jsonl（中文维基百科 + Wikidata，CC BY-SA 4.0 / CC0）
* 评分：全部为角色化模拟用户生成（source=simulated），演示账号评分 source=demo
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BACKEND = ROOT / "backend"
DATA = ROOT / "data"
RAW = DATA / "raw" / "citydata"
POI_JSONL = Path(os.getenv("POI_JSONL") or (DATA / "raw" / "poi_real.jsonl"))

# 必须在导入 app 之前指定模式；重复构建时先删旧库
os.environ["DATA_MODE"] = "real"
APP_DB = DATA / "app.db"

CATEGORIES = ["自然风光", "历史古迹", "古镇古村", "宗教文化", "博物馆与展馆", "主题乐园", "城市地标", "休闲公园", "民俗体验", "红色旅游"]

# (类别, 名称关键词, 简介关键词)；按顺序匹配，名称优先
RULES: list[tuple[str, list[str], list[str]]] = [
    ("红色旅游", ["烈士", "革命", "红色", "会址", "抗战", "纪念碑", "纪念馆", "故居", "旧址"], ["烈士", "革命", "红色", "抗战", "会师", "长征"]),
    ("博物馆与展馆", ["博物馆", "博物院", "美术馆", "展览馆", "博览馆", "科技馆", "陈列馆", "文化馆", "艺术馆", "水族馆"], ["馆藏", "展品", "展览", "博物馆"]),
    ("主题乐园", ["乐园", "游乐园", "欢乐谷", "迪士尼", "海洋馆", "海底世界", "动物园", "野生动物", "水上乐园", "影视城", "电影世界", "熊猫基地", "繁育研究基地", "梦幻", "嘉年华", "滑雪场", "温泉"], ["游乐设施", "过山车", "亲子", "旋转木马"]),
    ("宗教文化", ["寺", "庙", "观", "庵", "教堂", "清真寺", "礼拜", "道院", "道观", "佛院", "禅", "圣殿", "宫观"], ["佛教", "道教", "基督教", "伊斯兰", "香火", "古刹", "僧", "道姑"]),
    ("古镇古村", ["古镇", "古村", "古街", "古城", "老街", "村落", "胡同", "水乡", "古寨", "古巷", "巷子", "古民居", "古建筑群"], ["古镇", "古街", "老街", "民居", "村落", "民俗"]),
    ("民俗体验", ["民俗", "民族村", "文化村", "风情园", "风情", "非遗", "印象", "古街", "文化园"], ["民俗", "非遗", "手工艺", "民族风情"]),
    ("历史古迹", ["遗址", "陵", "墓", "长城", "城墙", "宫殿", "故宫", "王府", "阁", "石窟", "石刻", "故居", "祠", "庄园", "土楼", "堡", "碑林", "王城", "关", "堰", "塔", "古城墙", "皇陵", "陵园", "城墙", "桥", "牌坊", "楼", "宫", "台", "城楼", "衙"], ["遗址", "始建于", "唐代", "宋代", "明代", "清代", "历史", "文物", "世界遗产", "古迹", "古城", "陵墓"]),
    ("休闲公园", ["公园", "植物园", "湿地公园", "绿道", "湿地", "草坪", "湖畔", "滨水", "绿洲", "花园", "园"], ["公园", "散步", "草坪", "休闲", "湿地", "绿地"]),
    ("城市地标", ["广场", "步行街", "街", "路", "电视塔", "大厦", "中心", "夜景", "灯光", "大学", "车站", "码头", "小镇", "城", "塔", "桥", "标志", "天际线"], ["夜景", "地标", "商业街", "打卡", "步行街", "购物"]),
    ("自然风光", ["山", "湖", "江", "河", "瀑布", "峡", "谷", "岛", "滩", "海", "泉", "森林", "草原", "洞", "岩", "峰", "林", "潭", "溪", "池", "冰川", "沙漠", "雅丹", "梯田", "地质", "保护区", "风景区", "景区", "沟", "崖", "石林", "竹海", "湿地", "水库", "堤", "屿", "礁", "湾", "坡", "坪", "坝", "泉"], ["风景", "山水", "自然", "徒步", "登山", "观景", "湖光", "峡谷", "瀑布", "溶洞", "雪山", "森林", "草原", "海滩", "日出", "云海"]),
]

SEASON_MONTHS = {"春": [3, 4, 5], "夏": [6, 7, 8], "秋": [9, 10, 11], "冬": [12, 1, 2]}
CATEGORY_TAGS = {
    "自然风光": ["风景", "拍照"],
    "历史古迹": ["历史", "古建筑"],
    "古镇古村": ["老街", "小吃"],
    "宗教文化": ["古刹", "清幽"],
    "博物馆与展馆": ["展览", "室内"],
    "主题乐园": ["亲子", "游乐设施"],
    "城市地标": ["打卡", "夜景"],
    "休闲公园": ["散步", "休闲"],
    "民俗体验": ["手作", "当地生活"],
    "红色旅游": ["革命历史", "纪念"],
}


def clean_text(v: str | None) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return ""
    s = str(v).replace("\r", "\n")
    s = re.sub(r"[ \t\u3000]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s).strip()
    return s


def split_name(raw: str) -> tuple[str, str]:
    """“成都大熊猫繁育研究基地Chengdu Research Base...” → (“成都大熊猫繁育研究基地”, “Chengdu Research Base...”)"""
    name = clean_text(raw)
    m = re.match(r"^(.*?[\u4e00-\u9fff0-9）)])\s*([A-Za-z][A-Za-z0-9 .,'&\-]{3,})$", name)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return name, ""


def norm_name(name: str) -> str:
    return re.sub(r"[（）()\s·\-—]", "", name).lower()


def parse_score(v) -> float | None:
    try:
        x = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return x if 1.0 <= x <= 5.0 else None


def parse_ticket(v: str | None) -> float:
    s = clean_text(v)
    if not s:
        return -1.0
    if any(k in s for k in ("免费", "无需门票", "不收门票")):
        return 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*元", s)
    return float(m.group(1)) if m else -1.0


def parse_duration(v: str | None) -> str:
    s = clean_text(v).replace("建议游览时间：", "").replace("建议游玩时间：", "").replace("建议游览时间:", "")
    return s[:40]


def parse_seasons(v: str | None) -> list[int]:
    s = clean_text(v)
    if not s:
        return []
    if any(k in s for k in ("全年", "四季", "皆宜", "无明显季节")):
        return list(range(1, 13))
    months: set[int] = set()
    for key, ms in SEASON_MONTHS.items():
        if key in s:
            months.update(ms)
    for m in re.findall(r"(1[0-2]|[1-9])\s*月", s):
        months.add(int(m))
    return sorted(months)


def parse_hours(v: str | None) -> str:
    s = clean_text(v).replace("\n", " ")
    return s[:100]


def parse_address(v: str | None) -> str:
    s = clean_text(v).replace("地址:", "").replace("地址：", "").replace("\n", " ").strip()
    s = re.sub(r"\s{2,}", " ", s)
    return s[:200]


def parse_image(v: str | None) -> str:
    s = clean_text(v)
    if not s.startswith("http"):
        m = re.search(r"https?://\S+", s)
        s = m.group(0) if m else ""
    return s[:500]


def classify(name: str, intro: str, address: str) -> str:
    text = f"{name} {intro[:200]}"
    for cat, name_keys, intro_keys in RULES:
        if any(k in name for k in name_keys):
            return cat
    for cat, _, intro_keys in RULES:
        if any(k in intro for k in intro_keys):
            return cat
    return "自然风光"


KEYWORD_TAGS = [
    ("世界遗产", "世界遗产"), ("世界文化遗产", "世界遗产"), ("5A", "5A景区"), ("5a", "5A景区"), ("国家级", "国家级景区"), ("夜景", "夜景"), ("灯光", "夜景"), ("夜市", "夜市"),
    ("温泉", "温泉"), ("滑雪", "滑雪"), ("徒步", "徒步"), ("登山", "登山"), ("栈道", "徒步"), ("玻璃", "玻璃栈道"), ("熊猫", "熊猫"), ("动物", "动物"), ("海洋", "海洋"),
    ("植物", "植物"), ("花海", "赏花"), ("樱花", "赏花"), ("油菜花", "赏花"), ("荷花", "赏花"), ("杜鹃", "赏花"), ("湖", "湖泊"), ("瀑布", "瀑布"), ("溪", "溪流"), ("峡谷", "峡谷"),
    ("溶洞", "溶洞"), ("洞", "溶洞"), ("草原", "草原"), ("沙漠", "沙漠"), ("雪山", "雪山"), ("冰川", "冰川"), ("海滩", "海滩"), ("沙滩", "海滩"), ("海岛", "海岛"), ("岛", "海岛"),
    ("日出", "日出日落"), ("日落", "日出日落"), ("云海", "云海"), ("星空", "星空"), ("露营", "露营"), ("骑行", "骑行"), ("划船", "游船"), ("游船", "游船"), ("竹筏", "游船"),
    ("索道", "索道"), ("缆车", "索道"), ("表演", "演出表演"), ("演出", "演出表演"), ("非遗", "非遗"), ("民俗", "民俗"), ("寺", "古刹"), ("庙", "古刹"), ("石窟", "石窟"),
    ("石刻", "石窟"), ("遗址", "遗址"), ("故居", "名人故居"), ("陵", "陵墓"), ("城墙", "古城墙"), ("古城", "古城"), ("古镇", "古镇"), ("老街", "老街"), ("亲子", "亲子"),
    ("游乐", "游乐设施"), ("过山车", "游乐设施"), ("摩天轮", "游乐设施"), ("博物馆", "博物馆"), ("展览", "展览"), ("纪念馆", "纪念馆"), ("革命", "红色文化"), ("烈士", "红色文化"),
    ("美食", "美食"), ("小吃", "小吃"), ("摄影", "摄影"), ("观景", "观景平台"), ("观景台", "观景平台"), ("湿地", "湿地"), ("森林", "森林"), ("竹海", "竹林"), ("梯田", "梯田"),
    ("教堂", "教堂"), ("清真寺", "清真寺"), ("道观", "道观"), ("书院", "书院"), ("园林", "园林"), ("花园", "园林"), ("动物园", "动物园"), ("水族", "海洋馆"), ("科技", "科技"),
]


def derive_tags(name: str, category: str, intro: str, ticket: float) -> list[str]:
    tags = list(CATEGORY_TAGS[category])
    text = f"{name} {intro}"
    extras = []
    for key, tag in KEYWORD_TAGS:
        if key in text and tag not in extras and tag not in tags:
            extras.append(tag)
    if ticket == 0:
        extras.append("免费开放")
    if ticket < 0:
        extras.append("门票以现场公示为准")
    out = []
    for t in tags + extras:
        if t not in out:
            out.append(t)
    return out[:8]


GEO_SUFFIXES = ["风景名胜区", "风景旅游区", "旅游度假区", "旅游风景区", "风景区", "旅游区", "度假区", "国家森林公园", "森林公园", "国家地质公园", "地质公园", "湿地公园", "水利风景区", "自然保护区", "景区", "博物院", "博物馆", "纪念馆", "展览馆", "古镇", "古城", "古村", "旧址", "遗址", "公园", "广场", "寺", "观", "庵", "塔", "楼", "阁", "园", "湖", "山"]


def strip_geo_suffix(name: str) -> list[str]:
    """返回 progressively 去掉通用后缀后的候选名（最短 2 个字）。"""
    out = [name]
    for suf in GEO_SUFFIXES:
        if name.endswith(suf) and len(name) - len(suf) >= 2:
            out.append(name[: -len(suf)])
    return out


def load_poi_index() -> tuple[dict[str, tuple[float, float]], dict[str, list[tuple[float, float, str]]], dict[str, list[tuple[str, float, float]]]]:
    """返回 (景点名 → 坐标（含去后缀的唯一候选）， 城市名片段 → [(lat, lng, province)])。"""
    name_index: dict[str, tuple[float, float]] = {}
    stripped: dict[str, set[tuple[float, float]]] = defaultdict(set)
    city_points: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    if not POI_JSONL.exists():
        print(f"[warn] POI jsonl not found: {POI_JSONL}")
        return name_index, city_points, {}
    with POI_JSONL.open(encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            try:
                lat, lng = float(d.get("latitude")), float(d.get("longitude"))
            except (TypeError, ValueError):
                continue
            if not (18 <= lat <= 54 and 73 <= lng <= 135):
                continue
            name = norm_name(clean_text(d.get("name_zh")))
            if name:
                name_index.setdefault(name, (lat, lng))
                for cand in strip_geo_suffix(name):
                    stripped[cand].add((lat, lng))
            province = clean_text(d.get("province"))
            for unit in d.get("admin_unit") or []:
                unit = clean_text(unit)
                if not unit:
                    continue
                for strip in ("维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "特别行政区", "自治州", "地区", "自治县", "盟", "市", "省", "县", "区"):
                    if unit.endswith(strip):
                        unit = unit[: -len(strip)]
                        break
                if unit:
                    city_points[unit].append((lat, lng, province))
    # 去后缀后只剩唯一坐标的才可用，避免“北海公园→北海”这类跨城误配
    for cand, pts in stripped.items():
        if len(pts) == 1 and cand not in name_index:
            name_index[cand] = next(iter(pts))
    # 前缀索引：CSV 名是 POI 名的开头（或反之）时也允许匹配，但必须落在城市附近
    prefix_index: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    for nm, (lat, lng) in list(name_index.items()):
        prefix_index[nm[:2]].append((nm, lat, lng))
    return name_index, city_points, prefix_index


def build_city_index(city_names: list[str], city_points: dict[str, list[tuple[float, float, str]]]) -> dict[str, tuple[float, float, str]]:
    """城市文件名 → (lat, lng, province)；匹配不到的用全国中心点。"""
    index = dict(CITY_FALLBACK)
    missing_cities: list[str] = []
    for cname in city_names:
        if cname in index:
            continue
        base = re.sub(r"(市|地区|自治州|州|盟|县|新区|林区)$", "", cname)
        pts = city_points.get(base) or city_points.get(cname) or []
        if not pts and len(base) >= 2:
            # 行政区名与 POI 片段只差一个字时（如“楚雄”vs“楚雄市”），做包含匹配
            pts = [p for k, v in city_points.items() if base in k or k in base for p in v]
        if pts:
            lats = sorted(p[0] for p in pts)
            lngs = sorted(p[1] for p in pts)
            provinces = Counter(p[2] for p in pts if p[2])
            index[cname] = (round(lats[len(lats) // 2], 4), round(lngs[len(lngs) // 2], 4), provinces.most_common(1)[0][0] if provinces else "")
        else:
            index[cname] = (35.0, 105.0, "")
            missing_cities.append(cname)
    if missing_cities:
        print(f"[geo] {len(missing_cities)} cities without centroid: {missing_cities}")
    return index


CITY_FALLBACK = {
    "北京": (39.9042, 116.4074, "北京"), "上海": (31.2304, 121.4737, "上海"), "天津": (39.0842, 117.2010, "天津"), "重庆": (29.5630, 106.5516, "重庆"),
    "成都": (30.5728, 104.0668, "四川"), "西安": (34.3416, 108.9398, "陕西"), "杭州": (30.2741, 120.1551, "浙江"), "苏州": (31.2989, 120.5853, "江苏"),
    "南京": (32.0603, 118.7969, "江苏"), "广州": (23.1291, 113.2644, "广东"), "深圳": (22.5431, 114.0579, "广东"), "武汉": (30.5928, 114.3055, "湖北"),
    "长沙": (28.2282, 112.9388, "湖南"), "郑州": (34.7466, 113.6254, "河南"), "济南": (36.6512, 117.1201, "山东"), "青岛": (36.0671, 120.3826, "山东"),
    "昆明": (25.0389, 102.7183, "云南"), "贵阳": (26.6470, 106.6302, "贵州"), "南宁": (22.8170, 108.3665, "广西"), "福州": (26.0745, 119.2965, "福建"),
    "厦门": (24.4798, 118.0894, "福建"), "兰州": (36.0611, 103.8343, "甘肃"), "西宁": (36.6171, 101.7782, "青海"), "银川": (38.4872, 106.2309, "宁夏"),
    "呼和浩特": (40.8424, 111.7490, "内蒙古"), "乌鲁木齐": (43.8256, 87.6168, "新疆"), "拉萨": (29.6520, 91.1721, "西藏"), "海口": (20.0442, 110.1999, "海南"),
    "三亚": (18.2528, 109.5119, "海南"), "哈尔滨": (45.8038, 126.5349, "黑龙江"), "长春": (43.8171, 125.3235, "吉林"), "沈阳": (41.8057, 123.4315, "辽宁"),
    "大连": (38.9140, 121.6147, "辽宁"), "石家庄": (38.0428, 114.5149, "河北"), "太原": (37.8706, 112.5489, "山西"), "合肥": (31.8206, 117.2272, "安徽"),
    "南昌": (28.6820, 115.8579, "江西"), "杭州": (30.2741, 120.1551, "浙江"), "宁波": (29.8683, 121.5440, "浙江"), "丽江": (26.8721, 100.2299, "云南"),
    "桂林": (25.2742, 110.2902, "广西"), "张家界": (29.1170, 110.4793, "湖南"), "敦煌": (40.1421, 94.6620, "甘肃"), "洛阳": (34.6197, 112.4540, "河南"),
    # 维基 POI 覆盖不到的城市，用公开的市区坐标兜底
    "七台河": (45.7713, 131.0031, "黑龙江"), "三沙": (16.8310, 112.3376, "海南"), "丽水": (28.4515, 119.9229, "浙江"), "五指山": (18.7769, 109.5170, "海南"),
    "亳州": (33.8446, 115.7787, "安徽"), "克孜勒苏柯尔克孜": (39.7163, 76.1665, "新疆"), "内江": (29.5802, 105.0584, "四川"), "可克达拉": (43.9449, 81.2893, "新疆"),
    "商丘": (34.4144, 115.6564, "河南"), "固原": (36.0042, 106.2426, "宁夏"), "坝上": (41.0497, 115.5341, "河北"), "娄底": (27.6974, 111.9945, "湖南"),
    "宿州": (33.6461, 116.9643, "安徽"), "巴中": (31.8672, 106.7475, "四川"), "攀枝花": (26.5823, 101.7188, "四川"), "昭通": (27.3365, 103.7172, "云南"),
    "朔州": (39.3316, 112.4328, "山西"), "汕尾": (22.7863, 115.3753, "广东"), "河池": (24.6929, 108.0854, "广西"), "清远": (23.6817, 113.0560, "广东"),
    "漯河": (33.5814, 114.0168, "河南"), "白山": (41.9430, 126.4148, "吉林"), "百色": (23.9022, 106.6187, "广西"), "石嘴山": (38.9833, 106.3762, "宁夏"),
    "营口": (40.6665, 122.2350, "辽宁"), "葫芦岛": (40.7110, 120.8369, "辽宁"), "襄阳": (32.0090, 112.1226, "湖北"), "贵港": (23.1115, 109.5989, "广西"),
    "贺州": (24.4035, 111.5667, "广西"), "资阳": (30.1222, 104.6277, "四川"), "湘西": (28.3117, 109.7398, "湖南"),
    "赣州": (25.8309, 114.9303, "江西"), "辽源": (42.8885, 125.1436, "吉林"), "达州": (31.2095, 107.4680, "四川"), "铁门关": (41.8272, 85.5011, "新疆"),
    "铜仁": (27.7315, 109.1895, "贵州"), "铜川": (34.8968, 108.9452, "陕西"), "长白山": (42.4197, 128.4598, "吉林"), "阜阳": (32.8901, 115.8142, "安徽"),
    "阳泉": (37.8569, 113.5762, "山西"), "驻马店": (33.0113, 114.0222, "河南"), "鹤壁": (35.7472, 114.2973, "河南"), "鹤岗": (47.3497, 130.2977, "黑龙江"), "齐齐哈尔": (47.3543, 123.9180, "黑龙江"),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-city", type=int, default=20, help="每座城市进入候选池的景点数上限")
    parser.add_argument("--users", type=int, default=1200)
    parser.add_argument("--ratings-min", type=int, default=25)
    parser.add_argument("--ratings-max", type=int, default=45)
    args = parser.parse_args()

    import pandas as pd

    sys.path.insert(0, str(BACKEND))
    if APP_DB.exists():
        APP_DB.unlink()
    from app import sample_data as sd  # noqa: E402
    from app.db import SessionLocal, init_db  # noqa: E402
    from app.models import Attraction, City, Rating  # noqa: E402
    from sqlalchemy import func, select  # noqa: E402

    # ------------------------------------------------------------------ 读取与清洗
    frames = []
    for f in sorted(RAW.glob("*.csv")):
        df = pd.read_csv(f, dtype=str, encoding="utf-8")
        df["city_file"] = f.stem
        frames.append(df)
    raw = pd.concat(frames, ignore_index=True)
    print(f"[csv] rows={len(raw)} cities={raw.city_file.nunique()}")

    raw["zh"], raw["en"] = zip(*raw["名字"].map(split_name))
    raw["norm"] = raw["zh"].map(norm_name)
    raw["score"] = raw["评分"].map(parse_score)
    raw["ticket"] = raw["门票"].map(parse_ticket)
    raw["intro"] = raw["介绍"].map(clean_text)
    raw["addr"] = raw["地址"].map(parse_address)
    raw["hours"] = raw["开放时间"].map(parse_hours)
    raw["duration"] = raw["建议游玩时间"].map(parse_duration)
    raw["seasons"] = raw["建议季节"].map(parse_seasons)
    raw["image"] = raw["图片链接"].map(parse_image)
    raw["link"] = raw["链接"].map(lambda v: clean_text(v)[:500])
    raw["richness"] = raw["score"].notna().astype(int) * 2 + (raw["intro"].str.len() > 20).astype(int) + (raw["image"] != "").astype(int)
    raw = raw[raw["zh"].str.len() >= 2].copy()
    n_before = len(raw)

    # 去重：先按链接，再按规范化名称（优先保留地址里含本城名的记录，其次信息最全的）
    raw = raw.sort_values(["link", "richness"], ascending=[True, False]).drop_duplicates("link", keep="first")
    raw["addr_match"] = raw.apply(lambda r: int(r["city_file"] in str(r["addr"])), axis=1)
    raw = raw.sort_values(["norm", "addr_match", "richness"], ascending=[True, False, False]).drop_duplicates("norm", keep="first")
    print(f"[clean] kept {len(raw)} of {n_before}")

    # 分类
    raw["category"] = raw.apply(lambda r: classify(r["zh"], r["intro"], r["addr"]), axis=1)

    # 每城取前 N 进入候选池（评分优先，其次信息完整度）
    pool_rows = []
    for city, group in raw.groupby("city_file"):
        g = group.sort_values(["score", "richness"], ascending=[False, False], na_position="last")
        pool_rows.append(g.head(args.per_city))
    pool = pd.concat(pool_rows, ignore_index=True)
    print(f"[pool] {len(pool)} attractions in {pool.city_file.nunique()} cities")
    print("[pool] categories:", pool["category"].value_counts().to_dict())

    # ------------------------------------------------------------------ 坐标
    name_index, city_points, prefix_index = load_poi_index()
    city_index = build_city_index(sorted(pool.city_file.unique()), city_points)
    print(f"[geo] poi names={len(name_index)} city units={len(city_points)}")

    sys.path.insert(0, str(BACKEND))
    init_db()  # real 模式：只建表，不播种
    rng = random.Random(42)

    with SessionLocal() as db:
        cities: dict[str, City] = {}
        for cname in sorted(pool.city_file.unique()):
            lat, lng, province = city_index[cname]
            city = City(name=cname, province=province, lat=lat, lng=lng, tourism_heat=0.0)
            db.add(city)
            cities[cname] = city
        db.flush()

        attractions: list[Attraction] = []
        coord_source = Counter()
        for r in pool.itertuples(index=False):
            city = cities[r.city_file]
            exact = None
            for cand in strip_geo_suffix(r.norm):
                pt = name_index.get(cand)
                if pt and abs(pt[0] - city.lat) < 1.2 and abs(pt[1] - city.lng) < 1.5:
                    exact = pt
                    break
                if exact is None and len(cand) >= 2:
                    near = [p for p in prefix_index.get(cand[:2], []) if (p[0].startswith(cand) or cand.startswith(p[0])) and abs(len(p[0]) - len(cand)) <= 6 and abs(p[1] - city.lat) < 1.2 and abs(p[2] - city.lng) < 1.5]
                    if near:
                        # 多个候选时取名称最短（最接近原始地名）的那个
                        best = min(near, key=lambda p: len(p[0]))
                        exact = (best[1], best[2])
                        break
            if exact:
                lat, lng = exact
                coord_source["poi"] += 1
            else:
                clat, clng = city.lat, city.lng
                lat = round(clat + rng.uniform(-0.12, 0.12), 5)
                lng = round(clng + rng.uniform(-0.12, 0.12) / max(0.5, math.cos(math.radians(clat))), 5)
                coord_source["city"] += 1
            score = r.score if r.score is not None and not (isinstance(r.score, float) and math.isnan(r.score)) else 3.9
            a = Attraction(
                name=r.zh,
                city_id=city.id,
                category=r.category,
                tags=derive_tags(r.zh, r.category, r.intro, r.ticket),
                description=r.intro or f"{r.zh}位于{city.name}，属于{r.category}类景点。",
                address=r.addr or f"{city.province}{city.name}",
                lat=lat,
                lng=lng,
                image_url=r.image,
                avg_rating=round(float(score), 1),
                rating_count=0,
                ticket_price=float(r.ticket),
                open_hours=r.hours,
                suggested_duration=r.duration,
                suggested_seasons=list(r.seasons),
                popularity=0.0,
                in_pool=True,
                source="qunar+poi" if exact else "qunar+city",
                source_url=r.link,
            )
            db.add(a)
            attractions.append(a)
        db.flush()

        # 初始热度：评分 × 信息完整度，用于模拟用户抽样
        base = []
        for a in attractions:
            rich = 1.0 + 0.25 * bool(a.description) + 0.25 * bool(a.image_url) + 0.15 * bool(a.address)
            base.append(math.log1p(100 * (a.avg_rating / 5.0) * rich))
        mx = max(base) or 1.0
        for a, b in zip(attractions, base):
            a.popularity = round(b / mx, 4)

        # 城市：景点数与热度
        counts = Counter(a.city_id for a in attractions)
        for c in cities.values():
            c.tourism_heat = round(counts.get(c.id, 0) / max(counts.values() or [1]), 4)

        # ------------------------------------------------------------------ 模拟用户、评分、演示账号、评论
        users = sd.populate_users(db, attractions, n_users=args.users, seed=7, ratings_range=(args.ratings_min, args.ratings_max))
        sd.seed_demo_accounts(db, attractions)
        db.flush()

        # 回填评分统计
        stats = {row[0]: (row[1], row[2]) for row in db.execute(select(Rating.attraction_id, func.count(Rating.id), func.avg(Rating.score)).group_by(Rating.attraction_id)).all()}
        max_count = 1
        for a in attractions:
            cnt, avg = stats.get(a.id, (0, None))
            a.rating_count = int(cnt)
            if avg is not None:
                a.avg_rating = round(float(a.avg_rating) * 0.5 + float(avg) * 0.5, 1)
            max_count = max(max_count, cnt)
        for a in attractions:
            a.popularity = round(math.log1p(a.rating_count + 1) / math.log1p(max_count + 1), 4)

        sd.seed_reviews(db, attractions)
        db.commit()

        n_ratings = db.scalar(select(func.count(Rating.id)))
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "csv_rows": int(len(frames) and sum(len(f) for f in frames)),
            "cleaned_rows": int(len(raw)),
            "pool_attractions": len(attractions),
            "cities": len(cities),
            "simulated_users": len(users),
            "ratings": int(n_ratings or 0),
            "coord_sources": dict(coord_source),
            "categories": dict(Counter(a.category for a in attractions)),
            "per_city_cap": args.per_city,
            "sources": {"attractions": "去哪儿景点页采集（课程研究用）", "coordinates": "中文维基百科 / Wikidata（CC BY-SA 4.0 / CC0）", "ratings": "角色化模拟用户生成"},
        }
        (ROOT / "experiments").mkdir(parents=True, exist_ok=True)
        (ROOT / "experiments" / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
