#!/usr/bin/env python3
"""한도 초과/정상 안내서 이미지를 파일로 저장해 눈으로 확인한다."""
import base64, json
from pathlib import Path
from playwright.sync_api import sync_playwright

SRC = Path('/workspace/mini-apps/dsr-calculator/index.html')
OUT = Path('/workspace/work/dsr-calculator-pwa/_shots')

SCEN = {
    'over': {
        'dsr_income_unit_v1': 'won', 'dsr_income_man': '5000000', 'dsr_spouse_open': 'false',
        'dsr_region': 'local', 'dsr_limit': '40', 'dsr_loans_v1': '[]', 'dsr_loans_unit_v2': 'won',
        'dsr_rev_v1': json.dumps({'rate': 5, 'years': 40, 'type': 'cycle5', 'repay': 'epi', 'wishAmount': 100000000}),
    },
    'normal': {
        'dsr_income_unit_v1': 'won', 'dsr_income_man': '60000000', 'dsr_spouse_open': 'false',
        'dsr_region': 'local', 'dsr_limit': '40', 'dsr_loans_v1': '[]', 'dsr_loans_unit_v2': 'won',
        'dsr_rev_v1': json.dumps({'rate': 4.2, 'years': 30, 'type': 'cycle5', 'repay': 'epi', 'wishAmount': 300000000}),
    },
}

JS = r"""
() => {
  const d = getSummaryData();
  const opt = canvasToOptimizedDataUrl(renderSummaryCanvas(d));
  summaryBoxOpen = true;
  updateSummaryBox();
  const sheet = document.querySelector('#summaryReportBody .dsr-sheet');
  const r = sheet.getBoundingClientRect();
  return { dataUrl: opt.dataUrl, ext: opt.ext, isOverLimit: d.isOverLimit,
           sheet: {x: r.x, y: r.y, width: r.width, height: r.height} };
}
"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, store in SCEN.items():
        ctx = b.new_context(viewport={'width': 430, 'height': 1000}, device_scale_factor=2)
        p = ctx.new_page()
        p.add_init_script("(() => { const s = %s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(store))
        p.goto('file://' + str(SRC))
        p.wait_for_timeout(800)
        r = p.evaluate(JS)
        raw = base64.b64decode(r['dataUrl'].split(',', 1)[1])
        f = OUT / f"sched_{name}.{r['ext']}"
        f.write_bytes(raw)
        print(name, 'over=', r['isOverLimit'], '->', f, len(raw), 'bytes')
        if r['isOverLimit']:
            p.screenshot(path=str(OUT / 'modal_over.png'), clip=r['sheet'])
            # 하단 여백 확인용: 시트 끝 아래 60px까지 포함
            s = r['sheet']
            p.screenshot(path=str(OUT / 'modal_over_tail.png'),
                         clip={'x': s['x'], 'y': s['y'], 'width': s['width'], 'height': s['height'] + 40})
        ctx.close()
    b.close()
