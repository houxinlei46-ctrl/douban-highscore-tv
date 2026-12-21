// 豆瓣多榜单片单 QuickJS Spider for FongMi TV
import {Spider} from "catvod";

const DATA_URL = "https://cdn.jsdelivr.net/gh/houxinlei46-ctrl/douban-highscore-tv@main/data2.json";

const CATS = [
  {id: "classic", name: "🏆 经典高分"},
  {id: "new", name: "🔥 院线新片"},
  {id: "weekly", name: "⭐ 一周口碑"},
  {id: "tv", name: "📺 高分剧集"},
  {id: "show", name: "🎭 热门综艺"},
];

export default class DoubanMenu extends Spider {
  init() {}

  async getData() {
    const data = await this.net.json(DATA_URL);
    return (data && data.list) ? data.list : [];
  }

  homeContent(filter) {
    const classes = CATS.map(c => ({type_id: c.id, type_name: c.name}));
    return {class: classes};
  }

  async homeVideoContent() {
    const all = await this.getData();
    const list = all.filter(v => v.class_id === "classic");
    return {list};
  }

  async categoryContent(tid, pg, filter, extend) {
    const all = await this.getData();
    let list;
    if (tid === "all") {
      list = all;
    } else {
      list = all.filter(v => v.class_id === tid);
    }
    return {list, pagecount: 1};
  }

  async searchContent(key, quick, pg = "1") {
    let k = key;
    if (Array.isArray(key)) k = key[0];
    k = String(k || "");
    const all = await this.getData();
    const list = all.filter(v => String(v.vod_name || "").includes(k));
    return {list, pagecount: 1};
  }

  async detailContent(ids) {
    let idArr = ids;
    if (Array.isArray(ids) && Array.isArray(ids[0])) idArr = ids[0];
    const all = await this.getData();
    const list = [];
    for (const id of idArr) {
      const found = all.find(v => String(v.vod_id) === String(id));
      if (found) {
        list.push(found);
      } else {
        list.push({vod_id: id, vod_name: "", vod_play_from: "", vod_play_url: ""});
      }
    }
    return {list};
  }

  async playerContent(flag, id, vipFlags) {
    let url = id;
    if (Array.isArray(id)) url = id[0];
    return {parse: 0, url: String(url), format: "application/x-mpegURL"};
  }
}
