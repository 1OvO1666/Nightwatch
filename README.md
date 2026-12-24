# 守夜人 / Nightwatch

双人同屏、共用一套键盘的俯视角生存游戏：守卫和工程师一起守住发电机，直到黎明。

当前切片完成了**行走骨架**：简体中文标题画面、Enter 开始、守卫（WASD）与工程师（方向键）的八方向移动、斜向归一化、场地边界、朝向跟随、P 暂停／继续、暂停中 Esc 返回标题并复位。敌人、攻击、波次、倒地、炮塔、升级目录和升级尚未包含在本切片中。

## 环境与安装

需要 Python 3.13。运行时依赖（`pygame-ce==2.5.8`）与开发依赖（`pytest`）都声明在 [pyproject.toml](pyproject.toml) 中；没有其他运行时依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

已有环境的仓库根目录可以直接启动，不要求先做可编辑安装：

```powershell
.\.venv\Scripts\python.exe -m nightwatch
```

也可以激活虚拟环境后运行 `python -m nightwatch`（Linux/macOS 同理）。窗口固定为 1280×720、60 FPS，关闭窗口即退出。

## 当前操作

| 按键 | 动作 |
| --- | --- |
| Enter | 在标题画面开始一局全新的守夜 |
| W A S D | 守卫八方向移动 |
| 方向键 | 工程师八方向移动 |
| P | 场地中暂停；暂停中继续 |
| Esc | 暂停中返回标题（标题和场地中不触发其他操作） |

- 斜向输入会归一化，速度与正向移动相同。
- 玩家身体被场地边界挡住，不会互相阻挡，也不会被发电机阻挡。
- 朝向跟随最近一次非零移动输入；原地不动时保持原朝向。两名玩家初始朝下。
- 暂停时整个规则模拟冻结；恢复后从同一个 tick、同一个位置精确继续。
- 暂停中按 Esc 回到干净的标题状态，再按 Enter 是全新的一局，不残留上一局状态。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest
```

测试覆盖开局初始值、双人移动、斜向归一化、边界、朝向、穿越玩家与发电机、暂停／继续、返回标题与复位、输入帧键位映射、同一输入序列的确定性、快照不可变、规则核心不导入 Pygame 或随机数，以及用 Pygame 虚拟视频驱动启动应用并进入标题与场地的无窗口冒烟。全部通过且没有跳过项。

## 架构

```
nightwatch/
  core/          纯 Python 规则核心，不导入 Pygame，也不使用随机数
    session.py   GameSession：唯一规则入口，固定 1/60 秒推进
    input.py     InputFrame / PlayerInput：一个固定步的语义输入
    snapshot.py  不可变的 GameSnapshot 与领域枚举
    events.py    本步的领域事件（开始、暂停、继续、返回标题）
    rules.py     初始数值、场地常量与单步移动规则
  keyboard.py    Pygame 键盘适配：按键事件 → InputFrame 的按下／按住／松开
  render.py      只读快照的程序绘制渲染器（全部为 Pygame 图元）
  app.py         窗口、累积时间固定步循环、事件与输入适配
  __main__.py    python -m nightwatch 入口
tests/
```

规则的核心使用方式：

```python
from nightwatch.core import GameSession, InputFrame, PlayerInput, Vec2

session = GameSession()
session.step(InputFrame(confirm_pressed=True))  # Enter：开始新局
result = session.step(
    InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0)))
)
snapshot = result.snapshot  # 不可变；等价于 session.snapshot
events = result.events      # 本步事件；等价于 session.events
```

- `GameSession.step(frame)` 一次只推进一个固定步（`FIXED_DT = 1/60` 秒）。标题、暂停期间不推进规则 tick；阶段切换本身占用该步，下一次步进才继续模拟。
- 渲染与测试只读取 `GameSnapshot`；音频和界面提示只读取领域事件。
- Pygame 外壳用累积时间决定本帧执行几个固定步；按键边沿（如 Enter、P、Esc）只交给本帧第一个固定步，补步只读取按住状态，不会把一次暂停键处理两次。
- `InputFrame` 已预留后续切片的语义命令字段（攻击、举盾、交互、放炮塔、目录导航）；本切片的规则只消费移动与全局确认／取消／暂停。
