"""样例数据生成器。

mock 模式用它生成一座可直接演示的小型数据库：15 个城市、约 200 个真实景点名、
10 类旅行者角色、400 个模拟用户与约 7000 条评分，以及 9 个预置演示账号。
真实数据集到位后，同一套“角色化模拟用户”逻辑复用到 simulate_users.py。
"""

import math
import random
from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np

from .core.security import hash_password
from .models import Attraction, City, Rating, Review, User, UserPreference

CATEGORIES = ["自然风光", "历史古迹", "古镇古村", "宗教文化", "博物馆与展馆", "主题乐园", "城市地标", "休闲公园", "民俗体验", "红色旅游"]

CITIES = {
    "成都": (30.5728, 104.0668, "四川"),
    "重庆": (29.5630, 106.5516, "重庆"),
    "西安": (34.3416, 108.9398, "陕西"),
    "北京": (39.9042, 116.4074, "北京"),
    "上海": (31.2304, 121.4737, "上海"),
    "杭州": (30.2741, 120.1551, "浙江"),
    "苏州": (31.2989, 120.5853, "江苏"),
    "南京": (32.0603, 118.7969, "江苏"),
    "洛阳": (34.6197, 112.4540, "河南"),
    "桂林": (25.2742, 110.2902, "广西"),
    "丽江": (26.8721, 100.2299, "云南"),
    "张家界": (29.1170, 110.4793, "湖南"),
    "敦煌": (40.1421, 94.6620, "甘肃"),
    "青岛": (36.0671, 120.3826, "山东"),
    "厦门": (24.4798, 118.0894, "福建"),
}

# (名称, 类型, [标签1, 标签2])；列表顺序大致按知名度
ATTRACTIONS: dict[str, list[tuple[str, str, list[str]]]] = {
    "成都": [
        ("武侯祠", "历史古迹", ["三国文化", "古建筑"]),
        ("杜甫草堂", "历史古迹", ["园林", "诗歌"]),
        ("成都大熊猫繁育研究基地", "休闲公园", ["熊猫", "亲子"]),
        ("宽窄巷子", "古镇古村", ["老街", "小吃"]),
        ("锦里古街", "古镇古村", ["小吃", "夜景"]),
        ("青城山", "自然风光", ["道教名山", "登山"]),
        ("都江堰", "历史古迹", ["水利工程", "世界遗产"]),
        ("西岭雪山", "自然风光", ["雪山", "滑雪"]),
        ("成都博物馆", "博物馆与展馆", ["历史", "免费"]),
        ("四川博物院", "博物馆与展馆", ["文物", "免费"]),
        ("金沙遗址博物馆", "博物馆与展馆", ["古蜀文明", "文物"]),
        ("春熙路", "城市地标", ["购物", "夜景"]),
        ("成都远洋太古里", "城市地标", ["购物", "潮流"]),
        ("人民公园", "休闲公园", ["茶馆", "休闲"]),
        ("天府艺术公园", "休闲公园", ["艺术", "拍照"]),
        ("洛带古镇", "古镇古村", ["客家文化", "老街"]),
        ("黄龙溪古镇", "古镇古村", ["水乡", "老街"]),
        ("文殊院", "宗教文化", ["佛教", "素斋"]),
        ("大慈寺", "宗教文化", ["佛教", "古刹"]),
        ("成都欢乐谷", "主题乐园", ["游乐设施", "亲子"]),
        ("国色天乡乐园", "主题乐园", ["游乐设施", "亲子"]),
        ("东郊记忆", "城市地标", ["工业遗址", "拍照"]),
        ("望江楼公园", "休闲公园", ["竹林", "园林"]),
        ("街子古镇", "古镇古村", ["古镇", "山水"]),
        ("邛崃天台山", "自然风光", ["森林", "萤火虫"]),
    ],
    "重庆": [
        ("洪崖洞", "城市地标", ["吊脚楼", "夜景"]),
        ("解放碑步行街", "城市地标", ["购物", "步行街"]),
        ("磁器口古镇", "古镇古村", ["老街", "小吃"]),
        ("大足石刻", "历史古迹", ["石刻", "世界遗产"]),
        ("武隆天生三桥", "自然风光", ["喀斯特", "天坑"]),
        ("长江索道", "城市地标", ["过江索道", "观光"]),
        ("李子坝轻轨站", "城市地标", ["穿楼轻轨", "打卡"]),
        ("南山一棵树观景台", "自然风光", ["夜景", "观景"]),
        ("白公馆", "红色旅游", ["革命历史", "旧址"]),
        ("渣滓洞", "红色旅游", ["革命历史", "旧址"]),
        ("重庆中国三峡博物馆", "博物馆与展馆", ["历史", "免费"]),
        ("鹅岭二厂", "城市地标", ["文创园", "拍照"]),
        ("金佛山", "自然风光", ["雪山", "森林"]),
        ("酉阳桃花源", "自然风光", ["溶洞", "田园"]),
        ("湖广会馆", "历史古迹", ["会馆", "古建筑"]),
    ],
    "西安": [
        ("秦始皇兵马俑博物馆", "博物馆与展馆", ["世界遗产", "考古"]),
        ("西安城墙", "历史古迹", ["古建筑", "骑行"]),
        ("大雁塔", "历史古迹", ["佛教", "地标"]),
        ("华清宫", "历史古迹", ["皇家园林", "温泉"]),
        ("陕西历史博物馆", "博物馆与展馆", ["文物", "免费"]),
        ("回民街", "城市地标", ["小吃", "夜市"]),
        ("西安钟楼", "城市地标", ["古建筑", "地标"]),
        ("西安鼓楼", "城市地标", ["古建筑", "夜色"]),
        ("大唐不夜城", "城市地标", ["夜景", "演出"]),
        ("华山", "自然风光", ["登山", "险峰"]),
        ("法门寺", "宗教文化", ["佛教", "舍利"]),
        ("西安碑林博物馆", "博物馆与展馆", ["书法", "石刻"]),
        ("大明宫国家遗址公园", "历史古迹", ["遗址", "公园"]),
        ("秦岭野生动物园", "主题乐园", ["动物", "亲子"]),
        ("白鹿原影视城", "民俗体验", ["影视", "民俗"]),
    ],
    "北京": [
        ("故宫博物院", "博物馆与展馆", ["皇家宫殿", "世界遗产"]),
        ("八达岭长城", "历史古迹", ["长城", "世界遗产"]),
        ("天安门广场", "城市地标", ["地标", "升旗"]),
        ("颐和园", "历史古迹", ["皇家园林", "湖景"]),
        ("天坛", "历史古迹", ["祭祀", "古建筑"]),
        ("圆明园", "历史古迹", ["遗址", "园林"]),
        ("恭王府", "历史古迹", ["王府", "古建筑"]),
        ("南锣鼓巷", "古镇古村", ["胡同", "小吃"]),
        ("什刹海", "休闲公园", ["胡同", "划船"]),
        ("北京环球度假区", "主题乐园", ["游乐设施", "亲子"]),
        ("中国国家博物馆", "博物馆与展馆", ["文物", "免费"]),
        ("雍和宫", "宗教文化", ["佛教", "香火"]),
        ("奥林匹克公园", "休闲公园", ["鸟巢", "水立方"]),
        ("798艺术区", "城市地标", ["艺术", "展览"]),
        ("慕田峪长城", "历史古迹", ["长城", "红叶"]),
    ],
    "上海": [
        ("外滩", "城市地标", ["万国建筑", "夜景"]),
        ("豫园", "历史古迹", ["园林", "老街"]),
        ("南京路步行街", "城市地标", ["购物", "步行街"]),
        ("上海博物馆", "博物馆与展馆", ["文物", "免费"]),
        ("上海迪士尼乐园", "主题乐园", ["游乐设施", "亲子"]),
        ("东方明珠", "城市地标", ["电视塔", "观光"]),
        ("田子坊", "城市地标", ["弄堂", "文创"]),
        ("朱家角古镇", "古镇古村", ["水乡", "古桥"]),
        ("上海科技馆", "博物馆与展馆", ["科技", "亲子"]),
        ("武康路", "城市地标", ["梧桐", "拍照"]),
        ("静安寺", "宗教文化", ["佛教", "古刹"]),
        ("世纪公园", "休闲公园", ["草坪", "休闲"]),
    ],
    "杭州": [
        ("西湖", "自然风光", ["湖景", "世界遗产"]),
        ("灵隐寺", "宗教文化", ["佛教", "古刹"]),
        ("雷峰塔", "历史古迹", ["古塔", "白蛇传"]),
        ("西溪国家湿地公园", "自然风光", ["湿地", "摇橹船"]),
        ("千岛湖", "自然风光", ["湖岛", "亲水"]),
        ("宋城", "主题乐园", ["演出", "穿越"]),
        ("河坊街", "古镇古村", ["老街", "小吃"]),
        ("京杭大运河杭州段", "城市地标", ["运河", "夜游"]),
        ("浙江省博物馆", "博物馆与展馆", ["文物", "免费"]),
        ("六和塔", "历史古迹", ["古塔", "钱塘江"]),
        ("龙井村", "民俗体验", ["茶园", "茶文化"]),
        ("良渚古城遗址公园", "历史古迹", ["世界遗产", "考古"]),
    ],
    "苏州": [
        ("拙政园", "历史古迹", ["园林", "世界遗产"]),
        ("留园", "历史古迹", ["园林", "古建筑"]),
        ("虎丘山风景名胜区", "历史古迹", ["古塔", "园林"]),
        ("周庄古镇", "古镇古村", ["水乡", "古桥"]),
        ("平江路", "古镇古村", ["老街", "评弹"]),
        ("山塘街", "古镇古村", ["老街", "夜景"]),
        ("苏州博物馆", "博物馆与展馆", ["建筑", "文物"]),
        ("寒山寺", "宗教文化", ["佛教", "钟声"]),
        ("金鸡湖", "城市地标", ["湖景", "夜景"]),
        ("同里古镇", "古镇古村", ["水乡", "园林"]),
        ("太湖苏州湾", "自然风光", ["湖景", "骑行"]),
        ("苏州乐园森林世界", "主题乐园", ["游乐设施", "亲子"]),
    ],
    "南京": [
        ("中山陵", "历史古迹", ["陵墓", "民国建筑"]),
        ("明孝陵", "历史古迹", ["世界遗产", "神道"]),
        ("夫子庙秦淮风光带", "历史古迹", ["秦淮河", "夜游"]),
        ("南京博物院", "博物馆与展馆", ["文物", "免费"]),
        ("总统府", "历史古迹", ["民国", "近代史"]),
        ("侵华日军南京大屠杀遇难同胞纪念馆", "红色旅游", ["历史", "纪念"]),
        ("玄武湖公园", "休闲公园", ["湖景", "城墙"]),
        ("牛首山文化旅游区", "宗教文化", ["佛教", "文化旅游"]),
        ("老门东", "古镇古村", ["老街", "小吃"]),
        ("栖霞山", "自然风光", ["红叶", "寺庙"]),
        ("鸡鸣寺", "宗教文化", ["佛教", "樱花"]),
        ("南京眼步行桥", "城市地标", ["步行桥", "夜景"]),
    ],
    "洛阳": [
        ("龙门石窟", "历史古迹", ["石刻", "世界遗产"]),
        ("白马寺", "宗教文化", ["佛教", "祖庭"]),
        ("洛阳博物馆", "博物馆与展馆", ["文物", "免费"]),
        ("老君山", "自然风光", ["山景", "云海"]),
        ("应天门", "历史古迹", ["遗址", "灯光秀"]),
        ("洛邑古城", "古镇古村", ["古城", "汉服"]),
        ("隋唐洛阳城国家遗址公园", "历史古迹", ["遗址", "园林"]),
        ("鸡冠洞", "自然风光", ["溶洞", "喀斯特"]),
        ("白云山", "自然风光", ["森林", "瀑布"]),
        ("关林", "历史古迹", ["陵墓", "古建筑"]),
    ],
    "桂林": [
        ("漓江", "自然风光", ["山水", "竹筏"]),
        ("象鼻山", "城市地标", ["山水", "地标"]),
        ("阳朔西街", "古镇古村", ["老街", "骑行"]),
        ("龙脊梯田", "自然风光", ["梯田", "少数民族"]),
        ("遇龙河", "自然风光", ["河流", "竹筏"]),
        ("两江四湖", "城市地标", ["夜游", "湖景"]),
        ("银子岩", "自然风光", ["溶洞", "喀斯特"]),
        ("芦笛岩", "自然风光", ["溶洞", "喀斯特"]),
        ("兴坪古镇", "古镇古村", ["古镇", "漓江"]),
        ("独秀峰王城景区", "历史古迹", ["王城", "山峰"]),
    ],
    "丽江": [
        ("丽江古城", "古镇古村", ["世界遗产", "纳西文化"]),
        ("玉龙雪山", "自然风光", ["雪山", "冰川"]),
        ("束河古镇", "古镇古村", ["古镇", "安静"]),
        ("泸沽湖", "自然风光", ["湖景", "摩梭文化"]),
        ("蓝月谷", "自然风光", ["湖水", "雪山"]),
        ("黑龙潭公园", "休闲公园", ["泉水", "倒影"]),
        ("玉水寨", "民俗体验", ["纳西文化", "东巴文化"]),
        ("拉市海湿地", "自然风光", ["湿地", "骑马"]),
        ("白沙古镇", "古镇古村", ["古镇", "壁画"]),
        ("虎跳峡", "自然风光", ["峡谷", "徒步"]),
    ],
    "张家界": [
        ("张家界国家森林公园", "自然风光", ["石峰", "世界遗产"]),
        ("天门山国家森林公园", "自然风光", ["玻璃栈道", "索道"]),
        ("袁家界", "自然风光", ["石峰", "阿凡达"]),
        ("黄龙洞", "自然风光", ["溶洞", "喀斯特"]),
        ("宝峰湖", "自然风光", ["湖景", "山歌"]),
        ("张家界大峡谷玻璃桥", "城市地标", ["玻璃桥", "峡谷"]),
        ("天子山", "自然风光", ["石峰", "云海"]),
        ("十里画廊", "自然风光", ["峡谷", "观光电车"]),
        ("土家风情园", "民俗体验", ["土家族", "民俗"]),
        ("贺龙纪念馆", "红色旅游", ["革命历史", "纪念"]),
    ],
    "敦煌": [
        ("莫高窟", "博物馆与展馆", ["壁画", "世界遗产"]),
        ("鸣沙山月牙泉", "自然风光", ["沙漠", "泉"]),
        ("敦煌雅丹国家地质公园", "自然风光", ["雅丹", "风蚀"]),
        ("玉门关", "历史古迹", ["关隘", "遗址"]),
        ("阳关", "历史古迹", ["关隘", "遗址"]),
        ("敦煌夜市", "城市地标", ["夜市", "小吃"]),
    ],
    "青岛": [
        ("栈桥", "城市地标", ["海景", "地标"]),
        ("八大关", "历史古迹", ["洋房", "街道"]),
        ("崂山", "自然风光", ["海上名山", "道教"]),
        ("青岛啤酒博物馆", "博物馆与展馆", ["啤酒", "工业旅游"]),
        ("五四广场", "城市地标", ["广场", "夜景"]),
        ("奥帆中心", "城市地标", ["帆船", "海景"]),
        ("浙江路天主教堂", "宗教文化", ["哥特式", "打卡"]),
        ("小青岛", "休闲公园", ["海景", "灯塔"]),
        ("金沙滩", "自然风光", ["沙滩", "海水浴场"]),
        ("青岛海底世界", "主题乐园", ["海洋", "亲子"]),
    ],
    "厦门": [
        ("鼓浪屿", "城市地标", ["世界遗产", "琴岛"]),
        ("厦门大学", "城市地标", ["校园", "打卡"]),
        ("南普陀寺", "宗教文化", ["佛教", "香火"]),
        ("环岛路", "休闲公园", ["骑行", "海景"]),
        ("曾厝垵", "古镇古村", ["渔村", "小吃"]),
        ("中山路步行街", "城市地标", ["骑楼", "小吃"]),
        ("胡里山炮台", "历史古迹", ["炮台", "海景"]),
        ("厦门园林植物园", "休闲公园", ["植物", "仙人掌"]),
        ("集美学村", "城市地标", ["嘉庚建筑", "校园"]),
        ("白城沙滩", "自然风光", ["沙滩", "海景"]),
    ],
}

CATEGORY_BLURB = {
    "自然风光": "山水相依，适合慢走和拍照。",
    "历史古迹": "保存完好的历史遗存，适合边走边听故事。",
    "古镇古村": "老街与古建保留着本地生活的味道，小吃集中。",
    "宗教文化": "古刹宫观，环境清幽，建筑与香火都值得细看。",
    "博物馆与展馆": "馆藏丰富，讲解清楚，适合花半天慢慢看。",
    "主题乐园": "游乐设施集中，适合带孩子或朋友一起玩一天。",
    "城市地标": "城市最有代表性的地方，夜景和拍照都很出片。",
    "休闲公园": "草坪与步道，适合散步、野餐和发呆。",
    "民俗体验": "能亲手参与本地生活，带得走也记得住。",
    "红色旅游": "革命历史现场，适合带着敬意慢慢走。",
}

CATEGORY_LABEL = {
    "自然风光": "山水控",
    "历史古迹": "历史文化控",
    "古镇古村": "古镇漫游党",
    "宗教文化": "古刹寻访者",
    "博物馆与展馆": "博物馆常客",
    "主题乐园": "乐园玩家",
    "城市地标": "城市打卡族",
    "休闲公园": "公园散步党",
    "民俗体验": "民俗体验控",
    "红色旅游": "红色旅游迷",
}

# (角色名, 称号, 偏好类别, 出行半径公里, 评分严格度)
ROLES = [
    ("亲子家庭", "带着娃看世界", ["主题乐园", "休闲公园", "博物馆与展馆"], 300, -0.1),
    ("历史文化爱好者", "古城古建都要打卡", ["历史古迹", "博物馆与展馆", "古镇古村"], 800, 0.0),
    ("户外徒步党", "山野是我的主场", ["自然风光"], 600, -0.05),
    ("城市打卡族", "地标和夜景一个不落", ["城市地标", "休闲公园"], 200, 0.1),
    ("博物馆常客", "一城一馆，慢慢看", ["博物馆与展馆", "历史古迹"], 500, 0.05),
    ("周末短途党", "两小时车程内", ["休闲公园", "古镇古村"], 120, 0.0),
    ("摄影爱好者", "追光的人", ["自然风光", "城市地标"], 900, 0.0),
    ("美食猎手", "老街与夜市是我的地图", ["古镇古村", "城市地标", "民俗体验"], 400, -0.15),
    ("红色旅游迷", "重走来时路", ["红色旅游", "历史古迹"], 700, 0.0),
    ("民俗体验控", "走进当地人的生活", ["民俗体验", "古镇古村"], 500, 0.0),
]

DEMO_ACCOUNTS = [
    ("demo_family", "亲子家庭", "带着娃看世界", ["主题乐园", "休闲公园", "博物馆与展馆"], "成都"),
    ("demo_history", "历史文化爱好者", "古城古建都要打卡", ["历史古迹", "博物馆与展馆", "古镇古村"], "西安"),
    ("demo_hiker", "户外徒步党", "山野是我的主场", ["自然风光"], "成都"),
    ("demo_city", "城市打卡族", "地标和夜景一个不落", ["城市地标", "休闲公园"], "上海"),
    ("demo_museum", "博物馆常客", "一城一馆，慢慢看", ["博物馆与展馆", "历史古迹"], "北京"),
    ("demo_weekend", "周末短途党", "两小时车程内", ["休闲公园", "古镇古村"], "杭州"),
    ("demo_photo", "摄影爱好者", "追光的人", ["自然风光", "城市地标"], "丽江"),
    ("demo_food", "美食猎手", "老街与夜市是我的地图", ["古镇古村", "城市地标", "民俗体验"], "重庆"),
    ("demo_red", "红色旅游迷", "重走来时路", ["红色旅游", "历史古迹"], "南京"),
]

DEMO_PASSWORD = "demo1234"

REVIEW_TEMPLATES = {
    "自然风光": ["风景比照片还好看，值得早起。", "步道修得不错，慢慢走两个小时刚刚好。", "人多但找到安静的角落后就舒服了。", "带点干粮和水，山上买东西不方便。"],
    "历史古迹": ["讲解很有必要，不然很多细节会错过。", "保存得很完整，站在那里能感受到时间。", "建议避开节假日，人少体验更好。", "孩子听得津津有味，比课本生动。"],
    "古镇古村": ["小吃一路吃过去，性价比不错。", "早上来人少，巷子里拍照很好看。", "商业化有一点，但老建筑还在。", "傍晚的灯光亮起来，气氛一下就出来了。"],
    "宗教文化": ["环境很清幽，香火旺但不吵。", "建筑细节值得抬头细看。", "素斋出乎意料地好吃。", "进去后整个人都静下来了。"],
    "博物馆与展馆": ["展陈动线清楚，两个小时看不完。", "免费但要提前预约，记得带上证件。", "讲解器值得租，信息量大。", "孩子最喜欢的展厅是互动区。"],
    "主题乐园": ["项目排队时间还行，工作日来很划算。", "孩子玩了一整天不想走。", "夜场的灯光秀不要错过。", "餐饮偏贵，可以带点零食。"],
    "城市地标": ["夜景必须看，比白天好看十倍。", "拍照的人很多，早点来占位置。", "周边吃饭选择很多。", "交通方便，地铁直达。"],
    "休闲公园": ["草坪很大，适合铺垫子晒太阳。", "跑步道平坦，早晚都有人。", "茶馆里坐一下午，很成都。", "免费又干净，遛娃好去处。"],
    "民俗体验": ["能亲手参与，印象很深。", "当地人很热情，会讲很多故事。", "适合带外地朋友来体验。", "表演时间固定，记得提前查。"],
    "红色旅游": ["看完心情很沉重，也很受教育。", "讲解员讲得很动情。", "带老人来，他们很有感触。", "预约制，记得提前安排。"],
}


def _fame(rank: int, total: int) -> float:
    return 0.35 + 0.65 * (1 - rank / max(total, 1))


def seed_attractions(db) -> list[Attraction]:
    rng = random.Random(42)
    attractions: list[Attraction] = []
    for city_name, (lat, lng, province) in CITIES.items():
        city = City(name=city_name, province=province, lat=lat, lng=lng, tourism_heat=round(rng.uniform(0.4, 1.0), 3))
        db.add(city)
        db.flush()
        items = ATTRACTIONS[city_name]
        for rank, (name, category, tags) in enumerate(items):
            fame = _fame(rank, len(items))
            rating_count = int(400 + 6000 * fame * rng.uniform(0.6, 1.2))
            avg_rating = round(min(4.9, 3.9 + 0.7 * fame + rng.uniform(-0.2, 0.25)), 1)
            seasons = sorted(rng.sample(range(1, 13), rng.choice([3, 4, 6, 12])))
            attraction = Attraction(
                name=name,
                city_id=city.id,
                category=category,
                tags=tags,
                description=f"{name}位于{city_name}，属于{category}类景点，以{tags[0]}和{tags[1]}闻名。{CATEGORY_BLURB[category]}",
                address=f"{province}{city_name}",
                lat=round(lat + rng.uniform(-0.25, 0.25), 5),
                lng=round(lng + rng.uniform(-0.25, 0.25), 5),
                image_url="",
                avg_rating=avg_rating,
                rating_count=rating_count,
                ticket_price=round(rng.choice([0, 0, 30, 50, 60, 80, 120]), 1),
                open_hours="08:00-18:00",
                suggested_duration=rng.choice(["1-2 小时", "2-3 小时", "半天", "一天"]),
                suggested_seasons=seasons,
                popularity=0.0,
                in_pool=True,
                source="sample",
            )
            db.add(attraction)
            attractions.append(attraction)
    db.flush()
    max_count = max(a.rating_count for a in attractions)
    for a in attractions:
        a.popularity = round(math.log1p(a.rating_count) / math.log1p(max_count), 4)
    return attractions


def _sample_attractions(rng: random.Random, attractions: list[Attraction], prefs: dict[str, float], n: int, radius_km: float, home: tuple[float, float], taste: dict[str, float] | None = None) -> list[Attraction]:
    def latlng_dist(a: Attraction) -> float:
        dlat = (a.lat - home[0]) * 111.0
        dlng = (a.lng - home[1]) * 111.0 * math.cos(math.radians(home[0]))
        return math.hypot(dlat, dlng)

    weights = []
    for a in attractions:
        w = prefs.get(a.category, 0.04) * (0.4 + a.popularity)
        if taste:
            w *= 1.0 + 6.0 * _tag_match(a, taste)
        if latlng_dist(a) > radius_km:
            w *= 0.12
        weights.append(w)
    total = sum(weights)
    weights = [w / total for w in weights]
    chosen = rng.choices(attractions, weights=weights, k=min(n, len(attractions)))
    # 去重，保持顺序
    seen, out = set(), []
    for a in chosen:
        if a.id not in seen:
            seen.add(a.id)
            out.append(a)
    return out


def _tag_match(attraction: Attraction, taste: dict[str, float]) -> float:
    """用户的“口味标签”与景点标签的重合度，0–1。"""
    if not taste:
        return 0.0
    return min(1.0, sum(taste.get(t, 0.0) for t in (attraction.tags or [])) / 2.5)


def _rating_for(rng: random.Random, attraction: Attraction, prefs: dict[str, float], strictness: float, taste: dict[str, float] | None = None) -> float:
    quality = attraction.avg_rating / 5.0
    cat_match = prefs.get(attraction.category, 0.0) / max(prefs.values()) if prefs else 0.0
    match = 0.5 * cat_match + 0.5 * _tag_match(attraction, taste) if taste else cat_match
    raw = 1.4 + 3.4 * (0.45 * quality + 0.55 * match) + rng.gauss(0, 0.55) + strictness
    return float(round(min(5.0, max(1.0, raw)) * 2) / 2)


def _prefs(categories: list[str]) -> dict[str, float]:
    weights = np.linspace(1.0, 0.5, len(categories))
    return {c: float(w) for c, w in zip(categories, weights)}


def populate_users(db, attractions: list[Attraction], n_users: int = 400, seed: int = 7, ratings_range: tuple[int, int] = (12, 28)) -> list[User]:
    """角色化模拟用户：偏好分布、活跃度、严格度、出行半径都由角色决定。"""
    rng = random.Random(seed)
    cities = {c.id: c for c in db.query(City).all()}
    city_ids = list(cities)
    users: list[User] = []
    now = datetime.now(timezone.utc)
    # 口味标签词表：来自景点标签，按出现频率的平方根加权，让常见标签更容易被喜欢
    tag_counts = Counter(t for a in attractions for t in (a.tags or []))
    vocab = [t for t, c in tag_counts.items() if c >= 5 and "门票" not in t]
    vocab_weights = [int(tag_counts[t] ** 0.5 * 100) for t in vocab]
    for i in range(n_users):
        role_name, _, cats, radius, strictness = ROLES[rng.randrange(len(ROLES))]
        city = cities[rng.choice(city_ids)]
        prefs = _prefs(cats)
        # 每个模拟用户有 3–6 个偏好的“口味标签”（潜变量，不写入数据库，只能从评分行为中学到）
        k_taste = min(len(vocab), rng.randint(3, 6))
        taste = {t: round(rng.uniform(0.8, 1.6), 2) for t in rng.sample(vocab, k=k_taste, counts=vocab_weights)}
        user = User(
            username=f"u{i + 1:04d}",
            email=f"u{i + 1:04d}@example.com",
            password_hash=hash_password("simulated-user"),
            nickname=f"旅行者{i + 1}",
            age_band=rng.choice(["18-24", "25-34", "35-44", "45-54", "55+"]),
            gender=rng.choice(["男", "女", None]),
            city_id=city.id,
            is_seed=False,
            created_at=now - timedelta(days=rng.randint(1, 400)),
        )
        db.add(user)
        db.flush()
        db.add(UserPreference(user_id=user.id, categories=cats, travel_style=role_name))
        n_ratings = rng.randint(*ratings_range)
        chosen = _sample_attractions(rng, attractions, prefs, n_ratings, radius, (city.lat, city.lng), taste)
        for a in chosen:
            db.add(Rating(user_id=user.id, attraction_id=a.id, score=_rating_for(rng, a, prefs, strictness, taste), created_at=now - timedelta(days=rng.randint(1, 300)), source="simulated"))
        users.append(user)
    return users


def seed_demo_accounts(db, attractions: list[Attraction]) -> list[User]:
    rng = random.Random(11)
    cities = {c.name: c for c in db.query(City).all()}
    now = datetime.now(timezone.utc)
    accounts = []
    for username, role_name, title, cats, city_name in DEMO_ACCOUNTS:
        city = cities[city_name]
        prefs = _prefs(cats)
        user = User(
            username=username,
            email=f"{username}@demo.local",
            password_hash=hash_password(DEMO_PASSWORD),
            nickname=role_name,
            age_band="25-34",
            gender=None,
            city_id=city.id,
            is_seed=True,
            seed_role=role_name,
            seed_title=title,
            created_at=now - timedelta(days=120),
        )
        db.add(user)
        db.flush()
        db.add(UserPreference(user_id=user.id, categories=cats, travel_style=title))
        chosen = _sample_attractions(rng, attractions, prefs, 40, 1500, (city.lat, city.lng))
        for a in chosen:
            db.add(Rating(user_id=user.id, attraction_id=a.id, score=_rating_for(rng, a, prefs, 0.0), created_at=now - timedelta(days=rng.randint(1, 90)), source="demo"))
        accounts.append(user)
    return accounts


def seed_reviews(db, attractions: list[Attraction]) -> None:
    rng = random.Random(5)
    top = sorted(attractions, key=lambda a: -a.rating_count)[:90]
    for a in top:
        raters = db.query(Rating).filter(Rating.attraction_id == a.id, Rating.score >= 4).all()
        rng.shuffle(raters)
        for r in raters[: rng.randint(3, 6)]:
            db.add(Review(user_id=r.user_id, attraction_id=a.id, score=r.score, content=rng.choice(REVIEW_TEMPLATES[a.category]), source="simulated"))


def seed_all(db) -> None:
    attractions = seed_attractions(db)
    populate_users(db, attractions)
    seed_demo_accounts(db, attractions)
    seed_reviews(db, attractions)
