#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GitHub Actions 定时生成豆瓣多榜单片单 + 匹配真实播放地址。
输出 data.json：按 class_id 分类（经典/新片/口碑/剧集/综艺）。
"""
import json, re, os, urllib.request, urllib.parse, concurrent.futures

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
HERE = os.path.dirname(os.path.abspath(__file__))
POSTERS = os.path.join(HERE, "posters")
os.makedirs(POSTERS, exist_ok=True)

# 分类 -> 豆瓣榜单（可多个合并）
CATEGORIES = [
    ("classic", "🏆 经典高分", ["movie_top250"], 60),
    ("new", "🔥 院线新片", ["movie_real_time_hotest"], 30),
    ("weekly", "⭐ 一周口碑", ["movie_weekly_best"], 30),
    ("tv", "📺 高分剧集", ["tv_chinese_best_weekly", "tv_global_best_weekly"], 30),
    ("show", "🎭 热门综艺", ["show_chinese_best_weekly", "show_global_best_weekly"], 20),
]

PLAY_SOURCES = [
    ("https://www.huyaapi.com/api.php/provide/vod/from/hym3u8", "hym3u8"),
    ("https://taopianapi.com/cjapi/mc/vod/json.html", "tpm3u8"),
    ("https://api.dyttcj.com/api.php/provide/vod/", "dyttm3u8"),
    ("https://bfzyapi.com/api.php/provide/vod/", "bfzym3u8"),
]

BAD = ["解说", "预告", "花絮", "幕后", "拍摄", "纪录片"]

def fetch(url, headers=None, timeout=15):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def douban_list(collection, count=60):
    url = (f"https://m.douban.com/rexxar/api/v2/subject_collection/{collection}/items"
           f"?start=0&count={count}")
    data = json.loads(fetch(url, {"Referer": "https://m.douban.com/"}).decode("utf-8"))
    out = []
    for it in data.get("subject_collection_items", []):
        rating = (it.get("rating") or {}).get("value") or 0
        pic = (it.get("pic") or {})
        cover = pic.get("large") or pic.get("normal") or ""
        title = it.get("title", "")
        year = ""
        m = re.match(r"\s*(\d{4})", it.get("card_subtitle", "") or "")
        if m:
            year = m.group(1)
        out.append({"id": it.get("id"), "title": title, "score": rating,
                    "cover": cover, "year": year, "subtitle": it.get("card_subtitle", "")})
    return out

def clean_name(s):
    s = re.sub(r"[（(].*?[)）]|\[.*?\]", "", s or "")
    s = re.sub(r"\s*(The|the)\s+.*$", "", s)
    return s.strip()

def is_good_title(name, title):
    if any(b in name for b in BAD):
        return False
    cn, ct = clean_name(name), clean_name(title)
    return cn == ct or (ct in cn and len(cn) - len(ct) <= 3)

def pick_best_line(v):
    pu = v.get("vod_play_url", "")
    pf = str(v.get("vod_play_from", ""))
    first = pu.split("$$$")[0]
    first_from = pf.split("$$$")[0]
    lines = [x for x in first.split("#") if "$" in x and "http" in x]
    for tag in ["正片", "HD中字", "HD国语", "原声", "高清", "完整版", "HD", "1080P", "更新至", "完结"]:
        for line in lines:
            if tag in line.split("$")[0]:
                return f"{first_from}${line}"
    for line in lines:
        label = line.split("$")[0]
        if "第" not in label and "集" not in label:
            return f"{first_from}${line}"
    return f"{first_from}${lines[0]}" if lines else ""

def probe_res(url):
    """ffprobe 探测 m3u8 实际分辨率, 返回 (w*h, w, h); 失败 (0,0,0)"""
    import subprocess
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=p=0", url],
            capture_output=True, text=True, timeout=20)
        out = (r.stdout or "").strip().split("\n")[0]
        if "," in out:
            w, h = out.split(",")[:2]
            w, h = int(w), int(h)
            return w * h, w, h
    except Exception:
        pass
    return 0, 0, 0

def match_playurl(movie):
    """多源多候选 -> 逐个探测分辨率 -> 选最高清"""
    title = movie["title"]
    kw = urllib.parse.quote(title)
    cands = []  # (from, url)
    for base, _ in PLAY_SOURCES:
        try:
            url = f"{base}?ac=detail&wd={kw}"
            d = json.loads(fetch(url, timeout=10).decode("utf-8"))
            lst = d.get("list", []) if isinstance(d, dict) else []
            if not lst:
                continue
            for v in lst:
                vn = v.get("vod_name", "")
                # 严格：排除衍生（已有 BAD 之外再加 季/数字复活/原声版/普通话版 等）
                extra_bad = ["季", "复活", "导演剪辑", "加长版", "解说", "预告"]
                if any(b in vn for b in BAD + extra_bad):
                    continue
                strict_ok = is_good_title(vn, title)
                loose_ok = (title in vn and len(vn) - len(title) <= 6)
                if strict_ok or loose_ok:
                    # 收集该条目所有候选线路(不限首个源)
                    pu = v.get("vod_play_url", "")
                    pf = str(v.get("vod_play_from", ""))
                    for gi, group in enumerate(pu.split("$$$")):
                        this_from = pf.split("$$$")[gi] if gi < len(pf.split("$$$")) else pf.split("$$$")[0]
                        for line in group.split("#"):
                            if "$" in line and "http" in line:
                                label, lurl = line.split("$", 1)
                                if lurl.startswith("http") and ".m3u8" in lurl.lower():
                                    cands.append((this_from, lurl))
        except Exception:
            continue
    if not cands:
        return movie["id"], "", ""
    # 去重保序
    seen = set(); uniq = []
    for c in cands:
        if c[1] not in seen:
            seen.add(c[1]); uniq.append(c)
    # 并发探测分辨率
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(lambda c: probe_res(c[1]), uniq[:20]))
    best = None; bestpx = -1
    for (frm, u), (px, w, h) in zip(uniq[:20], res):
        if px > bestpx:
            bestpx = px; best = (frm, u)
    # 探测全部失败时退回首个候选
    if bestpx <= 0:
        best = uniq[0]
    return movie["id"], best[0], best[1]

def download_poster(item):
    mid = item["id"]
    path = f"posters/{mid}.jpg"
    full = os.path.join(HERE, path)
    if os.path.exists(full) and os.path.getsize(full) > 1000:
        return path
    if not item["cover"]:
        return ""
    try:
        data = fetch(item["cover"], {"Referer": "https://movie.douban.com/"}, timeout=15)
        if len(data) > 1000:
            with open(full, "wb") as f:
                f.write(data)
            return path
    except Exception:
        pass
    return ""

def main():
    base = "https://cdn.jsdelivr.net/gh/houxinlei46-ctrl/douban-highscore-tv@main/"
    all_items = []
    for cid, cname, collections, limit in CATEGORIES:
        movies, seen = [], set()
        for coll in collections:
            try:
                for m in douban_list(coll, limit):
                    if m["title"] in seen:
                        continue
                    seen.add(m["title"])
                    movies.append(m)
            except Exception as e:
                print(f"[warn] {coll}: {e}")
        # 经典按评分降序，其他保持榜单顺序
        if cid == "classic":
            movies.sort(key=lambda x: x["score"], reverse=True)
        movies = movies[:limit]
        print(f"[{cname}] {len(movies)} 部，匹配播放地址...")
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
            plays = list(ex.map(match_playurl, movies))
            posters = list(ex.map(download_poster, movies))
        for m, (pid, pf, pu), pp in zip(movies, plays, posters):
            score_tag = f"豆瓣{m['score']:.1f}" if m["score"] else "豆瓣待评"
            all_items.append({
                "vod_id": m["id"],
                "vod_name": m["title"],
                "vod_pic": base + pp if pp else "",
                "vod_remarks": " / ".join(x for x in [score_tag, m["year"]] if x),
                "vod_play_from": pf or "高分片单",
                "vod_play_url": f"高清${pu}" if pu else f"{score_tag}$",
                "vod_content": m["subtitle"],
                "type_name": cname,
                "class_id": cid,
            })
    with open(os.path.join(HERE, "data.json"), "w", encoding="utf-8") as f:
        json.dump({"list": all_items}, f, ensure_ascii=False, indent=2)
    matched = sum(1 for v in all_items if "http" in v["vod_play_url"])
    print(f"[ok] data.json: {len(all_items)} 部, 匹配播放地址 {matched} 部")

if __name__ == "__main__":
    main()
