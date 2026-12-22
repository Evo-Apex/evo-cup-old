"""读制图人给的文件 → 出图要的数据。缺东西、对不上就停下，说清楚该问制图人什么，不猜、不补数。"""
import csv
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "design" / "Evo_Evaluator_v6.0" / "code"
LEGENDS = json.loads((HERE / "assets" / "legends.json").read_text(encoding="utf-8"))  # Overstat 的英文名 → 中文名
PLAYERS = 3  # 一队几个人
LOBBY = 20  # 一个房间最多几队，也是 ELO 规则里的满员队伍数
START = 2400.0  # 新选手的 ELO
WEIGHTS = (1, 1.2, 1.4, 1.5, 2)  # ELO 系数能选的几档，和网站一样：整场的加减分乘上它
PLACE_POINTS = [12, 9, 7, 5, 4, 3, 3, 2, 2, 2, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0]
NUM = {"Kills": "kills", "Damage": "dmg", "Downs": "knocks", "Assists": "assists", "Time": "survival", "Revives": "revives"}
TEAM_COLS = ["Team Name", "Score", "Kills", "scoreArray", "placementArray"]
PLAYER_COLS = ["Player Name", "Player Id", "Team Name", "Score", "Legends", *NUM]
GAME_COLS = ["Player Id", "Team Name", "Score", *NUM]
SHORT = 60  # 队里有 0 分局时，存活时间比队友少多少秒，就当作那一局可能不在
BRACKET = re.compile(r"^(.+?)\s*[(（\[【]\s*(.+?)\s*[)）\]】]$")


class Stop(SystemExit):
    """停下来问制图人。"""

    def __init__(self, title, items=()):
        super().__init__("\n".join([f"没有出图：{title}", *(f"- {x}" for x in items)]))


def split_tag(name):
    """PPL(Paper Plane) → (PPL, Paper Plane)：括号里的排成小字。"""
    m = BRACKET.match(name)
    return (m[1], m[2]) if m else (name, "")


def read_csv(path, need, ask):
    if not path.is_file():
        raise Stop(f"缺 {path.name}", [ask])
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gb18030")  # Excel 另存的
    rows = list(csv.DictReader(text.splitlines()))
    lost = [c for c in need if not rows or c not in rows[0]]
    if lost:
        raise Stop(f"{path.name} 里没有这些列：{'、'.join(lost)}", [ask])
    return rows


def number(row, col, path, kind=int):
    try:
        return kind(row[col])
    except (TypeError, ValueError):
        raise Stop(f"{path} 里 {row.get('Team Name') or row.get('选手')} 的「{col}」不是数字：{row[col]!r}") from None


def load_config(folder):
    path = folder / "比赛.json"
    if not path.is_file():
        raise Stop("缺 比赛.json", ["照 example/示例赛1/比赛.json 写一份，里面每一项都要问制图人"])
    try:
        cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise Stop(f"比赛.json 的格式不对：{e}") from None
    if not isinstance(cfg.get("赛事"), str) or not cfg["赛事"].strip() or not isinstance(cfg.get("届"), int):
        raise Stop("比赛.json 里要有「赛事」和「届」", ['问制图人：这是什么赛事、第几届？写成 "赛事": "训练赛", "届": 1'])
    for key in ("队徽", "冠军头像", "使用后台ELO"):
        if key in cfg and not isinstance(cfg[key], bool):
            raise Stop(f"比赛.json 的「{key}」只能写 true 或 false")
    return cfg


# ---------------- 赛果 ----------------
def load_results(folder, cfg):
    """返回 (队伍，按名次排好；选手；要告诉制图人的话)。"""
    teams_csv = read_csv(folder / "队伍.csv", TEAM_COLS, "问制图人要队伍数据：Overstat 后台 Organizer → Matches → 这场比赛，Overall 旁边的 Export CSV，选 Team，所有列都勾上")
    players_csv = read_csv(folder / "选手.csv", PLAYER_COLS, "问制图人要选手个人数据：同一个地方的 Export CSV，选 Player，所有列都勾上")
    errors, notes, teams, players = [], [], [], []
    for r in teams_csv:
        places = [int(x) for x in r["placementArray"].split(",") if x.strip()]
        teams.append({"key": r["Team Name"], "name": r["Team Name"], "score": number(r, "Score", "队伍.csv"), "kills": number(r, "Kills", "队伍.csv"),
                      "places": places, "zero": "0" in [x.strip() for x in r["scoreArray"].split(",")], "place": sum(places) / len(places) if places else LOBBY})
    for r in players_csv:
        p = {"id": r["Player Id"].strip(), "name": r["Player Name"], "team": r["Team Name"], "key": r["Team Name"], "score": number(r, "Score", "选手.csv"),
             "legends": [x.strip() for x in r["Legends"].split(",") if x.strip()]}
        p.update({key: number(r, col, "选手.csv") for col, key in NUM.items()})
        players.append(p)

    played = max(len(t["places"]) for t in teams)
    if not isinstance(cfg.get("局数"), int):
        errors.append('比赛.json 里没有「局数」。问制图人：这场一共打了几局、是不是都打完了？写成 "局数": 6')
    elif cfg["局数"] != played:
        errors.append(f"制图人说打了 {cfg['局数']} 局，CSV 里是 {played} 局。多半是没打完就导出了：等全部打完再导出一次")
    if len(teams) > LOBBY:
        errors.append(f"有 {len(teams)} 队，一张图最多 {LOBBY} 队")
    if any(a["score"] < b["score"] for a, b in zip(teams, teams[1:])):
        errors.append("队伍.csv 不是按总分从高到低排的。用 Overstat 导出的原文件，不要重新排序")
    known = {t["key"] for t in teams}
    errors += [f"选手.csv 里的战队「{k}」不在 队伍.csv 里：两份 CSV 是不是同一场？" for k in sorted({p["key"] for p in players} - known)]
    errors += [f"不认识的传奇「{k}」：新传奇要先在 assets/legends.json 和 assets/legends/ 里加上" for k in sorted({k for p in players for k in p["legends"]} - set(LEGENDS))]
    for t in teams:
        mine = [p for p in players if p["key"] == t["key"]]
        if mine and not t["places"]:
            errors.append(f"{t['key']} 有队员数据，队伍.csv 里却没有名次（placementArray 是空的）")
        total = sum(p["kills"] for p in mine)
        if total != t["kills"]:
            errors.append(f"{t['key']}：队伍击杀 {t['kills']}，队员加起来 {total}。两份 CSV 是不是同一次导出的？")
        points = sum(PLACE_POINTS[x - 1] for x in t["places"]) + t["kills"]
        if points != t["score"]:
            notes.append(f"{t['key']} 的总分是 {t['score']}，按名次分加击杀算是 {points}：有罚分或用了别的计分规则？图上照 CSV 写")
    rename = cfg.get("改名") or {}
    errors += [f"比赛.json「改名」里的「{k}」在 队伍.csv 里找不到" for k in sorted(set(rename) - known)]
    if errors:
        raise Stop("数据对不上，下面这些要问制图人", errors)
    for t in teams:
        t["name"] = rename.get(t["key"], t["key"])
    for p in players:
        p["team"] = rename.get(p["key"], p["key"])
    for i, t in enumerate(teams):
        t["rank"] = i + 1
    return teams, players, notes + load_games(folder, cfg, teams, players)


def load_games(folder, cfg, teams, players):
    """给每个人加上 games（打了几局）、place（那几局的平均名次）、team_kills（那几局全队击杀），算 ELO 用。

    人人都打满时，看两份汇总就够了。有人没打满，就要每一局的 CSV 才知道他打了哪几局。返回要告诉制图人的话。
    没打满的人总分比全队少，但缺的那局全队 0 分时看不出来（训练赛 #1 就有两个，分数会差 17 分），只能看存活时间：宁可多问。
    """
    team = {t["key"]: t for t in teams}
    part = []
    for t in teams:
        mine = [p for p in players if p["key"] == t["key"]]
        for p in mine:
            p.update(games=len(t["places"]), place=t["place"], team_kills=t["kills"])
        less = [p["name"] for p in mine if p["score"] < t["score"]]
        maybe = [p["name"] for p in mine if t["zero"] and p["name"] not in less and p["survival"] + SHORT <= max(x["survival"] for x in mine)]
        if less or len(mine) > PLAYERS:
            part.append(f"{t['key']} 有 {len(mine)} 个人上过场" + (f"，{'、'.join(less)} 没打满" if less else ""))
        if maybe:
            part.append(f"{t['key']} 有一局全队 0 分，{'、'.join(maybe)} 的存活时间比队友少，看不出那一局在不在")
    files = [folder / f"第{n}局.csv" for n in range(1, cfg["局数"] + 1)]
    lost = [f.name for f in files if not f.is_file()]
    if cfg.get("按打满算") is True:
        if len(lost) < len(files):
            raise Stop("既有每一局的 CSV，又写了「按打满算」", ["有每一局的 CSV 就用它算，把 比赛.json 里的「按打满算」去掉"])
        return [f"没有每一局的 CSV，ELO 把所有人都按打满算，这几队的加减分可能有偏差：{'；'.join(part)}"] if part else []
    if not part and len(lost) == len(files):
        return []
    ask = "问制图人要每一局的选手数据：Overstat 后台这场比赛，每一局旁边也有 Export CSV，选 Player，所有列都勾上，一局一份"
    if lost:
        raise Stop(f"有人没打满，或者看不出来。算 ELO 要每一局的 CSV，还缺 {'、'.join(lost)}" if part else f"每一局的 CSV 不全，还缺 {'、'.join(lost)}",
                   [*(part if len(lost) == len(files) else []), ask, '制图人明确说「拿不到每一局的」或者「这些人都打满了」时，才在 比赛.json 里写 "按打满算": true'])

    ranks, kills, mine = {k: [] for k in team}, {}, {}  # 每队：[(第几名, 第几局)]；(队, 局)：全队击杀；每个人：[(第几局, 那一行)]
    for n, f in enumerate(files, 1):
        lobby = {}
        for r in read_csv(f, GAME_COLS, ask):
            row = {"team": r["Team Name"], "score": number(r, "Score", f.name), **{key: number(r, col, f.name) for col, key in NUM.items()}}
            lobby.setdefault(row["team"], []).append(row)
            mine.setdefault(r["Player Id"].strip(), []).append((n, row))
        unknown = sorted(set(lobby) - set(team))
        if unknown:
            raise Stop(f"{f.name} 里的战队「{'、'.join(unknown)}」不在 队伍.csv 里", ["问制图人：这一局是不是别场比赛的？"])
        for name, rows in lobby.items():
            kills[name, n] = sum(r["kills"] for r in rows)
        # CSV 里没有名次：得分减击杀是名次分，名次分一样的看谁活得久
        order = sorted(lobby, key=lambda k: (kills[k, n] - max(r["score"] for r in lobby[k]), -max(r["survival"] for r in lobby[k])))
        for i, name in enumerate(order, 1):
            ranks[name].append((i, n))
    wrong = [k for k, t in team.items() if len(ranks[k]) != len(t["places"])]
    wrong += [p["name"] for p in players if any(sum(r[c] for _, r in mine.get(p["id"], [])) != p[c] for c in ("score", *NUM.values()))
              or {r["team"] for _, r in mine.get(p["id"], [])} != {p["key"]}]
    wrong += [f"选手编号 {i}" for i in sorted(set(mine) - {p["id"] for p in players})]
    if wrong:
        raise Stop("每一局加起来，和两份汇总对不上", [f"对不上的有 {len(wrong)} 个：{'、'.join(wrong[:8])}{'……' if len(wrong) > 8 else ''}",
                                            "问制图人：有没有混进别场的、同一局导了两次，或者导出汇总以后又改过成绩？请他重新导出"])
    # 名次以 队伍.csv 为准：它只写了有哪些名次，没写是哪一局，照上面排的先后对进去
    at = {(k, n): place for k, t in team.items() for (_, n), place in zip(sorted(ranks[k]), sorted(t["places"]))}
    for p in players:
        ns = [n for n, _ in mine[p["id"]]]
        p.update(games=len(ns), place=sum(at[p["key"], n] for n in ns) / len(ns), team_kills=sum(kills[p["key"], n] for n in ns))
    return []


def find_mvp(players, cfg):
    name = cfg.get("MVP")
    if not name:
        raise Stop("比赛.json 里没有「MVP」", ["问制图人：导播选的 MVP 是谁？写他在游戏里的名字。不要自己按数据挑"])
    found = [p for p in players if p["name"] == name]
    if len(found) != 1:
        near = [p["name"] for p in players if name.lower() in p["name"].lower() or p["name"].lower() in name.lower()]
        raise Stop(f"选手.csv 里叫「{name}」的有 {len(found)} 个", [f"名字要和 选手.csv 里一模一样{'，是不是：' + '、'.join(near) if near else ''}"])
    return found[0]


def find_champions(teams, players, cfg):
    mine = [p for p in players if p["key"] == teams[0]["key"]]
    if len(mine) == PLAYERS:
        return mine
    names = cfg.get("冠军上场") or []
    picked = [p for n in names for p in mine if p["name"] == n]
    if len(picked) != PLAYERS or len({p["id"] for p in picked}) != PLAYERS:
        raise Stop(f"冠军 {teams[0]['name']} 有 {len(mine)} 个人上过场：{'、'.join(p['name'] for p in mine)}",
                   [f'问制图人冠军图放哪 {PLAYERS} 个，写成 "冠军上场": ["名字1", "名字2", "名字3"]'])
    return picked


# ---------------- ELO ----------------
def load_ratings(folder, cfg):
    """返回 (赛前 ELO 名册, 这份分数是哪一场之后的)。"""
    path = folder / "赛前ELO.csv"
    if not path.is_file():
        if cfg.get("全员2400") is True:
            return [], ""
        raise Stop("没有赛前 ELO", ["问制图人要选手的赛前 ELO 积分：上一场出图时生成的 ELO_赛后.csv 就是，改名叫 赛前ELO.csv 放进来",
                               '制图人明确说「这是第一场，全员从 2400 开始」时，才在 比赛.json 里写 "全员2400": true'])
    if cfg.get("全员2400"):
        raise Stop("既有 赛前ELO.csv，又写了「全员2400」", ["问制图人用哪一个，另一个去掉"])
    out, after = [], ""
    for r in read_csv(path, ["选手", "分数"], "至少要有「选手」「分数」两列；最好直接用上一场的 ELO_赛后.csv"):
        after = r.get("截至") or after
        now = number(r, "分数", path.name, float)
        out.append({"id": (r.get("选手编号") or "").strip(), "name": r["选手"], "team": r.get("战队") or "", "now": now,
                    "games": int(r.get("累计局数") or 0), "best": float(r.get("最高分") or now)})
    for key in ("id", "name"):
        seen = [x[key] for x in out if x[key] and (key == "id" or not x["id"])]
        if len(seen) != len(set(seen)):
            raise Stop("赛前ELO.csv 里有重复的选手", sorted({x for x in seen if seen.count(x) > 1}))
    if after == f"{cfg['赛事']}{cfg['届']}":
        raise Stop(f"赛前ELO.csv 是「{after}」自己打完之后的分数，再算一次会重复加分", ["问制图人要上一场的 ELO_赛后.csv"])
    return out, after


def load_weight(cfg):
    """这场比赛的 ELO 系数，没写就是 1。只参与计算，图上不写。"""
    w = cfg.get("系数", 1)
    if isinstance(w, bool) or w not in WEIGHTS:
        raise Stop(f"比赛.json 里的「系数」是 {w!r}", [f"只能是 {'、'.join(map(str, WEIGHTS))}。问制图人这场的 ELO 系数是多少，要和网站上这场比赛选的一样"])
    return w


def load_official(folder, players):
    """用编号和原始队名核对后台明细。缺行时不能混入本地估分。"""
    fields = ["选手编号", "选手", "战队", "原来", "变动", "之后"]
    source = read_csv(folder / "后台ELO.csv", fields, "请提供本场完整的后台加减分明细")
    rows = {r["选手编号"]: r for r in source}
    if len(rows) != len(source) or set(rows) != {p["id"] for p in players}:
        raise Stop("后台 ELO 选手有遗漏、重复或多余，请核对本场和不计分队伍")
    scores = {}
    for p in players:
        row = rows[p["id"]]
        if (row["选手"], row["战队"]) != (p["name"], p["key"]):
            raise Stop(f"后台 ELO 与原始选手名或战队不符：{p['name']}")
        try:
            before, delta, after = (Decimal(row[k]) for k in fields[3:])
            if not all(x.is_finite() and x == x.quantize(Decimal("0.01")) for x in (before, delta, after)):
                raise ValueError
        except (InvalidOperation, ValueError, TypeError):
            raise Stop(f"后台 ELO 分数格式有误：{p['name']}") from None
        if before + delta != after:
            raise Stop(f"后台 ELO 加减不符：{p['name']}")
        scores[p["id"]] = before, delta, after
    return scores


def settle(folder, cfg, players):
    """全场通过逐局校验后才筛选结算名单。标注不影响计分。"""
    ids = [p["id"] for p in players]
    if not all(ids) or len(set(ids)) != len(ids):
        raise Stop("选手编号为空或重复，请核对选手.csv")
    excluded = cfg.get("不计ELO", [])
    if not isinstance(excluded, list) or not all(isinstance(tag, str) for tag in excluded):
        raise Stop("「不计ELO」应填写展示简称列表")
    tags = {split_tag(p["team"])[0] for p in players}
    if set(excluded) - tags or len(excluded) != len(set(excluded)):
        raise Stop("「不计ELO」找不到战队或重复，请核对改名")
    eligible = [p for p in players if split_tag(p["team"])[0] not in excluded]
    if len({p["key"] for p in eligible}) < 2:
        raise Stop("参与 ELO 的战队少于两队，请核对「不计ELO」")
    if (folder / "后台ELO.csv").is_file() and not cfg.get("使用后台ELO"):
        raise Stop("已找到后台ELO.csv，请核对场次后启用「使用后台ELO」，或移走无关明细")
    official = load_official(folder, eligible) if cfg.get("使用后台ELO") else None
    rated, ledger, notes = rate(eligible, *load_ratings(folder, cfg), f"{cfg['赛事']}{cfg['届']}", load_weight(cfg), official)
    if excluded:
        notes.append(f"{'、'.join(excluded)} 不计本场 ELO，保留积分榜名次。共 {len(eligible)} 人参与结算。")
    if official is not None:
        notes.append(f"已按后台逐人核对 {len(rated)} 人的赛前分、变动和赛后分。")
    else:
        notes.append("本场 ELO 为本地计算结果，发布前请与后台结算明细核对。")
    return rated, ledger, notes


def rate(players, book, after, event, weight=1, official=None):
    """算这一场的 ELO。返回 (上过场的选手，按赛后分数排好；完整的赛后名册；要告诉制图人的话)。"""
    by_id, by_name = {x["id"]: x for x in book if x["id"]}, {x["name"]: x for x in book if not x["id"]}
    rows, new, used = [], [], set()
    for p in players:
        old = by_id.get(p["id"]) or by_name.get(p["name"])
        if old:
            used.add(id(old))
        else:
            new.append(p["name"])
        rows.append({**{k: p[k] for k in ("id", "name", "team")}, **{k: p[k] / p["games"] for k in NUM.values()}, "dmg_diff": None,
                     "kp": min(1.0, (p["kills"] + p["assists"]) / p["team_kills"]) if p["team_kills"] else None, "avg_place": p["place"], "lobby_games": p["games"],
                     "rating": old["now"] if old else START, "games": old["games"] if old else 0, "best": old["best"] if old else START,
                     "ever_top": bool(old and old["games"] and old["best"] >= START)})
    if official is None:
        sys.path.insert(0, str(MODEL))
        import elo_model
        out = elo_model.rate_lobby(rows, n_teams=LOBBY, stage_weight=weight)
        for r in out:
            r["now"] = round(r["rating"] + r["dR"], 2)
    else:
        out = rows
        for r in out:
            before, r["dR"], r["now"] = official[r["id"]]
            if before != Decimal(str(r["rating"])):
                raise Stop(f"后台赛前分和名册不符：{r['name']}")
            r["best"] = Decimal(str(r["best"]))
    for r in out:
        r["total_games"] = r["games"] + r["lobby_games"]
        r["best"] = max(r["best"], r["now"])
    out.sort(key=lambda r: (-r["now"], r["name"]))
    ledger = [[r["id"], r["name"], r["team"], f"{r['rating']:.2f}", f"{r['dR']:+.2f}", f"{r['now']:.2f}", r["total_games"], f"{r['best']:.2f}", event] for r in out]
    ledger += [[x["id"], x["name"], x["team"], f"{x['now']:.2f}", "", f"{x['now']:.2f}", x["games"], f"{x['best']:.2f}", event] for x in book if id(x) not in used]
    ledger.sort(key=lambda r: (-float(r[5]), r[1]))
    notes = [f"赛前 ELO 用的是「{after}」打完之后的分数，请制图人确认这就是上一场" if after else "赛前 ELO 看不出是哪一场之后的分数，请制图人确认是最新的"] if book else []
    notes += [f"ELO 的加减分按系数 {weight} 算，请制图人确认和网站上这场比赛选的一样（图上不写系数）"] if weight != 1 else []
    notes += [f"赛前 ELO 里没有这 {len(new)} 个人，按新选手 2400 算。请制图人看看有没有换了账号的：{'、'.join(new)}"] if book and new else []
    return out, ledger, notes


def write_ledger(path, ledger):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["选手编号", "选手", "战队", "赛前分数", "变动", "分数", "累计局数", "最高分", "截至"])
        w.writerows(ledger)


# ---------------- 参赛名单 ----------------
def load_roster(folder):
    path = folder / "名单.txt"
    if not path.is_file():
        raise Stop("缺 名单.txt", ["问制图人要参赛名单：从在线表格里复制粘贴，一行一队，列是 序号、战队名、队员1、队员2、队员3"])
    teams, notes, errors = [], [], []
    for i, line in enumerate(x for x in path.read_text(encoding="utf-8-sig").splitlines() if x.strip()):
        row = [c.strip() for c in line.split("\t")]
        if not row[0].isdigit():
            if i or "队名" not in line:
                errors.append(f"这一行没有序号，或者列之间不是 Tab：{line}")
            continue
        name, members = row[1] if len(row) > 1 else "", [c for c in row[2:] if c]
        if not name or not members:
            errors.append(f"第 {row[0]} 队没有队名或队员")
        elif len(members) != PLAYERS:
            notes.append(f"第 {row[0]} 队 {name} 有 {len(members)} 个人，不是 {PLAYERS} 个")
        teams.append({"no": int(row[0]), "name": name, "players": members})
    for label, values in (("序号", [t["no"] for t in teams]), ("队名", [t["name"].lower() for t in teams])):
        errors += [f"{label}重复：{v}" for v in sorted({v for v in values if values.count(v) > 1})]
    if not 1 <= len(teams) <= LOBBY:
        errors.append(f"有 {len(teams)} 队，要在 1 到 {LOBBY} 队之间")
    if errors:
        raise Stop("名单有问题，问制图人", errors)
    return sorted(teams, key=lambda t: t["no"]), notes
