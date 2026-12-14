#!/usr/bin/env python3
"""라이브(PWA) 페이지에서 한도 초과 안내서 저장 JPEG 검증 및 이미지 파일 생성."""
import base64, json
from pathlib import Path
from playwright.sync_api import sync_playwright

LIVE = 'https://p71021jw.github.io/dsr-calculator/index.html'
OUT = Path('/workspace/work/dsr-calculator-pwa/_shots')
DL = Path('/workspace/downloads')

SCEN = {
    'over_live': {
        'dsr_income_unit_v1': 'won', 'dsr_income_man': '5000000', 'dsr_spouse_open': 'false',
        'dsr_region': 'local', 'dsr_limit': '40', 'dsr_loans_v1': '[]', 'dsr_loans_unit_v2': 'won',
        'dsr_rev_v1': json.dumps({'rate': 5, 'years': 40, 'type': 'cycle5', 'repay': 'epi', 'wishAmount': 100000000}),
    },
    'normal_live': {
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
  const fontOk = document.fonts.check('700 16px SUIT');
  return {
    dataUrl: opt.dataUrl, ext: opt.ext, isOverLimit: d.isOverLimit,
    scheduleRows: (d.schedule || []).length,
    projDsr: d.projDsr,
    sheet: {x: r.x, y: r.y, width: r.width, height: r.height},
    condBottomToSheetBottom: (r.bottom - sheet.lastElementChild.getBoundingClientRect().bottom) / (r.width / 440),
    lastChild: sheet.lastElementChild.className,
    suitLoaded: fontOk,
  };
}
"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, store in SCEN.items():
        ctx = b.new_context(viewport={'width': 430, 'height': 1000}, device_scale_factor=2)
        p = ctx.new_page()
        p.add_init_script("(() => { const s = %s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(store))
        p.goto(LIVE, wait_until='networkidle')
        p.wait_for_timeout(1200)
        r = p.evaluate(JS)
        raw = base64.b64decode(r['dataUrl'].split(',', 1)[1])
        f = OUT / f"{name}.{r['ext']}"
        f.write_bytes(raw)
        print(name, '| over=', r['isOverLimit'], '| schedRows=', r['scheduleRows'],
              '| projDsr=%.2f' % r['projDsr'], '| ext=', r['ext'], '| bytes=', len(raw),
              '| <=200KB:', len(raw) <= 200 * 1024, '| lastChild=', r['lastChild'],
              '| tailGap=%.1fpx' % r['condBottomToSheetBottom'], '| SUIT:', r['suitLoaded'], '->', f)
        s = r['sheet']
        p.screenshot(path=str(OUT / f"{name}_modal.png"),
                     clip={'x': s['x'], 'y': s['y'], 'width': s['width'], 'height': min(s['height'] + 30, 1000 - s['y'])})
        if name == 'over_live':
            (DL / 'DSR_산출안내서_한도초과_스케줄숨김_20261211.jpg').write_bytes(raw)
        ctx.close()
    b.close()
