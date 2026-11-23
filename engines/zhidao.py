# engines/zhidao.py
from urllib.parse import quote
from engines.base import BaseEngine
from utils import log_suppressed_error

class ZhidaoEngine(BaseEngine):
    SOURCE_ID = 'zhidao'
    SOURCE_LABEL = '百度知道'
    SEARCH_URL = 'https://zhidao.baidu.com/search?word={kw}'
    EXTRA_URL = 'https://newcopyright.baidu.com/'
    RANDOM_WAIT_RANGE = (3, 5)
    CAPTCHA_URL_TOKENS = ("wappass", "verify", "captcha", "passport")

    def _build_search_url(self, term, page_num):
        offset = self.page_offset(page_num, 10, 0)
        return f"https://zhidao.baidu.com/search?word={quote(term)}&pn={offset}"

    def fetch(self, context, term, page_num=0, book_kw=''):
        results = []
        page = None
        try:
            url = self._build_search_url(term, page_num)
            page = self._create_stealth_page(context)
            self.goto_with_stop(page, url, wait_until="domcontentloaded", timeout=30000)
            if self.navigation_stopped:
                return []
            self.wait_random(*self.RANDOM_WAIT_RANGE)

            if self.detect_captcha(page, url_tokens=self.CAPTCHA_URL_TOKENS):
                self.pause_for_user("百度知道要求验证码/登录")
                return results

            items = page.evaluate(r"""
                () => {
                    const results = [];
                    const seen = new Set();
                    document.querySelectorAll('a').forEach(a => {
                        let href = a.getAttribute('href') || '';
                        if (!href.includes('/question/')) return;
                        if (!/\/question\/\d+/.test(href)) return;
                        if (href.startsWith('//')) href = 'https:' + href;
                        else if (href.startsWith('/')) href = 'https://zhidao.baidu.com' + href;
                        else if (!href.startsWith('http')) return;
                        // ★ 去重 key 忽略 query；落库地址保留完整 query，交给 Python 统一清洗
                        const key = href.split('?')[0].split('#')[0];
                        if (seen.has(key)) return;
                        seen.add(key);
                        const title = (a.innerText || '').trim();
                        if (!title || title.length < 5) return;
                        let container = a;
                        for (let i = 0; i < 6; i++) {
                            if (!container.parentElement) break;
                            container = container.parentElement;
                            if ((container.innerText || '').length > title.length + 30) break;
                        }
                        let summary = (container.innerText || '').replace(title, '').trim();
                        summary = summary.replace(/\s+/g, ' ').substring(0, 500);
                        let date = '未知';
                        const absDate = summary.match(/\d{4}-\d{1,2}-\d{1,2}/) || summary.match(/\d{4}年\d{1,2}月\d{1,2}日/);
                        if (absDate) date = absDate[0];
                        else {
                            const relDate = summary.match(/\d+\s*(?:秒|分钟|小时|天|周|个月|年)\s*之?前|刚刚|昨天|前天|今天/);
                            if (relDate) date = relDate[0];
                        }
                        results.push({ title, url: href, date, author: '百度知道',
                                       summary: summary || '（无摘要）' });
                    });
                    return results;
                }
            """)
            self.app._last_fetch_raw_count = len(items) if items else 0
            if not items:
                self.note("未解析到百度知道结果条目（可能无结果、风控/登录状态异常，或页面结构已变）")
            normalized = []
            for it in items:
                normalized.append(self.normalize_result(
                    source=self.SOURCE_ID,
                    title=it.get('title', ''),
                    url=it.get('url', ''),
                    summary=it.get('summary', ''),
                    date=it.get('date', '未知'),
                    author=it.get('author', '百度知道'),
                    content_url=it.get('url', ''),
                    long_url=it.get('url', ''),
                    is_zhinengti=False,
                ))
            return normalized
        except Exception as e:
            self.log(f"  [知道站内搜索错误] {type(e).__name__}: {e}")
            return results
        finally:
            try:
                if page and not getattr(self.app, 'keep_page', False):
                    page.close()
            except Exception as exc:
                log_suppressed_error("关闭百度知道搜索页面失败", exc)
                pass