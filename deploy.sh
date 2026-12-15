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
if ('serviceWorker' in navigator) {
  window.addEventListener('load', function() {
    navigator.serviceWorker.register('./sw.js').catch(function() {});
  });
}
</script>
</body>"""
out = src.replace('<meta name="color-scheme" content="light dark">', pwa_head, 1).replace('</body>', pwa_sw, 1)

# 미니앱과 PWA 모두 /se/l/cp 브릿지 링크를 쓴다(이전 quickPriceSearch가 남아 있으면 치환).
kb_old = 'href="https://kbland.kr/main/quickPriceSearch?buildingType=apartment&district=2729000000"'
kb_new = 'href="https://kbland.kr/se/l/cp?buildingType=apartment&district=2729000000"'
if out.count(kb_old) == 1:
    out = out.replace(kb_old, kb_new, 1)
elif out.count(kb_new) != 1:
    raise SystemExit("KB_LINK_PATCH_FAILED: KB시세 링크를 정확히 1곳에서 찾지 못했습니다(old=%d, new=%d)." % (out.count(kb_old), out.count(kb_new)))

if 'https://kbland.kr/se/l/cp?buildingType=apartment&district=2729000000' not in out:
    raise SystemExit("KB_LINK_CHECK_FAILED: 새 KB시세 URL이 확인되지 않습니다.")

Path("$DIR/index.html").write_text(out, encoding="utf-8")
print("PWA KB시세 링크 -> https://kbland.kr/se/l/cp?buildingType=apartment&district=2729000000 반영 완료")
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
