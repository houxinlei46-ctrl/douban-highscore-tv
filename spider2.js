// 豆瓣高分电影 QuickJS Spider for FongMi TV
import {Spider} from "catvod";

const DATA_URL = "https://cdn.jsdelivr.net/gh/houxinlei46-ctrl/douban-highscore-tv@main/data.json";

export default class DoubanHighscore extends Spider {
  init() {
    // no-op
  }

  async getData() {
    const data = await this.net.json(DATA_URL);
    return (data && data.list) ? data.list : [];
  }

  async homeContent(filter) {
    return { class: [{ type_id: "movie", type_name: "高分电影" }] };
  }

  async homeVideoContent() {
    const list = await this.getData();
    return { list };
  }

  async categoryContent(tid, pg, filter, extend) {
    const list = await this.getData();
    return { list, pagecount: 1 };
  }

  async searchContent(key, quick, pg = "1") {
    let k = key;
    if (Array.isArray(key)) k = key[0];
    k = String(k || "");
    const all = await this.getData();
    const list = all.filter(v => String(v.vod_name || "").includes(k));
    return { list, pagecount: 1 };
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
        list.push({ vod_id: id, vod_name: "", vod_play_from: "", vod_play_url: "" });
      }
    }
    return { list };
  }

  async playerContent(flag, id, vipFlags) {
    let url = id;
    if (Array.isArray(id)) url = id[0];
    return { parse: 0, url: String(url), format: "application/x-mpegURL" };
  }
}
