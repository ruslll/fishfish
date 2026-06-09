# Changelog

## [Unreleased]

### Added
- CI/CD: GitHub Actions for test (multi-Python 3.11/3.12) and PyPI publish
- pyproject.toml for `pip install -e .` and `pip install fishfish`
- CLI entry points: `fishfish-grade`, `fishfish-scan`, `fishfish-login`

## v0.2.0 (2026-06-09)

### Added
- 算法 v0.2: 残值公式 + 卖家信用 + 性价比综合分
- deal-grader.py 独立评分模块（CLI + Python API）
- 5 品类准则: 充电宝/SSD/HUB/耳机/镜头
- 适应性准则: 加新品类走 4 步法扩展
- scanner: 详情页抓取 + 真商品 URL + 飞书推送
- 12 个单元测试全过

### Fixed
- scanner parser bug: 价格标题错位
- lark-cli 路径探测 + bot 身份
- run-batch.sh 硬编码 hermes venv python
- chat_id fallback 修正

## v0.1.0 (2026-06-09 上午)

### Added
- market-scanner.py 第一版
- 5 个 cron 跑 4 个 batch
- 推飞书 home
