#!/usr/bin/env python3
"""기능 회귀 검증: 이전 PWA 빌드(수정 전)와 새 미니앱 소스의 DSR 계산 결과·입력 동작 비교."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path("/workspace")
OLD = ROOT / "work/dsr-calculator-pwa/index.html"   # 수정 전 (deploy.sh가 동기화한 이전 빌드)
NEW = ROOT / "mini-apps/dsr-calculator/index.html"  # 수정 후

SCENARIO = {
    "income": 60000000, "spouseIncome": 30000000, "spouseOpen": True,
    "region": "local", "limit": 70,
    "loans": [
        {"id": 1, "category": "mortgage", "customName": "", "directCategory": "mortgage",
         "amount": 430000000, "rate": 4.1, "years": 30, "repay": "epi", "rateType": "cofix_periodic", "excluded": False},
        {"id": 2, "category": "credit", "customName": "", "directCategory": "mortgage",
         "amount": 80000000, "rate": 5.6, "years": 5, "repay": "bullet", "rateType": "credit_5plus", "excluded": False},
        {"id": 3, "category": "jeonse", "customName": "", "directCategory": "mortgage",
         "amount": 250000000, "rate": 3.4, "years": "", "repay": "epi", "rateType": "", "excluded": False},
        {"id": 4, "category": "card_loan", "customName": "", "directCategory": "mortgage",
         "amount": 20000000, "rate": 12.5, "years": 3, "repay": "epi", "rateType": "", "excluded": False},
        {"id": 5, "category": "direct", "customName": "지인차입", "directCategory": "custom",
         "amount": "", "rate": "", "years": "", "repay": "epi", "rateType": "",
         "directPrincipalWon": 50000000, "directAnnualWon": 12000000, "directMonthlyWon": 1000000, "excluded": False}
    ]
}

READ_JS = """() => {
    const pick = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.trim() : null; };
    const items = [...document.querySelectorAll('.loan-item')].map(it => ({
        cat: it.querySelector('.loan-cat-line span').textContent.trim(),
        pill: it.querySelector('.loan-result-pill') ? it.querySelector('.loan-result-pill').textContent.trim() : null,
        note: (() => { const n = it.querySelector('.stress-note'); return n ? n.textContent.replace(/\\s+/g,' ').trim() : null; })(),
        amtLabel: it.querySelector('.loan-amt-won') ? it.querySelector('.loan-amt-won').textContent.trim() : null,
        disabled: [...it.querySelectorAll('input,select')].every(e => e.disabled)
    }));
    return {
        dsr: document.body.innerText.match(/예상 총 DSR[\\s\\S]{0,40}/) ? document.body.innerText.split('예상 총 DSR')[1].slice(0, 60).replace(/\\s+/g,' ') : null,
        totalDsr: pick('#totalDsr') || pick('#dsrValue') || pick('.dsr-value'),
        possible: (document.body.innerText.match(/약 [0-9,]+[^\\n]*가능/) || [null])[0],
        items,
        body: document.body.innerText.replace(/\\s+/g,' ')
    };
}"""


def run():
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 900})
        pg = ctx.new_page()
        errs = []
        for tag, path in (("old", OLD), ("new", NEW)):
            pg.goto(path.as_uri())
            pg.wait_for_timeout(300)
            pg.evaluate("() => { localStorage.clear(); }")
            pg.goto(path.as_uri())
            pg.wait_for_timeout(300)
            res = pg.evaluate("""(st) => {
                Object.assign(state, st);
                renderLoans(); recalculate(); syncControlsUI && syncControlsUI();
                const items = [...document.querySelectorAll('.loan-item')].map(it => ({
                    cat: it.querySelector('.loan-cat-line span').textContent.trim(),
                    pill: it.querySelector('.loan-result-pill') ? it.querySelector('.loan-result-pill').textContent.trim() : null,
                    note: (() => { const n = it.querySelector('.stress-note'); return n ? n.textContent.replace(/\\s+/g,' ').trim() : null; })(),
                    amtLabel: it.querySelector('.loan-amt-won') ? it.querySelector('.loan-amt-won').textContent.trim() : null
                }));
                return {items, body: document.body.innerText.replace(/\\s+/g,' ')};
            }""", SCENARIO)
            out[tag] = res

        # 새 버전 입력 동작: 대출금액 타이핑 → 라벨·연간상환액 갱신
        pg.goto(NEW.as_uri())
        pg.wait_for_timeout(300)
        pg.evaluate("""(st) => { Object.assign(state, st); renderLoans(); recalculate(); }""", SCENARIO)
        pg.wait_for_timeout(200)
        pg.fill('.loan-item:nth-child(1) .input-wrap.has-unit input[type="text"]', '')
        pg.fill('.loan-item:nth-child(1) .input-wrap.has-unit input[type="text"]', '500000000000')
        pg.wait_for_timeout(300)
        out["typing"] = pg.evaluate("""() => {
            const it = document.querySelector('.loan-item');
            const inp = it.querySelector('.input-wrap.has-unit input[type="text"]');
            return {
                value: inp.value,
                stateAmount: state.loans[0].amount,
                label: it.querySelector('.loan-amt-won').textContent.trim(),
                pill: it.querySelector('.loan-result-pill').textContent.trim(),
                saved: JSON.parse(localStorage.getItem('dsr_loans_v1') || 'null') ? 'yes' : 'no',
                overflow: inp.scrollWidth > inp.clientWidth + 1
            };
        }""")

        # 제외 토글 → 입력 잠금 확인
        pg.click('.loan-item:nth-child(1) .toggle-pill')
        pg.wait_for_timeout(250)
        out["excluded"] = pg.evaluate("""() => {
            const it = document.querySelector('.loan-item');
            const inps = [...it.querySelectorAll('input,select')];
            return {excluded: it.classList.contains('excluded'), allDisabled: inps.every(e => e.disabled), count: inps.length,
                    amtLabel: it.querySelector('.loan-amt-won').textContent.trim()};
        }""")
        pg.click('.loan-item:nth-child(1) .toggle-pill')
        pg.wait_for_timeout(200)

        # catCache: 주담대 → 신용대출 → 주담대 복귀 시 금액 복원
        out["catCache"] = pg.evaluate("""() => {
            const before = state.loans[0].amount;
            updateLoan(1, 'category', 'credit');
            const mid = state.loans[0].amount;
            updateLoan(1, 'category', 'mortgage');
            return {before, mid, after: state.loans[0].amount, rate: state.loans[0].rate, years: state.loans[0].years};
        }""")

        out["errors"] = errs
        b.close()
    print(json.dumps({k: v for k, v in out.items() if k in ("typing", "excluded", "catCache", "errors")}, ensure_ascii=False, indent=1))
    # 비교 요약
    print("\n=== OLD vs NEW ===")
    for a, bb in zip(out["old"]["items"], out["new"]["items"]):
        same = a == bb
        print(("OK  " if same else "DIFF"), a["cat"], "|", a["pill"], "|", a["note"], "|", a["amtLabel"])
        if not same:
            print("     new:", bb)
    ob = out["old"]["body"]; nb = out["new"]["body"]
    print("body 동일:", ob == nb)
    if ob != nb:
        import difflib
        for line in difflib.unified_diff(ob.split('\n'), nb.split('\n'), lineterm='', n=1):
            print(line)

if __name__ == "__main__":
    run()
