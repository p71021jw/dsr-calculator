#!/usr/bin/env bash
# DSR 계산기 PWA → GitHub Pages 배포
# 선행 조건: p71021jw/dsr-calculator 저장소가 존재하고 Pickle GitHub 연결이 그 저장소에 접근 가능해야 함.
set -uo pipefail

OWNER=p71021jw
REPO=dsr-calculator
DIR="$(cd "$(dirname "$0")" && pwd)"
BRANCH=main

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
