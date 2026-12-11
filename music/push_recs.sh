#!/usr/bin/env bash
git config user.name "raymusic-bot"
git config user.email "raymusic-bot@users.noreply.github.com"
git add music/recs.json
git diff --cached --quiet && exit 0
git commit -qm "Shorts 추천 $(TZ=Asia/Seoul date +%m/%d\ %H:%M)"
for i in 1 2 3 4; do git pull -q --rebase && git push -q && exit 0; sleep 7; done
exit 1
