# config.py
import os

# 模板配置
symbol_local_templates = {
    "glove": ["images/glove_canny_1.png", "images/glove_canny_2.png",
              "images/glove_canny_3.png", "images/glove_canny_4.png"],
    "log": ["images/log_canny_1.png", "images/log_canny_2.png",
            "images/log_canny_3.png", "images/log_canny_4.png"],
    "grass": ["images/grass_canny_1.png", "images/grass_canny_2.png",
              "images/grass_canny_3.png", "images/grass_canny_4.png"],
    "carrot": ["images/carrot_canny_1.png", "images/carrot_canny_2.png",
               "images/carrot_canny_3.png", "images/carrot_canny_4.png"],
    "bell": ["images/bell_canny_1.png", "images/bell_canny_2.png",
             "images/bell_canny_3.png", "images/bell_canny_4.png"],
    "bucket": ["images/bucket_canny_1.png", "images/bucket_canny_2.png",
               "images/bucket_canny_3.png", "images/bucket_canny_4.png"],
    "cabbage": ["images/cabbage_canny_1.png", "images/cabbage_canny_2.png",
                "images/cabbage_canny_3.png", "images/cabbage_canny_4.png"],
    "corn": ["images/corn_canny_1.png", "images/corn_canny_2.png",
             "images/corn_canny_3.png", "images/corn_canny_4.png"],
    "fork": ["images/fork_canny_1.png", "images/fork_canny_2.png",
             "images/fork_canny_3.png", "images/fork_canny_4.png"],
    # 需优化
    "fire": ["images/fire_canny_1.png", "images/fire_canny_2.png",
             "images/fire_canny_3.png", "images/fire_canny_4.png"],
    "scissors": ["images/scissors_canny_1.png", "images/scissors_canny_2.png",
                  "images/scissors_canny_3.png", "images/scissors_canny_4.png"],
    "wool": ["images/wool_canny_1.png", "images/wool_canny_2.png",
             "images/wool_canny_3.png", "images/wool_canny_4.png"],
    # 需优化
    "yarn": ["images/yarn_canny_1.png", "images/yarn_canny_2.png",
             "images/yarn_canny_3.png", "images/yarn_canny_4.png"],
    # 需优化
    "brush": ["images/brush_canny_1.png", "images/brush_canny_2.png",
              "images/brush_canny_3.png", "images/brush_canny_4.png"]
}

# 颜色条件配置
color_conditions = {
    "carrot": {
        1: [{"color_name": "红-橙红色", "min_ratio": 81, "max_ratio": 87},
            {"color_name": "红-橙红色", "min_ratio": 78, "max_ratio": 83}],
        2: [{"color_name": "红-橙红色", "min_ratio": 73, "max_ratio": 82},
            {"color_name": "红-橙红色", "min_ratio": 50, "max_ratio": 55}],
        3: [{"color_name": "红-橙红色", "min_ratio": 91, "max_ratio": 100},
            {"color_name": "红-橙红色", "min_ratio": 88, "max_ratio": 91}],
        4: [{"color_name": "红-橙红色", "min_ratio": 86, "max_ratio": 93},
            {"color_name": "红-橙红色", "min_ratio": 68, "max_ratio": 74}]
    },
    "grass": {
        1: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}],
        2: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}],
        3: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}],
        4: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}]
    },
    "log": {
        1: [{"color_name": "红-橙红色", "min_ratio": 60, "max_ratio": 69}],
        2: [{"color_name": "红-橙红色", "min_ratio": 62, "max_ratio": 72},
            {"color_name": "红-橙红色", "min_ratio": 60, "max_ratio": 67}],
        3: [{"color_name": "红-橙红色", "min_ratio": 92, "max_ratio": 100},
            {"color_name": "红-橙红色", "min_ratio": 80, "max_ratio": 86}],
        4: [{"color_name": "红-橙红色", "min_ratio": 95, "max_ratio": 100},
            {"color_name": "红-橙红色", "min_ratio": 85, "max_ratio": 95}]
    },
    "glove": {
        1: [{"color_name": "蓝-蓝紫色", "min_ratio": 89, "max_ratio": 96}],
        2: [{"color_name": "蓝-蓝紫色", "min_ratio": 93, "max_ratio": 100}],
        3: [{"color_name": "蓝-蓝紫色", "min_ratio": 93, "max_ratio": 100},
            {"color_name": "蓝-蓝紫色", "min_ratio": 87, "max_ratio": 93}],
        4: [{"color_name": "蓝-蓝紫色", "min_ratio": 80, "max_ratio": 95}]
    },
    "milk": {
        1: [{"color_name": "蓝-蓝紫色", "min_ratio": 86, "max_ratio": 96}],
        2: [{"color_name": "蓝-蓝紫色", "min_ratio": 75, "max_ratio": 88}],
        # 形状太简单，无法避免误检怎么办
        3: [{"color_name": "红-橙红色", "min_ratio": 50, "max_ratio": 70}],
        4: [{"color_name": "红-橙红色", "min_ratio": 50, "max_ratio": 70}]
    },
    "bell": {
        1: [{"color_name": "橙-橙黄色", "min_ratio": 95, "max_ratio": 99}],
        2: [{"color_name": "橙-橙黄色", "min_ratio": 95, "max_ratio": 99}],
        3: [{"color_name": "橙-橙黄色", "min_ratio": 73, "max_ratio": 80}],
        4: [{"color_name": "橙-橙黄色", "min_ratio": 95, "max_ratio": 99}]
    },
    "bucket": {
        1: [[{"color_name": "红-橙红色", "min_ratio": 42, "max_ratio": 47},
             {"color_name": "蓝-蓝紫色", "min_ratio": 40, "max_ratio": 47}]],
        2: [[{"color_name": "红-橙红色", "min_ratio": 46, "max_ratio": 53},
             {"color_name": "蓝-蓝紫色", "min_ratio": 35, "max_ratio": 42}]],
        3: [[{"color_name": "红-橙红色", "min_ratio": 94, "max_ratio": 98},
             {"color_name": "蓝-蓝紫色", "min_ratio":0.50, "max_ratio": 3}]],
        4: [{"color_name": "红-橙红色", "min_ratio": 90, "max_ratio": 100}]
    },
    "cabbage": {
        1: [{"color_name": "黄-黄绿色", "min_ratio": 93, "max_ratio": 99}],
        2: [[{"color_name": "橙-橙黄色", "min_ratio": 22, "max_ratio": 30},
            {"color_name": "黄-黄绿色", "min_ratio": 70, "max_ratio": 77}]],
        3: [[{"color_name": "橙-橙黄色", "min_ratio": 30, "max_ratio": 35},
            {"color_name": "黄-黄绿色", "min_ratio": 65, "max_ratio": 70}]],
        4: [[{"color_name": "橙-橙黄色", "min_ratio": 20, "max_ratio": 40},
            {"color_name": "黄-黄绿色", "min_ratio": 60, "max_ratio": 80}]]
    },
    "corn": {
        1: [[{"color_name": "黄-黄绿色", "min_ratio": 50, "max_ratio": 58},
             {"color_name": "橙-橙黄色", "min_ratio": 41, "max_ratio": 50}]],
        2: [[{"color_name": "橙-橙黄色", "min_ratio": 72, "max_ratio": 81},
             {"color_name": "黄-黄绿色", "min_ratio": 11, "max_ratio": 20}]],
        3: [[{"color_name": "橙-橙黄色", "min_ratio": 46, "max_ratio": 52},
             {"color_name": "黄-黄绿色", "min_ratio": 46, "max_ratio": 51}]],
        4: [{"color_name": "橙-橙黄色", "min_ratio": 90, "max_ratio": 96}]
    },
    "fork": {
        1: [[{"color_name": "橙-橙黄色", "min_ratio": 57, "max_ratio": 80},
             {"color_name": "红-橙红色", "min_ratio": 52, "max_ratio": 63}],
            [{"color_name": "红-橙红色", "min_ratio": 20, "max_ratio": 48},
             {"color_name": "橙-橙黄色", "min_ratio": 29, "max_ratio": 45}],
            [{"color_name": "红-橙红色", "min_ratio": 10, "max_ratio": 16},
             {"color_name": "橙-橙黄色", "min_ratio": 16, "max_ratio": 21},
             {"color_name": "黄-黄绿色", "min_ratio": 66, "max_ratio": 69}]
            ],
        2: [[{"color_name": "红-橙红色", "min_ratio": 70, "max_ratio": 80},
             {"color_name": "橙-橙黄色", "min_ratio": 18, "max_ratio": 30}],
            [{"color_name": "红-橙红色", "min_ratio": 52, "max_ratio": 67},
             {"color_name": "橙-橙黄色", "min_ratio": 23, "max_ratio": 35},
             {"color_name": "黄-黄绿色", "min_ratio": 0, "max_ratio": 29}]],
        3: [[{"color_name": "红-橙红色", "min_ratio": 70, "max_ratio": 85},
             {"color_name": "橙-橙黄色", "min_ratio": 10, "max_ratio": 25}],
            [{"color_name": "红-橙红色", "min_ratio": 27, "max_ratio": 35},
             {"color_name": "橙-橙黄色", "min_ratio": 18, "max_ratio": 28},
             {"color_name": "黄-黄绿色", "min_ratio": 43, "max_ratio": 50}]],
        4: [[{"color_name": "红-橙红色", "min_ratio": 57, "max_ratio": 80},
             {"color_name": "橙-橙黄色", "min_ratio": 20, "max_ratio": 40}],
            [{"color_name": "红-橙红色", "min_ratio": 8, "max_ratio": 25},
             {"color_name": "橙-橙黄色", "min_ratio": 8, "max_ratio": 32},
             {"color_name": "黄-黄绿色", "min_ratio": 50, "max_ratio": 80}]]
    },
    "fire": {
        1: [[{"color_name": "红-橙红色", "min_ratio": 92, "max_ratio":96},
             {"color_name": "橙-橙黄色", "min_ratio": 4, "max_ratio": 7}]],
        2: [[{"color_name": "红-橙红色", "min_ratio": 86, "max_ratio": 81},
             {"color_name": "橙-橙黄色", "min_ratio": 8, "max_ratio": 13}]],
        3: [[{"color_name": "红-橙红色", "min_ratio": 83, "max_ratio": 91},
             {"color_name": "橙-橙黄色", "min_ratio": 8, "max_ratio": 15}]],
        4: [[{"color_name": "红-橙红色", "min_ratio": 80, "max_ratio": 91},
             {"color_name": "橙-橙黄色", "min_ratio": 8, "max_ratio": 18}]]
    },
    "scissors": {
        1: [{"color_name": "红-橙红色", "min_ratio": 84, "max_ratio": 95}],
        2: [{"color_name": "红-橙红色", "min_ratio": 90, "max_ratio": 98}],
        3: [{"color_name": "红-橙红色", "min_ratio": 85, "max_ratio": 97}],
        4: [{"color_name": "红-橙红色", "min_ratio": 88, "max_ratio": 93}]
    },
    "wool": {
        1: [{"color_name": "橙-橙黄色", "min_ratio": 85, "max_ratio": 96}],
        2: [{"color_name": "橙-橙黄色", "min_ratio": 88, "max_ratio": 96}],
        3: [{"color_name": "橙-橙黄色", "min_ratio": 93, "max_ratio": 99}],
        4: [{"color_name": "橙-橙黄色", "min_ratio": 94, "max_ratio": 100}]
    },
    "yarn": {
        1: [{"color_name": "粉紫-粉红色", "min_ratio": 93, "max_ratio": 99}],
        2: [{"color_name": "粉紫-粉红色", "min_ratio": 89, "max_ratio": 99}],
        3: [{"color_name": "粉紫-粉红色", "min_ratio": 93, "max_ratio": 99}],
        4: [{"color_name": "粉紫-粉红色", "min_ratio": 91, "max_ratio": 97},
            {"color_name": "粉紫-粉红色", "min_ratio": 75, "max_ratio": 85}]
    },
    "brush": {
        1: [{"color_name": "蓝-蓝紫色", "min_ratio": 89, "max_ratio": 94}],
        2: [[{"color_name": "红-橙红色", "min_ratio": 53, "max_ratio": 60},
             {"color_name": "蓝-蓝紫色", "min_ratio": 36, "max_ratio": 43}]],
        3: [{"color_name": "蓝-蓝紫色", "min_ratio": 80, "max_ratio": 89}],
        4: [{"color_name": "红-橙红色", "min_ratio": 90, "max_ratio": 97}]
    },

}

# 配置参数（全局）
match_threshold = 0.37
duplicate_threshold = 20
cluster_threshold = 15
adjacency_threshold = 50

# 游戏窗口配置
GAME_WINDOW_TITLE = "羊了个羊"  # 游戏窗口标题

# 运行模式配置
USE_STATIC_SCREENSHOT = False
STATIC_SCREENSHOT_PATH = "images/test_2.png"

# 自动化执行配置
ENABLE_AUTOMATION = True
ENABLE_CONTINUOUS_AUTOMATION = True
AUTOMATION_DRY_RUN = False
AUTOMATION_MOVE_DURATION = 0.05
AUTOMATION_PRE_CLICK_DELAY = 0.10
AUTOMATION_POST_CLICK_DELAY = 0.10
AUTOMATION_SETTLE_DELAY = 1.20
ESC_POLL_INTERVAL = 0.05
SLOT_MAX_CAPACITY = 7
SHOW_VISUALIZATION = False

# 截图路径（默认）
screenshot_path = "images/screenshots/game_screenshot.png"
path = screenshot_path


# 区域坐标配置（根据实际游戏窗口调整）
x1_main, y1_main = 88, 190  # 牌堆区域左上角
x2_main, y2_main = 536, 792  # 牌堆区域右下角
x1_slot, y1_slot = 32, 893  # 卡槽区域左上角
x2_slot, y2_slot = 592, 1000  # 卡槽区域右下角
