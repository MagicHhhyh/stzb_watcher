#!/bin/bash
# 批量解决 rebase 冲突 - 保留 debug-version (theirs) 的版本

echo "开始批量解决冲突..."

# 核心 Python 文件 - 保留 debug-version 版本
git checkout --theirs api_server.py
git checkout --theirs battle_engine_adapter.py
git checkout --theirs sim_data.py

# world_scene 模块
git checkout --theirs world_scene/api.py
git checkout --theirs world_scene/models.py
git checkout --theirs world_scene/parser.py
git checkout --theirs world_scene/state_store.py

# score_center 模块
git checkout --theirs score_center/aggregation.py
git checkout --theirs score_center/api.py
git checkout --theirs score_center/repository.py
git checkout --theirs score_center/service.py

# 前端文件
git checkout --theirs static/app2.js
git checkout --theirs static/dashboard.html

# 文档和 README - 保留 origin/main 版本
git checkout --ours README.md

# battle-engine (Kotlin) - 保留 origin/main 版本
git checkout --ours battle-engine/src/main/kotlin/com/stzb/battle/core/BattleConfigRepository.kt

# Android 相关文件 - 全部保留 origin/main 版本
for file in $(git diff --name-only --diff-filter=U | grep "^astzb/"); do
    echo "处理 Android 文件: $file"
    git checkout --ours "$file"
done

# 测试文件 - 保留 debug-version 版本
for file in $(git diff --name-only --diff-filter=U | grep "^test/"); do
    echo "处理测试文件: $file"
    git checkout --theirs "$file"
done

# 文档文件 - 保留 origin/main 版本
for file in $(git diff --name-only --diff-filter=U | grep "^docs/"); do
    echo "处理文档文件: $file"
    git checkout --ours "$file"
done

# 添加所有已解决的文件
git add -A

echo "冲突解决完成！"
echo "请运行: git rebase --continue"
