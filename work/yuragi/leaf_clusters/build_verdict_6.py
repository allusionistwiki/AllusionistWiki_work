# -*- coding: utf-8 -*-
import json, re, collections, sys

BASE = r"C:/Users/d5dx/Downloads/Code/AllusionistWiki_work/work/yuragi"
SHEETS = [f"{BASE}/leaf_clusters/split_sheet_{i}.md" for i in (6,7,8,9)]

# ---- parse sheets ----
rows = []  # (leaf, page) in sheet order
cur = None
for fp in SHEETS:
    with open(fp, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            m = re.match(r"^## 葉: (\S+?) \(全体", line)
            if m:
                cur = m.group(1); continue
            if line.startswith("- 裁定書式:"):
                continue
            if line.startswith("- ") and cur:
                m2 = re.match(r"^- ([^:]+): ", line)
                if m2:
                    rows.append((cur, m2.group(1).strip()))

per_leaf = collections.Counter(l for l,_ in rows)
print("rows parsed:", len(rows))
for l,c in per_leaf.items(): print(" ", l, c)

# ---- system map leaf->count ----
with open(f"{BASE}/system_index/system_map.json", encoding="utf-8") as f:
    smap = json.load(f)
leaf_count = collections.Counter(smap.values())

# ---- group assignments: (leaf, page) -> new_leaf ----
G = {}
def add(leaf, name, pages):
    for p in pages:
        G[(leaf, p)] = name

L1 = "物語・文学/キュトス世界/二つの遺作"
add(L1, "遺作前編群", ["二つの遺作_前編_2","二つの遺作_前編_3","二つの遺作_前編_4","二つの遺作_前編_5","二つの遺作_前編_7"])
add(L1, "遺作後編群", ["二つの遺作_8","二つの遺作_9","二つの遺作_後編","二つの遺作_後編_2","二つの遺作_後編_3","二つの遺作_後編_4","二つの遺作_後編_5","二つの遺作_後編_7"])

L2 = "物語・文学/キュトス世界/遺された紀憶"
add(L2, "紀憶湖辺篇群", ["遺された紀憶_2","遺された紀憶_13","遺された紀憶_14","遺された紀憶_15","遺された紀憶_16","遺された紀憶_17","遺された紀憶_19","遺された紀憶_20"])
add(L2, "紀憶星見塔群", ["遺された紀憶_21","遺された紀憶_22","遺された紀憶_23","遺された紀憶_24","遺された紀憶_25","遺された紀憶_26","遺された紀憶_27","遺された紀憶_28","遺された紀憶_3","遺された紀憶_5","遺された紀憶_6"])
add(L2, "紀憶フィランソフィア群", ["遺された紀憶_7","遺された紀憶_8","遺された紀憶_9","遺された紀憶_10","遺された紀憶_11","遺された紀憶_12"])

L3 = "物語・文学/現代系/短編・詩・断章群"
add(L3, "作中媒体作品群", ["ふゆつきのりゅう","ゆらぎ魔法マジカルプリティ","アルシャマ_マレタ","機動戦艦アルセス","神は、取材のためお休みです(ノットエターナル)","ゆらぎ魔法マジカルプリティ第3333話予告","アルセス(おまるの逸話)"])
add(L3, "私立ゆらぎ学園群", ["カタンたちの会話(ゆらぎ学園編)","コルセスカとフォグラントの会話"])
add(L3, "魔法少女きゆら群", ["VRきゆら学園の目的と崩壊","きゆらファイル_no_021"])
add(L3, "おねえちゃんものがたり", ["おねえちゃんのお弁当","しょうげきのじじつです。"])
add(L3, "詩歌断章群", ["ぐずぐずフワフワなマロゾロンド","せかいのスパム(引用された詩的断片)","キスが僕たちを狂わせる","無き子の葬式"])
add(L3, "探偵小説群", ["とある探偵の話","アークベルモンド探偵社の使命"])
add(L3, "実況創作群", ["nouseの物語","うん_そうする_どうだい_この仕事をやってみる気になったかい","どすこい挫折","カブのヴィジョン","カヨ少年の冒険"])
add(L3, "日常食生活群", ["お腹すいた、ちょっとで良いから食べさせて〜","ここには誰もいません","ゆらぎ食堂の落胆","カラオケでの惨状と人生の迷い","クマさんの食事","クラブでの黒服仕事とVIPルーム"])
add(L3, "幻想短編群", ["1と2の物語(日傘と幻影)","いざ行かんサーベルよ!今宵のお主は血に飢えておる!たぶん!","しんしんと雪が降る","アチェリッド学園女子寮第七号棟","カオリ(コピペ小説)","キリ番"])
add(L3, "奇想創作群", ["2016年日本_情報機関リレー小説の設定資料","みんなで貧乏になろう作戦","アスファルトが立ち上がる話"])

L4 = "種族・生物/キュトス世界/獣人"
add(L4, "獣頭人集落群", ["イタチの頭をした者たち","熊の頭をした者たち","狐人間"])
add(L4, "猫縁生物群", ["熊猫","猫熊(パンダ)","猫の縄"])
add(L4, "兎系種族群", ["ウサギ","大葉ウサギ","猫兎"])
add(L4, "諸部族群", ["アンデルカルラ人","カフラ族","ガセラ族","ガヤール族","泡良の民"])
add(L4, "ガンド諸族", ["ガンド人","ガンド民族"])
add(L4, "魔物獣群", ["オーク","オーシャット","ガース"])
add(L4, "固有生物群", ["ガマダイタ","カオウモ","九蘭輝人"])

L5 = "組織・勢力/キュトス世界/北方諸国連合"
add(L5, "諸宗教勢力群", ["ポニー教会","ポルポフォン教","マハ=ディヤルニ信仰","マレタ教","マロゾンド教","ラナ教医師団","ラーズ_ア_ナイン(中部ルザナイ教)","ルザナイ","ルズ_アナイ_アナィ(北部ルザナイ教)"])
add(L5, "国家王朝群", ["ボルドザール王国","ボーステンタクス","ムサド帝国","ムサド王朝","千年帝国","千年王朝","北方諸侯による連合帝国","北方諸国による連合帝国","リュムヂレィイ","南方のトゥルサ","単眼巨人族の王国"])
add(L5, "戦士軍勢群", ["ホーマルハウトの七魔性","メクセオールの四十四勇士","ユンダリャー戦士団","先制派","先陣部隊","勅許軍","公察"])
add(L5, "諸組織体群", ["ポニー出版","ムーズルーン","劇団マレナカッタ","医学狂団","協会","列強企業複合体","友民党","ラーカルの兄弟のメンバー","兎共同体"])
add(L5, "南東脅威群", ["南東からの脅威の眷属","南東脅威"])
add(L5, "学派法制群", ["原人学派","劣性遺伝子廃絶法"])

L6 = "魔術・科学の仕組み/キュトス世界/魔術体系"
add(L6, "術派体系群", ["ゲヘナの魔術","バルサ派の氷炎術","幻実系魔術","元素魔術","剣技魔術","九仙流","魔術"])
add(L6, "魔法設定群", ["コネクション魔法の設定解説","三半規管をビクビクさせる魔術","究極魔法","治癒と賦活","知覚の術","女の子だけが使える秘密の魔法"])
add(L6, "付箋紙魔術群", ["スティッキーノーツマジック","付箋紙魔術(スティッキーノーツマジック)"])
add(L6, "詠唱技法群", ["マリアン式分割詠唱","二重唱(デュエット)"])
add(L6, "技法装置群", ["タイムバゼットアゴーゴー","バインド","パンゲオ_ヘキサグラム","テツガク(魔法_学問)","スタンド_アローン"])

# ---- validation ----
errs = []
SERIAL = re.compile(r"[・・]\s*\d|\(\d\)|（\d）|第\d|No\.\d|No\d|同系\d|番号\d")
GENERIC = {"小説","創作","その他","メタ","作品","呪文","詩","群","語"}
FORBIDDEN_CN = set("实种类记网时长门话语们这的让过与关问间书发军从几")  # 学 is standard JIS (学生), allowed
assigned = collections.Counter()
out = []
for leaf, page in rows:
    key = (leaf, page)
    if key not in G:
        errs.append(f"unassigned: {leaf} :: {page}")
        continue
    g = G[key]
    assigned[(leaf,g)] += 1
    out.append({"leaf": leaf, "page": page, "new_leaf": g})

for (leaf,g), c in assigned.items():
    if not (2 <= len(g) <= 12): errs.append(f"len {g} ({len(g)})")
    if SERIAL.search(g): errs.append(f"serial {g}")
    if g in GENERIC: errs.append(f"generic {g}")
    for ch in g:
        if ch in FORBIDDEN_CN: errs.append(f"CN glyph {ch} in {g}")
    try:
        g.encode("cp932")
    except UnicodeEncodeError as e:
        errs.append(f"cp932 fail {g}: {e}")
    parent = leaf.rsplit("/",1)[0]
    full = parent + "/" + g
    existing = leaf_count.get(full, 0)
    if existing > 0:
        print("REUSE leaf:", full, "existing", existing, "assigned", c, "total", existing+c)
        if existing + c > 20: errs.append(f"reuse overflow {full}: {existing+c}")
        if existing + c < 2: errs.append(f"reuse underflow {full}")
    if c > 20: errs.append(f"group over20 {leaf}/{g}: {c}")

groups = set(assigned.keys())
print("rows:", len(out), "groups:", len(groups))
for (leaf,g),c in sorted(assigned.items()): print("  ", leaf.split('/')[-1], "/", g, "=", c)
print("ERRORS:", errs if errs else "none")

if not errs:
    with open(f"{BASE}/leaf_clusters/split_verdict_6.json","w",encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("WROTE split_verdict_6.json")
else:
    print("NOT WRITTEN")
