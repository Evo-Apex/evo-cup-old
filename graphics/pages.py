"""五张横图的版式，1920×1080。字号、颜色、位置都定死了：改一个数，所有人出的图就不一样了，要改先问 Evo 的维护者。"""
import base64
import html
import re
from pathlib import Path

import data

ASSETS = Path(__file__).resolve().parent / "assets"
MIN = 21  # 字最小缩到几像素
CUP_WHITE = ["M40.9 477.3L40.9 368.2L225.0 368.2L225.0 129.5L320.5 184.1L320.5 368.2L409.1 368.2L409.1 211.4L504.5 265.9L504.5 477.3Z",
             "M225.0 473.9L320.5 473.9L320.5 555.7L225.0 555.7Z", "M143.2 552.3L402.3 552.3L452.9 640.9L92.5 640.9Z"]
CUP_BLUE = "M40.9 368.2L40.9 40.9L136.4 95.5L136.4 368.2Z"
E_WHITE = "256,240 384,240 384,456 664,456 600,568 384,568 384,672 568,672 504,784 256,784"
E_BLUE = "384,240 768,240 704,352 384,352"

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1920px;height:1080px;overflow:hidden}
body{background:#0F141A;color:#E8ECF1;font-family:"Evo Latin","Evo CJK",sans-serif;font-weight:400;line-height:1.32;position:relative}
.num{font-variant-numeric:tabular-nums}
.who{font-family:"Evo CJK",sans-serif}
.fit{display:block;min-width:0;white-space:nowrap}
.icon{display:block;flex:none;background:#E8ECF1;-webkit-mask:center/contain no-repeat;mask:center/contain no-repeat}
.cut{clip-path:polygon(0 0,calc(100% - 44px) 0,100% calc(44px / .571),100% 100%,0 100%)}
.bgcup{position:absolute;right:-120px;top:-330px;height:1000px}
.head{position:absolute;left:96px;right:96px;top:60px;height:52px;display:flex;justify-content:space-between;align-items:center}
.mark{display:block;height:83.2px;margin:-15.6px}
.logo{display:flex;align-items:center;gap:16px}
.logo svg{height:40px}
.logo span{font-size:24px;font-weight:700;letter-spacing:.14em}
.title{position:absolute;left:90px;right:0;top:132px;display:flex;align-items:center;gap:52px}
h1{flex:none;font-size:132px;font-weight:700;line-height:1;white-space:nowrap;display:flex;align-items:baseline;gap:34px}
h1 b{font-size:148px;color:#3B9EFF}
.hero h1{font-size:148px;color:#3B9EFF}
.sub{flex:1}
.sub div{display:flex;align-items:baseline;gap:28px;margin-bottom:30px;white-space:nowrap}
.sub strong{font-size:60px;font-weight:700;line-height:1}
.sub strong b{font-weight:700}
.sub span{font-size:30px;font-weight:600;color:#9FB0C3}
.bar{display:block;height:30px;background:#E8ECF1;clip-path:polygon(17.13px 0,100% 0,100% 100%,0 100%)}
.club{display:flex;align-items:center;gap:16px;min-width:0;--size:52px}
.badge{display:grid;place-items:center;flex:none;width:var(--size);height:var(--size);
 object-fit:contain;border-radius:12%;font:700 calc(var(--size)*.43)/1 "Evo Latin","Evo CJK",sans-serif}
span.badge{background:#1A3049;color:#B7D9FF}
.club .note{flex:none;font-size:21px;font-weight:600;line-height:1.35;
 padding:1px 10px 3px;color:#FFCA89;background:#382B22}
.champ .club{flex:1;--size:112px;gap:26px;margin-right:24px;align-self:center}
.mvp .club{flex:none;--size:58px;gap:14px;align-self:center}
"""

# 放不下的字从原来的字号往下缩，最小 data-min；缩过的、还放不下的写进 body 的 data-report
FIT = """
document.fonts.ready.then(()=>{const r={small:[],over:[]};
for(const el of document.querySelectorAll('.fit')){const s0=parseFloat(getComputedStyle(el).fontSize),lo=+el.dataset.min;let s=s0;
while(el.scrollWidth>el.clientWidth&&s>lo){s-=.5;el.style.fontSize=s+'px'}
const t=el.dataset.t;if(el.scrollWidth>el.clientWidth||(el.classList.contains('long')&&el.offsetHeight>el.parentElement.clientHeight))r.over.push(t);else if(s<s0)r.small.push(t+'（'+s0+' → '+s+'）')}
document.body.dataset.report=JSON.stringify(r)})
"""


def font_face(family, weight, name, ascent, descent):
    """ascent、descent：字在行里的上下位置，占字号的百分之几。Windows 和 Mac、Linux 读字体里的不同字段，不写死就会差几个像素。"""
    return (f'@font-face{{font-family:"{family}";font-weight:{weight};src:url("{(ASSETS / "fonts" / name).as_uri()}");'
            f'ascent-override:{ascent}%;descent-override:{descent}%;line-gap-override:0%}}')


FONTS = (font_face("Evo Latin", 600, "ChakraPetch-600.woff2", 99.2, 30.8) + font_face("Evo Latin", 700, "ChakraPetch-700.woff2", 99.2, 30.8)
         + font_face("Evo CJK", "100 900", "NotoSansSC-VF.woff2", 116, 28.8))


def esc(s):
    """网页转义；⚡ 这类符号后面加 U+FE0E，显示成单色字，不显示成彩色表情。"""
    return re.sub("([\u2190-\u2bff])\ufe0f?", "\\1\ufe0e", html.escape(s))


def fit(text, what, cls, small=MIN):
    return f'<span class="fit {cls}" data-min="{small}" data-t="{html.escape(what, quote=True)}">{text}</span>'


def team_html(name):
    base, tag = data.split_tag(name)
    return esc(base) + (f"<small>{esc(tag)}</small>" if tag else "")


def icon(key):
    raw = base64.b64encode((ASSETS / "legends" / data.LEGENDS[key]["file"]).read_bytes()).decode()
    uri = f"data:image/svg+xml;base64,{raw}"
    return f'<i class="icon" style="-webkit-mask-image:url({uri});mask-image:url({uri})"></i>'


def picture(value, cls):
    if isinstance(value, Path):
        return f'<img class="{cls}" src="{value.as_uri()}" alt="">'
    return f'<span class="{cls}">{esc(value)}</span>'


def club(name, label, badges, note=""):
    tag = data.split_tag(name)[0]
    badge = picture(badges[tag], "badge") if badges else ""
    annotation = f'<span class="note">{esc(note)}</span>' if note else ""
    return f'<span class="club">{badge}{label}{annotation}</span>'


def frame(css, title, body):
    cup = "".join(f'<path d="{d}" fill="#141B24"/>' for d in CUP_WHITE) + f'<path d="{CUP_BLUE}" fill="#12284A"/>'
    logo = f'<svg viewBox="240 224 544 576"><polygon points="{E_WHITE}" fill="#E8ECF1"/><polygon points="{E_BLUE}" fill="#3B9EFF"/></svg>'
    return (f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>{FONTS}{CSS}{css}</style></head><body>'
            f'<svg class="bgcup" viewBox="0 0 545.5 681.8">{cup}</svg>'
            f'<div class="head"><img class="mark" src="{(ASSETS / "brand" / "wordmark.png").as_uri()}"><div class="logo">{logo}<span>EVO TRACKER</span></div></div>'
            f'{title}{body}<script>{FIT}</script></body></html>')


def event_title(cfg, sub, extra=""):
    """「训练赛 #1」当大标题，后面写这张图是什么。"""
    more = f'<span class="num">{esc(extra)}</span>' if extra else ""
    return (f'<div class="title"><h1>{esc(cfg["赛事"])}<b class="num">#{cfg["届"]}</b></h1>'
            f'<div class="sub"><div><strong>{sub}</strong>{more}</div><i class="bar"></i></div></div>')


def hero_title(cfg, word):
    """「MVP」「冠军」当大标题，后面写第几届。"""
    return (f'<div class="title hero"><h1>{word}</h1><div class="sub"><div><strong>{esc(cfg["赛事"])} <b class="num">#{cfg["届"]}</b></strong></div>'
            f'<i class="bar"></i></div></div>')


# ---------------- 参赛名单 ----------------
def roster(cfg, teams):
    per = -(-len(teams) // 2)
    css = f"""
.rows{{position:absolute;left:96px;right:96px;top:314px;display:grid;grid-auto-flow:column;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:32px;grid-template-rows:repeat({per},{min(80, 710 // per)}px)}}
.row{{display:grid;grid-template-columns:62px 230px minmax(0,1fr);column-gap:8px;align-items:center;padding-right:14px;background:#0F141A;min-width:0}}
.row.odd{{background:#141B24}}
.no{{text-align:center;font-size:28px;font-weight:700;color:#3B9EFF}}
.name{{font-size:30px;font-weight:700;line-height:1.2}}
.name small{{font-size:21px;font-weight:600;color:#9FB0C3;letter-spacing:.04em;margin-left:9px}}
.pl{{font-size:23px;line-height:1.4}}
.pl i{{display:inline-block;width:12px;height:13px;margin:0 10px;background:#9FB0C3;opacity:.5;clip-path:polygon(7.4px 0,100% 0,4.6px 100%,0 100%)}}
"""
    rows = "".join(f'<div class="row{" odd" if i % per % 2 == 0 else ""}"><span class="no num">{t["no"]:02d}</span>{fit(team_html(t["name"]), t["name"], "name")}'
                   f'{fit("<i></i>".join(esc(p) for p in t["players"]), t["name"] + " 的队员", "pl who")}</div>' for i, t in enumerate(teams))
    return frame(css, event_title(cfg, "参赛名单", cfg.get("开赛时间", "")), f'<div class="rows">{rows}</div>')


# ---------------- 积分榜 ----------------
def board(cfg, teams, badges):
    labels = cfg.get("积分榜标注", {})
    css = """
.cols{position:absolute;left:96px;right:96px;top:300px;display:grid;grid-template-columns:1fr 1fr;column-gap:32px}
.r{display:grid;grid-template-columns:84px 1fr 130px 150px;align-items:center;height:68px;padding-right:28px;background:#0F141A}
.r.odd{background:#141B24}
.r.th{height:40px;font-size:21px;color:#9FB0C3}
.r .k,.r .s{text-align:right}
.r:not(.th) .rk{text-align:center;font-size:32px;font-weight:700;color:#9FB0C3}
.r:not(.th) .rk.top{color:#3B9EFF}
.tn{font-size:32px;font-weight:700;line-height:1.3}
.tn small{font-size:22px;font-weight:600;color:#9FB0C3;letter-spacing:.04em;margin-left:10px}
.r:not(.th) .k,.r:not(.th) .s{font-size:40px;font-weight:700}
"""
    cols = []
    def team_cell(name):
        text = fit(team_html(name), name, "tn")
        return club(name, text, badges, labels.get(data.split_tag(name)[0]))

    for part in (teams[:10], teams[10:]):
        rows = "".join(f'<div class="r{" odd" if i % 2 == 0 else ""}"><span class="rk num{" top" if t["rank"] <= 3 else ""}">{t["rank"]}</span>'
                       f'{team_cell(t["name"])}<span class="k num">{t["kills"]}</span><span class="s num">{t["score"]}</span></div>'
                       for i, t in enumerate(part))
        if part:
            cols.append(f'<div><div class="r th"><span></span><span>战队</span><span class="k">击杀</span><span class="s">总分</span></div>{rows}</div>')
    return frame(css, event_title(cfg, "积分榜"), f'<div class="cols">{"".join(cols)}</div>')


# ---------------- 选手 ELO ----------------
def elo(cfg, rated, badges):
    per = max(20, -(-len(rated) // 3))
    css = f"""
.cols{{position:absolute;left:96px;right:96px;top:288px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:20px}}
.r{{display:grid;grid-template-columns:35px minmax(0,1fr) 98px 75px 98px;column-gap:4px;align-items:center;height:{716 // per}px;padding-right:8px;background:#0F141A;line-height:1.2}}
.r.odd{{background:#141B24}}
.r.th{{height:30px;font-size:21px;color:#9FB0C3}}
.r:not(.th) .rk{{text-align:center;font-size:21px;font-weight:600;color:#9FB0C3}}
.r:not(.th) .rk.top{{color:#3B9EFF;font-weight:700}}
.pn{{font-size:22px;white-space:pre}}
.pn.long{{font-size:15px;line-height:1.1;white-space:normal;overflow-wrap:anywhere;text-wrap:balance}}
.tm{{font-size:21px;font-weight:600;color:#BAC9D8}}
.r .club{{--size:26px;gap:6px}}
.r.th span:nth-child(3){{padding-left:{32 if badges else 0}px}}
.r .d,.r .n{{text-align:right}}
.r:not(.th) .d{{font-size:20px;font-weight:600;color:#9FB0C3}}
.r:not(.th) .d.up{{color:#3B9EFF}}
.r:not(.th) .n{{font-size:22px;font-weight:700}}
"""
    cols = []
    for c in range(0, len(rated), per):
        rows = []
        for i, p in enumerate(rated[c:c + per]):
            no, d = c + i + 1, p["dR"]
            sign = f"{d:+.2f}".replace("-", "−") if d else "0.00"
            cls = "pn who long" if len(p["name"]) >= 18 else "pn who"
            team = fit(esc(data.split_tag(p["team"])[0]), p["team"], "tm", 16)
            rows.append(f'<div class="r{" odd" if i % 2 == 0 else ""}"><span class="rk num{" top" if no <= 3 else ""}">{no}</span>'
                        f'{fit(esc(p["name"]), p["name"], cls, 16)}{club(p["team"], team, badges)}'
                        f'<span class="d num{" up" if d > 0 else ""}">{sign}</span><span class="n num">{p["now"]:.2f}</span></div>')
        cols.append(f'<div><div class="r th"><span></span><span>选手</span><span>战队</span><span class="d">变动</span><span class="n">总分</span></div>{"".join(rows)}</div>')
    return frame(css, event_title(cfg, "选手 ELO"), f'<div class="cols">{"".join(cols)}</div>')


# ---------------- MVP ----------------
STATS = (("击杀", "kills"), ("伤害", "dmg"), ("击倒", "knocks"), ("助攻", "assists"))


def mvp(cfg, players, me, face, badges):
    css = """
.mvp{position:absolute;left:0;right:0;top:300px;bottom:0;padding:16px 96px 0;background:#0F141A}
.up{display:grid;grid-template-columns:380px minmax(0,1fr);column-gap:48px;height:380px}
.art{width:380px;height:380px;background:#12284A;display:flex;align-items:center;justify-content:center}
.art{color:#C5DCF5;font-size:160px;font-weight:700;line-height:1;letter-spacing:.035em}
.art img{display:block;width:100%;height:100%;object-fit:cover}
.id{display:flex;align-items:baseline;gap:36px;height:132px;margin-top:-14px}
.id .who{flex:0 1 auto;font-size:104px;font-weight:700;line-height:1.2}
.id .tn{flex:none;font-size:44px;font-weight:700;color:#3B9EFF;white-space:nowrap}
.lgs{display:flex;gap:20px;height:240px;margin-top:22px}
.lg{flex:1;min-width:0;display:flex;align-items:center;justify-content:center;gap:18px;background:#12284A;font-size:38px;font-weight:700;white-space:nowrap}
.lg .icon{width:176px;height:176px}
.lgs.many .lg{flex-direction:column;gap:14px;font-size:30px}
.lgs.many .lg .icon{width:140px;height:140px}
.grid{display:grid;grid-template-columns:repeat(4,1fr);margin-top:44px;border-top:3px solid #E8ECF1}
.cell{padding-top:26px}
.cell p{font-size:30px;color:#9FB0C3}
.cell b{display:block;margin-top:2px;font-size:120px;line-height:1.05;font-weight:700}
.cell em{display:block;margin-top:6px;font-size:28px;font-style:normal;font-weight:600;color:#9FB0C3}
.cell em.top{color:#3B9EFF}
"""
    cells = []
    for label, key in STATS:
        rk = 1 + sum(p[key] > me[key] for p in players)
        cells.append(f'<div class="cell"><p>{label}</p><b class="num">{me[key]:,}</b><em class="num{" top" if rk <= 3 else ""}">第 {rk} / {len(players)}</em></div>')
    legends = me["legends"][:6]
    art = f'<img src="{face.as_uri()}" alt="">' if isinstance(face, Path) else esc(face)
    team = f'<span class="tn">{esc(data.split_tag(me["team"])[0])}</span>'
    lgs = "".join(f'<div class="lg">{icon(k)}{data.LEGENDS[k]["zh"]}</div>' for k in legends)
    return frame(css, hero_title(cfg, "MVP"), f'<div class="mvp"><div class="up"><div class="art cut">{art}</div><div>'
                 f'<div class="id">{fit(esc(me["name"]), me["name"], "who", 48)}{club(me["team"], team, badges)}</div>'
                 f'<div class="lgs{" many" if len(legends) > 3 else ""}">{lgs}</div></div></div><div class="grid">{"".join(cells)}</div></div>')


# ---------------- 冠军 ----------------
def champion(cfg, team, three, portraits, badges):
    css = """
.champ{position:absolute;left:92px;right:96px;top:296px;display:flex;align-items:flex-end;justify-content:space-between}
.champ .tn{flex:1;font-size:112px;font-weight:700;line-height:1.05}
.champ .tn small{font-size:48px;color:#9FB0C3;margin-left:20px}
.sum{display:flex;gap:56px;padding-bottom:4px}
.sum p{font-size:26px;color:#9FB0C3}
.sum b{display:block;font-size:68px;line-height:1.1;font-weight:700}
.sum b.hi{color:#3B9EFF}
.cards{position:absolute;left:96px;right:96px;top:440px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:32px}
.card{height:568px;background:#141B24}
.card .top{height:216px;background:#12284A;display:flex;align-items:center;justify-content:center;gap:36px}
.card .top .icon{width:132px;height:132px}
.card .top.many{gap:14px}
.card .top.many .icon{width:78px;height:78px}
.card .top:has(.portrait){justify-content:flex-start;padding:0 36px;gap:24px}
.portrait{display:grid;place-items:center;flex:none;width:152px;height:152px;object-fit:cover;
      background:#0F1928;color:#C5DCF5;font-size:64px;font-weight:700;letter-spacing:.035em;
      clip-path:polygon(0 0,calc(100% - 14px) 0,100% 24px,100% 100%,0 100%)}
.picks{display:flex;align-items:center;justify-content:center;flex:1;gap:12px;flex-wrap:wrap}
.card .top .picks .icon{width:91px;height:91px}
.card .top.many .picks .icon{width:72px;height:72px}
.card .bd{padding:26px 36px 0}
.card .pn{font-size:44px;font-weight:700;line-height:1.3}
.st{display:grid;grid-template-columns:1fr 1fr;margin-top:18px;border-top:3px solid #E8ECF1}
.st div{height:118px;padding-top:14px;border-bottom:1px solid #2A3646}
.st div:nth-child(n+3){border-bottom:0}
.st p{font-size:24px;color:#9FB0C3}
.st b{display:block;font-size:54px;line-height:1.1;font-weight:700}
"""
    cards = []
    for p in three:
        st = "".join(f'<div><p>{label}</p><b class="num">{p[key]:,}</b></div>' for label, key in STATS)
        icons = "".join(icon(k) for k in p["legends"][:6])
        if cfg.get("冠军头像", True):
            icons = picture(portraits[p["id"]], "portrait") + f'<div class="picks">{icons}</div>'
        cards.append(f'<div class="card cut"><div class="top{" many" if len(p["legends"]) > 3 else ""}">{icons}</div>'
                     f'<div class="bd">{fit(esc(p["name"]), p["name"], "pn who")}<div class="st">{st}</div></div></div>')
    total = "".join(f'<div><p>{label}</p><b class="num{hi}">{v}</b></div>' for label, v, hi in
                    (("总分", team["score"], " hi"), ("总击杀", team["kills"], ""), ("平均名次", f'{team["place"]:.1f}', "")))
    return frame(css, hero_title(cfg, "冠军"), f'<div class="champ">{club(team["name"], fit(team_html(team["name"]), team["name"], "tn", 56), badges)}<div class="sum">{total}</div></div>'
                 f'<div class="cards">{"".join(cards)}</div>')
