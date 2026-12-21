// 豆瓣高分电影 QuickJS Spider for FongMi TV
// 数据来自 CDN 静态 JSON，逻辑在本地执行以正确响应 detail(ids)

const DATA_URL = 'https://cdn.jsdelivr.net/gh/houxinlei46-ctrl/douban-highscore-tv@main/data.json';

export class Spider {
  constructor() {
    this.data = null;
  }

  async init() {
    await this.load();
  }

  async load() {
    try {
      this.data = await this.net.json(DATA_URL);
    } catch (e) {
      this.data = { list: [] };
    }
  }

  async ensure() {
    if (!this.data || !this.data.list || this.data.list.length === 0) {
      await this.load();
    }
  }

  // 首页推荐卡片
  async homeVideoContent() {
    await this.ensure();
    return { list: this.data.list };
  }

  // 分类（单一"高分电影"分类）
  async homeContent(filter) {
    return {
      class: [{ type_id: 'movie', type_name: '高分电影' }]
    };
  }

  async categoryContent(tid, pg, filter, extend) {
    await this.ensure();
    return { list: this.data.list, pagecount: 1 };
  }

  // 搜索：按片名过滤
  async searchContent(key, quick) {
    await this.ensure();
    const k = (key || '').toLowerCase();
    const list = this.data.list.filter(v => (v.vod_name || '').toLowerCase().includes(k));
    return { list, pagecount: 1 };
  }

  // 详情：按 ID 精确返回（这是修复"都播肖申克"的关键）
  async detailContent(ids) {
    await this.ensure();
    const list = [];
    for (const id of ids) {
      const found = this.data.list.find(v => String(v.vod_id) === String(id));
      if (found) {
        list.push(found);
      } else {
        list.push({ vod_id: id, vod_name: '', vod_play_from: '', vod_play_url: '' });
      }
    }
    return { list };
  }

  // 播放：id 就是 m3u8 直链，直接返回
  async playerContent(flag, id, vipFlags) {
    return { parse: 0, url: id, format: 'application/x-mpegURL' };
  }
}
