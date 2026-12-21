// 豆瓣高分电影 QuickJS Spider for FongMi TV
const DATA_URL = 'https://cdn.jsdelivr.net/gh/houxinlei46-ctrl/douban-highscore-tv@main/data.json';

export class Spider {
  async init() {
    // 不在这里 await，避免 QuickJS 初始化时序问题
  }

  async getData() {
    const data = await this.net.json(DATA_URL);
    return (data && data.list) ? data.list : [];
  }

  async homeContent(filter) {
    return { class: [{ type_id: 'movie', type_name: '高分电影' }] };
  }

  async homeVideoContent() {
    const list = await this.getData();
    return { list };
  }

  async categoryContent(tid, pg, filter, extend) {
    const list = await this.getData();
    return { list, pagecount: 1 };
  }

  async searchContent(key, quick) {
    // 兼容 FongMi 传数组 [key, quick]
    let k = key;
    if (Array.isArray(key)) k = key[0];
    k = String(k || '');
    const all = await this.getData();
    const list = all.filter(v => String(v.vod_name || '').includes(k));
    return { list, pagecount: 1 };
  }

  async detailContent(ids) {
    // 兼容数组套数组
    let idArr = ids;
    if (Array.isArray(ids) && Array.isArray(ids[0])) idArr = ids[0];
    const all = await this.getData();
    const list = [];
    for (const id of idArr) {
      const found = all.find(v => String(v.vod_id) === String(id));
      list.push(found || { vod_id: id, vod_name: '', vod_play_from: '', vod_play_url: '' });
    }
    return { list };
  }

  async playerContent(flag, id, vipFlags) {
    return { parse: 0, url: String(id), format: 'application/x-mpegURL' };
  }
}
