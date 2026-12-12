#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成珠海观鸟图鉴静态站点。"""
import json, os, re, shutil, datetime, hashlib
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist")

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def clean_dist():
    """清空 dist。删不干净也不许崩。

    无人值守的月度构建最怕「因为一个删不掉的条目整个流程静默停止」——那意味着
    站点永远停在上个月。所以这里先整棵删，失败了再逐个删，剩下的记一笔警告让
    后面的校验去判断，而不是抛异常把本次更新废掉。
    """
    if not os.path.isdir(DIST):
        return
    try:
        shutil.rmtree(DIST)
        return
    except OSError:
        pass
    left = []
    for dp, dns, fns in os.walk(DIST, topdown=False):
        for name in fns:
            try:
                os.unlink(os.path.join(dp, name))
            except OSError:
                left.append(os.path.join(dp, name))
        for name in dns:
            try:
                os.rmdir(os.path.join(dp, name))
            except OSError:
                left.append(os.path.join(dp, name))
    try:
        os.rmdir(DIST)
    except OSError:
        left.append(DIST)
    if left:
        print("  警告：dist 有 %d 项没能清除，产物里可能残留旧文件：%s"
              % (len(left), left[:5]))



def ruby(zh, py=""):
    """把拼音逐音节标到对应汉字的头顶（HTML ruby 注音）。

    例：ruby("白头鹎", "bái tóu bēi")
        → <ruby class="rb">白<rt>bái</rt></ruby><ruby ...>头<rt>tóu</rt></ruby>...

    65 个中文名的汉字数与拼音音节数刚好一一对应；如果将来新增的名字对不上
    （比如带儿化音、或多字音节），就退回「汉字 + 并排拼音」的老写法，避免错位。
    """
    zh = zh or ""
    py = (py or "").strip()
    syl = py.split()
    chars = list(zh)
    if not py:
        return Markup(escape(zh))
    if not syl or sum(1 for c in chars if CJK_RE.match(c)) != len(syl):
        return Markup("%s<em class=\"py\">%s</em>" % (escape(zh), escape(py)))
    out, i = [], 0
    for c in chars:
        if CJK_RE.match(c):
            out.append('<ruby class="rb">%s<rt>%s</rt></ruby>' % (escape(c), escape(syl[i])))
            i += 1
        else:
            out.append(str(escape(c)))
    return Markup("".join(out))


def asset_ver(name):
    """静态资源的短哈希，用来打破 CDN / 浏览器缓存。

    Cloudflare Pages 对 *.css / *.js 设的是 max-age=14400，文件名不带版本号时，
    部署新版本后浏览器最多还会用 4 小时的旧样式表 —— 新 HTML + 旧 CSS 会让
    依赖样式定尺寸的图片被 width/height 属性撑变形。加 ?v= 哈希可以彻底避免。
    """
    p = os.path.join(ROOT, "static", name)
    if not os.path.exists(p):
        return "0"
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()[:8]

GROUPS = [
    {"id": "songbird", "zh": "林鸟与城市常客", "en": "Songbirds", "short": "林鸟",
     "intro": "清晨把你叫醒的那些声音，多半来自这一群。它们体型小、嗓门大，把城市绿化带当成了自己的森林。", "tags": ["公园","林缘","村落"]},
    {"id": "water", "zh": "湿地与河涌", "en": "Wetland Birds", "short": "湿地",
     "intro": "鹭、秧鸡、鸊鷉——它们的脚趾、喙形和耐心，都为了同一件事：在浅水里抓到下一条鱼。", "tags": ["河涌","鱼塘","湿地"]},
    {"id": "shore", "zh": "海岸与滩涂", "en": "Shorebirds & Gulls", "short": "海岸",
     "intro": "潮水退去时，滩涂成了一座餐厅。全世界的候鸟沿着这条海岸线南北往返，珠海正好在它们的路上。", "tags": ["滩涂","沙滩","河口"]},
    {"id": "raptor", "zh": "天空的猎手", "en": "Raptors", "short": "猛禽",
     "intro": "抬头看，永远值得。珠海的风里有上升气流，也有正在盘旋的鹰。", "tags": ["海岸","水库","山脊"]},
    {"id": "kingfisher", "zh": "翠鸟家族", "en": "Kingfishers", "short": "翠鸟",
     "intro": "蓝、绿、红、白，颜色浓得不像真的。它们用俯冲的速度，把水与光切开来。", "tags": ["溪流","水塘","红树林"]},
]

SPOTS = [
    {"no": "01", "name": "淇澳—担杆岛自然保护区", "area": "淇澳岛",
     "desc": "华南少见的连片红树林湿地，也是珠海最重要的候鸟越冬地。退潮时滩涂上挤满鹭类、鸻鹬，冬季有黑脸琵鹭稳定越冬。进入核心区需预约，外围基围与堤岸可自由观察。",
     "birds": ["黑脸琵鹭", "池鹭", "苍鹭", "褐翅鸦鹃", "青脚鹬"],
     "season": "最佳：11 月–次年 3 月"},
    {"no": "02", "name": "横琴芒洲湿地公园", "area": "横琴",
     "desc": "芦苇荡、红树林与鱼塘交织的人工—自然复合湿地，栈道深入水面，是近距离观察水鸟最舒服的地方。清晨与傍晚光线最好。",
     "birds": ["白鹭", "夜鹭", "白胸苦恶鸟", "黑翅长脚鹬", "小鸊鷉"],
     "season": "全年，秋冬水鸟最多"},
    {"no": "03", "name": "鹭鸟天下（三板村）", "area": "金湾 · 三板村",
     "desc": "珠海最大的水鸟繁殖栖息地：25 万平方米湿地常年栖息七十余种鸟，每年十万只以上鹭鸟在此出生长大。鹭巢就架在步道边的竹架与树丛上，白鹭、夜鹭并不太怕人。繁殖季从三月下旬一直排到秋天——别处「鸟荒」的盛夏，正是这里最热闹的时候。",
     "birds": ["白鹭", "夜鹭", "池鹭", "褐翅鸦鹃", "白胸翡翠", "黑鸢"],
     "season": "最佳：3–7 月繁殖季，黄昏 16:00–18:00 归巢",
     "note": "需微信小程序「鹭鸟天下」预约 · 9:00–18:00 · 收费入园"},
    {"no": "04", "name": "金湾海滩与滩涂", "area": "金湾",
     "desc": "珠三角西岸保存较好的开阔沙滩与泥滩，退潮后数公里滩面暴露，是鸻鹬类与鸥类的主战场。需要望远镜，注意潮汐表。",
     "birds": ["环颈鸻", "黑嘴鸥", "红嘴鸥", "青脚鹬", "黑翅长脚鹬"],
     "season": "最佳：10 月–次年 4 月"},
    {"no": "05", "name": "香山湖公园", "area": "香洲",
     "desc": "城市里的综合公园，湖面、湿地与林带俱全。适合初学者：不用走远，一小时能记录十几种鸟，黑水鸡与小鸊鷉几乎必见。",
     "birds": ["小鸊鷉", "黑水鸡", "白鹭", "白头鹎", "红耳鹎", "乌鸫"],
     "season": "全年"},
    {"no": "06", "name": "野狸岛与香炉湾", "area": "香洲",
     "desc": "环岛绿道连着海面与山体，退潮时礁石与沙滩上都有惊喜。冬季海面上有成群红嘴鸥，上空常有黑鸢盘旋。",
     "birds": ["红嘴鸥", "黑鸢", "白头鹎", "叉尾太阳鸟", "暗绿绣眼鸟"],
     "season": "全年，冬季海鸟最盛"},
    {"no": "07", "name": "斗门水稻田与河涌", "area": "斗门",
     "desc": "典型的岭南农业湿地景观。田埂、水渠与鱼塘构成密集的水网，是池鹭、翠鸟与伯劳的猎场，也是观察「人鸟共处」最好的窗口。",
     "birds": ["池鹭", "斑鱼狗", "白胸翡翠", "棕背伯劳", "八哥"],
     "season": "全年，春耕与秋收前后最热闹"},
]

ETHICS = [
    ("01", "远观，不打扰", "用望远镜或长焦，不靠近、不驱赶、不追逐。繁殖期与越冬期（11–3 月）尤其要保持距离，一次惊飞可能耗尽它们一天的能量。"),
    ("02", "不用回放引诱", "播放鸟鸣录音会把鸟从领地、巢区或觅食地引开，长期使用会显著降低繁殖成功率。观察野生行为，比拍到「标准照」重要。"),
    ("03", "不投喂、不放生", "面包会伤害水鸟的消化系统；放生外来物种（如巴西龟、家鸭）会破坏本地生态。让它们自己找吃的。"),
    ("04", "不踩滩涂、不进核心区", "沙滩上的一个小凹坑可能就是一窝卵。保护区的核心区、缓冲区请勿进入，无人机在鸟类栖息地上空属违规行为。"),
    ("05", "记录，而不是收集", "拍照片、记时间地点、上传到公民科学平台，比带走一根羽毛更有价值。所有野生鸟类在中国均受法律保护。"),
    ("06", "带走垃圾，包括看不见的", "鱼线、塑料袋、废弃口罩对水鸟是致命的。滩涂上的垃圾请顺手带走，这比任何口号都实际。"),
]

GROUPS_EN = [
    {"id": "songbird", "zh": "Songbirds & City Birds", "en": "", "short": "Songbirds",
     "intro": "Most of the voices that wake a southern city belong to this group. Small, loud, and entirely at home in the greenery we plant.",
     "tags": ["Park", "Forest edge", "Village"]},
    {"id": "water", "zh": "Wetlands & Waterways", "en": "", "short": "Wetland",
     "intro": "Herons, rails, grebes — their toes, their bills and their patience are all built for one thing: the next fish in shallow water.",
     "tags": ["Creek", "Fish pond", "Wetland"]},
    {"id": "shore", "zh": "Coast & Tidal Flats", "en": "", "short": "Shore",
     "intro": "When the tide falls, the flats become a restaurant. Migrants shuttle along this coast twice a year, and Zhuhai is directly on the route.",
     "tags": ["Tidal flat", "Beach", "Estuary"]},
    {"id": "raptor", "zh": "Hunters of the Sky", "en": "", "short": "Raptors",
     "intro": "It always pays to look up. Zhuhai's air carries thermals, and thermals carry circling hawks.",
     "tags": ["Coast", "Reservoir", "Ridge"]},
    {"id": "kingfisher", "zh": "The Kingfishers", "en": "", "short": "Kingfisher",
     "intro": "Blue, green, red, white — colours too saturated to look real. They cut water and light apart at diving speed.",
     "tags": ["Stream", "Pond", "Mangrove"]},
]

SPOTS_EN = [
    {"no": "01", "name": "Qi'ao–Dangan Island Nature Reserve", "area": "Qi'ao Island",
     "desc": "One of the few large, continuous mangrove wetlands in southern China, and Zhuhai's most important wintering ground. At low tide the flats fill with herons, plovers and sandpipers; Black-faced Spoonbills winter here reliably. The core zone needs a booking — the outer gei wai and seawalls are open for watching.",
     "birds": ["黑脸琵鹭", "池鹭", "苍鹭", "褐翅鸦鹃", "青脚鹬"],
     "season": "Best: November – March"},
    {"no": "02", "name": "Hengqin Mangzhou Wetland Park", "area": "Hengqin",
     "desc": "A hybrid wetland of reedbeds, mangroves and fish ponds, with boardwalks reaching out over the water — the most comfortable place in the city to watch waterbirds at close range. Light is best at dawn and dusk.",
     "birds": ["白鹭", "夜鹭", "白胸苦恶鸟", "黑翅长脚鹬", "小鸊鷉"],
     "season": "All year; most waterbirds in autumn and winter"},
    {"no": "03", "name": "Egret World (Sanban Village)", "area": "Jinwan · Sanban",
     "desc": "Zhuhai's largest waterbird breeding site: 25 hectares of wetland holding 70-plus species year-round, with more than 100,000 egrets born and raised here every year. Nests sit in the bamboo frames right beside the boardwalk, and the herons are unusually tame. The breeding season runs from late March into autumn — the summer lull elsewhere is this place's busiest stretch.",
     "birds": ["白鹭", "夜鹭", "池鹭", "褐翅鸦鹃", "白胸翡翠", "黑鸢"],
     "season": "Best: March–July breeding season; birds return to roost 16:00–18:00",
     "note": "Book via the WeChat mini-program 鹭鸟天下 · 09:00–18:00 · paid entry"},
    {"no": "04", "name": "Jinwan Beaches & Tidal Flats", "area": "Jinwan",
     "desc": "Some of the best-preserved open sand and mudflat on the western shore of the Pearl River Delta. At low tide kilometres of flat are exposed — prime ground for waders and gulls. Bring a scope, and check the tide table first.",
     "birds": ["环颈鸻", "黑嘴鸥", "红嘴鸥", "青脚鹬", "黑翅长脚鹬"],
     "season": "Best: October – April"},
    {"no": "05", "name": "Xiangshan Lake Park", "area": "Xiangzhou",
     "desc": "A general-purpose city park with a lake, wetlands and belts of trees. Ideal for beginners: no travelling required, a dozen species in an hour, and Moorhens and Little Grebes almost guaranteed.",
     "birds": ["小鸊鷉", "黑水鸡", "白鹭", "白头鹎", "红耳鹎", "乌鸫"],
     "season": "All year"},
    {"no": "06", "name": "Yeli Island & Xianglu Bay", "area": "Xiangzhou",
     "desc": "A coastal path linking open sea to the hillside; at low tide the rocks and the sand both hold surprises. In winter Black-headed Gulls gather offshore and Black Kites often circle overhead.",
     "birds": ["红嘴鸥", "黑鸢", "白头鹎", "叉尾太阳鸟", "暗绿绣眼鸟"],
     "season": "All year; best seabirds in winter"},
    {"no": "07", "name": "Doumen Rice Fields & Creeks", "area": "Doumen",
     "desc": "Classic Lingnan agricultural wetland. Bunds, channels and fish ponds form a dense water network — hunting ground for pond herons, kingfishers and shrikes, and the best place to watch people and birds sharing the same landscape.",
     "birds": ["池鹭", "斑鱼狗", "白胸翡翠", "棕背伯劳", "八哥"],
     "season": "All year; busiest around spring ploughing and the autumn harvest"},
]

ETHICS_EN = [
    ("01", "Watch from a distance",
     "Use binoculars or a long lens. Don't approach, flush or chase. Keep even more distance in the breeding season and in winter (Nov–Mar): one flush can cost a bird a day's energy."),
    ("02", "Never use playback",
     "Playing a recording pulls a bird off its territory, its nest or its feeding grounds, and repeated use measurably lowers breeding success. Watching natural behaviour matters more than getting the standard shot."),
    ("03", "Don't feed, don't release",
     "Bread damages waterbirds' digestion, and releasing non-native species — red-eared sliders, domestic ducks — damages the local ecology. Let them find their own food."),
    ("04", "Stay off the flats, out of core zones",
     "A small depression in the sand may be a clutch of eggs. Keep out of core and buffer zones; flying a drone over a roost is an offence."),
    ("05", "Record, don't collect",
     "A photograph, a date, a place, an upload to a citizen-science platform, is worth more than a feather. All wild birds are protected by law in China."),
    ("06", "Take your litter, including the litter you can't see",
     "Fishing line, plastic bags and discarded masks are lethal to waterbirds. Carry out what you find on the flats — it does more than any slogan."),
]

MONTH_ACT = [
    ("1", 3), ("2", 3), ("3", 2), ("4", 1), ("5", 1), ("6", 0),
    ("7", 0), ("8", 1), ("9", 2), ("10", 3), ("11", 3), ("12", 3),
]

def today():
    """当前日期。可用 ZHUHAI_TODAY=2026-12-01 覆盖，用来预演别的月份。

    构建脚本里所有「今天」都必须走这里：如果一处用 date.today()、一处用这个
    覆盖值，产物会自相矛盾（比如标题写 12 月、封面池按 11 月选）。
    """
    raw = os.environ.get("ZHUHAI_TODAY")
    if raw:
        y, m, d = (int(x) for x in raw.split("-"))
        return datetime.date(y, m, d)
    return datetime.date.today()


YEAR = today().year


def sb_configured():
    """留言板是否已接通 Supabase。

    配置写在 static/supabase-config.js 里（前端公开信息）。构建时读一眼：
    两项都填了，导航栏和页脚才出现「留言」入口、页面才进 sitemap；
    没填时页面照样生成，但只显示一句「还没接通」的说明。
    """
    p = os.path.join(ROOT, "static", "supabase-config.js")
    try:
        s = open(p, encoding="utf-8").read()
    except OSError:
        return False
    m = re.search(r"url:\s*['\"](https?://[^'\"]+)['\"]", s)
    k = re.search(r"anon:\s*['\"]([A-Za-z0-9._\-]{20,})['\"]", s)
    return bool(m and k)


def load():
    species = json.load(open(os.path.join(ROOT, "data", "species.json")))
    assets_path = os.path.join(ROOT, "data", "assets.json")
    assets = json.load(open(assets_path)) if os.path.exists(assets_path) else {}
    for sp in species:
        a = assets.get(sp["slug"], {})
        sp["img"] = a.get("img")
        sp["audio"] = a.get("audio")
        gal = a.get("gallery") or []
        # 绘图排在前面：这是本页最有信息量的一张
        sp["gallery"] = sorted(gal, key=lambda g: 0 if g.get("kind") == "plate" else 1)
    return species, assets


def pclass(p):
    if "一级" in p:
        return "p1"
    if "二级" in p:
        return "p2"
    return "p3"


GROUP_ORDER = {"songbird": 0, "water": 1, "shore": 2, "raptor": 3, "kingfisher": 4}
RARITY_LABEL = {1: "极常见", 2: "常见", 3: "不常见", 4: "局部常见", 5: "罕见"}

I18N_DIR = os.path.join(ROOT, "data", "i18n")
SITE = "https://birds.signupeverywhere.cc"
# IndexNow 密钥：放在站点根目录的 <key>.txt 里，Bing / Yandex / Seznam / Naver
# 先来取这个文件确认域名归属，之后就能用一次 POST 通知它们 URL 变了。
INDEXNOW_KEY = "3898acb4267601cdbe79afa64928d45a"
LANGS = ("zh", "en")

# 分享卡片统一尺寸（1080×1080：微信缩略图是 1:1，横图会被裁掉两侧）
OG_W, OG_H = 1080, 1080


def og_url(slug):
    """每个物种一张 1200×630 的分享图（scripts/make_og.py 生成）。
    退回原图是为了兜底：万一某张没生成，至少还有图，不会是光秃秃的灰卡。"""
    return "%s/assets/og/%s.jpg" % (SITE, slug)


def page_url(path):
    """Pages 会把 /x.html 以 308 跳到 /x，canonical / sitemap 必须写最终地址，
    否则等于把搜索引擎指向一个重定向。"""
    return SITE + re.sub(r"\.html$", "", path)


_MON3 = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
         "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_DAY3 = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _x(s):
    """XML 文本转义。& 必须最先换，否则会把后面换出来的 &amp; 再转一次。"""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _rfc822(d):
    """RSS 的 pubDate 要 RFC 822 格式，星期与月份必须是英文缩写。

    不能用 strftime("%a %b")：那会跟着系统 locale 走，在中文环境下输出
    「周六」这种字符串，解析器直接报错、订阅器当成无效条目。
    """
    return "%s, %02d %s %04d 00:00:00 +0800" % (
        _DAY3[d.weekday()], d.day, _MON3[d.month], d.year)


HERO_SLUG = "zhu-jing-ban-jiu"
DEFAULT_OG = og_url(HERO_SLUG)

# 首页封面每天换一只：按日期取模，选中的鸟连同它的鸣声一起换。
# 池子里只放「鸣声好听 + 图清楚 + 全年可见」的常见种——封面是引导用户往下看的，
# 放一只难得一见或叫声难听的，等于第一眼就把人劝走。
# 顺序固定，不能随手调：日期取模依赖下标，改顺序等于打乱已经排好的日历。
HERO_POOL = [
    "zhu-jing-ban-jiu",       # 珠颈斑鸠：咕—咕—咕，最容易被认出的城市声音
    "wu-dong",                # 乌鸫：百舌，会学别的鸟叫
    "bai-tou-bei",            # 白头鹎：清晨最吵的那只
    "hong-er-bei",            # 红耳鹎：哨音上扬，脸上有红点
    "an-lu-xiu-yan-niao",     # 暗绿绣眼鸟：细碎的铃声
    "ba-ge",                  # 八哥：会模仿，学得还挺像
    "pu-tong-cui-niao",       # 普通翠鸟：一道蓝影 + 尖细哨声
    "chun-se-shan-jiao-ying", # 纯色山鹪莺：草丛里连续冒泡的叫声
]
HERO_WINDOW = (0, 14)         # 默认只试听前 14 秒


def jld(obj):
    """结构化数据。ensure_ascii=False 让中文原样输出；
    </ 转义避免提前闭合 script。"""
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return Markup('<script type="application/ld+json">%s</script>'
                  % s.replace("</", "<\\/"))


def load_i18n():
    ui = json.load(open(os.path.join(I18N_DIR, "ui.json")))
    vocab = json.load(open(os.path.join(I18N_DIR, "vocab.json")))
    p = os.path.join(ROOT, "data", "species_en.json")
    sen = json.load(open(p)) if os.path.exists(p) else {}
    return ui, vocab, sen


def clean_credit(s):
    """署名里少数几条中文前缀，英文版统一成英文。"""
    return (s or "").replace("iNaturalist 用户 ", "iNaturalist user ")


def make_view(sp, lang, sen, vocab):
    """把一条物种数据整理成某个语言下可直接渲染的视图。"""
    v = dict(sp)
    v["is_en"] = lang == "en"
    v["og_image"] = og_url(sp["slug"])
    v["og_w"], v["og_h"] = OG_W, OG_H
    if lang == "zh":
        v["name"] = sp["zh"]
        return v

    t = sen.get(sp["slug"]) or {}
    E = vocab["enum"]
    v["name"] = sp["en"]
    v["family"] = vocab["family"].get(sp["family"], sp["family"])
    for k in ("residency", "common", "protect"):
        v[k] = E[k].get(sp[k], sp[k])
    v["iucn"] = E["iucn"].get(sp["iucn"], sp["iucn"])
    v["rlabel"] = E["rarity"].get(str(sp.get("rank", 2)), "Common")
    v["habitat"] = [vocab["habitat"].get(h, h) for h in sp["habitat"]]
    v["where"] = [vocab["where"].get(w, w) for w in sp["where"]]

    fz = t.get("features") or []
    if len(fz) == len(sp["features"]):
        v["features"] = fz
    else:  # 还没翻译的物种，先退到「特征键英文 + 中文正文」
        v["features"] = [{"k": vocab["feature_k"].get(f["k"], f["k"]), "v": f["v"]}
                         for f in sp["features"]]
    for k in ("tagline", "summary", "behavior", "voice", "tip"):
        if t.get(k):
            v[k] = t[k]

    gal = []
    for g in sp.get("gallery") or []:
        gg = dict(g)
        if gg.get("note"):
            gg["note"] = vocab["gallery_note"].get(gg["note"], gg["note"])
        if gg.get("credit"):
            gg["credit"] = clean_credit(gg["credit"])
        gal.append(gg)
    v["gallery"] = gal
    if v.get("audio"):
        au = dict(v["audio"])
        au["credit"] = clean_credit(au.get("credit"))
        v["audio"] = au
    return v


def nm(x):
    """名字渲染：中文走逐字注音（ruby），英文直接输出。"""
    if x.get("is_en"):
        return Markup(escape(x["name"]))
    return ruby(x.get("zh") or x["name"], x.get("py", ""))


# ---------------------------------------------------------------- 听声辨鸟

QUIZ_N = 8              # 一轮几题。8 题大约 2 分钟，刚好看完又没看完。
QUIZ_CLIP = 10          # 每题试听窗口（秒）。10 秒够听出句式，又不至于让人干等。


def _seed(*parts):
    """稳定的整数哈希。

    这里不能用内置 hash()：字符串哈希每个进程的盐都不一样，同一份数据两次
    构建会排出不同的题。自动更新脚本靠「产物有没有 diff」决定要不要提交，
    一旦用了 hash()，build.py 每次跑都能造出 diff，于是每次都提交一次空改动。
    """
    return int(hashlib.md5("|".join(str(p) for p in parts).encode()).hexdigest()[:8], 16)


def _clip(v):
    """一题的播放窗口。返回 (入点, 出点)，单位秒。"""
    au = v.get("audio") or {}
    a = au.get("hero_in")
    b = au.get("hero_out")
    return (a if a is not None else 0, b if b is not None else QUIZ_CLIP)


def build_quiz(views, root, month):
    """生成「听声辨鸟」的题目。

    选题只从有录音的鸟里挑，干扰项优先取 similar —— 这个字段本来就是
    「野外最容易认错的那几只」，拿它当选项，题才是真的难。随便凑三只不同科的
    鸟，人人都会答对，也就没意思了。similar 不够三个时按同一个 group 补。

    难度按「有几个近似的同类」排：近似的越多越难认。前半段用近似的少的，
    后半段留给那些长得像、叫声也像的，题序自然往上走。
    """
    pool = [v for v in views if (v.get("audio") or {}).get("file")]
    by = {v["slug"]: v for v in pool}

    def fam(v):
        """「鹎科 · Pycnonotidae」取中文那半截，同科的鸟外形和习性往往更接近。"""
        return (v.get("family") or "").split("·")[0].strip()

    def peers(v):
        """候补干扰项，由近到远三层：
        1. similar —— 数据里本来就写着「野外最容易认错的那几只」；
        2. 同科 —— similar 不够三个时，同科的通常长得也像；
        3. 同 group —— 还凑不齐就按生态类群补（都是水鸟/都是猛禽）。
        再不够才用全体兜底，正常情况走不到这一步。
        """
        out = []
        for s in (v.get("similar") or []):
            if s in by and s != v["slug"] and s not in out:
                out.append(s)
        for x in pool:
            if fam(x) == fam(v) and x["slug"] != v["slug"] and x["slug"] not in out:
                out.append(x["slug"])
        for x in pool:
            if x["group"] == v["group"] and x["slug"] != v["slug"] and x["slug"] not in out:
                out.append(x["slug"])
        for x in pool:
            if x["slug"] != v["slug"] and x["slug"] not in out:
                out.append(x["slug"])
        return out

    cand = [(v, peers(v)) for v in pool]
    cand = [(v, p) for v, p in cand if len(p) >= 3]

    def n_sim(v):
        """难度指标：有几个「近似的同类」也带了录音。

        不能拿 len(peers) 当难度——那个函数最后会兜底补上全体物种，
        结果每只都是 63，等于没排序。真正决定难不难的是 similar 里有几个
        是可听的：三个近似种都在这儿，光靠耳朵基本分不开。
        """
        return len([s for s in (v.get("similar") or []) if s in by])

    def n_near(v):
        """近亲干扰项有几个（similar ∪ 同科，都要有录音）。

        少于 2 个的题目会变成「鸭子混在鹭里」，一眼就排除掉两个，
        选项再多也只是摆设。这类物种先不进题池。
        """
        near = set(s for s in (v.get("similar") or []) if s in by)
        near |= set(x["slug"] for x in pool
                    if fam(x) == fam(v) and x["slug"] != v["slug"])
        near.discard(v["slug"])
        return len(near)

    # 先只用「近亲够多」的物种；万一某种月份筛得太狠，再放开补满
    strong = [t for t in cand if n_near(t[0]) >= 2]
    if len(strong) >= QUIZ_N * 4:
        cand = strong

    cand.sort(key=lambda t: (n_sim(t[0]), t[0].get("rank", 9), t[0]["slug"]))

    # 按月取一段：题目跟着月份换一批，但同一个月内每次构建完全一致。
    # 三段各取 3/3/2 题，形成「容易 → 中等 → 难」的坡。
    want = [3, 3, QUIZ_N - 6]
    third = max(1, len(cand) // 3)
    bands = [cand[:third], cand[third:third * 2], cand[third * 2:]]
    picked = []

    def group_full(v, cap):
        n = sum(1 for q in picked if q[0]["group"] == v["group"])
        return n >= cap

    for i, (band, need) in enumerate(zip(bands, want)):
        if not band or need <= 0:
            continue
        # 用 _seed 做一次确定性轮转，代替随机打乱
        off = _seed("quiz", month, i) % len(band)
        rot = band[off:] + band[:off]
        for cap in (2, 99):
            for v, p in rot:
                if need <= 0:
                    break
                if any(v["slug"] == q[0]["slug"] for q in picked):
                    continue
                if group_full(v, cap):
                    continue
                picked.append((v, p))
                need -= 1
            if need <= 0:
                break
    # 万一某段没凑够，用剩下的补满
    if len(picked) < QUIZ_N:
        have = {q[0]["slug"] for q in picked}
        for v, p in cand:
            if v["slug"] not in have:
                picked.append((v, p))
                if len(picked) >= QUIZ_N:
                    break

    questions = []
    for v, p in picked:
        cin, cout = _clip(v)
        # 干扰项也带窗口和音频路径：答错后要能当场听见「你选的那只」到底什么声
        opts = []
        for s in p[:3]:
            w = by[s]
            oin, oout = _clip(w)
            opts.append({
                "slug": w["slug"],
                "name": w.get("name") or w["zh"],
                "sci": w.get("sci", ""),
                "href": "bird/" + w["slug"] + ".html#voice",
                "audio": root + "assets/audio/" + ((w.get("audio") or {}).get("file") or ""),
                "in": oin, "out": oout,
            })
        opts.append({
            "slug": v["slug"],
            "name": v.get("name") or v["zh"],
            "sci": v.get("sci", ""),
            "href": "bird/" + v["slug"] + ".html#voice",
            "audio": root + "assets/audio/" + ((v.get("audio") or {}).get("file") or ""),
            "in": cin, "out": cout,
        })
        # 正确答案不能总在第四个
        k = _seed("pos", month, v["slug"]) % len(opts)
        opts[k], opts[-1] = opts[-1], opts[k]
        for o in opts:
            o["right"] = (o["slug"] == v["slug"])
        questions.append({
            "slug": v["slug"],
            "answer": v.get("name") or v["zh"],
            "sci": v.get("sci", ""),
            "audio": root + "assets/audio/" + ((v.get("audio") or {}).get("file") or ""),
            "in": cin, "out": cout,
            "href": "bird/" + v["slug"] + ".html#voice",
            # 答完之后才显示：先让人听，别一上来就把答案写在描述里
            "tip": v.get("tip") or "",
            "voice": v.get("voice") or "",
            "opts": opts,
        })
    return questions


# ---------------------------------------------------------------- 本月鸟况（月度专栏）
#
# 为什么地址是 /monthly/03/ 而不是 /monthly/2026-03/：
# 珠海的鸟按年循环，今年三月的名单和明年三月几乎一样。按月做地址，一年之后
# 同一个页面只是内容微调；按年做地址，每年会凭空多出 12 个内容几乎相同的页面，
# 那才是真正的薄内容。目录固定 12 格，年份只写在页脚的年份里。

MON_LONG = ["", "一月", "二月", "三月", "四月", "五月", "六月",
            "七月", "八月", "九月", "十月", "十一月", "十二月"]
MON_FULL_EN = ["", "January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]


def mon_name(m, lang):
    return MON_FULL_EN[m] if lang == "en" else MON_LONG[m]


def _mon_has(sp, m):
    """这一种鸟在这个月是否在名单上。缺 months 字段的当成全年可见。"""
    mo = sp.get("months")
    if not mo:
        return True
    return m in mo


def month_facts(species, m):
    """一个月的名单：在册 / 整年都在 / 候鸟 / 刚到 / 要走的。

    「刚到」「要走」只算候鸟。留鸟的 months 是 12 个月，前后两个月都成立，
    算进来恒为 0——但万一日后有人给某种留鸟写了 1–11 月，这两栏就会凭空多
    出一堆「刚到」，逻辑上说不通，所以这里显式排除。

    判定「刚到一个月的鸟」用的是「上个月不在名单上」，不是「居留型写着冬候鸟」：
    两者在数据里并不总是一致（比如「留鸟 / 部分越冬」这种混合型），而读者关心的
    是名单变没变，不是分类学。
    """
    pv = 12 if m == 1 else m - 1
    nx = 1 if m == 12 else m + 1
    here = [sp for sp in species if _mon_has(sp, m)]
    year = [sp for sp in here if len(sp.get("months") or []) == 12]
    seas = [sp for sp in here if len(sp.get("months") or []) != 12]
    new = [sp for sp in seas if not _mon_has(sp, pv)]
    gone = [sp for sp in seas if not _mon_has(sp, nx)]
    return dict(here=here, year=year, seas=seas, new=new, gone=gone)


def next_change(species, m):
    """下一次名单会发生变动的月份。给「这个月什么都没变」的月份一句确切的话，
    而不是让人对着两格空白自己猜。找不到（理论上不会）返回 0。"""
    for k in range(1, 13):
        mm = (m - 1 + k) % 12 + 1
        f = month_facts(species, mm)
        if f["new"] or f["gone"]:
            return mm
    return 0


def mon_cover(here, m, prev_m):
    """这个月的封面鸟 + 分享图用哪只。

    优先「本月新到」的：封面换的是月份，不是物种，所以封面鸟最好也换。
    同一个月里再按保护级别、遇见率排——一级优先，然后极常见优先。
    只挑有图的：分享卡片没图等于白做。
    """
    def key(sp):
        prot = 0 if "一级" in (sp.get("protect") or "") else (
            1 if "二级" in (sp.get("protect") or "") else 2)
        arriv = 0 if (len(sp.get("months") or []) != 12 and not _mon_has(sp, prev_m)) else 1
        # 同一级别里选「在本地待得最久」的那只当封面：它更能代表这个月，
        # 也避免一级保护有两三种时，封面永远按汉字编码顺序落到同一只身上。
        return (arriv, prot, sp.get("rank", 9),
                -len(sp.get("months") or []), sp["zh"])

    cand = [sp for sp in here if sp.get("img")]
    if not cand:
        cand = here
    return sorted(cand, key=key)[0] if cand else None


def main():
    species, assets = load()
    slugs = {s["slug"] for s in species}

    # 按遇见率排序：极常见 → 罕见；同等级内按类群、名称稳定排列
    species.sort(key=lambda s: (s.get("rank", 2), GROUP_ORDER.get(s["group"], 9), s["zh"]))
    for i, sp in enumerate(species, 1):
        sp["no"] = "%03d" % i
        sp["rlabel"] = RARITY_LABEL.get(sp.get("rank", 2), "常见")

    from collections import Counter
    rank_counts = Counter(s.get("rank", 2) for s in species)

    for sp in species:
        sp["similar"] = [x for x in sp.get("similar", []) if x in slugs]
        sp["pclass"] = pclass(sp["protect"])

    ui, vocab, sen = load_i18n()
    # 月度专栏的逐月手记：正片内容是它，其余都是数据算出来的。
    mtxt = json.load(open(os.path.join(I18N_DIR, "monthly.json"), encoding="utf-8"))
    zh2en = {s["zh"]: s["en"] for s in species}
    zh2slug = {s["zh"]: s["slug"] for s in species}
    PY = {s["zh"]: s.get("py", "") for s in species}

    env = Environment(
        loader=FileSystemLoader(os.path.join(ROOT, "templates")),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True, lstrip_blocks=True,
    )
    env.globals.update(YEAR=YEAR, CSSV=asset_ver("style.css"), JSV=asset_ver("app.js"),
                       BV=asset_ver("beacon.js"),
                       SBV=asset_ver("supabase-config.js"), BOV=asset_ver("board.js"),
                       SUV=asset_ver("vendor/supabase.js"), VSV=asset_ver("visits.js"),
                       ruby=ruby, nm=nm)

    sb_on = sb_configured()

    clean_dist()
    for d in ("bird", "zh/bird", "assets/img", "assets/audio", "assets/og", "static",
              "board", "zh/board", "visits", "monthly", "zh/monthly"):
        p = os.path.join(DIST, d)
        if not os.path.isdir(p):
            os.makedirs(p)
    # 专栏的 12 期目录（两种语言各一套），每期一个 index.html
    for _sub in ("monthly", "zh/monthly"):
        for _m in range(1, 13):
            p = os.path.join(DIST, _sub, "%02d" % _m)
            if not os.path.isdir(p):
                os.makedirs(p)

    for f in os.listdir(os.path.join(ROOT, "static")):
        src_p = os.path.join(ROOT, "static", f)
        dst_p = os.path.join(DIST, "static", f)
        if os.path.isdir(src_p):          # static/vendor 这类子目录（Supabase SDK）
            shutil.copytree(src_p, dst_p, dirs_exist_ok=True)
        else:
            shutil.copy2(src_p, dst_p)
    for sub in ("img", "audio", "og"):
        src = os.path.join(ROOT, "assets", sub)
        if os.path.isdir(src):
            for f in os.listdir(src):
                if f.startswith("."):
                    continue
                shutil.copy2(os.path.join(src, f), os.path.join(DIST, "assets", sub, f))

    totals = {}
    feed_picks = {}          # {lang: (月份显示值, 当月 12 只)}，供下面生成 RSS
    for lang in LANGS:
        en = lang == "en"
        # 英文是站点默认语言，放在根目录；中文镜像到 /zh/ 下
        sub = "" if en else "zh"
        base = os.path.join(DIST, sub) if sub else DIST
        root_i = "" if en else "../"          # 首页所在层级的资源前缀
        root_d = "../" if en else "../../"    # 详情页所在层级的资源前缀
        pr_i = ""                             # 同语言内的页面链接（首页与 404 都在本语言根目录）
        # RSS 自动发现：要在 <head> 里声明，订阅器才知道有这个源。
        # 两种语言各有一份 feed，所以在这里按语言切换全局变量。
        env.globals["FEED"] = SITE + ("/feed.xml" if en else "/zh/feed.xml")
        T = ui[lang]
        hl = "en" if en else "zh-CN"
        groups = GROUPS_EN if en else GROUPS
        spots_src = SPOTS_EN if en else SPOTS
        ethics = ETHICS_EN if en else ETHICS
        views = [make_view(s, lang, sen, vocab) for s in species]
        by = {v["slug"]: v for v in views}

        counts = {g["id"]: 0 for g in groups}
        for v in views:
            counts[v["group"]] = counts.get(v["group"], 0) + 1
        for g in groups:
            g["count"] = counts.get(g["id"], 0)

        spots = []
        for s in spots_src:
            items = []
            for b in s["birds"]:
                # slug 带上：月度专栏要按「这个点记录过的鸟里有几只本月在」排序，
                # 只有中文名对不上 months 数据。
                if en:
                    items.append({"name": zh2en.get(b, b), "is_en": True,
                                  "slug": zh2slug.get(b)})
                else:
                    items.append({"name": b, "zh": b, "py": PY.get(b, ""),
                                  "is_en": False, "slug": zh2slug.get(b)})
            spots.append(dict(s, bird_items=items))

        common = dict(T=T, hl=hl, lang=lang, total=len(views),
                      GROUPS=groups, SPOTS=spots, ETHICS=ethics,
                      rank_counts=rank_counts, SB=sb_on)

        # ---- 首页 ----
        # 封面鸟每天换：池子里的 8 只都是「鸣声好听 + 图清楚 + 全年可见」的常见种。
        # 静态页渲染的是「今天」那一只（爬虫和禁 JS 的用户看到的就是它），
        # 页面里再带一份候选表，浏览器按本地日期重算一次——
        # 这样既不用每天重新构建，跨过零点也会自动换。
        sp_path = "/species.html" if en else "/zh/species.html"
        sp_canon = page_url(sp_path)

        pool_views = [by[s] for s in HERO_POOL if s in by]
        today_ = today()
        eligible = [v for v in pool_views
                    if today_.month in (v.get("months") or range(1, 13))] or pool_views
        hero = eligible[today_.toordinal() % len(eligible)]

        def hero_entry(v):
            img = v.get("img") or {}
            au = v.get("audio") or {}
            w_in, w_out = HERO_WINDOW
            return {
                "slug": v["slug"],
                "name": v.get("name") or v["zh"],
                "sci": v.get("sci", ""),
                "img": root_i + "assets/img/" + img.get("big", ""),
                "w": img.get("w", 0),
                "h": img.get("h", 0),
                "credit": img.get("credit", ""),
                "license": img.get("license", ""),
                "audio": root_i + "assets/audio/" + au.get("file", ""),
                "in": au.get("hero_in", w_in),
                "out": au.get("hero_out", w_out),
                "months": v.get("months") or list(range(1, 13)),
                "href": pr_i + "bird/" + v["slug"] + ".html#voice",
            }

        hero_json = json.dumps([hero_entry(v) for v in pool_views],
                               ensure_ascii=False, separators=(",", ":"))

        # 首页名录：8 只「全年都在」的常见种 + 4 只「本月才到」的候鸟。
        # 为什么不全按 rank 排：留鸟每个月的 rank 都一样，排出来 12 个月长得完全相同，
        # 「这个月」就成了空话。真正随月变化的是候鸟——11 月是红嘴鸥、白鹡鸰，
        # 7 月换成家燕、噪鹃。这样这块内容每个月都真的不一样，而且都看得到。
        # 注意：v["residency"] 是本地化之后的值（英文页是 "Winter visitor"），
        # 判断候鸟必须回到 species.json 里的中文原文，否则英文页会全部判成留鸟。
        raw_res = {sp["slug"]: (sp.get("residency") or "") for sp in species}

        def is_seasonal(v):
            r = raw_res.get(v["slug"], "")
            return ("候鸟" in r or "过境" in r) and "留鸟" not in r

        order = {v["slug"]: i for i, v in enumerate(views)}
        here = [v for v in views
                if today_.month in (v.get("months") or range(1, 13))]

        picked = [v for v in pool_views if v["slug"] in {x["slug"] for x in here}]
        seasonal = [v for v in here
                    if v["slug"] not in HERO_POOL and is_seasonal(v)]
        seasonal.sort(key=lambda v: (v.get("rank", 9), order[v["slug"]]))
        picked += seasonal[:4]

        if len(picked) < 12:
            chosen = {v["slug"] for v in picked}
            filler = [v for v in here if v["slug"] not in chosen]
            filler.sort(key=lambda v: (v.get("rank", 9), order[v["slug"]]))
            picked += filler[:12 - len(picked)]
        picked = picked[:12]
        n_seasonal = sum(1 for v in picked if is_seasonal(v))
        # 中文用月份数字（「11 月」），英文用月份名（"November"）——和首页标题一致
        feed_picks[lang] = (
            datetime.date(2000, today_.month, 1).strftime("%B") if en else today_.month,
            picked)
        home_canon = SITE + ("/" if en else "/zh/")
        home_jld = jld({
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/",
                 "name": T["brand"], "inLanguage": hl,
                 "description": (T["idx"]["desc"] % len(views))},
                {"@type": "CollectionPage", "@id": home_canon,
                 "url": home_canon, "name": T["idx"]["title"] % len(views),
                 "isPartOf": {"@id": SITE + "/#website"}, "inLanguage": hl},
            ],
        })
        quiz_qs = build_quiz(views, root_i, today_.month)
        html = env.get_template("index.html").render(
            **common, root=root_i, pr=pr_i, hero=hero, nav="home", species=picked,
            hero_pool=Markup(hero_json), hero_day=today_.toordinal(),
            mon=(datetime.date(2000, today_.month, 1).strftime('%B') if en else today_.month),
            n_seasonal=n_seasonal,
            # 首页那块「本月精选」其实就是专栏的引子，给它一条通往当期页的线，
            # 免得手机上（导航链接在 880px 以下被隐藏）只能从页脚找到专栏。
            mon_href=pr_i + "monthly/%02d/" % today_.month,
            # 第一题直接渲染进 HTML：禁 JS 的访客和爬虫也有内容可看，
            # 而且不会先闪一个空面板再被脚本填满。
            quiz=Markup(json.dumps(quiz_qs, ensure_ascii=False, separators=(",", ":"))
                        .replace("</", "<\\/")),
            quiz_first=quiz_qs[0] if quiz_qs else None,
            quiz_n=len(quiz_qs),
            quiz_clip=QUIZ_CLIP,
            hero_in=hero["audio"].get("hero_in", HERO_WINDOW[0]) if hero.get("audio") else 0,
            hero_out=hero["audio"].get("hero_out", HERO_WINDOW[1]) if hero.get("audio") else 0,
            all_total=len(views), species_href=pr_i + "species.html",
            page_title=T["idx"]["title"] % len(views),
            page_desc=T["idx"]["desc"] % len(views),
            canon=SITE + ("/" if en else "/zh/"),
            zh_url=SITE + "/zh/", en_url=SITE + "/",
            alt_url=("../zh/index.html" if en else "../index.html"),
            jsonld=home_jld)
        open(os.path.join(base, "index.html"), "w").write(html)

        # ---- 完整名录（首页瘦身后，65 种搬到这里）----
        idx_jld = jld({
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "url": sp_canon, "name": T["idx"]["index_title"].replace("<em>", "").replace("</em>", ""),
            "inLanguage": hl, "isPartOf": {"@id": SITE + "/#website"},
            "mainEntity": {
                "@type": "ItemList", "numberOfItems": len(views),
                "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": v["name"],
                     "url": page_url("/bird/%s.html" % v["slug"] if en
                                     else "/zh/bird/%s.html" % v["slug"])}
                    for i, v in enumerate(views)],
            },
        })
        html = env.get_template("species.html").render(
            **common, root=root_i, pr=pr_i, nav="species", species=views,
            page_title=(T["idx"]["index_title"].replace("<em>", "").replace("</em>", "")
                        + " · " + T["brand"]),
            page_desc=T["idx"]["desc"] % len(views),
            canon=sp_canon,
            zh_url=page_url("/zh/species.html"), en_url=page_url("/species.html"),
            alt_url=("../zh/species.html" if en else "../species.html"),
            og=DEFAULT_OG, ogw=OG_W, ogh=OG_H, jsonld=idx_jld)
        open(os.path.join(base, "species.html"), "w").write(html)

        # ---- 详情页 ----
        for i, v in enumerate(views):
            prev = views[(i - 1) % len(views)]
            nxt = views[(i + 1) % len(views)]
            sims = [by[x] for x in v["similar"]]
            zh_path = "/zh/bird/%s.html" % v["slug"]
            en_path = "/bird/%s.html" % v["slug"]
            path = en_path if en else zh_path
            title = (T["d"]["title"] % (v["name"], v["sci"]))
            desc = (T["d"]["desc"] % (v["name"], v["sci"], v["tagline"]))
            d_jld = jld({
                "@context": "https://schema.org",
                "@graph": [
                    {"@type": "Taxon", "@id": page_url(path) + "#taxon",
                     "name": v["name"], "scientificName": v["sci"],
                     "alternateName": [v["sci"], v["en"] if en else v["zh"]],
                     "url": page_url(path), "image": v["og_image"],
                     "description": v["tagline"],
                     "isPartOf": {"@id": SITE + "/#website"}},
                    {"@type": "BreadcrumbList", "itemListElement": [
                        {"@type": "ListItem", "position": 1,
                         "name": T["nav"]["species"], "item": sp_canon},
                        {"@type": "ListItem", "position": 2,
                         "name": v["name"], "item": page_url(path)}]},
                ],
            })
            html = env.get_template("detail.html").render(
                **common, sp=v, prev=prev, next=nxt, sims=sims, nav="species",
                root=root_d, pr="../",
                group=next(g for g in groups if g["id"] == v["group"]),
                page_title=title, page_desc=desc,
                canon=page_url(path),
                zh_url=page_url(zh_path),
                en_url=page_url(en_path),
                alt_url=("../../zh/bird/%s.html" % v["slug"]) if en
                        else ("../../bird/%s.html" % v["slug"]),
                jsonld=d_jld)
            open(os.path.join(base, "bird", v["slug"] + ".html"), "w").write(html)

        # ---- 指南页 ----
        gpath = "/guide.html" if en else "/zh/guide.html"
        html = env.get_template("guide_en.html" if en else "guide.html").render(
            **common, root=root_i, pr=pr_i, nav="guide",
            page_title=T["guide"]["title"], page_desc=T["guide"]["desc"],
            canon=page_url(gpath), zh_url=page_url("/zh/guide.html"),
            en_url=page_url("/guide.html"),
            alt_url=("../zh/guide.html" if en else "../guide.html"),
            og=DEFAULT_OG, ogw=OG_W, ogh=OG_H)
        open(os.path.join(base, "guide.html"), "w").write(html)

        # ---- 本月鸟况（月度专栏）：12 期 + 一个索引 ----
        # 这一块和首页「本月精选」的分工：首页回答「今天先认哪 12 只」，
        # 栏目回答「这个月名单变了什么、该去哪个点」。所以这里刻意不放 12 张卡片
        # 的图片墙，而是「变化 / 地点 / 只在此时」三段——同一批数据，不同的问法。
        n12 = {sp["slug"]: len(sp.get("months") or []) == 12 for sp in species}
        mon_facts = {m: month_facts(species, m) for m in range(1, 13)}
        mon_pub = {}                       # {m: 这一期最近一次发布的日期}，供 RSS 用

        def vlist(lst):
            """按 views 的顺序（遇见率→类群→名称）排，中英文一致。"""
            return sorted((by[x["slug"]] for x in lst), key=lambda v: order[v["slug"]])

        # 先算一遍每期的「代表鸟」，索引页要用
        mon_reps = {}
        seen_trios = set()          # 已经用过的三个人名组合，避免两张卡一模一样
        for m in range(1, 13):
            f = mon_facts[m]
            # 预览取「只在此时」的名单，用月份做种子里轮转三个。
            # 不轮转的话 5—8 月的候鸟名单本来就一模一样，四张卡会显示成同样的
            # 三个人名，看着像生成错了——而事实是这四个月真的就是那五只。
            cands = vlist(f["seas"]) or vlist(f["here"])
            # 只在「最容易遇到的前六只」里轮转：池子放到全名单的话，索引卡会随机
            # 落到某只罕见种上，而卡片的用处是让人一眼认得出这页大概讲什么。
            # 从第一位开始取，不打乱：池子按遇见率排过序，前三只就是「这个月最
            # 容易撞见的候鸟」，这正是卡片该说的话。只有和前面的卡撞了才往后挪。
            pool = cands[:6] or cands
            reps = []
            if pool:
                off = 0
                rot = pool[off:] + pool[:off]
                reps = [v["slug"] for v in rot[:3]]
            # 撞上已经出现过的人名组合就往后挪一格。实测 5—8 月的候鸟名单本来就
            # 完全相同，不挪的话四张卡会印着同一行字；池子太小挪不出新组合时
            # 就接受重复——那是数据本身的样子，不是排版出错。
            for _ in range(len(pool)):
                if tuple(reps) not in seen_trios:
                    break
                off = (off + 1) % len(pool)
                rot = pool[off:] + pool[:off]
                reps = [v["slug"] for v in rot[:3]]
            seen_trios.add(tuple(reps))
            for v in vlist(f["here"]):        # 万一不满三个，用整月名单补齐
                if len(reps) >= 3:
                    break
                if v["slug"] not in reps:
                    reps.append(v["slug"])
            mon_reps[m] = reps

        for m in range(1, 13):
            f = mon_facts[m]
            pv = 12 if m == 1 else m - 1
            nx = 1 if m == 12 else m + 1
            mname = mon_name(m, lang)
            seq = vlist(f["seas"])
            year_list = vlist(f["year"])
            # 模板里必须用本地化之后的视图（make_view 的产物），不能用 month_facts
            # 返回的原始 species：原始数据只有中文名，英文页会漏出「黑腹滨鹬」。
            new_list = vlist(f["new"])
            gone_list = vlist(f["gone"])
            cover = mon_cover(f["here"], m, pv)
            cover_v = by.get(cover["slug"]) if cover else None

            # 观鸟点：这个点记录过的鸟里有几只本月在。按这个比例排，
            # 是在提示「哪个点正当时」，不是在给保护区排名。
            hs = {x["slug"] for x in f["here"]}
            spot_rows = []
            for s in spots:
                # 键名不能叫 items：Jinja 里 s.items 会先命中 dict.items 这个方法。
                items = [b for b in s["bird_items"] if b.get("slug")]
                pres = [b for b in items if b["slug"] in hs]
                for b in items:
                    b["here"] = b["slug"] in hs
                spot_rows.append(dict(
                    s, bird_items=items, n_pres=len(pres), n_all=len(items),
                    n_seas=sum(1 for b in pres if not n12[b["slug"]])))
            # 先按「本月能遇到的候鸟数」排，再看「有多少种在册」。
            # 只按在册数排会把居民区公园排到最前面——十二月它 6 只全在，但那 6 只
            # 每个月都在，读者跑一趟什么也没多看到。候鸟多的点才是「这个月」的理由。
            spot_rows.sort(key=lambda s: (-s["n_seas"], -s["n_pres"], s["no"]))

            # 同一格里如果全是同一种居留型（十月刚到的那 12 只全是冬候鸟），
            # 逐条重复写十二遍「冬候鸟」是噪音——升到标题旁写一次。
            def _res(lst):
                return sorted({by[x["slug"]]["residency"] for x in lst})

            f["new_res"] = _res(f["new"])
            f["gone_res"] = _res(f["gone"])

            nd = next_change(species, m)
            settled = "" if (f["new"] or f["gone"]) else (
                T["mon"]["settled"] % mon_name(nd or m, lang))

            zh_path = "/zh/monthly/%02d/" % m
            en_path = "/monthly/%02d/" % m
            path = en_path if en else zh_path
            desc = T["mon"]["desc"] % (mname, len(f["here"]), len(f["seas"]))
            og = cover_v["og_image"] if cover_v else DEFAULT_OG
            # 这一期最近一次真正「发布」的日期：本月及以前的月份算今年，
            # 还没到的月份算去年。RSS 的 pubDate 必须是一个过去的时间。
            yr = today_.year if m <= today_.month else today_.year - 1
            mon_pub[m] = datetime.date(yr, m, 1)

            m_jld = jld({
                "@context": "https://schema.org",
                "@graph": [
                    {"@type": "Article", "@id": page_url(path) + "#article",
                     "headline": ("What's about in %s" % mname) if en
                                 else ("%s的珠海鸟况" % mname),
                     "description": desc, "url": page_url(path),
                     "image": og, "inLanguage": hl,
                     "datePublished": mon_pub[m].isoformat(),
                     "dateModified": mon_pub[m].isoformat(),
                     "isPartOf": {"@id": SITE + "/#website"},
                     "publisher": {"@type": "Organization", "name": T["brand"],
                                   "url": SITE + "/"},
                     "about": [{"@type": "Taxon", "name": v["name"],
                                "scientificName": v["sci"],
                                "url": page_url("/bird/%s.html" % v["slug"] if en
                                                else "/zh/bird/%s.html" % v["slug"])}
                               for v in seq[:12]]},
                    {"@type": "BreadcrumbList", "itemListElement": [
                        {"@type": "ListItem", "position": 1,
                         "name": T["brand"], "item": SITE + ("/" if en else "/zh/")},
                        {"@type": "ListItem", "position": 2,
                         "name": T["mon"]["index_h1"].replace("<em>", "").replace("</em>", ""),
                         "item": SITE + ("/monthly/" if en else "/zh/monthly/")},
                        {"@type": "ListItem", "position": 3,
                         "name": mname, "item": page_url(path)}]},
                ],
            })

            # 资源前缀不能复用 root_d：那一套是给 /zh/bird/x.html（两层）用的，
            # 专栏每期在 /zh/monthly/09/ 是三层，往上要退三级才到站点根。
            m_root = "../../" if en else "../../../"
            html = env.get_template("monthly.html").render(
                **common, root=m_root, pr="../../", nav="monthly",
                mon=m, mon_name=mname,
                text=mtxt[lang][str(m)],
                f=f, seq=seq, year_list=year_list, settled=settled,
                new_list=new_list, gone_list=gone_list,
                n_here=len(f["here"]), n_year=len(f["year"]), n_seas=len(f["seas"]),
                spots=spot_rows, cover=cover_v,
                prev_m=pv, next_m=nx,
                prev_name=mon_name(pv, lang), next_name=mon_name(nx, lang),
                page_title=T["mon"]["title"] % mname, page_desc=desc,
                canon=page_url(path),
                zh_url=page_url(zh_path), en_url=page_url(en_path),
                alt_url=("../../zh/monthly/%02d/index.html" % m) if en
                        else ("../../../monthly/%02d/index.html" % m),
                og=og, ogw=OG_W, ogh=OG_H, jsonld=m_jld,
                feed=SITE + ("/monthly/feed.xml" if en else "/zh/monthly/feed.xml"),
                feed_title=T["mon"]["feed_title"])
            open(os.path.join(base, "monthly", "%02d" % m, "index.html"), "w").write(html)

        # ---- 本月鸟况 · 索引 ----
        mon_cards = []
        for m in range(1, 13):
            f = mon_facts[m]
            mon_cards.append(dict(
                mon=m, name=mon_name(m, lang), href="%02d/" % m,
                n_here=len(f["here"]), n_seas=len(f["seas"]),
                reps=[by[s] for s in mon_reps[m]],
                cur=(m == today_.month)))
        mpath = "/monthly/" if en else "/zh/monthly/"
        idx_jld2 = jld({
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "url": page_url(mpath),
            "name": T["mon"]["index_title"].split("|")[0].strip(),
            "description": T["mon"]["index_desc"], "inLanguage": hl,
            "isPartOf": {"@id": SITE + "/#website"},
            "hasPart": [{"@type": "Article", "name": c["name"],
                         "url": page_url(mpath + "%02d/" % c["mon"])}
                        for c in mon_cards],
        })
        # 索引页在 /monthly/（英文两层）与 /zh/monthly/（中文两层），
        # 资源前缀两种语言都是往上两级。
        html = env.get_template("monthly_index.html").render(
            # pr 不能用 pr_i（那是首页与 404 用的空串，只在自己那一层才对）：
            # 索引页比语言根目录深一层，两种语言都要退一级。
            **common, root="../../" if not en else "../", pr="../", nav="monthly",
            cards=mon_cards,
            page_title=T["mon"]["index_title"], page_desc=T["mon"]["index_desc"],
            canon=page_url(mpath),
            zh_url=page_url("/zh/monthly/"), en_url=page_url("/monthly/"),
            alt_url=("../zh/monthly/index.html" if en else "../../monthly/index.html"),
            og=DEFAULT_OG, ogw=OG_W, ogh=OG_H, jsonld=idx_jld2,
            feed=SITE + ("/monthly/feed.xml" if en else "/zh/monthly/feed.xml"),
            feed_title=T["mon"]["feed_title"])
        open(os.path.join(base, "monthly", "index.html"), "w").write(html)

        # ---- 专栏 RSS：一期一条，pubDate 用该月最近一次发布的 1 日 ----
        items = []
        for m in range(12, 0, -1):
            f = mon_facts[m]
            # 逆序写进 items 会被 feed 读者当成时间倒序，但 pubDate 只跟月份走，
            # 所以这里按日期从新到旧排一次，保证订阅器里顺序正常。
            items.append((mon_pub[m], m, f))
        items.sort(key=lambda t: t[0], reverse=True)
        xml_items = []
        for pub, m, f in items:
            mname = mon_name(m, lang)
            url = page_url(mpath + "%02d/" % m)
            cov = next((x for x in (by[s] for s in mon_reps[m]) if x), None)
            body = mtxt[lang][str(m)]
            xml_items.append(
                "  <item>\n"
                "    <title>%s</title>\n"
                "    <link>%s</link>\n"
                "    <guid isPermaLink=\"true\">%s</guid>\n"
                "    <pubDate>%s</pubDate>\n"
                "    <description>%s</description>\n"
                "  </item>" % (
                    _x("%s · %s" % (mname, T["mon"]["flow_h"])), url, url,
                    _rfc822(pub), _x(body)))
        feed = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            "<channel>\n"
            "  <title>%s</title>\n"
            "  <link>%s</link>\n"
            "  <description>%s</description>\n"
            "  <language>%s</language>\n"
            "  <atom:link href=\"%s\" rel=\"self\" type=\"application/rss+xml\"/>\n"
            "%s\n"
            "</channel>\n"
            "</rss>\n" % (
                _x(T["mon"]["index_title"]), page_url(mpath),
                _x(T["mon"]["index_desc"]), hl,
                SITE + ("/monthly/feed.xml" if en else "/zh/monthly/feed.xml"),
                "\n".join(xml_items)))
        open(os.path.join(base, "monthly", "feed.xml"), "w").write(feed)

        # ---- 留言板 ----
        bpath = "/board/" if en else "/zh/board/"
        html = env.get_template("board.html").render(
            **common, root=root_d, pr="../", nav="board",
            page_title="%s · %s" % (T["board"]["h1"], T["brand"]),
            page_desc=T["board"]["lede"],
            canon=SITE + bpath,
            zh_url=SITE + "/zh/board/", en_url=SITE + "/board/",
            alt_url=("../zh/board/index.html" if en else "../../board/index.html"),
            og=DEFAULT_OG, ogw=OG_W, ogh=OG_H)
        open(os.path.join(base, "board", "index.html"), "w").write(html)

        # ---- 404 ----
        html = env.get_template("404.html").render(
            **common, root=root_i, nav="", page_title=T["e"]["title"], page_desc=T["e"]["desc"],
            pr=pr_i, canon="", zh_url="", en_url="",
            picks=views[:6],
            alt_url=("../zh/index.html" if en else "../index.html"))
        open(os.path.join(base, "404.html"), "w").write(html)
        totals[lang] = len(views)

    # ---- 访客看板（站长专用：noindex、不进导航与 sitemap、robots 屏蔽）----
    Tzh = ui["zh"]
    birds_map = {s["slug"]: s["zh"] for s in species}
    html = env.get_template("visits.html").render(
        T=Tzh, hl="zh-CN", lang="zh", nav="", total=totals["zh"], SB=sb_on,
        root="../", pr="../zh/", alt_url="/zh/",
        GROUPS=GROUPS, SPOTS=SPOTS, ETHICS=ETHICS, rank_counts=rank_counts,
        BIRDS_JSON=json.dumps(birds_map, ensure_ascii=False).replace("</", "<\\/"))
    open(os.path.join(DIST, "visits", "index.html"), "w").write(html)

    # ---- robots / sitemap ----
    open(os.path.join(DIST, "robots.txt"), "w").write(
        # 不在 robots 里写 /visits/：那等于把路径告诉所有人；靠口令 + noindex 就够
        # 两条 Sitemap 都写：索引是新的入口，扁平那份留在原处不动。
        # robots.txt 允许多条 Sitemap，Google 会自己去重，不会因此抓两遍。
        "User-agent: *\nDisallow: /admin/\nDisallow: /api/\nAllow: /\n"
        "Sitemap: %s/sitemap-index.xml\n"
        "Sitemap: %s/sitemap.xml\n" % (SITE, SITE))
    open(os.path.join(DIST, INDEXNOW_KEY + ".txt"), "w").write(INDEXNOW_KEY + "\n")

    # ---- 缓存策略 ----
    # 静态资源都带 ?v=<内容哈希>，文件名没变时内容一定没变，可以放心永久缓存。
    # 图片和音频同理（文件名即内容），给 7 天足够回访时不重复下载。
    # HTML 不写规则：默认 max-age=0 是对的，页面要跟着日期变。
    open(os.path.join(DIST, "_headers"), "w").write(
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n"
        "\n"
        "/static/*\n"
        "  Cache-Control: public, max-age=31536000, immutable\n"
        "\n"
        "/assets/img/*\n"
        "  Cache-Control: public, max-age=604800\n"
        "\n"
        "/assets/audio/*\n"
        "  Cache-Control: public, max-age=604800\n")
    pairs = [("/zh/", "/"), ("/zh/species.html", "/species.html"),
             ("/zh/guide.html", "/guide.html"),
             # 目录型地址原样写（不带 .html），page_url 不会动它
             ("/zh/monthly/", "/monthly/")]
    if sb_on:
        pairs.append(("/zh/board/", "/board/"))
    pairs += [("/zh/monthly/%02d/" % m, "/monthly/%02d/" % m) for m in range(1, 13)]
    pairs += [("/zh/bird/%s.html" % s["slug"], "/bird/%s.html" % s["slug"]) for s in species]
    # sitemap 里每条 URL 只写 <loc>，别的一概不写。
    #
    # 原来这里挂了 414 个 <xhtml:link rel="alternate" hreflang>。那套写法按
    # sitemaps.org 规范是合法的，我也逐项验过：XML 严格解析通过、gzip 与 brotli
    # 解压后与原文逐字节一致、Content-Type 是 application/xml、状态码 200 无重定向、
    # 138 条地址域名全部落在本属性内、无空值无重复。可是 Google Search Console
    # 连着几天报 "Sitemap could not be read"，Discovered pages 恒为 0。
    # 三个站里只有这一个站的 sitemap 带 <xhtml:link>，另外两个不带——嫌疑只能落在它身上。
    #
    # 而 hreflang 其实一点没少：_macros.html 里每页 <head> 都输出了 zh-CN / en /
    # x-default 三行 <link rel="alternate">，Google 官方也更推荐用 HTML 声明，
    # sitemap 这套是给几万页的大站省抓取预算用的，本站 138 条用不上。
    # 所以直接删。一个元素都不多留，就少一个能被解析器挑剔的地方。
    #
    # <changefreq> 也一起去掉：Google 公开说明过会忽略它，留着只是噪音。
    # <lastmod> 不加：全站每次构建都会变，写构建时间等于告诉 Google「每天全站都更新」，
    # 这种不可信的 lastmod 反而会被整体降权。
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for zh_p, en_p in pairs:
        for p in (zh_p, en_p):
            sm.append("  <url>")
            sm.append("    <loc>%s</loc>" % page_url(p))
            sm.append("  </url>")
    sm.append("</urlset>")
    open(os.path.join(DIST, "sitemap.xml"), "w").write("\n".join(sm))

    # 再写一个 sitemap 索引，路径 /sitemap-index.xml。
    #
    # 它指向上面那份 sitemap.xml，本身不含任何 URL。看着像是多绕了一道，但要绕的
    # 理由很具体：GSC 对 /sitemap.xml 这一条记录卡在 "Sitemap could not be read"，
    # 反复重新提交也不改状态——很可能是这条路径上存着一份早期的失败结果，而 GSC
    # 的站点地图记录是按「提交的地址」缓存的，删不掉也刷不新（那一行的 ⋮ 里
    # 没有 Remove sitemap，只有灰掉的 See page indexing）。
    # 换一个从没被记录过的地址，等于从零开始建一条干净记录。
    #
    # 为什么是「索引」而不是「再抄一份 urlset」：索引是 sitemaps.org 里就有的正规结构，
    # 名字和内容对得上，将来物种多到要按语言拆成两份，直接在这里加一条 <sitemap> 就行，
    # 不用再改路径。而且索引比 urlset 简单得多——只有一个 <loc>，能被挑剔的地方更少。
    smi = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
           "  <sitemap>",
           "    <loc>%s/sitemap.xml</loc>" % SITE,
           "  </sitemap>",
           "</sitemapindex>"]
    open(os.path.join(DIST, "sitemap-index.xml"), "w").write("\n".join(smi))

    # 旧地址（英文曾在 /en/ 下）永久跳转到新位置
    open(os.path.join(DIST, "_redirects"), "w").write(
        "/en/*  /:splat  301\n"
        "/en    /        301\n"
        "/admin/*  /visits/  301\n"
        "/admin    /visits/  301\n"
        "/zh/visits/*  /visits/  301\n"
        "/zh/visits    /visits/  301\n")

    # ---- RSS ----
    # 这条站没有「文章」，唯一真正每月发生的事就是「这个月先认这 12 种」。
    # 所以一期 = 当月这 12 种，pubDate 用当月 1 日，guid 里带月份：
    # 订阅者每月收到一次，点进去是具体的物种页，而不是回到主页。
    for lang, (mon_label, picks_) in feed_picks.items():
        sub = [] if lang == "en" else ["zh"]
        pub_day = datetime.date(today_.year, today_.month, 1)
        items = []
        for v in picks_:
            sp_ = next((x for x in species if x["slug"] == v["slug"]), {})
            name = v.get("name") or v["zh"]
            path = ("/bird/%s.html" % v["slug"]) if lang == "en" \
                else ("/zh/bird/%s.html" % v["slug"])
            url = page_url(path)
            desc = sp_.get("tagline") or sp_.get("summary") or ""
            items.append(
                "  <item>\n"
                "    <title>%s</title>\n"
                "    <link>%s</link>\n"
                "    <guid isPermaLink=\"false\">%s#%s</guid>\n"
                "    <pubDate>%s</pubDate>\n"
                "    <description>%s</description>\n"
                "  </item>" % (
                    _x(name), url, url, pub_day.strftime("%Y-%m"), _rfc822(pub_day),
                    _x(desc)))
        home = page_url("/" if lang == "en" else "/zh/")
        feed = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
            "<channel>\n"
            "  <title>%s</title>\n"
            "  <link>%s</link>\n"
            "  <description>%s</description>\n"
            "  <language>%s</language>\n"
            "  <atom:link href=\"%s\" rel=\"self\" type=\"application/rss+xml\"/>\n"
            "%s\n"
            "</channel>\n"
            "</rss>\n" % (
                _x("珠海观鸟图鉴 · 月度名录" if lang != "en"
                     else "Zhuhai Birds · Monthly Shortlist"),
                home,
                _x("每月 1 日更新：这个月在珠海最容易见到的 12 种鸟。" if lang != "en"
                     else "Updated monthly: the twelve birds you are most likely to see in Zhuhai right now."),
                "zh-CN" if lang != "en" else "en",
                SITE + ("/feed.xml" if lang == "en" else "/zh/feed.xml"),
                "\n".join(items)))
        open(os.path.join(DIST, *sub, "feed.xml"), "w").write(feed)

    n_img = sum(1 for s in species if s["img"])
    n_aud = sum(1 for s in species if s["audio"])
    print("生成完成：%d 个物种 × %d 种语言，%d 图片，%d 音频" % (len(species), len(LANGS), n_img, n_aud))
    print("留言板：%s" % ("已接通 Supabase，导航已显示入口" if sb_on
                        else "未配置 —— 填 static/supabase-config.js 后入口才出现"))
    missing = [s["zh"] for s in species if s["slug"] not in sen]
    if missing:
        print("待翻译（%d）：%s" % (len(missing), "、".join(missing)))
    if n_img < len(species):
        print("缺图：", [s["zh"] for s in species if not s["img"]])
    if n_aud < len(species):
        print("缺音频：", [s["zh"] for s in species if not s["audio"]])


if __name__ == "__main__":
    main()
