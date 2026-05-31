import ctypes
import time
from collections.abc import Mapping

import pyautogui as pa

from screenshot import activate_window_by_title


VK_ESCAPE = 0x1B    # ESC键的Windows虚拟键码


# 实时检测 ESC 键是否被按下
def is_escape_pressed():
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)
    except Exception:
        return False


# 在等待过程中持续检测 ESC 键，允许用户随时中断等待
def wait_with_escape(seconds, poll_interval=0.05):
    end_time = time.time() + max(seconds, 0)
    while time.time() < end_time:
        if is_escape_pressed():
            return False
        sleep_seconds = min(poll_interval, max(end_time - time.time(), 0))
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)
    return True


# 从 best_action 字典中提取要点击的卡牌的相对坐标
def extract_click_target(best_action):
    if not isinstance(best_action, Mapping):
        raise TypeError("best_action 必须是包含 coords 的字典")

    coords = best_action.get("coords")
    if not coords or len(coords) != 2:
        raise ValueError("best_action 中缺少合法的 coords 坐标")

    x, y = coords
    return int(round(x)), int(round(y))


# 将窗口内的图像相对坐标转换为屏幕上的绝对坐标
def translate_to_screen_coords(image_coords, window_context):
    """
    :param image_coords：图像内的相对坐标
    :param window_context：窗口上下文字典，必须包含left（窗口左边界）、top（窗口上边界）、width（窗口宽）、height（窗口高）；
    :return: 屏幕上的绝对坐标
    """
    if not isinstance(window_context, Mapping):
        raise TypeError("window_context 必须是包含窗口位置的字典")

    required_keys = ("left", "top", "width", "height")
    for key in required_keys:
        if key not in window_context:
            raise ValueError(f"window_context 缺少字段: {key}")

    image_x, image_y = image_coords
    width = int(window_context["width"])
    height = int(window_context["height"])
    if not (0 <= image_x < width and 0 <= image_y < height):
        raise ValueError(
            f"点击坐标超出截图范围: image_coords={image_coords}, window_size=({width}, {height})"
        )

    # 图像相对坐标 → 屏幕绝对坐标：窗口左上角 + 图像内偏移
    screen_x = int(window_context["left"]) + image_x
    screen_y = int(window_context["top"]) + image_y
    return screen_x, screen_y


def execute_best_action_click(
    best_action,
    window_context,
    move_duration=0.05,
    pre_click_delay=0.10,
    post_click_delay=0.10,
    dry_run=False,
):
    """
    :param best_action：包含要点击的卡牌信息的字典，必须包含 "card_id"、"card_type"、"coords"（图像内相对坐标）等字段
    :param window_context：包含窗口位置和大小的字典，必须包含 "left"、"top"、"width"、"height" 等字段；如果包含 "window_title"，会尝试激活该窗口
    :param move_duration：鼠标移动到目标位置的持续时间
    :param pre_click_delay：移动后、点击前的等待时长（秒）
    :param post_click_delay：点击后的等待时长（秒
    :param dry_run：干运行标识（True = 仅打印，不执行真实点击）
    """
    # 激活目标窗口（若有窗口标题）
    active_window_context = dict(window_context)
    window_title = active_window_context.get("window_title")
    if window_title:
        active_window_context.update(activate_window_by_title(window_title))    # 调用 screenshot 模块的函数，激活指定标题的窗口，并返回窗口最新的 left/top/width/height

    # 提取并转换坐标
    image_coords = extract_click_target(best_action)
    screen_coords = translate_to_screen_coords(image_coords, active_window_context)

    click_payload = {
        "card_id": best_action.get("card_id"),
        "card_type": best_action.get("card_type"),
        "image_coords": image_coords,   # 截图内相对坐标
        "screen_coords": screen_coords, # 屏幕绝对坐标
        "window_title": window_title,
    }

    print("\n===== 自动化执行 =====")
    print(f"目标卡牌 ID     : {click_payload['card_id']}")
    print(f"目标卡牌类型    : {click_payload['card_type']}")
    print(f"图像坐标        : {click_payload['image_coords']}")
    print(f"屏幕坐标        : {click_payload['screen_coords']}")

    if dry_run:
        print("已启用 dry_run，本次不执行真实鼠标点击。")
        return click_payload

    if is_escape_pressed():
        print("本次操作已取消")
        click_payload["aborted"] = True
        return click_payload

    pa.moveTo(screen_coords[0], screen_coords[1], duration=move_duration)   # 调用 pyautogui的 moveTo 函数，将鼠标移动到目标坐标

    if not wait_with_escape(pre_click_delay):
        print("本次操作已取消")
        click_payload["aborted"] = True
        return click_payload

    pa.click(screen_coords[0], screen_coords[1], button="left")     # 调用 pyautogui 的 click 函数，在目标坐标执行左键单击

    # 点击后等待 post_click_delay 时长，监听 ESC 键
    if not wait_with_escape(post_click_delay):
        print("已终止等待。")
        click_payload["aborted"] = True
        return click_payload
    print("已执行鼠标点击")
    return click_payload
