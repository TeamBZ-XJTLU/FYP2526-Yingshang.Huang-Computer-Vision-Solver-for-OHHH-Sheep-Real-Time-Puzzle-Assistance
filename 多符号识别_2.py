import numpy as np
import cv2 as cv
from matplotlib import pyplot as plt
import math
from collections import defaultdict
import os


# 模板配置
symbol_local_templates = {
    # "glove": ["images/glove_canny_1.png", "images/glove_canny_2.png",
    #           "images/glove_canny_3.png", "images/glove_canny_4.png"],
    "log": ["images/log_canny_1.png", "images/log_canny_2.png",
            "images/log_canny_3.png", "images/log_canny_4.png"],
    "grass": ["images/grass_canny_1.png", "images/grass_canny_2.png",
              "images/grass_canny_3.png", "images/grass_canny_4.png", ],
    "carrot": ["images/carrot_canny_1.png", "images/carrot_canny_2.png",
               "images/carrot_canny_3.png", "images/carrot_canny_4.png"],
    "milk": ["images/milk_canny_1.png", "images/milk_canny_2.png",
             "images/milk_canny_3.png", "images/milk_canny_4.png"],
    # 。。。
}

# 颜色条件
color_conditions = {
    # 胡萝卜（同时检测受卡牌厚度影响的和正常的匹配结果）
    "carrot": {
        1: [
            {"color_name": "红-橙红色", "min_ratio": 81, "max_ratio": 87},
            {"color_name": "红-橙红色", "min_ratio": 78, "max_ratio": 83}
        ],
        2: [
            {"color_name": "红-橙红色", "min_ratio": 73, "max_ratio": 82},
            {"color_name": "红-橙红色", "min_ratio": 50, "max_ratio": 55}
        ],
        3: [
            {"color_name": "红-橙红色", "min_ratio": 91, "max_ratio": 100},
            {"color_name": "红-橙红色", "min_ratio": 88, "max_ratio": 91}
        ],
        4: [
            {"color_name": "红-橙红色", "min_ratio": 86, "max_ratio": 93},
            {"color_name": "红-橙红色", "min_ratio": 68, "max_ratio": 74}
        ]
    },
    # 草
    "grass": {
        1: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}],
        2: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}],
        3: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}],
        4: [{"color_name": "黄-黄绿色", "min_ratio": 100, "max_ratio": 100}]
    },
    # 木头
    "log": {
        1: [{"color_name": "红-橙红色", "min_ratio": 60, "max_ratio": 69}],
        2: [{"color_name": "红-橙红色", "min_ratio": 62, "max_ratio": 72},
            {"color_name": "红-橙红色", "min_ratio": 60, "max_ratio": 67}
            ],
        3: [
            {"color_name": "红-橙红色", "min_ratio": 92, "max_ratio": 100},
            {"color_name": "红-橙红色", "min_ratio": 80, "max_ratio": 86}
        ],
        4: [{"color_name": "红-橙红色", "min_ratio": 95, "max_ratio": 100},
            {"color_name": "红-橙红色", "min_ratio": 85, "max_ratio": 95}
            ]
    },
    # 牛奶（未调试完成）
    "milk": {
        1: [{"color_name": "蓝-蓝紫色", "min_ratio": 85, "max_ratio": 95}],
        2: [{"color_name": "蓝-蓝紫色", "min_ratio": 75, "max_ratio": 87}],
        3: [{"color_name": "红-橙红色", "min_ratio": 89, "max_ratio": 99}],
        4: [{"color_name": "红-橙红色", "min_ratio": 89, "max_ratio": 99}]
    },
    # 手套
    # 。。。
}

# 为每个符号的不同模板设置独立的相似度阈值
# 结构：{符号: {模板文件名: 阈值, ...}, ...}
symbol_template_thresholds = {
    "log": {
        "log_canny_1.png": 0.3762,
        "log_canny_2.png": 0.3762,
        "log_canny_3.png": 0.3762,
        "log_canny_4.png": 0.3762
    },
    "grass": {
        "grass_canny_1.png": 0.3762,
        "grass_canny_2.png": 0.3762,
        "grass_canny_3.png": 0.3762,
        "grass_canny_4.png": 0.3762
    },
    "carrot": {
        "carrot_canny_1.png": 0.3762,
        "carrot_canny_2.png": 0.3762,
        "carrot_canny_3.png": 0.3762,
        "carrot_canny_4.png": 0.3762
    },
    "milk": {
        "milk_canny_1.png": 0.3762,
        "milk_canny_2.png": 0.3762,
        "milk_canny_3.png": 0.6,    # 粗略，还没细调
        "milk_canny_4.png": 0.4     # 粗略，还没细调
    }
    #。。。
}


# 计算两点之间的距离
def calculate_distance(pt1, pt2):
    return math.sqrt((pt1[0] - pt2[0]) ** 2 + (pt1[1] - pt2[1]) ** 2)


# 聚类算法（贪心聚类）
# 算法逻辑：
# 1.遍历所有匹配结果，对每个结果尝试加入距离最近的已有聚类（距离＜阈值）
# 2.若无法加入任何聚类，则新建一个聚类
# 3.聚类中心随新匹配的加入动态更新（取平均值）
# 4.过滤掉匹配数不足的聚类
# 最终聚类结果：[(组中心x, 组中心y, 组内匹配列表), ...]
def cluster_match(points, threshold):
    if not points:
        return []
    clusters = [[points[0]]]
    for point in points[1:]:
        closest_cluster_idx = None
        min_distance = float('inf')
        for i, cluster in enumerate(clusters):
            cluster_center = np.mean(cluster, axis=0)
            distance = calculate_distance(point, cluster_center)
            if distance < min_distance:
                min_distance = distance
                closest_cluster_idx = i
        if min_distance < threshold:
            clusters[closest_cluster_idx].append(point)
        else:
            clusters.append([point])
    return clusters


# 根据距离移除重复匹配结果
# 接收的参数：
# matches: 要去重的匹配结果的列表，元素为(center_x, center_y, 局部模板名)
# threshold：距离阈值
# 返回值：
# unique_matches：去重后的匹配列表
def remove_duplicate_matches(matches, threshold):
    unique_matches = []
    # 遍历所有匹配结果
    for match in matches:
        cx, cy, temp_name = match   # 解包 matches
        is_duplicate = False    # 初始时，所有匹配结果的is_duplicate状态（是否和其他结果重复）都标记为 False
        # 遍历 unique_matches中的元素unique（就是被加入unique_matches中的match）
        for unique in unique_matches:
            ux, uy, _ = unique  # 解包 unique
            # 若当前匹配结果（match，外层for循环）的中心坐标（cx, cy）与当前已加入unique_matches中的匹配结果（unique，内层for循环）的中心
            # 坐标（ux, uy）间的距离小于距离阈值，则将当前匹配结果（match）的 is_duplicate状态标为 True，内层for循环结束
            if calculate_distance((cx, cy), (ux, uy)) < threshold:
                is_duplicate = True
                break
        # 若当前匹配结果与已加入unique_matches中的所有元素都进行了距离去重比较后is_duplicate状态仍为 False，代表没有与其他元素重复，加入unique_matches
        if not is_duplicate:
            unique_matches.append(match)
    return unique_matches


# 颜色分布分析函数（根据target_symbol选择不同的底色H值范围）
# 将匹配得到的 ROI 转 HSV 格式，提取色相通道；
# 排除卡牌底色，计算有效像素数（valid_pixels）和总像素数（total_pixels）；
# 通过h_ranges列表划分 9 个 H 值区间，每个区间对应一个颜色名称；
# 对每个色相区间，计算该区间内的有效像素数（排除底色且在当前区间），并计算占比（当前区间像素数 / 有效像素总数 × 100%）；
# 按占比从高到低排序color_stats并返回
#     roi_bgr: BGR格式的图像区域
#     return: 按比例排序的颜色统计结果列表
def analyze_color_distribution(roi_bgr, target_symbol):
    # 不同目标的底色H值范围配置（除草、蔬菜外均排除绿色以避免卡牌厚度影响）
    color_config = {
        "glove": (34, 42),
        "log": (34, 42),
        "grass": (36, 39),
        "carrot": (34, 42),
        "milk": (34, 42)
        # ...
    }

    # 获取当前目标对应的底色H值范围
    h_min, h_max = color_config.get(target_symbol)

    roi_hsv = cv.cvtColor(roi_bgr, cv.COLOR_BGR2HSV)
    h_channel = roi_hsv[:, :, 0]

    invalid_mask = (h_channel >= h_min) & (h_channel <= h_max)  # 使用配置的H值范围
    valid_pixels = np.sum(~invalid_mask)
    total_pixels = roi_hsv.shape[0] * roi_hsv.shape[1]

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
        h_mask = (h_channel >= h_start) & (h_channel < h_end)
        current_mask = ~invalid_mask & h_mask
        pixel_count = np.sum(current_mask)
        ratio = round(pixel_count / valid_pixels * 100, 2) if valid_pixels > 0 else 0
        color_stats.append((color_name, pixel_count, ratio))

    color_stats.sort(key=lambda x: x[2], reverse=True)
    return color_stats, valid_pixels, total_pixels


# 多颜色条件筛选（根据target_symbol选择对应的颜色条件）
# 根据模板ID和颜色条件筛选匹配结果
# 遍历analyzed_matches中的每个匹配项；
# 提取匹配项的corner_id（模板角落 ID），若 ID 不在color_conditions中，视为无效并过滤；
# 对有效 ID，从color_conditions中获取对应的目标颜色和占比范围；
# 从color_stats中查找目标颜色的占比，检查是否在[min_ratio, max_ratio]区间内；
# 符合条件的匹配加入filtered列表
#     analyzed_matches: 包含匹配信息和颜色分析结果的列表
#     color_conditions: 各角落ID对应的颜色条件字典
#     return: 筛选后的匹配列表
def filter_by_color_condition(analyzed_matches, color_conditions, target_symbol):
    filtered = []
    # 获取当前目标符号对应的颜色条件配置
    target_color_conditions = color_conditions.get(target_symbol)

    for item in analyzed_matches:
        match = item["match"]
        color_stats = item["color_stats"]
        corner_id = item["corner_id"]

        if corner_id not in target_color_conditions:
            print(f"匹配 {item['index']}（模板：{match[2]}）：目标{target_symbol}的角落ID {corner_id}无配置，被过滤")
            continue

        conditions = target_color_conditions[corner_id]
        is_valid = False
        satisfied_condition = None

        target_ratio = 0
        for color, _, ratio in color_stats:
            if color == conditions[0]["color_name"]:
                target_ratio = ratio
                break

        for cond in conditions:
            min_ratio = cond["min_ratio"]
            max_ratio = cond["max_ratio"]
            if min_ratio <= target_ratio <= max_ratio:
                is_valid = True
                satisfied_condition = cond
                break

        if is_valid:
            filtered.append(match)
            print(
                f"匹配 {item['index']}（模板：{match[2]}）：符合{target_symbol}颜色条件（{satisfied_condition['color_name']} {target_ratio}% 在 {satisfied_condition['min_ratio']}-{satisfied_condition['max_ratio']}% 区间），保留")
        else:
            ranges = [f"{cond['min_ratio']}-{cond['max_ratio']}%" for cond in conditions]
            print(
                f"匹配 {item['index']}（模板：{match[2]}）：不符合{target_symbol}颜色条件（{conditions[0]['color_name']} {target_ratio}% 不在 {'或'.join(ranges)} 区间），被过滤")

    return filtered


# 解析模板名获取ID（最后一个数字）
def get_template_id(temp_name):
    try:
        parts = os.path.splitext(temp_name)[0].split("_")
        last_part = parts[-1]
        return int(last_part) if last_part.isdigit() else None
    except:
        return None


# 函数get_corner_coords：根据不同匹配模板id选择不同角点作为中心坐标
#    eg: 匹配模板id为4 => 右下角 => 匹配结果的左上角坐标为符号中心坐标       匹配模板id为2 => 右上角 => 匹配结果的左下角坐标为符号中心坐标
# 接收的参数：匹配结果的左上角、右下角坐标和匹配结果对应的模板的id
# 返回的参数：匹配模板id判断得到的符号中心坐标
def get_corner_coords(pt1, pt2, template_id):
    x1, y1 = pt1
    x2, y2 = pt2

    if template_id == 1:
        return (x2, y2)  # 右下角
    elif template_id == 2:
        return (x1, y2)  # 左下角
    elif template_id == 3:
        return (x2, y1)  # 右上角
    elif template_id == 4:
        return (x1, y1)  # 左上角
    else:
        return None


# 函数process_single_symbol：处理单个符号的识别流程
# 接收的参数：
# 目标符号（target_symbol）
# 处理图像：img_c, img_canny
#   img_c：游戏截图原图    main =>process_all_symbols => process_single_symbol
#   img_canny：加掩码后的canny图  main =>process_all_symbols => process_single_symbol
# 掩码（mask）
# 颜色条件（color_conditions）    结构：{符号: {角落ID: [条件1, 条件2, ...]}, ...}
# 存储好的符号模板（symbol_local_templates）  结构：{符号: [模板路径1, 模板路径2, ...], ...}
# 去重阈值（duplicate_threshold）聚类阈值（cluster_threshold）
# 返回值：该符号的识别结果（包含经过颜成分筛选和距离去重后保留的匹配结果、角点记录、聚类结果（符号中心坐标））
def process_single_symbol(target_symbol, img_c, img_canny, mask, color_conditions, symbol_local_templates,
                          duplicate_threshold, cluster_threshold):
    local_templates = symbol_local_templates[target_symbol]     # 获取当前符号的所有模板存储路径
    height, width = img_c.shape[:2]

    """
    多模板匹配
    """
    all_matches = []    # 用于存储所有匹配结果    结构：(中心x, 中心y, 模板名)
    # 遍历local_templates中的每个模板路径（1-4），进行模板匹配
    for local_template_path in local_templates:
        template = cv.imread(local_template_path, 0)
        if template is None:
            print(f"跳过无效模板：{local_template_path}")
            continue
        h, w = template.shape[:2]
        res = cv.matchTemplate(img_canny, template, cv.TM_CCOEFF_NORMED)

        # 获取当前模板的文件名
        template_filename = os.path.basename(local_template_path)
        # 获取该模板对应的阈值
        # symbol_template_thresholds：存储每个符号的每个模板分别使用的相似度阈值
        # 结构：{符号: {模板文件名: 阈值, ...}, ...}
        template_threshold = symbol_template_thresholds.get(
            target_symbol, {}).get(template_filename)
        print(f"使用模板 {template_filename}，阈值：{template_threshold}")

        # 使用模板专属阈值进行匹配
        loc = np.where(res >= template_threshold)
        for pt in zip(*loc[::-1]):
            center_x = pt[0] + w / 2
            center_y = pt[1] + h / 2
            temp_name = os.path.basename(local_template_path)
            all_matches.append((center_x, center_y, temp_name))

    """
    颜色分布分析
    """
    color_analyzed_matches = []
    for i, match in enumerate(all_matches, 1):
        cx, cy, temp_name = match   # 将all_matches中的每个匹配结果（match）拆包成cx, cy（匹配结果的中心坐标）和 temp_name（匹配结果对应的模板符号）
        # 重新读取模板以获取尺寸
        template_path = os.path.join("images", temp_name)
        template = cv.imread(template_path, 0)  # 重新读取模板以获取尺寸
        if template is None:
            print(f"匹配 {i}（模板：{temp_name}）：无法读取模板，跳过颜色分析")
            continue
        h, w = template.shape[:2]

        # 提取模板角落ID
        temp_base = os.path.splitext(temp_name)[0]
        last_part = temp_base.split("_")[-1]
        try:
            corner_id = int(last_part) if last_part.isdigit() else 1
        except (ValueError, IndexError):
            corner_id = 1

        # 计算ROI区域
        # 定义收缩像素量
        shrink = 8
        shrink_1 = 2
        # 计算基础边界框坐标
        base_x1 = int(cx - w / 2)
        base_y1 = int(cy - h / 2)
        base_x2 = int(cx + w / 2)
        base_y2 = int(cy + h / 2)

        # 根据角落ID调整ROI坐标以减轻卡牌厚度影响
        if corner_id == 1:
            x1_roi = max(0, base_x1 + shrink)
            y1_roi = max(0, base_y1 + shrink)
            x2_roi = min(img_c.shape[1], base_x2 - shrink_1)
            y2_roi = min(img_c.shape[0], base_y2 - shrink_1)
        elif corner_id == 2:
            x1_roi = max(0, base_x1)
            y1_roi = max(0, base_y1 + shrink)
            x2_roi = min(img_c.shape[1], base_x2 - shrink)
            y2_roi = min(img_c.shape[0], base_y2)
        elif corner_id == 3:
            x1_roi = max(0, base_x1 + shrink)
            y1_roi = max(0, base_y1)
            x2_roi = min(img_c.shape[1], base_x2)
            y2_roi = min(img_c.shape[0], base_y2 - shrink)
        else:
            x1_roi = max(0, base_x1)
            y1_roi = max(0, base_y1)
            x2_roi = min(img_c.shape[1], base_x2 - shrink)
            y2_roi = min(img_c.shape[0], base_y2 - shrink)

        # 提取ROI区域
        roi = img_c[y1_roi:y2_roi, x1_roi:x2_roi]
        if roi.size == 0:
            continue

        # 调用analyze_color_distribution函数进行颜色分析
        color_stats, valid_pixels, total_pixels = analyze_color_distribution(roi, target_symbol)
        color_analyzed_matches.append({
            "index": i,
            "match": match,
            "color_stats": color_stats,
            "corner_id": corner_id
        })

    """
    颜色条件筛选
    """
    # 调用filter_by_color_condition函数，按颜色成分条件筛选匹配结果；筛选后保留的结果存储在color_filtered_matches中
    color_filtered_matches = filter_by_color_condition(color_analyzed_matches, color_conditions, target_symbol)

    """
    去重
    """
    # 调用remove_duplicate_matches函数，按照匹配结果（roi）的中心坐标距离去重；去重后保留的结果存储在unique_matches中
    unique_matches = remove_duplicate_matches(color_filtered_matches, duplicate_threshold)

    """
    角点计算与聚类
    """
    corner_records = []
    # 遍历经过颜成分筛选和距离去重后保留的匹配结果
    for match in unique_matches:
        cx, cy, temp_name = match   # 解包 match 为 cx, cy, temp_name
        template_id = get_template_id(temp_name)    # 调用get_template_id方法得到当前匹配结果对应模板的id（最后一位数字）
        # 读取当前匹配结果对应模板以获得模板尺寸
        template = cv.imread(os.path.join("images", temp_name), 0)
        h, w = template.shape[:2] if template is not None else (27, 27)
        # 计算匹配结果左上角和右下角坐标
        pt1 = (int(cx - w / 2), int(cy - h / 2))
        pt2 = (int(cx + w / 2), int(cy + h / 2))
        # 根据模板ID计算角点坐标
        if template_id in [1, 2, 3, 4]:
            # 调用get_corner_coords函数，按匹配结果对应模板的id计算中心坐标（根据不同匹配模板id选择不同角点作为中心坐标），将返回的判断出的中心坐标存储在corner_coord中
            corner_coord = get_corner_coords(pt1, pt2, template_id)
            # 存储角点详细信息
            if corner_coord:
                corner_records.append({
                    "template_name": temp_name,
                    "template_id": template_id,
                    "corner_type": {1: "右下角", 2: "左下角", 3: "右上角", 4: "左上角"}[template_id],
                    "coordinates": corner_coord
                })

    """
    聚类中心坐标
    """
    clusters = []
    # 仅当有有效判断出的中心坐标时执行聚类
    if corner_records:
        # 提取所有判断出的中心坐标（仅保留(x, y)坐标，不提取 corner_records 中 template_name 等其他信息）
        corner_points = [record['coordinates'] for record in corner_records]
        # 调用函数cluster_match，按距离合并判断出的中心坐标
        clusters = cluster_match(corner_points, cluster_threshold)

    # 返回该符号的所有识别结果
    return {
        "matches": unique_matches,
        "corner_records": corner_records,
        "clusters": clusters
    }


# 函数process_all_symbols：批量处理所有符号
# 接收的参数：
# 处理图像（img_c，img_canny）
# 掩码（mask）
# 颜色条件（color_conditions）
# 存储好的符号模板（symbol_local_templates）
# 去重阈值（duplicate_threshold）聚类阈值（cluster_threshold）
# 返回值：所有符号的识别结果（字典形式）
def process_all_symbols(img_c, img_canny, mask, color_conditions, symbol_local_templates,
                        duplicate_threshold, cluster_threshold):
    all_symbols_results = {}    # 初始化字典all_symbols_results用于存储所有符号的识别结果
    all_symbols = symbol_local_templates.keys()  # 获取所有符号类型
    # 遍历每个符号，调用process_single_symbol函数逐个处理
    for symbol in all_symbols:
        print(f"\n===== 开始处理符号：{symbol} =====")
        result = process_single_symbol(
            target_symbol=symbol,
            img_c=img_c,
            img_canny=img_canny,
            mask=mask,
            color_conditions=color_conditions,
            symbol_local_templates=symbol_local_templates,
            duplicate_threshold=duplicate_threshold,
            cluster_threshold=cluster_threshold
        )
        # 将结果保存到all_symbols_results字典中
        all_symbols_results[symbol] = result
        print(f"符号 {symbol} 处理完成，检测到 {len(result['clusters'])} 个聚类")
    return all_symbols_results


# 函数visualize_all_symbols：可视化所有符号的识别结果
# 接收的参数：
# 原始图像（original_img）
# 所有符号的识别结果（all_symbols_results）
def visualize_all_symbols(original_img, all_symbols_results):
    img_draw = original_img.copy()  # 使用原始图像作为绘制底图
    # 不同符号用不同颜色绘制框
    symbol_colors = {
        "glove": (255, 0, 0),  # 蓝色
        "log": (0, 255, 0),  # 绿色
        "grass": (0, 0, 255),  # 红色
        "carrot": (0, 255, 255),  # 青色
        "milk": (255, 0, 255)  # 紫色
        # 。。。
    }
    # 绘制每个符号的结果
    for symbol, result in all_symbols_results.items():
        color = symbol_colors.get(symbol)
        # 绘制匹配框
        for match in result["matches"]:
            cx, cy, temp_name = match
            template = cv.imread(os.path.join("images", temp_name), 0)
            h, w = template.shape[:2] if template is not None else (27, 27)
            pt1 = (int(cx - w / 2), int(cy - h / 2))
            pt2 = (int(cx + w / 2), int(cy + h / 2))
            cv.rectangle(img_draw, pt1, pt2, color, 2)
        # 绘制根据id推测出的符号中心
        for record in result["corner_records"]:
            cv.circle(img_draw, record["coordinates"], 3, color, -1)
        # 绘制多个不同模板id的识别结果推测的符号中心聚类得到的中心
        for cluster in result["clusters"]:
            cluster_center = np.mean(cluster, axis=0).astype(int)
            cv.circle(img_draw, tuple(cluster_center), 8, (255, 255, 255), 2)  # 白色边框
    # 显示图像
    plt.figure(figsize=(15, 10))
    plt.imshow(img_draw[:, :, ::-1])
    plt.title("All Symbols Detection Results")
    plt.axis('off')
    plt.show()
    return img_draw


# 结果输出函数
def print_all_results(all_symbols_results):
    print("\n===== 所有符号的聚类中心汇总 =====")
    for symbol, result in all_symbols_results.items():
        print(f"\n符号 {symbol}：")
        for i, cluster in enumerate(result["clusters"], 1):
            cluster_center = np.mean(cluster, axis=0).astype(int)
            print(f"  聚类 {i}：中心坐标 {tuple(cluster_center)}，包含 {len(cluster)} 个点")


# 主函数：串联整个流程
def main():
    # 配置参数
    duplicate_threshold = 20
    cluster_threshold = 10
    path = 'images/test_2.png'

    # 读取图像
    original_img = cv.imread(path)  # 保存原始图像
    if original_img is None:
        raise FileNotFoundError(f"无法读取图像：{path}")

    # 创建用于处理的图像副本（加掩码）
    img_c = original_img.copy()
    height, width = img_c.shape[:2]
    # 掩码处理（仅露出符号部分）
    x1, y1 = 88, 212
    x2, y2 = 536, 792
    mask = np.zeros((height, width), dtype=np.bool_)
    mask[y1:y2, x1:x2] = True
    img_c[~mask] = [0, 0, 0]
    img_g = cv.cvtColor(img_c, cv.COLOR_BGR2GRAY)
    img_canny = cv.Canny(img_g, 0, 100)

    # 调用函数 process_all_symbols，批量处理所有符号，将结果（聚类得到的所有符号）保存到all_results中
    all_results = process_all_symbols(
        img_c=img_c,
        img_canny=img_canny,
        mask=mask,
        color_conditions=color_conditions,
        symbol_local_templates=symbol_local_templates,
        duplicate_threshold=duplicate_threshold,
        cluster_threshold=cluster_threshold
    )
    # 调用visualize_all_symbols函数，可视化所有符号的识别结果
    visualize_all_symbols(original_img, all_results)
    print_all_results(all_results)


if __name__ == "__main__":
    main()