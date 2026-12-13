# -*- coding: utf-8 -*-
"""CN_CHAR ゲート: 生成記事への中国語（簡体字等 JIS 圏外）文字混入検出。

AllusionistWiki 恒久監査基準: 日本語記事に 的・实・网・时・长・门・话・语・们・这 等の
JIS 圏外／簡体字が混入したら不合格（引用「」内は原文逐語なので除外してよいが、
生成本文に出たら drop）。
"""
import re

# 頻出簡体字／日本漢字として成立しない形（JIS X 0208 に無い或いは日本で使われない形）
CN_CHARS = set(
    "实网长们说话语这来对让从马书见观记讲难灭显变认产问间维网页击术树战运进签简历"
    "录录尽与习乡义乐习乱争亚亏亿伞传伤伞体闪岛饭馆驶骂烧烂爱牺党严历历宪"
    "阶图圈园团帅师帐帐币厂广庆庐库应庙废异弃弹当录彻凤链举旧时尽层属岁岁"
    "师帐币厂广庆庐库应庙废异弃弹当录彻凤链举旧时尽层属岁显变认产问间维网页"
    "击术树战运进签简历录尽与习乡义乐乱争亚亏亿伞传伤体闪岛饭馆驶骂烧烂爱牺党严宪"
    "阶图圈园团帅师张帐币厂广庆庐库应庙废异弃弹当录彻凤链举旧时尽层属岁显变"
)
# 「的」は日本語でも使う（的・まと）が、記事本文での中国語的用法は混入の兆候。別扱いで warn のみ。
WARN_CHARS = set("的")




# 2026-11-22 常時監査で追加: 監査定義（cp932=JIS X0208 で round-trip しない CJK 文字）を
# ゲート本体にも適用する。簡体字 种/类/侧/现/记述投稿系の語が CN_CHARS 漏れで通過していたため、
# レガシー CN_CHARS は下位集合として保持し、判定は cp932 round-trip 基準＋日本共用字ホワイトリストにする。
JP_SHARED = set("的了叶马乌风飞书东车" + "〜々〇㈱№℃°§±×÷∮∴∽≒≡≠≤≥←↑→↓⇒⇔∀∃∠⊥⌒∂∇≦≧≪≫"
                "㈤㈥㈦㈧㈩①②③④⑤⑥⑦⑧⑨⑩ⅰⅱⅲⅳⅴ"
                "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩαβγδεζηθικλμνξοπρστυφχψω"
                "ＡＢＣＤ" + "─│┌┐└┘├┤┬┼┴┬" + "▓★☆◎○●◆◇□■▲△▽"
                "ー‐–―‐―〜" + "㍿㎡" + "＿" + "〔〕［］｛｝" + "！？＂＃＄％＆（）＊＋，－．／：；＜＝＞￥"
                "°℃ÅΩµ" + "♪☞☟✕✖" + "™™")

def _non_jis(ch: str) -> bool:
    o = ord(ch)
    if o < 0x2E80:
        return False
    if ch in JP_SHARED or ch in "「」『』・、。":
        return False
    try:
        return ch.encode("cp932").decode("cp932") != ch
    except Exception:
        return True



# 簡体字候補（常用）→ cp932(JIS X0208) でround-trip しないものだけを CN_STRICT にする。
# JIS に在る日本共用字（体・旧・与・乱・争・党・当・圈・属・厂・尽 等）は自動で除外される。
_CANDIDATES = """
万与丽义乐习书买乱争于亚产亲亵斋稳卖艺术杀赵陕触尘层击码吨砖巫亩盖盗众长门闭闻问阶阵险损
铸铁银针钟钢钩顾贱视览觉顶敌断隐显苏药护报抬杯杰构板机栋栏标槽枪样梦检楼概欢歼毁氢氧族炼
亲巩币冈册廉壤晓么仪们优会伞伟传伤佣伦价坏块坚坛坟坠垄娃宁宝实宠审宪宫寻导属岛币帅师帘帐
帮并广庄庆庐应庙废厅历严疗员侣脑肿脚脸许论设访证评识诉译词试话询语请读课谁谈谢让训议讯记
讲运远过还边热灭独狮猪猎献环现珠宝蚕饰绝继纪纯纳纱纲纷纸纹线练组细终绍经结给络统绣续综绿缓
缩网罗职联聪肃肠肤肾肿脑脚脸艺艾节芯坠垄庙废护报抬杯杰构板机栋栏标槽枪样梦检楼概欢歼毁氢氧
类种变观规视亲近违运远过还连进运违迁逊迹园圆电击钉针钟钢钩银铁顾贱视览觉触词诉译试话询语
请读课谁谈谢宾费贺贾资赏赐赠赢赵赶趋跃跄践蹲车轨转轮轻载较辅辆辈辉辞农连迟远违遗运这进
远违运麦产苏码砖砚硕确碍礼秃私秋种积稳秽穷窍立竖竞笔简补装侧顶锐偿倾椭楼标栏桩槽梁榜脑
临举渐浊测济浏洁洪涝洞津活派流浅浆浊济洋浏涤涨渐滚滤澜灭灯灵灾烂炉烦烧烨烂烀炼热爱牵牺
特狮猎猪猫献玛珑玲珠玻瓶瓷甘甚生用电界监灭盆盈盗睁眯灭省真实瞩类纷纸线练组细终绍经结给
络统绣续综绿缓缩网罗羊议讯记讲让训议质赚赛赢赶起超越跃跄践蹲车轨转轮轻载较辅辆辈辉
"""
def _mk_strict():
    s = set()
    for ch in "".join(_CANDIDATES.split()):
        if _non_jis(ch):
            s.add(ch)
    for o in range(0x3400, 0x4DC0):   # CJK ext-A は日本語表記に通常使わない
        s.add(chr(o))
    for o in range(0xF900, 0xFB00):   # 互換表意文字
        s.add(chr(o))
    for o in range(0x20000, 0x30000): # CJK ext-B 以降
        s.add(chr(o))
    return s
_CN_STRICT = _mk_strict()

def find_cn(text: str, allow_in_quotes: bool = True):
    """(cn_hits, warn_hits) を返す。allow_in_quotes=True なら「…」内の命中は除外。"""
    scan = text
    if allow_in_quotes:
        scan = re.sub(r"「[^」]*」", lambda m: "".join(ch if ch.isascii() else " " for ch in m.group(0)), scan)
        scan = re.sub(r"『[^』]*』", lambda m: "".join(ch if ch.isascii() else " " for ch in m.group(0)), scan)
    hits = [ch for ch in scan if ch in _CN_STRICT]
    rare = [ch for ch in scan if _non_jis(ch) and ch not in _CN_STRICT]
    warn = [ch for ch in scan if ch in WARN_CHARS]
    return hits, warn


def is_cn_free(text: str) -> bool:
    hits, _ = find_cn(text)
    return len(hits) == 0


# 恒久正規化: 簡体字→日本語標準字体変換マップ（生成記事の混入を落さず直して保つ）。
CN2JP = {
    "种": "種", "实": "実", "类": "類", "记": "記", "载": "載", "网": "網",
    "长": "長", "门": "門", "话": "話", "语": "語", "们": "們", "这": "這",
    "说": "説", "对": "対", "让": "譲", "从": "従", "马": "馬", "书": "書",
    "见": "見", "观": "観", "讲": "講", "难": "難", "灭": "滅", "显": "顕",
    "变": "変", "认": "認", "产": "産", "问": "問", "间": "間", "维": "維",
    "页": "頁", "击": "撃", "术": "術", "树": "樹", "战": "戦", "运": "運",
    "进": "進", "签": "簽", "简": "簡", "历": "歴", "录": "録", "习": "習",
    "乡": "郷", "义": "義", "乐": "楽", "亚": "亜", "亿": "億", "伞": "傘",
    "伤": "傷", "闪": "閃", "岛": "島", "饭": "飯", "馆": "館", "骂": "罵",
    "烧": "焼", "烂": "爛", "爱": "愛", "牺": "犠", "严": "厳", "宪": "憲",
    "阶": "階", "图": "図", "圈": "圏", "园": "園", "团": "団", "帅": "帥",
    "师": "師", "帐": "帳", "币": "幣", "厂": "廠", "广": "広", "庆": "慶",
    "庐": "廬", "库": "庫", "应": "応", "庙": "廟", "废": "廃", "异": "異",
    "弃": "棄", "弹": "弾", "彻": "徹", "凤": "鳳", "链": "鏈", "举": "挙",
    "时": "時", "层": "層", "岁": "歳", "苏": "蘇", "亏": "虧", "术": "術",
}


def jp_fix(text: str, drop_nonjis: bool = True) -> str:
    """CN 混入を日本語標準字体へ置換し、地図外の JIS 圏外文字は除去する。

    drop_nonjis=False（verbatim 層用・恒久 2026-12-14）: 除去分岐を走らせず
    CN2JP 置換のみ行う。full/・old/・units/ の原文逐語層で 踟蹰→踟 のような
    正規日本語グリフ欠損を起こさないための層別化。
    """
    out = []
    for ch in text:
        if ch in CN2JP:
            out.append(CN2JP[ch])
        elif (drop_nonjis and _non_jis(ch) and not ch.isascii()
              and ch not in JP_SHARED and ch not in "「」『』・、。ー"):
            continue  # 変換先のない JIS 圏外文字は落ちる（prose 層のみ）
        else:
            out.append(ch)
    return "".join(out)


if __name__ == "__main__":
    import sys
    for path in sys.argv[1:]:
        t = open(path, encoding="utf-8", errors="replace").read()
        h, w = find_cn(t)
        print(path, "CN_hits:", len(h), "".join(sorted(set(h)))[:40], "warn:", len(w))
