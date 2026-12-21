#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GitHub Actions 定时生成豆瓣高分电影静态数据。
输出 data.json（苹果CMS VOD格式），海报下载到 posters/ 目录。
"""
import json, re, os, urllib.request, concurrent.futures

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
HERE = os.path.dirname(os.path.abspath(__file__))
POSTERS = os.path.join(HERE, "posters")
os.makedirs(POSTERS, exist_ok=True)

def fetch(url, headers=None, timeout=15):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def douban_list(collection, count=120):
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
        out.append({
            "id": it.get("id"), "title": title, "score": rating,
            "cover": cover, "year": year, "subtitle": it.get("card_subtitle", ""),
        })
    return out

def download_poster(item):
    """下载海报到本地，返回仓库相对路径"""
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
    movies, seen = [], set()
    for coll in ["movie_top250", "movie_weekly_best", "movie_real_time_hotest"]:
        try:
            for m in douban_list(coll):
                if m["title"] in seen:
                    continue
                seen.add(m["title"])
                movies.append(m)
        except Exception as e:
            print(f"[warn] {coll}: {e}")
    movies.sort(key=lambda x: x["score"], reverse=True)
    movies = movies[:120]

    print(f"抓取 {len(movies)} 部电影，下载海报...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        poster_paths = list(ex.map(download_poster, movies))

    # CDN 基址：raw.githubusercontent + jsDelivr
    base = "https://cdn.jsdelivr.net/gh/houxinlei46-ctrl/douban-highscore-tv@main/"
    vod_list = []
    for i, (m, pp) in enumerate(zip(movies, poster_paths)):
        score_tag = f"豆瓣{m['score']:.1f}" if m["score"] else "豆瓣待评"
        pic_url = base + pp if pp else ""
        vod_list.append({
            "vod_id": m["id"] or i,
            "vod_name": m["title"],
            "vod_pic": pic_url,
            "vod_remarks": " / ".join(x for x in [score_tag, m["year"]] if x),
            "vod_play_from": "豆瓣高分",
            # 播放地址留空，FongMi 会用片名跨站搜索匹配播放源
            "vod_play_url": f"{score_tag}$",
            "vod_content": m["subtitle"],
            "type_name": "高分电影",
        })
    result = {"list": vod_list}
    with open(os.path.join(HERE, "data.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"[ok] data.json 生成完成: {len(vod_list)} 部, 海报 {sum(1 for p in poster_paths if p)} 张")

if __name__ == "__main__":
    main()
