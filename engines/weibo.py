from urllib.parse import quote

from engines.base import BaseEngine
from utils import log_suppressed_error


class WeiboEngine(BaseEngine):
    SOURCE_ID = 'weibo'
    SOURCE_LABEL = '微博'
    SEARCH_URL = 'https://s.weibo.com/realtime?q={kw}&rd=realtime&tw=realtime&Refer=weibo_realtime'
    EXTRA_URL = 'https://service.account.weibo.com/rights/movie'   # 微博版权投诉页
    RANDOM_WAIT_RANGE = (2, 4)
    CAPTCHA_URL_TOKENS = ('captcha', 'verify')
    CAPTCHA_TEXT_TOKENS = ('验证码', '人机验证')

    def _build_search_url(self, term, page_num):
        return f"https://s.weibo.com/realtime?q={quote(term)}&rd=realtime&tw=realtime&Refer=weibo_realtime"

    def fetch(self, context, term, page_num=0, book_kw=''):
        page = None
        try:
            url = self._build_search_url(term, page_num)
            page = self._create_stealth_page(context)
            self.goto_with_stop(page, url, wait_until="domcontentloaded", timeout=30000)
            if self.navigation_stopped:
                return []
            self.wait_random(*self.RANDOM_WAIT_RANGE)

            cur = (page.url or '').lower()
            body_text = (page.text_content('body') or '').lower()
            if self.detect_captcha(
                page,
                url_tokens=self.CAPTCHA_URL_TOKENS,
                text_tokens=self.CAPTCHA_TEXT_TOKENS,
                url_text=cur,
                body_text=body_text,
            ):
                self.pause_for_user('微博搜索要求验证码/登录。提示：未登录访客态下微博会降级为【综合排序】（结果含旧帖），登录后可获得【实时排序】')
                return []

            items = page.evaluate(r"""
                () => {
                    const blocks = Array.from(document.querySelectorAll('.card-wrap, .card, .feed, li, .search-result'));
                    const results = [];
                    const seen = new Set();

                    blocks.forEach(block => {
                        const titleEl = block.querySelector('a[href], h3 a[href], .txt a[href], .name a[href]') || block.querySelector('a');
                        if (!titleEl) return;
                        const title = (titleEl.innerText || titleEl.textContent || '').replace(/\s+/g, ' ').trim();
                        if (!title || title.length < 3) return;

                        const href = (titleEl.getAttribute('href') || '').trim();
                        if (!href || href.startsWith('javascript:')) return;
                        let clean = href;
                        if (clean.startsWith('//')) clean = 'https:' + clean;
                        if (!clean.startsWith('http')) return;
                        if (clean.includes('s.weibo.com')) return;
                        // ★ 去重 key 忽略 query；落库地址保留完整，交给 Python 按微博详情规则清洗
                        const key = clean.split('?')[0].split('#')[0];
                        if (seen.has(key)) return;
                        seen.add(key);

                        const summaryEl = block.querySelector('.txt, .content, .text, .feed_text, .summary') || block;
                        let summary = (summaryEl.innerText || '').replace(title, '').trim();
                        summary = (summary || '（无摘要）').replace(/\s+/g, ' ').substring(0, 500);

                        let date = '未知';
                        const textAll = (block.innerText || '').replace(/\s+/g, ' ');
                        const dm = textAll.match(/\d{4}[/-]\d{1,2}[/-]\d{1,2}/) || textAll.match(/\d{4}年\d{1,2}月\d{1,2}日/);
                        if (dm) date = dm[0];

                        results.push({ title, url: clean, summary, date, author: '微博搜索' });
                    });

                    return results.slice(0, 20);
                }
            """)

            if not items:
                self.note("未解析到微博结果条目（可能无结果、风控/登录状态异常，或页面结构已变）")

            normalized = []
            for it in items:
                normalized.append(self.normalize_result(
                    source=self.SOURCE_ID,
                    title=it.get('title', ''),
                    url=it.get('url', ''),
                    summary=it.get('summary', ''),
                    date=it.get('date', '未知'),
                    author=it.get('author', '微博搜索'),
                    content_url=it.get('url', ''),
                    long_url=it.get('url', ''),
                    is_zhinengti=False,
                ))
            return normalized
        except Exception as e:
            self.log(f"  [微博搜索错误] {type(e).__name__}: {e}")
            return []
        finally:
            try:
                if page and not getattr(self.app, 'keep_page', False):
                    page.close()
            except Exception as exc:
                log_suppressed_error("关闭微博搜索页面失败", exc)
                pass
