"""Evo Cup 横图。步骤和要问制图人的话都在 AGENTS.md。

python make.py matches/训练赛2            赛果四张：积分榜、选手ELO、MVP、冠军，外加 ELO_赛后.csv
python make.py matches/训练赛2 --roster   赛前一张：参赛名单
赛后每张只出 1920×1080，赛前名单另有 4K。赛后 ZIP 只包含四张图。
"""
import argparse
import sys
import tempfile
import zipfile
from pathlib import Path

import artwork
import data
import pages
import render


def build(folder, roster=False):
    """返回 ({图名: 网页}, 赛后名册, 要告诉制图人的话)。"""
    cfg = data.load_config(folder)
    if roster:
        teams, notes = data.load_roster(folder)
        return {"参赛名单": pages.roster(cfg, teams)}, None, notes
    teams, players, notes = data.load_results(folder, cfg)
    me, three = data.find_mvp(players, cfg), data.find_champions(teams, players, cfg)
    badges = artwork.badges(folder, cfg, teams)
    portraits = artwork.portraits(folder, cfg, me, three, notes)
    rated, ledger, more = data.settle(folder, cfg, players)
    notes += more
    return {"积分榜": pages.board(cfg, teams, badges), "选手ELO": pages.elo(cfg, rated, badges),
            "MVP": pages.mvp(cfg, players, me, portraits[me["id"]], badges),
            "冠军": pages.champion(cfg, teams[0], three, portraits, badges)}, ledger, notes


def make(folder, out, roster=False, scales=None):
    """出图到 out，返回 (出好的文件, 要告诉制图人的话)。"""
    cfg = data.load_config(folder)
    if any(c in cfg["赛事"] for c in '/\\:*?"<>|'):
        raise data.Stop("赛事名不能含文件名禁用字符")
    scales = scales or ((1, 2) if roster else (1,))
    html, ledger, notes = build(folder, roster)
    out.mkdir(parents=True, exist_ok=True)
    files = []
    with render.browser() as b:
        for kind, page in html.items():
            targets = {s: out / f"EvoCup_{cfg['赛事']}{cfg['届']}_{kind}{'_4K' if s == 2 else ''}.png" for s in scales}
            notes += [f"{kind}字缩小了：{x}" for x in render.shoot(b, page, targets)]
            files += targets.values()
    if ledger:
        files.append(out / "ELO_赛后.csv")
        data.write_ledger(files[-1], ledger)
    return files, notes


def deliver(folder, roster=False):
    """全部渲染成功后才交付。不覆盖旧稿，允许同一场先出名单再出赛果。"""
    out = folder / "出图"
    with tempfile.TemporaryDirectory(dir=folder, prefix="制图校验_") as temp:
        stage = Path(temp)
        files, notes = make(folder, stage, roster)
        if not roster:
            images = [p for p in files if p.suffix == ".png"]
            archive = stage / f"{folder.name}_赛后四图.zip"
            with zipfile.ZipFile(archive, "x") as z:
                for image in images:
                    z.write(image, image.name)
            files.append(archive)
            if notes:
                report = stage / "留意.txt"
                report.write_text("".join(f"留意：{n}\n" for n in dict.fromkeys(notes)), encoding="utf-8")
                files.append(report)
        targets = [(folder if p.suffix == ".zip" else out) / p.name for p in files]
        if any(p.exists() for p in targets):
            raise data.Stop("已有同名文件，请先保留旧稿和压缩包再出图")
        out.mkdir(exist_ok=True)
        for src, dest in zip(files, targets):
            src.rename(dest)
    return targets, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path, help="这场比赛的文件夹")
    ap.add_argument("--roster", action="store_true", help="出赛前的参赛名单")
    args = ap.parse_args()
    folder = args.folder.resolve()
    if not folder.is_dir():
        raise data.Stop(f"没有这个文件夹：{folder}")
    files, notes = deliver(folder, args.roster)
    print("出好了：")
    for f in files:
        print("-", f)
    for n in dict.fromkeys(notes):
        print("留意：" + n)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    main()
