# main.py
# 主程序入口
# 截图 → 图像读取 → 匹配 → 分析 → 可视化
import numpy as np
import cv2 as cv
from matplotlib import pyplot as plt
import os
import traceback

import config
from automation import execute_best_action_click, is_escape_pressed, wait_with_escape
from utils import (filter_matches_by_region, analyze_color_distribution,
                   filter_by_color_condition, remove_duplicate_matches,
                   get_template_id, get_corner_coords, cluster_match,
                   get_cluster_center, is_cluster_occluded, get_level_color,
                   calculate_distance)
from occlusion_analysis import (build_global_cluster_adjacency,
                                calculate_global_cluster_levels, print_unlock_dependencies)
from data_structures import (build_card_objects, build_slot_card_objects,
                             build_game_state, print_game_state)
from screenshot import capture_window_context
from solver_algorithm import (analyze_single_step_detail, evaluate_game_situation)

# 自动获取项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")

# 解决 OpenCV 无法读取中文路径、无法读取相对路径的问题
def safe_read_image(file_name):
    file_path = os.path.join(IMAGES_DIR, file_name)
    if not os.path.exists(file_path):
        return None
    # 中文路径兼容读取
    data = np.fromfile(file_path, dtype=np.uint8)
    return cv.imdecode(data, cv.IMREAD_GRAYSCALE)


def prepare_runtime_context():
    if config.USE_STATIC_SCREENSHOT:
        config.path = config.STATIC_SCREENSHOT_PATH
        print(f"\n当前使用静态测试图片：{config.path}")
        return {
            "source": "static",
            "screenshot_path": config.path,
        }

    print("\n开始截取游戏窗口...")
    window_context = capture_window_context(
        config.GAME_WINDOW_TITLE,
        save_path=config.screenshot_path,
    )
    config.path = window_context["screenshot_path"]
    window_context["source"] = "live"
    return window_context


def build_empty_game_state(card_type_label):
    return {
        "card_type_label": card_type_label,
        "total_cards": 0,
        "operable_cards": 0,
        "all_cards": {},
    }


def filter_slot_clusters_by_min_points(clusters, min_points=2):
    """卡槽区弱簇过滤：少于最小角点数的聚类视为误检。"""
    valid_clusters = [cluster for cluster in clusters if len(cluster) >= min_points]
    rejected_count = len(clusters) - len(valid_clusters)
    return valid_clusters, rejected_count


def append_slot_cluster_with_global_dedup(all_slot_clusters, all_slot_symbol_mapping, cluster, target_symbol,
                                          dedupe_threshold):
    """
    卡槽区跨符号全局去重：
    若新簇中心与已有簇足够接近，则视为同一张卡，仅保留角点更充分的簇。
    """
    new_center = tuple(get_cluster_center(cluster))
    for cluster_idx, existing_cluster in enumerate(all_slot_clusters):
        existing_center = tuple(get_cluster_center(existing_cluster))
        if calculate_distance(new_center, existing_center) < dedupe_threshold:
            if len(cluster) > len(existing_cluster):
                old_symbol = all_slot_symbol_mapping.get(cluster_idx, "unknown")
                print(
                    f"卡槽跨符号去重：中心接近 {new_center}，"
                    f"以 {target_symbol}({len(cluster)}点) 替换 {old_symbol}({len(existing_cluster)}点)"
                )
                all_slot_clusters[cluster_idx] = cluster
                all_slot_symbol_mapping[cluster_idx] = target_symbol
            else:
                old_symbol = all_slot_symbol_mapping.get(cluster_idx, "unknown")
                print(
                    f"卡槽跨符号去重：中心接近 {new_center}，"
                    f"保留 {old_symbol}({len(existing_cluster)}点)，忽略 {target_symbol}({len(cluster)}点)"
                )
            return

    all_slot_clusters.append(cluster)
    all_slot_symbol_mapping[len(all_slot_clusters) - 1] = target_symbol


def should_run_continuously():
    if not config.ENABLE_CONTINUOUS_AUTOMATION:
        return False
    if config.USE_STATIC_SCREENSHOT:
        return False
    if not config.ENABLE_AUTOMATION:
        return False
    if config.AUTOMATION_DRY_RUN:
        return False
    return True


def handle_round_exit_conditions(result):
    if not result:
        print("\n>>> 单轮执行失败，程序停止。")
        return "error"

    main_total = result["main_game_state"]["total_cards"]
    slot_total = result["slot_game_state"]["total_cards"]
    best_action = result["best_action"]

    if main_total == 0:
        print("\n>>> 检测到牌堆已空，程序判定为已通关。")
        return "cleared"
    if slot_total >= config.SLOT_MAX_CAPACITY:
        print(f"\n>>> 卡槽已满（{slot_total}/{config.SLOT_MAX_CAPACITY}），程序停止。")
        return "slot_full"
    if not best_action:
        print("\n>>> 当前局面未得到可执行动作，程序停止。")
        return "stuck"
    return "continue"


def show_visualization(img_canny, img_draw, main_cards, slot_cards):
    plt.figure(figsize=(18, 10))
    plt.subplot(1, 2, 1)
    plt.imshow(img_canny, cmap='gray')
    plt.title("Canny Edge Detection")
    plt.axis('off')

    plt.subplot(1, 2, 2)
    plt.imshow(img_draw[:, :, ::-1])  # BGR转RGB适配matplotlib
    plt.title(f"Main + Slot Symbols (Main: {len(main_cards)}, Slot: {len(slot_cards)})")
    plt.axis('off')

    plt.tight_layout()
    plt.show()


def build_execution_context():
    return {
        "locked_triple_type": None,
        "lock_progress_started": False,
    }


def run_single_round(round_index=1, execution_context=None):
    print("\n" + "#" * 60)
    print(f"开始执行第 {round_index} 轮自动化")
    print("#" * 60)

    # ====================== 截图游戏窗口 ======================
    try:
        runtime_context = prepare_runtime_context()
    except Exception as e:
        print(f"\n截图失败，程序退出：{e}")
        return

    # ====================== 读取、预处理图像 ======================
    print(f"\n开始分析截图：{config.path}")
    img_c = cv.imread(config.path)
    if img_c is None:
        raise FileNotFoundError(f"无法读取截图图像：{config.path}")
    height, width = img_c.shape[:2]

    # 掩码调整，只保留牌堆和卡槽区域（掩码坐标配置在config中）
    mask = np.zeros((height, width), dtype=np.bool_)
    mask[config.y1_main:config.y2_main, config.x1_main:config.x2_main] = True
    mask[config.y1_slot:config.y2_slot, config.x1_slot:config.x2_slot] = True
    img_c[~mask] = [0, 0, 0]

    img_g = cv.cvtColor(img_c, cv.COLOR_BGR2GRAY)   # 转换为灰度图
    img_canny = cv.Canny(img_g, 50, 100)     # Canny边缘检测    参数为 Sobel算子计算得到的的梯度幅值，赋值在范围内的像素点才会被识别为边缘

    # ====================== 牌堆区域卡牌识别 ======================
    main_region_rect = (config.x1_main, config.y1_main, config.x2_main, config.y2_main) # 牌堆区域
    all_main_clusters = []  # 存储最终所有卡牌的聚类结果
    all_main_symbol_mapping = {}    # 字典：聚类索引 → 符号类型
    main_cluster_idx = 0    # 聚类计数器，用于生成唯一索引。

    # 读取所有符号模板并进行模板匹配
    for target_symbol, local_templates in config.symbol_local_templates.items():
        all_matches = []
        for local_template_path in local_templates:
            # 处理模板路径，确保跨平台
            template_path = os.path.join(IMAGES_DIR, os.path.basename(local_template_path))
            template = safe_read_image(template_path)
            if template is None:
                print(f"无法读取模板文件：{template_path}")
                continue
            h, w = template.shape[:2]   # 获取模板高度和宽度
            # 模板匹配与阈值筛选
            res = cv.matchTemplate(img_canny, template, cv.TM_CCOEFF_NORMED)    # res[y, x] 表示模板左上角位于图像坐标 (x, y) 时的匹配分数
            loc = np.where(res >= config.match_threshold)
            # 坐标转换与结果记录
            for pt in zip(*loc[::-1]):
                all_matches.append((pt[0] + w / 2, pt[1] + h / 2, os.path.basename(local_template_path), target_symbol))

        # 筛选牌堆区的卡牌匹配结果
        main_matches = filter_matches_by_region(all_matches, main_region_rect)  # filter_matches_by_region: 根据给定区域（牌堆or卡槽）筛选对应区域的卡牌
        if not main_matches:
            continue

        # 颜色分析过滤
        color_analyzed_matches = []
        for i, match in enumerate(main_matches, 1):
            cx, cy, temp_name, _ = match
            template = safe_read_image(temp_name)
            if template is None:
                print(f"无法读取模板文件：{temp_name}")
                continue
            h, w = template.shape[:2]

            # 获取模板ID，对应卡牌的不同角落
            corner_id = get_template_id(temp_name) or 1

            # 调整ROI区域参数
            shrink, shrink_1 = 8, 2
            base_x1, base_y1 = int(cx - w / 2), int(cy - h / 2)
            base_x2, base_y2 = int(cx + w / 2), int(cy + h / 2)

            # 按 corner_id调整 ROI范围
            if corner_id == 1:
                x1_roi, y1_roi, x2_roi, y2_roi = (max(0, base_x1 + shrink), max(0, base_y1 + shrink),
                                                  min(width,base_x2 - shrink_1), min(height, base_y2 - shrink_1))
            elif corner_id == 2:
                x1_roi, y1_roi, x2_roi, y2_roi = (max(0, base_x1), max(0, base_y1 + shrink),
                                                  min(width, base_x2 - shrink), min(height, base_y2))
            elif corner_id == 3:
                x1_roi, y1_roi, x2_roi, y2_roi = (max(0, base_x1 + shrink), max(0, base_y1),
                                                  min(width, base_x2), min(height, base_y2 - shrink))
            else:
                x1_roi, y1_roi, x2_roi, y2_roi = (max(0, base_x1), max(0, base_y1),
                                                  min(width, base_x2 - shrink), min(height, base_y2 - shrink))

            roi = img_c[y1_roi:y2_roi, x1_roi:x2_roi]
            if roi.size == 0:
                continue
            # 调用函数analyze_color_distribution，分析匹配结果颜色分布
            color_stats, valid_pixels, total_pixels = analyze_color_distribution(roi, target_symbol)
            color_analyzed_matches.append({
                "index": i, "match": match, "color_stats": color_stats, "corner_id": corner_id
            })

        # 颜色条件过滤
        # filter_by_color_condition：根据config中预设的颜色条件，结合analyze_color_distribution的分析结果，对匹配结果进行过滤，剔除不符合颜色特征的匹配项
        color_filtered_matches = filter_by_color_condition(color_analyzed_matches, config.color_conditions,
                                                           target_symbol)
        # 距离去重
        unique_matches = remove_duplicate_matches(color_filtered_matches, config.duplicate_threshold)

        # 聚类处理
        corner_records = [] # 存储当前符号类型下所有有效匹配的角点坐标
        # 遍历去重后的匹配列表
        for match in unique_matches:
            cx, cy, temp_name, _ = match
            template_id = get_template_id(temp_name)
            temp_path = os.path.join("images", temp_name)
            template = cv.imread(temp_path, 0)
            h, w = template.shape[:2] if template is not None else (27, 27)
            coord = get_corner_coords((int(cx - w / 2), int(cy - h / 2)), (int(cx + w / 2), int(cy + h / 2)),
                                      template_id)
            if coord:
                corner_records.append(coord)

        if corner_records:
            current_symbol_clusters = cluster_match(corner_records, config.cluster_threshold)
            for cluster in current_symbol_clusters:
                all_main_clusters.append(cluster)
                all_main_symbol_mapping[main_cluster_idx] = target_symbol
                main_cluster_idx += 1

    # 牌堆区域结果处理
    if all_main_clusters:
        main_adjacency = build_global_cluster_adjacency(all_main_clusters, config.adjacency_threshold)
        main_cluster_levels = calculate_global_cluster_levels(all_main_clusters, main_adjacency)
        main_cards, main_dag = build_card_objects(all_main_clusters, main_cluster_levels, all_main_symbol_mapping,
                                                  main_adjacency, card_base_id=1)
        main_game_state = build_game_state(main_cards, main_dag, card_type_label="牌堆")
        print_game_state(main_game_state)
        print_unlock_dependencies(main_dag, main_cards, card_type_label="牌堆")
    else:
        main_dag = None
        main_cards, main_cluster_levels = {}, []
        main_game_state = build_empty_game_state("牌堆")
        print("\n牌堆区域未识别到任何卡牌")

    # ====================== 卡槽区域卡牌识别 ======================
    slot_region_rect = (config.x1_slot, config.y1_slot, config.x2_slot, config.y2_slot)
    all_slot_clusters = []
    all_slot_symbol_mapping = {}

    for target_symbol, local_templates in config.symbol_local_templates.items():
        all_matches = []
        for local_template_path in local_templates:
            template_path = os.path.join(IMAGES_DIR, os.path.basename(local_template_path))
            template = safe_read_image(template_path)
            if template is None:
                print(f"无法读取模板文件：{template_path}")
                continue
            h, w = template.shape[:2]
            res = cv.matchTemplate(img_canny, template, cv.TM_CCOEFF_NORMED)
            loc = np.where(res >= config.match_threshold)
            for pt in zip(*loc[::-1]):
                all_matches.append((pt[0] + w / 2, pt[1] + h / 2, os.path.basename(local_template_path), target_symbol))

        slot_matches = filter_matches_by_region(all_matches, slot_region_rect)
        if not slot_matches:
            continue

        # 颜色分析过滤
        color_analyzed_matches = []
        for i, match in enumerate(slot_matches, 1):
            cx, cy, temp_name, _ = match
            template = safe_read_image(temp_name)
            if template is None:
                print(f"无法读取模板文件：{temp_name}")
                continue
            h, w = template.shape[:2]
            corner_id = get_template_id(temp_name) or 1

            # 调整ROI区域参数
            shrink, shrink_1 = 8, 2
            base_x1, base_y1 = int(cx - w / 2), int(cy - h / 2)
            base_x2, base_y2 = int(cx + w / 2), int(cy + h / 2)

            if corner_id == 1:
                x1_roi, y1_roi, x2_roi, y2_roi = max(0, base_x1 + shrink), max(0, base_y1 + shrink), min(width,
                                                                                                         base_x2 - shrink_1), min(
                    height, base_y2 - shrink_1)
            elif corner_id == 2:
                x1_roi, y1_roi, x2_roi, y2_roi = max(0, base_x1), max(0, base_y1 + shrink), min(width,
                                                                                                base_x2 - shrink), min(
                    height, base_y2)
            elif corner_id == 3:
                x1_roi, y1_roi, x2_roi, y2_roi = max(0, base_x1 + shrink), max(0, base_y1), min(width, base_x2), min(
                    height, base_y2 - shrink)
            else:
                x1_roi, y1_roi, x2_roi, y2_roi = max(0, base_x1), max(0, base_y1), min(width, base_x2 - shrink), min(
                    height, base_y2 - shrink)

            roi = img_c[y1_roi:y2_roi, x1_roi:x2_roi]
            if roi.size == 0:
                continue
            color_stats, valid_pixels, total_pixels = analyze_color_distribution(roi, target_symbol)
            color_analyzed_matches.append({
                "index": i, "match": match, "color_stats": color_stats, "corner_id": corner_id
            })

        # 颜色条件过滤 + 去重
        color_filtered_matches = filter_by_color_condition(color_analyzed_matches, config.color_conditions,
                                                           target_symbol)
        unique_matches = remove_duplicate_matches(color_filtered_matches, config.duplicate_threshold)

        # 聚类处理
        corner_records = []
        for match in unique_matches:
            cx, cy, temp_name, _ = match
            template_id = get_template_id(temp_name)
            temp_path = os.path.join("images", temp_name)
            template = cv.imread(temp_path, 0)
            h, w = template.shape[:2] if template is not None else (27, 27)
            coord = get_corner_coords((int(cx - w / 2), int(cy - h / 2)), (int(cx + w / 2), int(cy + h / 2)),
                                      template_id)
            if coord:
                corner_records.append(coord)

        if corner_records:
            current_symbol_clusters = cluster_match(corner_records, config.cluster_threshold)
            valid_symbol_clusters, rejected_cluster_count = filter_slot_clusters_by_min_points(
                current_symbol_clusters,
                min_points=2,
            )
            if rejected_cluster_count > 0:
                print(
                    f"卡槽弱簇过滤：符号 {target_symbol} 剔除 {rejected_cluster_count} 个"
                    "少于2个角点的误检聚类"
                )

            slot_global_dedupe_threshold = max(config.duplicate_threshold, config.cluster_threshold)
            for cluster in valid_symbol_clusters:
                append_slot_cluster_with_global_dedup(
                    all_slot_clusters,
                    all_slot_symbol_mapping,
                    cluster,
                    target_symbol,
                    slot_global_dedupe_threshold,
                )

    # 卡槽区域结果处理
    if all_slot_clusters:
        slot_cards = build_slot_card_objects(all_slot_clusters, all_slot_symbol_mapping, card_base_id=100)
        slot_game_state = build_game_state(slot_cards, None, card_type_label="卡槽")
        print_game_state(slot_game_state)
    else:
        slot_cards = {}
        slot_game_state = build_empty_game_state("卡槽")
        print("\n卡槽区域未识别到任何卡牌")

    # ====================== 单次求解分析逻辑 ======================
    # 执行决策评估并在控制台输出最优动作
    execution_context = dict(execution_context or build_execution_context())
    best_action = None
    analysis_result = None
    if slot_game_state["total_cards"] < config.SLOT_MAX_CAPACITY:
        analysis_result = analyze_single_step_detail(
            main_dag,
            main_game_state,
            slot_game_state,
            slot_max_capacity=config.SLOT_MAX_CAPACITY,
            execution_context=execution_context,
        )
        best_action = analysis_result["最佳动作"]
        execution_context = dict(analysis_result.get("执行上下文", execution_context))
    else:
        print(f"\n当前卡槽已满（{slot_game_state['total_cards']}/{config.SLOT_MAX_CAPACITY}），跳过求解。")

    if config.ENABLE_AUTOMATION and best_action:
        if is_escape_pressed():
            print("\n检测到 ESC，跳过本轮点击。")
            best_action = None
        elif runtime_context.get("source") == "live":
            execute_best_action_click(
                best_action,
                runtime_context,
                move_duration=config.AUTOMATION_MOVE_DURATION,
                pre_click_delay=config.AUTOMATION_PRE_CLICK_DELAY,
                post_click_delay=config.AUTOMATION_POST_CLICK_DELAY,
                dry_run=config.AUTOMATION_DRY_RUN,
            )
        else:
            print("\n当前为静态图片模式，跳过真实鼠标点击。")

    # 评估局势好坏
    score_result = evaluate_game_situation(
        main_game_state,
        slot_game_state,
        slot_max_capacity=config.SLOT_MAX_CAPACITY,
    )
    print("\n===== 游戏局势评分 =====")
    for k, v in score_result.items():
        print(f"{k}: {v}")

    # ====================== 可视化结果 ======================
    #print("\n生成可视化结果...")
    img_draw = img_c.copy()

    # 绘制牌堆区域聚类
    if all_main_clusters:
        for cluster_idx in range(len(all_main_clusters)):
            cluster = all_main_clusters[cluster_idx]
            level = main_cluster_levels[cluster_idx]
            color = get_level_color(level, is_slot_card=False)
            for point in cluster:
                cv.circle(img_draw, point, 2, color, -1)
            cluster_center = get_cluster_center(cluster)
            cv.circle(img_draw, tuple(cluster_center), 6, color, -1)
            cv.circle(img_draw, tuple(cluster_center), 6, (255, 255, 255), 1)
            # cv.putText(img_draw,
            #            f"ID:{cluster_idx + 1} | {all_main_symbol_mapping.get(cluster_idx, 'unknown')} | L{level}",
            #            (cluster_center[0] + 10, cluster_center[1]), cv.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
            # 调整以便展示
            cv.putText(img_draw,
                       f"{cluster_idx + 1}|L{level}",
                       (cluster_center[0] + 10, cluster_center[1]), cv.FONT_HERSHEY_SIMPLEX, 0.3, color, 1)

    # 绘制卡槽区域聚类
    if all_slot_clusters:
        for cluster_idx in range(len(all_slot_clusters)):
            cluster = all_slot_clusters[cluster_idx]
            color = get_level_color(0, is_slot_card=True)
            for point in cluster:
                cv.circle(img_draw, point, 2, color, -1)
            cluster_center = get_cluster_center(cluster)
            cv.circle(img_draw, tuple(cluster_center), 6, color, -1)
            cv.circle(img_draw, tuple(cluster_center), 6, (0, 0, 0), 1)
            cv.putText(img_draw,
                       f"ID:{cluster_idx + 100} | {all_slot_symbol_mapping.get(cluster_idx, 'unknown')} | L0",
                       (cluster_center[0] + 10, cluster_center[1]), cv.FONT_HERSHEY_SIMPLEX, 0.3, color, 1)

    # 绘制区域边框
    cv.rectangle(img_draw, (config.x1_main, config.y1_main), (config.x2_main, config.y2_main), (0, 255, 0), 2)
    cv.rectangle(img_draw, (config.x1_slot, config.y1_slot), (config.x2_slot, config.y2_slot), (0, 255, 255), 2)

    if config.SHOW_VISUALIZATION:
        show_visualization(img_canny, img_draw, main_cards, slot_cards)

    return {
        "runtime_context": runtime_context,
        "main_dag": main_dag,
        "main_game_state": main_game_state,
        "slot_game_state": slot_game_state,
        "best_action": best_action,
        "analysis_result": analysis_result,
        "execution_context": execution_context,
        "score_result": score_result,
    }


def main():
    continuous_mode = should_run_continuously()
    if continuous_mode:
        print("\n持续自动化已启用，运行中可随时按 ESC 终止程序。")
    else:
        print("\n当前为单轮模式。若要持续运行，请关闭静态截图和 dry_run，并保持自动化开关开启。")

    round_index = 1
    execution_context = build_execution_context()
    while True:
        if is_escape_pressed():
            print("\n检测到 ESC，程序已终止。")
            break

        result = run_single_round(round_index, execution_context)
        if result and "execution_context" in result:
            execution_context = dict(result["execution_context"])
        exit_status = handle_round_exit_conditions(result)
        if exit_status != "continue":
            break

        if not continuous_mode:
            break

        if not wait_with_escape(config.AUTOMATION_SETTLE_DELAY, config.ESC_POLL_INTERVAL):
            print("\n检测到 ESC，程序已终止。")
            break

        round_index += 1


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n程序运行出错：{e}")
        traceback.print_exc()  # 打印详细错误堆栈，方便调试
