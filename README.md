# 守夜人 / Nightwatch

双人同屏、共用一套键盘的俯视角生存游戏：守卫和工程师一起守住发电机，直到黎明。

当前切片是**爬行者的十波**：简体中文标题画面、Enter 开始、守卫（WASD）与工程师（方向键）的八方向移动、空格挥砍、回车脉冲、从场外预警点涌入的爬行者、击杀齿轮、清场后的无倒计时整备期、双方就绪开下一波、第十波后的黎明胜利、发电机归零失败、结算重开／回标题，以及 P 暂停／继续。冲锋者、爆破者、玩家倒地与救援、炮塔、引导修理、升级目录和升级尚未包含在本切片中。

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
| Enter / 小键盘 Enter | 标题开始一局；工程师发射脉冲；整备期切换工程师就绪；结算开始新一局 |
| W A S D | 守卫八方向移动 |
| 空格 | 守卫挥砍；整备期切换守卫就绪 |
| 方向键 | 工程师八方向移动 |
| P | 场地与整备期中暂停；暂停中继续 |
| Esc | 暂停中返回标题；胜利／失败结算返回标题 |

- 斜向输入会归一化，速度与正向移动相同；玩家身体被场地边界挡住，不会互相阻挡，也不会被发电机阻挡。
- 朝向跟随最近一次非零移动输入；原地不动时保持原朝向。两名玩家初始朝下。
- 守卫按住空格，冷却好了就自动朝面向挥砍：110° 扇形、92 px 内的所有爬行者各受 34 伤害，可边移动边攻击，无弹药、无误伤、无击退。
- 工程师按住 Enter，冷却好了就自动朝面向发射单发脉冲：弹速 760 px/s，最大射程 520 px，命中路径上第一个爬行者造成 14 伤害后消失，不穿透、不误伤、可边移动边射击。
- 冷却按 60 Hz 固定步向上取整到整 tick：守卫 0.46 秒为 28 tick，工程师 0.36 秒为 22 tick；爬行者 0.75 秒攻击间隔为 45 tick。
- 爬行者有 26 生命、85 px/s 移速，只走向发电机，到近身范围后停下，每 0.75 秒对发电机造成 7 伤害；它穿行玩家和其他怪物，不伤害玩家。每个出生点先预警，怪物从场地边缘外进入。
- 十波的爬行者数量依次是 8、10、12、14、16、18、20、22、26、30。只有该波计划出场的爬行者全部出生并被击杀才清场，没有波次时限。
- 每击杀一只爬行者自动把 3 齿轮记入共享池；HUD 显示波次、齿轮和发电机生命。本切片还没有商店或升级目录。
- 清空第 1 至第 9 波后进入无倒计时整备期；两人分别用空格／Enter 切换自己的就绪状态，HUD 下方显示两人状态，两人同时就绪就立刻开始下一波并清除就绪状态。
- 清空第十波直接进入黎明胜利结算，不再刷怪、不进整备期；发电机生命归零立即失败。结算按 Enter 开全新一局并清零状态，按 Esc 回标题；P 仍可暂停和继续。
- 暂停时整个规则模拟冻结；恢复后从同一个 tick、同一个位置精确继续。暂停中按 Esc 回到干净的标题状态，再按 Enter 是全新的一局，不残留上一局状态。

## 测试

```powershell
.\.venv\Scripts\python.exe -m pytest
```

测试覆盖开局初始值、双人移动、斜向归一化、边界、朝向、穿越玩家与发电机、暂停／继续、返回标题与复位、输入帧键位映射、同一输入序列的确定性、快照不可变、规则核心不导入 Pygame 或随机数；也覆盖守卫与工程师的攻击、冷却、射程、命中与不误伤，爬行者的预警、生成、移动、停止和发电机伤害，十波数量与清场条件，齿轮入账，整备期与就绪，胜利、失败、重开和暂停，以及用 Pygame 虚拟视频驱动启动应用并进入第 1 波的无窗口冒烟。全部通过且没有跳过项。

## 架构

```
nightwatch/
  core/          纯 Python 规则核心，不导入 Pygame，也不使用随机数
    data.py      数值、十波脚本与固定出生点数据
    session.py   GameSession：唯一规则入口，固定 1/60 秒推进
    input.py     InputFrame / PlayerInput：一个固定步的语义输入
    snapshot.py  不可变的 GameSnapshot 与领域枚举
    events.py    本步的领域事件（开始、暂停、继续、返回标题、挥砍、脉冲、命中、击杀、整备、就绪切换、开波、胜利、失败）
    rules.py     单步移动、攻击、生成、怪物、整备期与结算规则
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
    InputFrame(guard=PlayerInput(move=Vec2(1.0, 0.0), attack_held=True))
)
snapshot = result.snapshot  # 不可变；等价于 session.snapshot
events = result.events      # 本步事件；等价于 session.events
```

- `GameSession.step(frame)` 一次只推进一个固定步（`FIXED_DT = 1/60` 秒）。标题、暂停和结算期间不推进规则 tick；阶段切换本身占用该步，下一次步进才继续模拟。
- 渲染与测试只读取 `GameSnapshot`；音频和界面提示只读取领域事件。
- Pygame 外壳用累积时间决定本帧执行几个固定步；按键边沿（如 Enter、P、Esc）只交给本帧第一个固定步，补步只读取按住状态，不会把一次暂停键处理两次。
- `InputFrame` 的移动、攻击按住／按下已用于本切片；举盾、交互、放炮塔和目录导航字段留给后续切片。
