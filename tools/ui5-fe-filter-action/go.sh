#!/bin/bash
# 사용: tools/ui5-fe-filter-action/go.sh '<cases JSON>'   (UI5V 로 UI5 버전 고정 가능, 기본 1.148.12)  (RUN=run_sel.js 로 selectByFilter 버튼)
D=$(dirname $(readlink -f $0)); pkill -f "python fwd.py"; sleep 1
(cd $D; UI5V=${UI5V:-1.148.12} python fwd.py > fwd.log 2>&1 &)
for i in $(seq 40); do curl -s --noproxy 127.0.0.1 -o /dev/null http://127.0.0.1:8767/index.html && break; sleep 1; done
NODE_PATH=$(npm root -g) timeout 600 node $D/${RUN:-run.js} "$1"; pkill -f "python fwd.py"
