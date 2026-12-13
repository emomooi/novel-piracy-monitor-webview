from urllib.parse import quote

from engines.base import BaseEngine
from utils import log_suppressed_error, title_or_summary_matches


# 微信结果页公众号文章条目提取脚本
_WEIXIN_EXTRACT_JS = r"""
    () => {
        const isArticle = (u) => {
            try {
                const x = new URL(u);
                return x.hostname === 'mp.weixin.qq.com'
                    && x.pathname.indexOf('/s') === 0;
            } catch (e) { return false; }
        };
        const out = [];
        const seen = new Set();
        document.querySelectorAll('a[href]').forEach(a => {
            const href = String(a.getAttribute('href') || '').trim();
            if (!href) return;
            let abs = '';
            try { abs = new URL(href, location.href).href; } catch (e) { return; }
            if (!isArticle(abs)) return;
            if (abs.indexOf('http://mp.weixin.qq.com/') === 0) {
                abs = 'https://' + abs.slice(7);
            }
            const title = String(a.innerText || a.textContent || '')
                .replace(/\s+/g, ' ').trim();
            if (!title) return;
            const key = abs.split('#')[0];
            if (seen.has(key)) return;
            seen.add(key);
            out.push({ title: title, url: key, summary: '', date: '未知' });
        });
        return out;
    }
"""


class SogouWeixinEngine(BaseEngine):
    SOURCE_ID = 'sogou_weixin'
    SOURCE_LABEL = '微信'
    SEARCH_URL = 'https://www.sogou.com/iweixin?tab=weixin_vertical&query={kw}'
    EXTRA_URL = 'https://mp.weixin.qq.com/'
    RANDOM_WAIT_RANGE = (2, 4)
    SEARCH_CAPTCHA_URL_TOKENS = ('captcha', 'verify', 'antispider')
    SEARCH_CAPTCHA_TEXT_TOKENS = ('验证码', '人机验证')

    def _build_search_url(self, term, page_num):
        return f"https://www.sogou.com/iweixin?tab=weixin_vertical&query={quote(term)}"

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
                url_tokens=self.SEARCH_CAPTCHA_URL_TOKENS,
                text_tokens=self.SEARCH_CAPTCHA_TEXT_TOKENS,
                url_text=cur,
                body_text=body_text,
            ):
                self.pause_for_user('搜狗微信搜索要求验证码/登录')
                return []

            items = page.evaluate(_WEIXIN_EXTRACT_JS)

            raw_items = list(items or [])
            self.app._last_fetch_raw_count = len(raw_items)
            if not raw_items:
                self.note("未解析到搜狗微信结果条目（可能无结果、风控/登录状态异常，或页面结构已变）")

            # 先按书名过滤，再组装结果
            if book_kw:
                todo = [it for it in raw_items
                        if title_or_summary_matches(
                            book_kw, it.get('title', ''), it.get('summary', ''))]
            else:
                todo = raw_items

            normalized = []
            for it in todo:
                link_url = (it.get('url') or '').strip()
                if not link_url:
                    continue
                normalized.append(self.normalize_result(
                    source=self.SOURCE_ID,
                    title=it.get('title', ''),
                    url=link_url,
                    summary=it.get('summary', ''),
                    date=it.get('date', '未知'),
                    author='微信',
                    content_url=link_url,
                    long_url=link_url,
                    is_zhinengti=False,
                ))
            return normalized
        except Exception as e:
            self.log(f"  [搜狗微信搜索错误] {type(e).__name__}: {e}")
            return []
        finally:
            try:
                if page and not getattr(self.app, 'keep_page', False):
                    page.close()
            except Exception as exc:
                log_suppressed_error("关闭搜狗微信搜索页面失败", exc)
                pass
