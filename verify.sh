#!/usr/bin/env bash
# 배포 후 실서빙 검증: 각 자원의 HTTP 상태·Content-Type 확인
BASE="${1:-https://p71021jw.github.io/dsr-calculator}"
for p in "/" "/index.html" "/manifest.webmanifest" "/sw.js" "/icon-192.png" "/icon-512.png"; do
  url="$BASE$p"
  out=$(curl -sS -L -o /dev/null -w "%{http_code} %{content_type} %{size_download}" "$url" 2>&1)
  echo "$p -> $out"
done
