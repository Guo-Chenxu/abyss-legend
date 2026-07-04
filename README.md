# 深渊传说（Abyss Legend）

《深渊传说》是一款运行在终端中的回合制 Roguelike 地牢探索游戏。玩家扮演勇者，在随机生成的深渊地牢中探索房间、遭遇怪物、拾取武器护甲与消耗品，并通过楼梯深入更危险的楼层。

游戏特性：

- 终端 `curses` 渲染界面
- 随机房间与走廊地牢
- 回合制移动、战斗与敌人 AI
- 视野 / 已探索区域系统
- 武器、护甲、药水、卷轴等物品
- 每 10 层出现章节 Boss
- 楼层缓存、5 个存档槽、永久死亡
- 历史最高分记录
- 提供完整复现提示词，可通过 `docs/prompts/abyss-legend.md` 让 AI 从零复现游戏

## 截图

> 截图占位符：后续可在这里放游戏运行截图。

![Abyss Legend screenshot](docs/asset/game.png)

## 环境要求

- Python 3.10+
- 支持 `curses` 的终端
- 推荐终端尺寸至少：`112 列 × 40 行`

> 运行游戏本身只使用 Python 标准库，无第三方运行时依赖。

## 安装

> 非开发和测试可跳过本步骤

可选：创建虚拟环境。

```bash
conda create -n abyss python=3.10
conda activate abyss
```

安装依赖：

```bash
pip install -r requirements.txt
```

`requirements.txt` 主要用于开发和测试；游戏运行不需要额外第三方库。

## 启动游戏

```bash
python main.py
```

## 操作说明

- `W/A/S/D` 或方向键：移动
- `G`：拾取脚下物品
- `I`：打开 / 关闭背包
- 背包内：`U` / `E` / `Enter` 使用或装备，`X` 丢弃
- `<`：上楼
- `>`：下楼
- `Q`：保存并退出

## 运行测试

```bash
pytest tests/ -v
```
