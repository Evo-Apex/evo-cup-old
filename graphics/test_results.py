"""赛后四图回归测试，只读仓库内虚构样本。"""
import csv
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import artwork
import data
import make
import pages

EXAMPLE = Path(__file__).resolve().parent / "example" / "示例赛1"


class Results(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.cfg = data.load_config(EXAMPLE)
        self.teams, self.players, _ = data.load_results(EXAMPLE, self.cfg)
        self.mvp = data.find_mvp(self.players, self.cfg)
        self.three = data.find_champions(self.teams, self.players, self.cfg)

    def test_badge_after_rename(self):
        self.cfg["无队徽"].pop("RM")
        with self.assertRaises(data.Stop):
            artwork.badges(self.folder, self.cfg, self.teams)
        logos = self.folder / "队徽"
        logos.mkdir()
        shutil.copyfile(EXAMPLE / "MVP头像.png", logos / "RM.png")
        result = artwork.badges(self.folder, self.cfg, self.teams)
        self.assertEqual(result["RM"], logos / "RM.png")
        self.assertEqual(result["QS"], "QS")
        self.cfg["无队徽"]["RM"] = "RM"
        with self.assertRaises(data.Stop):
            artwork.badges(self.folder, self.cfg, self.teams)

    def test_mvp_and_champion_share_face(self):
        def read():
            return artwork.portraits(self.folder, self.cfg, self.mvp, self.three, [])

        with self.assertRaises(data.Stop):
            read()
        key = self.mvp["id"]
        self.cfg["冠军默认头像"][key] = "PU"
        self.assertEqual(read()[key], "PU")
        self.cfg["MVP默认头像"] = "XX"
        with self.assertRaises(data.Stop):
            read()
        photo = self.folder / "MVP头像.png"
        shutil.copyfile(EXAMPLE / photo.name, photo)
        self.assertEqual(read()[key], photo)

    def test_exclusion_preserves_history(self):
        rated, ledger, _ = data.settle(EXAMPLE, self.cfg, self.players)
        self.assertEqual(len(rated), len(self.players) - 3)
        self.assertNotIn("404", {p["team"] for p in rated})
        old = next(p for p in data.load_ratings(EXAMPLE, self.cfg)[0] if p["id"] == "9000021")
        row = next(r for r in ledger if r[0] == old["id"])
        self.assertEqual(row[4:8], ["", f"{old['now']:.2f}", old["games"], f"{old['best']:.2f}"])
        self.cfg["不计ELO"] = []
        self.assertEqual(len(data.settle(EXAMPLE, self.cfg, self.players)[0]), len(self.players))
        self.cfg["不计ELO"] = ["未知队"]
        with self.assertRaises(data.Stop):
            data.settle(EXAMPLE, self.cfg, self.players)

    def test_official_scores(self):
        cfg = {"赛事": "示例", "届": 2, "全员2400": True, "使用后台ELO": True}
        a, b = self.players[0], next(p for p in self.players if p["key"] != self.players[0]["key"])
        first = [a["id"], a["name"], a["key"], "2400.00", "+0.12", "2400.12"]
        second = [b["id"], b["name"], b["key"], "2400.00", "-0.12", "2399.88"]

        def settle(rows):
            with (self.folder / "后台ELO.csv").open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["选手编号", "选手", "战队", "原来", "变动", "之后"])
                writer.writerows(rows)
            return data.settle(self.folder, cfg, [a, b])

        rated, ledger, _ = settle([second, first])
        self.assertEqual(ledger[0][2:6], [a["team"], *first[3:]])
        self.assertEqual(ledger[1][7], "2400.00")
        self.assertIn(">+0.12</span>", pages.elo(cfg, rated, {}))
        with self.assertRaises(data.Stop):
            data.settle(self.folder, {**cfg, "使用后台ELO": False}, [a, b])
        for bad in ([], [first, first], [first[:2] + ["错误战队"] + first[3:]],
                    [first[:3] + ["2401", "+0.12", "2401.12"]], [first[:-1] + ["2400.13"]],
                    [first[:-1] + ["NaN"]], [first[:-2] + ["0.123", "2400.123"]]):
            with self.subTest(bad=bad), self.assertRaises(data.Stop):
                settle([second, *bad])

    def test_png_only_archive_and_no_overwrite(self):
        def shoot(browser, source, targets):
            self.assertEqual(list(targets), [1])
            targets[1].write_bytes(b"test")
            return []

        shutil.copytree(EXAMPLE, self.folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("标准图"))
        with patch("render.browser"), patch("render.shoot", side_effect=shoot):
            files, _ = make.deliver(self.folder)
            images = [p.name for p in files if p.suffix == ".png"]
            self.assertEqual(len(images), 4)
            with zipfile.ZipFile(next(p for p in files if p.suffix == ".zip")) as z:
                self.assertEqual(z.namelist(), images)
            with self.assertRaises(data.Stop):
                make.deliver(self.folder)
