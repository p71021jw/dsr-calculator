#!/usr/bin/env bash
# DSR 계산기 PWA → GitHub Pages 배포
# 선행 조건: p71021jw/dsr-calculator 저장소가 존재하고 Pickle GitHub 연결이 그 저장소에 접근 가능해야 함.
set -uo pipefail

OWNER=p71021jw
REPO=dsr-calculator
DIR="$(cd "$(dirname "$0")" && pwd)"
BRANCH=main

echo "== 0) mini-apps/dsr-calculator/index.html 동기화 및 PWA 태그 주입 =="
python3 - <<PY
from pathlib import Path
src = Path("$DIR/../../mini-apps/dsr-calculator/index.html").read_text(encoding="utf-8")
pwa_head = """<meta name="color-scheme" content="light dark">
<meta id="pwaThemeColor" name="theme-color" content="#f4f7f7">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="DSR 계산기">
<link rel="manifest" href="manifest.webmanifest">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/sun-typeface/SUIT@2/fonts/static/woff2/SUIT.css">
<link rel="icon" type="image/png" sizes="192x192" href="icon-192.png">
<link rel="apple-touch-icon" href="icon-192.png">
<script>
(function() {
  var mq = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)');
  function syncThemeColor() {
    var meta = document.getElementById('pwaThemeColor');
    if (!meta) return;
    var isDark = mq ? mq.matches : false;
    var target = isDark ? '#0f1415' : '#f4f7f7';
    if (meta.getAttribute('content') !== target) meta.setAttribute('content', target);
  }
  syncThemeColor();
  if (mq) {
    if (mq.addEventListener) mq.addEventListener('change', syncThemeColor);
    else if (mq.addListener) mq.addListener(syncThemeColor);
  }
  document.addEventListener('visibilitychange', function() {
    if (!document.hidden) syncThemeColor();
  });
  window.addEventListener('pageshow', syncThemeColor);
  window.addEventListener('focus', syncThemeColor);
})();
</script>"""
pwa_sw = """<script>
// KB시세: 안드로이드가 아니면(데스크톱 등) 앱 실행 인텐트 대신 공식 연결 링크로 연다.
(function() {
  document.addEventListener('click', function(ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href^="intent://map"]') : null;
    if (!a) return;
    if (/Android/i.test(navigator.userAgent)) return;
    ev.preventDefault();
    window.open('https://kbland.kr/se/l/cp?buildingType=apartment&district=2729000000', '_blank', 'noopener');
  }, true);
})();
</script>
<script>
if ('serviceWorker' in navigator) {
  window.addEventListener('load', function() {
    navigator.serviceWorker.register('./sw.js').catch(function() {});
  });
}
</script>
</body>"""
out = src.replace('<meta name="color-scheme" content="light dark">', pwa_head, 1).replace('</body>', pwa_sw, 1)

# 미니앱은 https://kbland.kr/se/l/cp?... 유지, PWA 빌드본에서만 중간 웹페이지 없이 바로 앱(liivland://map)을 띄우도록 치환한다.
kb_old = 'href="https://kbland.kr/se/l/cp?buildingType=apartment&district=2729000000" target="_blank" rel="noopener noreferrer"'
kb_new = 'href="intent://map?buildingType=apartment&district=2729000000&detailType=BLANK&alarmHostPath=main%2FquickPriceSearch&danji=#Intent;scheme=liivland;package=com.kbstar.land;S.browser_fallback_url=https%3A%2F%2Fkbland.kr%2Fse%2Fl%2Fcp%3FbuildingType%3Dapartment%26district%3D2729000000;end"'
if out.count(kb_old) != 1:
    raise SystemExit("KB_INTENT_PATCH_FAILED: KB시세 링크를 정확히 1곳에서 찾지 못했습니다(발견 %d곳)." % out.count(kb_old))
out = out.replace(kb_old, kb_new, 1)
if 'scheme=liivland;package=com.kbstar.land;' not in out:
    raise SystemExit("KB_INTENT_PATCH_FAILED: liivland 스킴 인텐트 치환 결과를 확인할 수 없습니다.")

Path("$DIR/index.html").write_text(out, encoding="utf-8")
print("KB시세 링크 -> intent://map?... (scheme=liivland, 달서구 시세간편조회) 치환 완료")
PY

echo "== 1) 저장소 접근 확인 =="
if ! gh api "repos/$OWNER/$REPO" --jq '.full_name' 2>/dev/null; then
  echo "REPO_NOT_ACCESSIBLE: 저장소가 없거나 GitHub 연결 권한 범위에 없습니다."
  exit 2
fi

echo "== 2) 커밋 & 푸시 =="
cd "$DIR" || exit 1
if [ ! -d .git ]; then
  git init -q
  git remote add origin "https://github.com/$OWNER/$REPO.git"
  git checkout -q -b "$BRANCH"
fi
git add -A
git -c user.name="$OWNER" -c user.email="360724535+$OWNER@users.noreply.github.com" \
  commit -q -m "DSR 계산기 PWA 패키지 (manifest·service worker·아이콘)" || echo "(변경 사항 없음)"
git push -u origin "$BRANCH" 2>&1 | tail -5

echo "== 3) GitHub Pages 활성화 (main / root) =="
if gh api "repos/$OWNER/$REPO/pages" >/dev/null 2>&1; then
  gh api -X PUT "repos/$OWNER/$REPO/pages" -f "source[branch]=$BRANCH" -f "source[path]=/" 2>&1 | head -5
else
  gh api -X POST "repos/$OWNER/$REPO/pages" -f "source[branch]=$BRANCH" -f "source[path]=/" 2>&1 | head -5
fi

echo "== 4) Pages 정보 =="
gh api "repos/$OWNER/$REPO/pages" --jq '{status, html_url, source}' 2>&1
