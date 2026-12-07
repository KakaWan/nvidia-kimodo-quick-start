# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import os

from kimodo.assets import DEMO_EXAMPLES_ROOT
from kimodo.model.registry import (
    AVAILABLE_MODELS,
    DEFAULT_MODEL,
    FRIENDLY_NAMES,
    get_datasets,
    get_model_info,
    get_models_for_dataset_skeleton,
    get_short_key_from_display_name,
    get_skeleton_display_name,
    get_skeleton_display_names_for_dataset,
    get_skeleton_key_from_display_name,
    get_skeletons_for_dataset,
    get_versions_for_dataset_skeleton,
    resolve_to_short_key,
)

SERVER_NAME = os.environ.get("SERVER_NAME", "0.0.0.0")
SERVER_PORT = int(os.environ.get("SERVER_PORT", "7860"))
HF_MODE = os.environ.get("HF_MODE", False)

# HF mode: user queue and session limit (override via env in Spaces)
MAX_ACTIVE_USERS = int(os.environ.get("MAX_ACTIVE_USERS", "5"))
MAX_SESSION_MINUTES = float(os.environ.get("MAX_SESSION_MINUTES", "5.0"))

DEFAULT_PLAYBACK_SPEED = 1.0
# default start duration is 6.0 sec, but model can handle up to 10 sec
DEFAULT_CUR_DURATION = 6.0
DEFAULT_PROMPT = "A person walks forward."
MIN_DURATION = 2.0
MAX_DURATION = 10.0

SHOW_TRANSITION_PARAMS = True
INIT_POSTPROCESSING = True
NB_TRANSITION_FRAMES = 5

LIGHT_THEME = dict(
    floor=(220, 220, 220),
    grid=(180, 180, 180),
)

# Dark theme: slightly lighter grid and floor for better visibility and less flat black
DARK_THEME = dict(
    floor=(48, 48, 52),
    grid=(105, 105, 110),
)

EXAMPLES_ROOT_DIR = str(DEMO_EXAMPLES_ROOT)

# Model list and paths from kimodo registry (all models: Kimodo + TMR)
MODEL_NAMES = tuple(AVAILABLE_MODELS)
MODEL_EXAMPLES_DIRS = {name: os.path.join(EXAMPLES_ROOT_DIR, name) for name in MODEL_NAMES}
# Display labels for backward compatibility (short_key -> display name)
MODEL_LABELS = {name: FRIENDLY_NAMES.get(name, f"Model ({name})") for name in MODEL_NAMES}
MODEL_LABEL_TO_NAME = {label: name for name, label in MODEL_LABELS.items()}

# -----------------------------------------------------------------------------
# Demo UI copy
# -----------------------------------------------------------------------------

DEMO_UI_QUICK_START_CORE_MD = """
### 视角控制
- **左键拖动**：旋转视角
- **右键拖动**：平移视角
- **鼠标滚轮**：缩放视角

### 播放控制
- **空格键 (Space)**：播放 / 暂停
- **← / → 方向键**：逐帧前进或后退，也可直接点击帧号跳转
- **时间轴内上下滚动**：左右平移时间轴
- **时间轴内 Shift + 滚轮**：放大 / 缩小时间轴

### 提示词（Prompt）
- **双击**提示词条即可编辑文本（建议使用英文描述动作）
- **拖动提示词条右边缘**可拉长或缩短动作时长（2–10 秒）
- **点击时间轴空白处**可新增分段提示词
- **右键点击**提示词条可删除

### 动作生成
- 在右侧 **生成** 面板中切换模型或调整参数
- 也可以直接加载预设 **示例** 体验效果
- 点击绿色 **生成动作** 按钮即可生成 3D 动作

### 运动学约束（可选）
- 建议先生成一次基础动作后再按需添加约束
- **左键点击**时间轴中的约束轨道（Full-Body 全身 / 2D Root 地面路径 / 手脚末端等）即可添加关键帧约束
- **右键点击**约束点可删除
- **编辑约束姿态**：
    - 将播放头移至目标帧
    - 在“约束控制”折叠栏中点击 **进入编辑模式**
"""

DEMO_UI_QUICK_START_MODAL_MD = (
    DEMO_UI_QUICK_START_CORE_MD
    + """

完整教程请切换至右侧 **使用说明** 标签页查看。
"""
)

DEMO_UI_INSTRUCTIONS_TAB_MD = (
    """
## Kimodo 交互式动作生成使用指南

"""
    + DEMO_UI_QUICK_START_CORE_MD
    + """

---

### 动作生成步骤

1. **编辑提示词**：在底部时间轴双击提示词条，输入英文动作描述（例如 `A person walks forward.`）
2. **调整时长**：拖动提示词条右边缘调整每段动作时长（2–10 秒）
3. **添加约束（可选）**：
   - 点击 **进入编辑模式** 调整角色姿态
   - 在时间轴对应轨道上添加关键帧或区间约束（详见下文）
4. **点击“生成动作”**：等待扩散模型生成 3D 动作
5. 如果一次生成了多个样本（生成数量 > 1），**直接点击 3D 场景中的某个人物网格**即可选中保留该版本

### 时间轴与约束编辑

**添加约束：**
1. 点击约束轨道任意帧即可基于当前姿态创建关键帧约束
2. 按住 `Ctrl/Cmd` + 左键拖动可创建区间约束，或拖动关键帧边缘扩展为区间
3. 点击 **进入编辑模式** 可在添加约束前后手动微调角色关节姿态

**约束类型说明：**
- **Full-Body（全身姿态）**：约束角色该帧的完整全身骨骼姿态
- **2D Root（地面路径）**：约束角色在地面上的移动轨迹与朝向
  - 勾选 **生成连续平滑路径** 可生成连续平滑的地面路线
- **End-Effectors（末端执行器）**：分别约束左手、右手、左脚、右脚的 3D 位置与朝向

**移动与删除：**
- **拖动**关键帧或区间即可调整到其他帧
- **右键点击**关键帧或区间即可删除
- 点击 **清空全部约束** 可一键重置

**实用技巧：**
- 进入编辑模式后会显示可拖拽的骨骼控制器（Gizmo）用于精确定位
- 使用 **吸附到约束** 可将当前帧角色姿态对齐到已有约束

### 保存与加载

在 **加载 / 保存** 折叠栏中可保存或重新载入动作、约束文件，保存 **示例** 会同时保存约束、动作与生成参数。

### 可视化选项

切换至右侧 **可视化** 标签页可以：
- 开关蒙皮网格（Mesh）与骨骼（Skeleton）显示
- 调节网格透明度
- 显示 / 隐藏足部触地标记（Foot Contacts）
- 切换浅色 / 深色界面主题
"""
)

DEMO_UI_INSTRUCTIONS_TAB_MD_ZH = DEMO_UI_INSTRUCTIONS_TAB_MD

DEMO_UI_INSTRUCTIONS_TAB_MD_EN = """
## How to Use This Demo

### Camera
- **Left-drag**: rotate
- **Right-drag**: pan
- **Scroll**: zoom

### Playback
- **Space** to play/pause
- **←/→** to step frames, or click the frame number.
- **Scroll up/down** in the timeline: move left/right
- **Shift + scroll** in the timeline: zoom in/out

### Prompts
- **Double-click** a text prompt to edit it.
- **Click and drag** the right edge of a prompt box to extend/shorten it.
- **Click empty space** to add a prompt.
- **Right-click** a prompt to delete it.

### Generate
- Go to the **Generate** tab to modify options
- It is also possible to **load** examples
- Click **Generate** to generate a motion

### Constraints
- This is **optional**: best used after a first generation
- **Click** in the timeline tracks (Full-Body / 2D Root / Hands / Feet) to add a constraint.
- **Right-click** on a constraint to delete it.
- To **edit** a constraint:
    - Move playback to the target frame
    - Click **Enter Editing Mode** in the Constraints section.

---

### Generating Motion (step-by-step)

1. **Edit the text prompts** in the timeline (e.g., "A person walks forward.")
2. **Modify the duration** by moving the right edge of each prompt (2–10 seconds)
3. **Add constraints** (optional) to control the motion
4. **Click Generate** to create the motion
5. If generating multiple samples, **click on a mesh** in the 3D scene to select which one to keep
"""
