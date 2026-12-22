"""核对本场队徽和个人头像。映射值是图片路径或官网默认字样。"""
from PIL import Image

import data


def images(folder):
    for path in folder.glob("*"):
        if path.is_file() and path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            yield path


def check_image(path):
    try:
        with Image.open(path) as im:
            if im.format not in ("PNG", "JPEG", "WEBP") or getattr(im, "is_animated", False):
                raise data.Stop(f"请提供静态 PNG、JPG 或 WebP：{path.name}")
            im.load()
            return min(im.size)
    except OSError as error:
        raise data.Stop(f"图片打不开：{path.name}") from error


def initials(value, who):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 2:
        raise data.Stop(f"请查 {who} 的官网资料，提供原图或填入官网默认头像字样")
    return value.strip()


def badges(folder, cfg, teams):
    tags = {data.split_tag(t["name"])[0] for t in teams}
    if len(tags) != len(teams) or "" in tags:
        raise data.Stop("展示简称为空或重复，请核对改名")
    labels = cfg.get("积分榜标注", {})
    if not isinstance(labels, dict) or set(labels) - tags or not all(isinstance(v, str) for v in labels.values()):
        raise data.Stop("积分榜标注应按展示简称填写文字，请核对改名")
    if not cfg.get("队徽", True):
        return {}
    defaults = cfg.get("无队徽", {})
    if not isinstance(defaults, dict) or set(defaults) - tags:
        raise data.Stop("「无队徽」应按展示简称填写官网占位字")
    result = {tag: initials(value, tag) for tag, value in defaults.items()}
    for path in images(folder / "队徽"):
        if path.stem not in tags or path.stem in result:
            raise data.Stop(f"队徽与展示简称不符或重复：{path.name}")
        check_image(path)
        result[path.stem] = path
    if tags - result.keys():
        raise data.Stop("缺队徽，请查官网，确认未上传的再填「无队徽」", sorted(tags - result.keys()))
    return result


def portraits(folder, cfg, me, three, notes):
    # 冠军兼任 MVP 时，只认同一选手编号的头像。
    champions = three if cfg.get("冠军头像", True) else []
    selected = {p["id"]: p["name"] for p in champions}
    defaults = cfg.get("冠军默认头像", {}) if champions else {}
    if not isinstance(defaults, dict) or set(defaults) - selected.keys():
        raise data.Stop("「冠军默认头像」应按上场选手编号填写")
    defaults = defaults.copy()
    photos = {}
    if champions:
        for path in images(folder / "冠军头像"):
            if path.stem not in selected or path.stem in photos:
                raise data.Stop(f"冠军头像编号不符或重复：{path.name}")
            photos[path.stem] = path
    key = me["id"]
    selected[key] = me["name"]
    for path in images(folder):
        if path.stem == "MVP头像":
            if key in photos and path.read_bytes() != photos[key].read_bytes():
                raise data.Stop("同一位 MVP 有多张不同头像，请核实原图")
            photos[key] = path
    if key not in photos and "MVP默认头像" in cfg:
        if key in defaults and defaults[key] != cfg["MVP默认头像"]:
            raise data.Stop("MVP 和冠军卡的默认头像字样不一致，请核对官网选手卡")
        defaults[key] = cfg["MVP默认头像"]
    result = {}
    for pid, name in selected.items():
        if pid in photos:
            size = 380 if pid == key else 152
            if check_image(photos[pid]) < size:
                notes.append(f"{name} 的头像短边不足 {size} 像素，放大后可能模糊。")
            result[pid] = photos[pid]
        else:
            result[pid] = initials(defaults.get(pid), name)
            notes.append(f"{name} 使用官网默认头像 {result[pid]}。")
    return result
