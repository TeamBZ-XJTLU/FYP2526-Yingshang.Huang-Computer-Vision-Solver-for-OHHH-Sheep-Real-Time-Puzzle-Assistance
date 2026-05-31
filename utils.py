# utils.py
# 通用工具函数
# 距离计算、聚类、颜色分析、匹配筛选等
import numpy as np
import cv2 as cv
import math
import os

def calculate_distance(pt1, pt2):
    return math.sqrt((pt1[0] - pt2[0]) ** 2 + (pt1[1] - pt2[1]) ** 2)

def cluster_match(points, threshold):
    if not points:
        return []
    # 将第一个点作为初始簇的第一个元素
    clusters = [[points[0]]]
    for point in points[1:]:
        closest_cluster_idx = None
        min_distance = float('inf')
        # 计算点到各簇中心的距离
        for i, cluster in enumerate(clusters):
            cluster_center = np.mean(cluster, axis=0)
            distance = calculate_distance(point, cluster_center)
            if distance < min_distance:
                min_distance = distance
                closest_cluster_idx = i
        # 若最短距离 < 阈值：将该点归入最近的现有簇。
        if min_distance < threshold:
            clusters[closest_cluster_idx].append(point)
        # 否则：以该点为种子，新建一个簇。
        else:
            clusters.append([point])
    return clusters

def remove_duplicate_matches(matches, threshold):
    unique_matches = []
    for match in matches:
        cx, cy, temp_name, symbol_type = match
        is_duplicate = False
        for unique in unique_matches:
            ux, uy, _, _ = unique
            if calculate_distance((cx, cy), (ux, uy)) < threshold:
                is_duplicate = True
                break
        if not is_duplicate:
            unique_matches.append(match)
    return unique_matches

def analyze_color_distribution(roi_bgr, target_symbol):
    """
    :param roi_bgr：OpenCV 格式的 BGR 色彩空间图像（ROI 区域，即感兴趣区域）；
    :param target_symbol：目标符号标识（如 "glove"、"log"、"grass" 等），用于匹配对应的颜色过滤规则。

    :return 排序后的颜色统计列表，每个元素为 (颜色名称, 像素数, 占比%)；
    :return valid_pixels：有效像素总数（排除无效色相区间后的像素数）；
    :return total_pixels：ROI 区域的总像素数。"""
    # 定义不同目标符号对应的无效色相范围（H 通道），用于过滤背景干扰像素
    color_config = {
        "glove": (34, 42),
        "log": (34, 42),
        "grass": (36, 39),
        "carrot": (34, 42),
        "milk": (34, 42),
        "cabbage": None
    }
    invalid_h_range = color_config.get(target_symbol, (34, 42))    # 若 target_symbol 不在字典中，默认使用 (34, 42) 作为无效区间（卡牌底色）

    # 颜色空间转换（BGR => hsv）
    roi_hsv = cv.cvtColor(roi_bgr, cv.COLOR_BGR2HSV)
    h_channel = roi_hsv[:, :, 0]
    total_pixels = roi_hsv.shape[0] * roi_hsv.shape[1]  # ROI 区域的总像素数

    # cabbage 的主体色与通用背景色相区间重叠，因此仅跳过该对象的无效掩码过滤
    if invalid_h_range is None:
        invalid_mask = np.zeros_like(h_channel, dtype=np.bool_)
    else:
        h_min, h_max = invalid_h_range
        invalid_mask = (h_channel >= h_min) & (h_channel <= h_max)  # 标记无效像素（背景色相范围内的像素为 True）
    valid_pixels = np.sum(~invalid_mask)    # 统计有效像素数量（统计 invalid_mask 取反后的 True 数量）

    h_ranges = [
        (0, 20, "红-橙红色"),
        (20, 40, "橙-橙黄色"),
        (40, 60, "黄-黄绿色"),
        (60, 80, "绿-青绿色"),
        (80, 100, "青-青蓝色"),
        (100, 120, "蓝-蓝紫色"),
        (120, 140, "紫-紫红色"),
        (140, 160, "粉紫-粉红色"),
        (160, 180, "红紫-红色")
    ]

    color_stats = []
    for h_start, h_end, color_name in h_ranges:
        h_mask = (h_channel >= h_start) & (h_channel < h_end)   # h_mask：标记当前色相区间的所有像素
        current_mask = ~invalid_mask & h_mask   # current_mask：仅统计有效像素和当前色相区间的像素的交集
        pixel_count = np.sum(current_mask)  # 统计当前颜色区间的像素数量
        # 计算当前颜色占所有有效像素的百分比
        ratio = round(pixel_count / valid_pixels * 100, 2) if valid_pixels > 0 else 0
        color_stats.append((color_name, pixel_count, ratio))

    # 按占比 %降序排序统计结果
    color_stats.sort(key=lambda x: x[2], reverse=True)
    return color_stats, valid_pixels, total_pixels

def filter_by_color_condition(analyzed_matches, color_conditions, target_symbol):
    """
    :param analyzed_matches：待过滤的匹配列表，每个元素是字典，核心字段包括：
            match：模板匹配的原始结果（格式：(cx, cy, 模板名, 符号类型)）；
            color_stats：调用 analyze_color_distribution 返回的颜色统计结果；
            corner_id：匹配对应的角落 ID（如 1/2/3/4，对应模板的四个角落）；
            index：匹配项的索引
    :param color_conditions：颜色规则配置字典（配置在config中），第一层 key 是目标符号，第二层 key 是角落 ID，value 是该角落的颜色占比条件
    （支持单层 / 多层列表嵌套）
    :param target_symbol：当前要过滤得到的目标符号

    :return filtered：符合颜色规则的匹配项列表（仅保留match字段）。
    """
    filtered = []
    target_color_conditions = color_conditions.get(target_symbol, {})   # 从 color_conditions 中提取当前 target_symbol 对应的颜色要求

    # 拆解每个匹配项的核心字段
    for item in analyzed_matches:
        match = item["match"]   # 原始匹配结果
        color_stats = item["color_stats"]   # 该匹配区域的颜色分布统计（来自analyze_color_distribution）
        corner_id = item["corner_id"]

        if corner_id not in target_color_conditions:
            print(f"匹配 {item['index']}（模板：{match[2]}）：目标{target_symbol}的角落ID {corner_id}无配置，被过滤")
            continue

        conditions = target_color_conditions[corner_id]
        is_valid = False
        satisfied_condition = None

        # ========== 兼容多层列表嵌套 ==========
        # 展平可能的多层列表（如 [[{}], {}] → [{}]）
        import itertools
        flat_conditions = list(itertools.chain.from_iterable(
            c if isinstance(c, list) else [c] for c in conditions
        ))
        # 若展平后为空，用原条件兜底
        if not flat_conditions:
            flat_conditions = conditions if isinstance(conditions, list) else [conditions]
        # ===========================================

        # 定义需要同时满足多个条件的符号（如bucket 必须红+蓝同时达标）
        AND_SYMBOLS = {"bucket"}
        # 初始化校验结果
        is_valid = False

        if target_symbol in AND_SYMBOLS:
            # ========== 逻辑1：所有条件必须同时满足 ==========
            is_valid = True  # 默认为通过，任意不满足则失败
            for cond in flat_conditions:
                current_color = cond["color_name"]
                min_ratio = cond["min_ratio"]
                max_ratio = cond["max_ratio"]

                # 查询当前颜色的实际占比
                current_ratio = 0
                for color, _, ratio in color_stats:
                    if color == current_color:
                        current_ratio = ratio
                        break

                # 任意一个条件不满足 → 直接判定失败
                if not (min_ratio <= current_ratio <= max_ratio):
                    is_valid = False
                    break
        else:
            # ========== 逻辑2：任意一个条件满足即可 ==========
            for cond in flat_conditions:
                current_color = cond["color_name"]
                min_ratio = cond["min_ratio"]
                max_ratio = cond["max_ratio"]

                # 查询当前颜色的实际占比
                current_ratio = 0
                for color, _, ratio in color_stats:
                    if color == current_color:
                        current_ratio = ratio
                        break

                # 满足任意一个条件 => 直接判定通过
                if min_ratio <= current_ratio <= max_ratio:
                    is_valid = True
                    break
        # ==================================================================================

        if is_valid:
            filtered.append(match)
            print(f"匹配 {item['index']}（模板：{match[2]}）：符合{target_symbol}颜色条件，保留")
        else:
            print(f"匹配 {item['index']}（模板：{match[2]}）：不符合{target_symbol}颜色条件，被过滤")

    return filtered

def get_template_id(temp_name):
    try:
        parts = os.path.splitext(temp_name)[0].split("_")
        last_part = parts[-1]
        return int(last_part) if last_part.isdigit() else None
    except:
        return None

def get_corner_coords(pt1, pt2, template_id):
    x1, y1 = pt1
    x2, y2 = pt2
    if template_id == 1: return (x2, y2)
    elif template_id == 2: return (x1, y2)
    elif template_id == 3: return (x2, y1)
    elif template_id == 4: return (x1, y1)
    return None

def is_cluster_occluded(cluster):
    return len(cluster) < 4

def get_cluster_center(cluster):
    return np.mean(cluster, axis=0).astype(int)

def filter_matches_by_region(matches, region_rect):
    x1, y1, x2, y2 = region_rect
    filtered = []
    for match in matches:
        cx, cy = match[0], match[1]
        if x1 <= cx <= x2 and y1 <= cy <= y2:
            filtered.append(match)
    return filtered

def get_level_color(level, is_slot_card=False):
    color_map_main = {
        0: (0, 255, 0), 1: (255, 255, 0), 2: (255, 165, 0),
        3: (255, 0, 0), 4: (128, 0, 128), -10: (128, 128, 128)
    }
    color_map_slot = {
        0: (0, 255, 255), 1: (255, 0, 255), 2: (0, 128, 255),
        3: (128, 0, 255), 4: (0, 64, 128), -10: (192, 192, 192)
    }
    color_map = color_map_slot if is_slot_card else color_map_main
    return color_map.get(level, (0, 0, 255))
