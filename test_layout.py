#!/usr/bin/env python3
"""일반 부채 카드 레이아웃 검증: 대출금액 전체 폭 + 기본금리/만기 2단 + 상환방식 줄.
- 360px / 390px 모바일 폭에서 금액(5억/50억/5,000억) 앞자리 잘림(overflow) 검사
- 콘솔 오류 수집, 카드별 스크린샷 저장
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "mini-apps/dsr-calculator/index.html"
OUT = ROOT / "work/dsr-calculator-pwa/_shots"
OUT.mkdir(exist_ok=True)

CATS = ["mortgage", "credit", "officetel", "card_loan", "nonhouse", "jeonse", "interim", "jeonse_deposit", "securities", "etc_col", "etc_1y", "direct"]
AMOUNTS = [500_000_000, 5_000_000_000, 500_000_000_000]

def run():
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (360, 390):
            ctx = browser.new_context(viewport={"width": width, "height": 900},
                                      device_scale_factor=2, is_mobile=True,
                                      has_touch=True, locale="ko-KR")
            page = ctx.new_page()
            errors = []
            page.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.goto(PAGE.as_uri())
            page.wait_for_timeout(400)

            # 테스트용 부채 구성: 카테고리별 1건
            page.evaluate("""(cats) => {
                state.loans = cats.map((c, i) => ({
                    id: 9000 + i, category: c, customName: '', directCategory: 'mortgage',
                    amount: 0, rate: '', years: (c === 'credit' ? 5 : ''), repay: 'epi',
                    rateType: '', excluded: false, catCache: {}
                }));
                renderLoans(); recalculate();
            }""", CATS)
            page.wait_for_timeout(300)

            for amt in AMOUNTS:
                page.evaluate("""(amt) => {
                    state.loans.forEach(l => { l.amount = amt; if (l.category === 'mortgage') l.rate = 4.2; });
                    renderLoans(); recalculate();
                }""", amt)
                page.wait_for_timeout(150)
                info = page.evaluate("""() => {
                    const out = [];
                    document.querySelectorAll('.loan-item').forEach(item => {
                        const name = item.querySelector('.loan-cat-line span').textContent.trim();
                        const inp = item.querySelector('.input-wrap.has-unit input[type="text"]');
                        if (!inp) return;
                        const wrap = inp.closest('.input-wrap');
                        out.push({
                            cat: name,
                            value: inp.value,
                            inputW: Math.round(inp.clientWidth),
                            inputScrollW: Math.round(inp.scrollWidth),
                            wrapW: Math.round(wrap.getBoundingClientRect().width),
                            fontSize: getComputedStyle(inp).fontSize,
                            overflow: inp.scrollWidth > inp.clientWidth + 1,
                            overflowLeft: inp.getBoundingClientRect().left < wrap.getBoundingClientRect().left + 1,
                            cardW: Math.round(item.getBoundingClientRect().width),
                            docScrollW: document.documentElement.scrollWidth,
                            viewportW: window.innerWidth
                        });
                    });
                    return out;
                }""")
                for row in info:
                    row["width"] = width
                    row["amount"] = amt
                    results.append(row)

            # 구조 확인(첫 카드=주담대, 전세=만기 없음)
            struct = page.evaluate("""() => {
                const grab = (cat) => {
                    const items = [...document.querySelectorAll('.loan-item')];
                    const it = items.find(i => i.querySelector('.loan-cat-line span').textContent.trim().startsWith(cat));
                    if (!it) return null;
                    const labels = [...it.querySelectorAll('.field-label > span:first-child')].map(s => s.textContent.trim());
                    const rows = [...it.querySelectorAll(':scope > .field, :scope > .two-col')].map(r => ({
                        cls: r.className,
                        fields: [...r.querySelectorAll(':scope > .field .field-label > span:first-child')].map(s => s.textContent.trim()),
                        width: Math.round(r.getBoundingClientRect().width)
                    }));
                    return {labels, rows};
                };
                return {mortgage: grab('주택'), credit: grab('신용'), jeonse: grab('전세대출'), nonhouse: grab('비주택'), direct: grab('연간 상환액')};
            }""")

            # 주담대·신용·전세 카드 스크린샷 (50억 입력 상태)
            page.evaluate("""() => {
                state.loans.forEach(l => { l.amount = 5000000000; if (l.category === 'mortgage') l.rate = 4.2; if (l.category === 'credit') l.rate = 5.5; if (l.category==='jeonse') l.rate = 3.4; l.years = l.years || 30; });
                renderLoans(); recalculate();
            }""")
            page.wait_for_timeout(250)
            for cat, label in (("주택", "mortgage"), ("신용", "credit"), ("전세대출", "jeonse")):
                el = page.locator(".loan-item", has=page.locator(f".loan-cat-line span:text-matches('^{cat}')")).first
                if el.count() > 0:
                    el.screenshot(path=str(OUT / f"{label}_{width}.png"))
                    # 카드 상단만 잘라 보기 쉽게: 상단부터 상환방식/금리유형 포함
            page.screenshot(path=str(OUT / f"full_{width}.png"), full_page=True)
            results.append({"width": width, "struct": struct, "errors": errors})
            ctx.close()
        browser.close()
    print(json.dumps(results, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    run()
