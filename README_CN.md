# LPL 2026 Playoffs Analytics

**数据工程、无畏征召策略与职业选手研究**

[English](README.md) · [数据与复现](DATA_SOURCES.md) · [发布说明](RELEASE_NOTES_v1.0.0.md)

## 项目概览

队伍仍有机会选择某个英雄时，有多常选它？无畏征召会让双方已经选过的英雄在系列赛余下比赛中退出可选池。只看登场次数，很容易忽略选择空间如何改变。

本项目从关系数据库课程设计延伸到独立电竞研究。范围为 2026 LPL 第三赛段季后赛正赛。研究按最终分路重建选取时点，用 Python 和 SQL 交叉验证，并用录像抽样观察 Knight 的表现。

## 关键发现

- 瑞兹中单选取 11 次。开局禁用前可选 34 次，中单位选取前仅剩 13 次，条件选率从 32.4% 变为 84.6%。
- 第二局至第三局，首轮选择中单从 15/24 降至 7/24，逐场剔除后方向仍一致。瑞兹、奥莉安娜和阿卡丽合计从 11 次首轮选取降至 2 次。
- Knight 在八位中单中分均经济第一、分均伤害第四。逐场剔除后分均伤害排名在第二至第八之间。
- 五局交叉匹配的 15 分钟经济领先中，有两局在 25 分钟仍然领先却最终失利，含一个约数。该现象可用于选择复盘窗口，不能直接归因于选手。

## 数据规模

| 范围 | 已验证研究版本 |
|---|---|
| 赛事 | 8 队、12 场五局三胜系列赛、49 局 |
| 选手 | 41 人、490 条选手局、98 条中单记录 |
| 禁选 | 490 选、490 禁、94 名出现过的英雄 |
| 可选机会 | 6269 个英雄与决策组合，21 名中单英雄 |
| MySQL | 12 表、12 视图、4 次迁移 |
| 录像 | Knight 11 局、38 条时间戳检查、22 个中期检查点位置 |

## 仪表盘预览

本地可直接打开双语研究摘要。包括禁选回放和 Knight 复盘在内的七页交互功能需要另行授权的数据。界面截图和图表暂不随仓库分发。

## 研究报告

下列公开摘要对应最新三组研究。含逐局记录或私有审核标记的 PDF 保留在授权项目中。

- 中路英雄优先级与无畏征召调整 · [中文](reports/Meta_CN.md) · [English](reports/Meta_EN.md)
- Knight 表现与战术复盘 · [中文](reports/Knight_CN.md) · [English](reports/Knight_EN.md)
- 数据工程与分析系统架构 · [中文](reports/System_CN.md) · [English](reports/System_EN.md)


## 技术架构与方法

![数据处理与交付流程](assets/architecture/pipeline.svg)

[现行 ERD](assets/architecture/ERD.md) · [数据库迁移](sql/migrations) · [研究代码](research/analysis.py)

核对来源局号、选手和英雄映射，分开处理先选权与颜色。每个中单决策前剔除系列赛历史选取、本局已禁和已选英雄，禁用每局重置。中单选取次数除以可选机会得到条件选率，零机会时不定义。SQL 和 pandas 对照七组结果，同队同系列赛配对并逐场剔除。录像整数、约数、冲突、遮挡和提前结束分别存储。

## 快速开始

在仓库根目录使用 Python 3.12，创建环境后只执行对应系统的激活命令。

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS or Linux
source .venv/bin/activate
```

```sh
python -m pip install -r requirements.txt
python -m pip check
python -m pytest -q
python -m streamlit run app.py
```

打开 Streamlit 输出的本地地址，按 Ctrl+C 停止。公开预览和测试不需要数据库凭据。

如已安装 MySQL 8.4，可运行 `python -m research.schema_check "<mysqld 路径>"`，在独立临时实例建空库并验证对象。完整流程仅在私有副本中恢复 23 份授权输入后运行 `python scripts/replay.py`。详见[加载、数据库、私有测试与浏览器步骤](DATA_SOURCES.md)。

## 局限与来源

对手重复，分路为事后标记，无法确认战术意图。蛇女 49 局均被记录为禁用，实际机制未确认。赛事热修未核实。Knight 的 GD@15 仅七局匹配，另有一局冲突。18 个可读中期检查点中 13 个为约数，缺少准确经验差和连续兵线。

比赛来自 PEM.LOL，Games of Legends 和 RiftWise 用于核对，Riot Data Dragon 用于英雄标识，EpicSkillshot 录像用于人工抽样。见[发布核对表](PUBLICATION_CHECKLIST.md)。

项目源自关系数据库课程，后续独立研究使用 AI 辅助编程与编辑。未获校方、战队或 Riot Games 背书。

## 作者

**Sheng Huang**<br>
University of Wisconsin–Madison<br>
B.S. in Data Science<br>
[GitHub · will62h](https://github.com/will62h)
