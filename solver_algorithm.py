import copy
from itertools import combinations
from collections import defaultdict
from occlusion_analysis import apply_remove, rollback_remove


def calculate_card_type_count(card_list):
    """统计卡牌列表中不重复的类型数"""
    type_set = {card["card_type"] for card in card_list}
    return len(type_set)


def count_pile_match_slot_types(pile_cards, slot_cards):
    """统计牌堆与卡槽的类型匹配数"""
    slot_type_dict = defaultdict(int)
    for sc in slot_cards:
        if not sc["is_eliminated"]:
            slot_type_dict[sc["card_type"]] += 1

    pile_match_dict = defaultdict(int)
    total_match = 0
    for pc in pile_cards:
        if not pc["is_eliminated"] and pc["card_type"] in slot_type_dict:
            pile_match_dict[pc["card_type"]] += 1
            total_match += 1

    return pile_match_dict, total_match


# 评估当前游戏局势
def evaluate_game_situation(main_game_state, slot_game_state, slot_max_capacity=7):
    """游戏局势评估函数"""
    # 提取数据
    operable_cards = [c for c in main_game_state["all_cards"].values() if c["is_operable"]]
    all_main_cards = list(main_game_state["all_cards"].values())
    slot_cards = list(slot_game_state["all_cards"].values()) if slot_game_state else []
    visible_cards = [c for c in main_game_state["all_cards"].values() if
                     not c["is_operable"] and not c["is_eliminated"]]

    # 可操作牌维度（权重30%）
    operable_card_num = len(operable_cards)
    operable_type_num = calculate_card_type_count(operable_cards)
    # 可操作牌数量得分（满分50分）
    operable_num_score = min(operable_card_num / 40 * 50, 50) if operable_card_num > 0 else 0
    # 可操作牌类型数得分（满分50分）
    operable_type_score = min(operable_type_num / 15 * 50, 50) if operable_type_num > 0 else 0
    operable_total_score = operable_num_score + operable_type_score

    # 可视牌维度（权重20%）
    visible_card_num = len(visible_cards)
    visible_type_num = calculate_card_type_count(visible_cards)
    # 可视牌数量得分（满分60）：最优数量为40张，超过40张不再增加得分
    visible_num_score = min(visible_card_num / 40 * 60, 60) if visible_card_num > 0 else 0
    # 可视牌类型数得分（满分40）：最优类型数为10种，超过10种不再增加得分
    visible_type_score = min(visible_type_num / 10 * 40, 40) if visible_type_num > 0 else 0
    visible_total_score = visible_num_score + visible_type_score

    # 卡槽维度（权重25%）
    slot_occupy_num = len(slot_cards)
    slot_type_num = calculate_card_type_count(slot_cards)
    actual_occupy_rate = slot_occupy_num / slot_max_capacity if slot_max_capacity > 0 else 0
    # 占用量得分（满分60）：最优占用率为0
    # 随占用率从 0 到 1，得分从 60 线性递减至 0
    slot_occupy_score = 60 * (1 - actual_occupy_rate)
    slot_occupy_score = max(slot_occupy_score, 0)
    # 类型数得分（满分40)
    # 若卡槽为空则直接满分
    if slot_occupy_num == 0:
        slot_type_score = 40.0
    else:
        # 非空状态下，类型数为 1 时得 35 分。类型数趋近 slot_max_capacity 时逼近 0 分
        if slot_max_capacity > 1:
            slot_type_score = 35 - ((slot_type_num - 1) / (slot_max_capacity - 1)) * 35
        else:
            slot_type_score = 10.0
    slot_type_score = max(slot_type_score, 0)
    slot_total_score = slot_occupy_score + slot_type_score

    # 牌堆-卡槽匹配维度（权重25%）
    pile_slot_match_dict, total_pile_match = count_pile_match_slot_types(all_main_cards, slot_cards)
    pile_match_type_num = len(pile_slot_match_dict)
    # 卡槽为空则直接满分
    if slot_occupy_num == 0:
        pile_match_score = 70.0
        pile_match_type_score = 30.0
    else:
        # 非空状态下
        if slot_max_capacity > 1:
            # 匹配数得分（满分70）：总匹配数越多得分越高，超过6张不再增加得分
            pile_match_score = min(total_pile_match / 6 * 70, 70) if total_pile_match > 0 else 0
            # pile_match_type_num：卡槽中有多少种类型，能在牌堆中找到匹配（即 pile_slot_match_dict的键数量）
            # slot_type_num：卡槽中所有不重复的卡牌类型数（来自卡槽维度的计算结果）
            # 匹配类型数得分（满分30）
            pile_match_type_score = min(pile_match_type_num / slot_type_num * 30, 30) if slot_type_num > 0 else 0
        else:
            pile_match_score = 10.0
            pile_match_type_score = 10.0
    pile_match_score = max(pile_match_score, 0)
    pile_match_type_score = max(pile_match_type_score, 0)
    pile_total_score = pile_match_score + pile_match_type_score

    # 总评分
    total_score = (
            operable_total_score * 0.35 +
            visible_total_score * 0.15 +
            slot_total_score * 0.2 +
            pile_total_score * 0.30
    )
    total_score = round(total_score, 2)

    return {
        "总评分": total_score,
        "可操作牌维度": {"数量": operable_card_num, "类型数": operable_type_num,
                         "得分": round(operable_total_score, 2)},
        "可视牌维度": {"数量": visible_card_num, "类型数": visible_type_num, "得分": round(visible_total_score, 2)},
        "卡槽维度": {"占用量": slot_occupy_num, "类型数": slot_type_num, "得分": round(slot_total_score, 2)},
        "牌堆匹配维度": {"各类型匹配": dict(pile_slot_match_dict), "总匹配数": total_pile_match,
                         "得分": round(pile_total_score, 2)}
    }


def _evaluate_leaf_state(main_game_state, slot_game_state, slot_max_capacity=7):
    return evaluate_game_situation(main_game_state, slot_game_state, slot_max_capacity)


def _get_operable_cards(main_game_state):
    """提取当前仍可操作的主牌堆卡牌。"""
    return [
        card for card in main_game_state["all_cards"].values()
        if card["is_operable"] and not card["is_eliminated"]
    ]


def _get_slot_cards(slot_game_state):
    """提取卡槽中的全部卡牌记录。"""
    if not slot_game_state or "all_cards" not in slot_game_state:
        return []
    return list(slot_game_state["all_cards"].values())


def _build_analysis_context(main_game_state, slot_game_state):
    """构建单步候选评分所需的统计信息。"""
    operable_cards = _get_operable_cards(main_game_state)
    slot_cards = [
        card for card in _get_slot_cards(slot_game_state)
        if not card["is_eliminated"]
    ]
    slot_len = len(slot_cards)
    all_main_cards = list(main_game_state["all_cards"].values())
    visible_cards = [
        card for card in all_main_cards
        if not card["is_operable"] and not card["is_eliminated"]
    ]

    slot_counts = defaultdict(int)
    for sc in slot_cards:
        slot_counts[sc["card_type"]] += 1

    operable_main_counts = defaultdict(int)
    for card in operable_cards:
        operable_main_counts[card["card_type"]] += 1

    total_card_counts = defaultdict(int)
    for card in operable_cards + visible_cards:
        total_card_counts[card["card_type"]] += 1

    return {
        "operable_cards": operable_cards,
        "slot_cards": slot_cards,
        "slot_len": slot_len,
        "slot_counts": slot_counts,
        "operable_main_counts": operable_main_counts,
        "total_card_counts": total_card_counts,
        "total_card_num": len(operable_cards + visible_cards),
    }


def _normalize_execution_context(execution_context=None):
    context = {
        "locked_triple_type": None,
        "lock_progress_started": False,
    }
    if execution_context:
        context.update(execution_context)
    return context


def _score_single_candidate(dag, main_game_state, slot_game_state, card, slot_max_capacity=7):
    context = _build_analysis_context(main_game_state, slot_game_state)
    slot_cards = context["slot_cards"]
    slot_len = context["slot_len"]
    slot_counts = context["slot_counts"]
    operable_main_counts = context["operable_main_counts"]
    total_card_counts = context["total_card_counts"]
    total_card_num = max(context["total_card_num"], 1)

    cid = card["card_id"]
    ctype = card["card_type"]
    match_count = slot_counts.get(ctype, 0)
    main_ctype_count = operable_main_counts.get(ctype, 0)

    # 权重
    W_match = 50.0        # 凑对收益
    W_unlock = 10.0       # 基础解锁收益（遮挡数量）
    W_unlock_value = 12.0 # 解锁卡牌的匹配价值
    W_layer = 2.0         # 层级
    W_risk = 15.0         # 卡槽风险
    W_chain = 20.0        # 连锁消除收益
    W_scarcity = 18.0     # 类型稀缺性收益
    W_triple = 15.0       # 三张消除潜力收益
    W_slot_cap = 20.0     # 卡槽剩余容量动态惩罚
    priority_reason = "none"
    if match_count == 2 and main_ctype_count >= 1:
        immediate_triple_priority = 1
        priority_reason = "slot_has_2_and_main_has_1"
    elif match_count == 1 and main_ctype_count >= 2:
        immediate_triple_priority = 1
        priority_reason = "slot_has_1_and_main_has_2"
    else:
        immediate_triple_priority = 0

    M = 1 if match_count == 1 else 0
    U = len(card.get("occludes", []))
    L = -card.get("layer", 0)

    slot_remaining = slot_max_capacity - slot_len
    if match_count == 0:
        R = (slot_max_capacity / (slot_remaining + 1)) ** 1.8 if slot_remaining > 0 else 100
    else:
        R = 0

    unlock_match_value = 0
    if card.get("occludes"):
        occluded_cards = [
            main_game_state["all_cards"].get(ocid)
            for ocid in card["occludes"]
            if ocid in main_game_state["all_cards"]
        ]
        occluded_cards = [occluded_card for occluded_card in occluded_cards if occluded_card is not None]
        occlude_match_dict, _ = count_pile_match_slot_types(occluded_cards, slot_cards)
        unlock_match_value = sum(occlude_match_dict.values())

    chain_score = 0
    undo_log = None
    try:
        _, _, undo_log = apply_remove(
            dag=dag,
            u=cid,
            main_game_state=main_game_state,
            slot_game_state=slot_game_state
        )
        if undo_log is not None:
            temp_triple = find_best_triple_elimination(dag, main_game_state, slot_game_state, slot_max_capacity)
            if temp_triple["最优消除组合"]:
                chain_score = 1
    except Exception as exc:
        print(f"模拟连锁消除失败（卡牌ID:{cid}）：{exc}")
        chain_score = 0
    finally:
        if undo_log is not None:
            rollback_remove(dag, main_game_state, slot_game_state, undo_log)

    scarcity_ratio = total_card_counts.get(ctype, 1) / total_card_num
    triple_potential = max(0, main_ctype_count - 2) / 3

    score = (
        W_match * M +
        W_unlock * U +
        W_unlock_value * unlock_match_value +
        W_layer * L +
        W_chain * chain_score +
        W_scarcity * scarcity_ratio +
        W_triple * triple_potential -
        W_risk * R
    )

    return {
        "card": card,
        "priority": immediate_triple_priority,
        "score": score,
        "metrics": {
            "immediate_triple_priority": immediate_triple_priority,
            "priority_reason": priority_reason,
            "match_count": match_count,
            "main_ctype_count": main_ctype_count,
            "M": M,
            "U": U,
            "L": L,
            "R": R,
            "unlock_match_value": unlock_match_value,
            "chain_score": chain_score,
            "scarcity_score": scarcity_ratio,
            "triple_potential": triple_potential,
            "slot_remaining": slot_remaining,
        }
    }


def rank_candidate_actions(dag, main_game_state, slot_game_state, slot_max_capacity=7, limit=None):
    """
    对当前所有可操作卡牌做粗排。
    limit 用于搜索时限制每层展开的候选数。
    """
    ranked_candidates = [
        _score_single_candidate(dag, main_game_state, slot_game_state, card, slot_max_capacity)
        for card in _get_operable_cards(main_game_state)
    ]
    ranked_candidates.sort(key=lambda item: (item["priority"], item["score"]), reverse=True)
    if limit is not None:
        return ranked_candidates[:limit]
    return ranked_candidates


def _select_locked_triple_followup(dag, main_game_state, slot_game_state, execution_context, slot_max_capacity=7):
    """在锁定最高评分三消类型后，仅围绕该类型推进补牌。"""
    locked_type = execution_context.get("locked_triple_type")
    if not locked_type:
        return None

    context = _build_analysis_context(main_game_state, slot_game_state)
    slot_match_count = context["slot_counts"].get(locked_type, 0)
    main_ctype_count = context["operable_main_counts"].get(locked_type, 0)

    if slot_match_count > 0:
        execution_context["lock_progress_started"] = True

    if slot_match_count == 0:
        if execution_context.get("lock_progress_started"):
            print(f"\n锁定三消类型 {locked_type} 已完成消除，返回主逻辑重新分析三消组合。")
        else:
            print(f"\n锁定三消类型 {locked_type} 未进入卡槽，清除锁定并返回主逻辑。")
        execution_context["locked_triple_type"] = None
        execution_context["lock_progress_started"] = False
        return None

    should_continue = (
        (slot_match_count == 1 and main_ctype_count >= 2) or
        (slot_match_count == 2 and main_ctype_count >= 1)
    )
    if not should_continue:
        print(
            f"\n锁定三消类型 {locked_type} 当前不满足续接条件"
            f"（slot_count={slot_match_count}, main_operable={main_ctype_count}），"
            "清除锁定并返回主逻辑。"
        )
        execution_context["locked_triple_type"] = None
        execution_context["lock_progress_started"] = False
        return None

    ranked_candidates = rank_candidate_actions(dag, main_game_state, slot_game_state, slot_max_capacity)
    locked_candidates = [
        candidate for candidate in ranked_candidates
        if candidate["card"]["card_type"] == locked_type
    ]
    if not locked_candidates:
        print(f"\n锁定三消类型 {locked_type} 当前无可操作候选，清除锁定并返回主逻辑。")
        execution_context["locked_triple_type"] = None
        execution_context["lock_progress_started"] = False
        return None

    best_candidate = locked_candidates[0]
    best_card = best_candidate["card"]
    return {
        "最佳动作": best_card,
        "最佳路径": [best_card["card_id"]],
        "决策类型": "locked_triple_followup",
        "评分": best_candidate["score"],
        "评分说明": f"锁定类型 {locked_type} 的单步续接得分",
        "评分结果": None,
        "候选列表": ranked_candidates,
        "锁定类型": locked_type,
        "执行上下文": execution_context,
    }


def _print_ranked_candidates(ranked_candidates):
    """打印粗排结果，便于观察启发式评分。"""
    for candidate in ranked_candidates:
        card = candidate["card"]
        metrics = candidate["metrics"]
        print(
            f"评估候选 -> ID: {card['card_id']:>3} | 类型: {card['card_type']:>6} | "
            f"匹配(match_count:{metrics['match_count']}, main_count:{metrics['main_ctype_count']}, "
            f"最高优先级:{metrics['immediate_triple_priority']}, 原因:{metrics['priority_reason']}) | "
            f"基础收益(M:{metrics['M']}, U:{metrics['U']}, L:{metrics['L']}) | "
            f"收益(解锁价值:{metrics['unlock_match_value']}, 连锁:{metrics['chain_score']}, "
            f"稀缺:{metrics['scarcity_score']:.2f}, 三张潜力:{metrics['triple_potential']:.2f}) | "
            f"风险(卡槽R:{metrics['R']:.1f}) | 综合得分: {candidate['score']:.1f}"
        )
def _enumerate_lockable_triple_candidates(main_game_state, slot_game_state):
    """枚举可被锁定的三消候选，支持牌堆3张、牌堆2+卡槽1、牌堆1+卡槽2。"""
    operable_cards = {card["card_id"]: card for card in _get_operable_cards(main_game_state)}
    slot_cards = [
        card for card in _get_slot_cards(slot_game_state)
        if not card["is_eliminated"]
    ]

    type_to_cards = defaultdict(list)
    for cid, card in operable_cards.items():
        type_to_cards[card["card_type"]].append(cid)

    slot_type_counts = defaultdict(int)
    for card in slot_cards:
        slot_type_counts[card["card_type"]] += 1

    eligible_combinations = []
    for card_type, cid_list in type_to_cards.items():
        slot_match_count = slot_type_counts.get(card_type, 0)
        pile_needed = 3 - slot_match_count
        if pile_needed < 1 or pile_needed > 3:
            continue
        if len(cid_list) < pile_needed:
            continue

        for combo in combinations(cid_list, pile_needed):
            eligible_combinations.append({
                "card_type": card_type,
                "pile_card_ids": combo,
                "slot_match_count": slot_match_count,
                "pile_pick_count": pile_needed,
            })

    return eligible_combinations


def find_best_triple_elimination(dag, main_game_state, slot_game_state, slot_max_capacity=7):
    """
    遍历所有可被当前牌堆与卡槽状态直接凑成三消的组合，模拟消除并选择最优方案。
    :param dag: OcclusionDAG 实例（遮挡关系有向无环图）
    :param main_game_state: 原始牌堆状态
    :param slot_game_state: 原始卡槽状态
    :param slot_max_capacity: 卡槽最大容量
    :return: 最优方案字典（包含消除的卡牌ID、模拟后状态、评分）
    """
    eligible_combinations = _enumerate_lockable_triple_candidates(main_game_state, slot_game_state)
    if not eligible_combinations:
        print("无可用的锁定三消候选组合，无法直接完成当前三消")
        return {
            "最优消除组合": None,
            "模拟后牌堆状态": main_game_state,
            "模拟后卡槽状态": slot_game_state,
            "评分结果": evaluate_game_situation(main_game_state, slot_game_state, slot_max_capacity),
            "说明": "无可用消除组合，返回原始状态"
        }

    best_score = -1
    best_result = None

    for candidate in eligible_combinations:
        combo_type = candidate["card_type"]
        combo_cids = candidate["pile_card_ids"]
        slot_match_count = candidate["slot_match_count"]
        pile_pick_count = candidate["pile_pick_count"]
        print(
            f"\n开始模拟锁定三消组合：类型={combo_type}，"
            f"牌堆点击ID={combo_cids}，模式=牌堆{pile_pick_count}+卡槽{slot_match_count}"
        )
        undo_logs = []
        try:
            for cid in combo_cids:
                _, _, undo_log = apply_remove(
                    dag=dag,
                    u=cid,
                    main_game_state=main_game_state,
                    slot_game_state=slot_game_state
                )
                if undo_log is None:
                    raise ValueError(f"无法模拟移除卡牌 {cid}")
                undo_logs.append(undo_log)

            score_result = evaluate_game_situation(main_game_state, slot_game_state, slot_max_capacity)
            current_score = score_result["总评分"]
            print(f"该组合消除后评分：{current_score}")

            if current_score > best_score:
                best_score = current_score
                best_result = {
                    "最优消除组合": (combo_type, combo_cids),
                    "候选详情": candidate,
                    "模拟后牌堆状态": None,
                    "模拟后卡槽状态": None,
                    "评分结果": score_result
                }
        finally:
            for undo_log in reversed(undo_logs):
                rollback_remove(dag, main_game_state, slot_game_state, undo_log)

    best_combo_type, best_combo_cids = best_result["最优消除组合"]
    best_candidate = best_result["候选详情"]
    snapshot_undo_logs = []
    try:
        for cid in best_combo_cids:
            _, _, undo_log = apply_remove(
                dag=dag,
                u=cid,
                main_game_state=main_game_state,
                slot_game_state=slot_game_state
            )
            if undo_log is None:
                raise ValueError(f"无法为最优组合生成状态快照，卡牌ID {cid}")
            snapshot_undo_logs.append(undo_log)

        best_result["模拟后牌堆状态"] = copy.deepcopy(main_game_state)
        best_result["模拟后卡槽状态"] = copy.deepcopy(slot_game_state)
    finally:
        for undo_log in reversed(snapshot_undo_logs):
            rollback_remove(dag, main_game_state, slot_game_state, undo_log)

    best_result["说明"] = (
        f"选择评分最高的锁定三消组合（类型={best_combo_type}，"
        f"牌堆点击ID={best_combo_cids}，模式=牌堆{best_candidate['pile_pick_count']}"
        f"+卡槽{best_candidate['slot_match_count']}），评分={best_score}"
    )
    print(f"\n最优消除方案：{best_result['说明']}")
    return best_result


def select_best_action_greedy(dag, main_game_state, slot_game_state, slot_max_capacity=7, execution_context=None):
    """贪心决策：优先保留原有三消直达逻辑，其次使用粗排评分选择最高分候选。"""
    result = select_best_action_greedy_detail(
        dag,
        main_game_state,
        slot_game_state,
        slot_max_capacity,
        execution_context=execution_context,
    )
    best_card = result["最佳动作"]

    if best_card is None:
        print("\n>>> 分析结论：当前局面为绝对死锁，无安全可操作解 <<<")
        return None

    if result["决策类型"] == "triple_combo":
        print(f"消除最优决策 选择评分最高的锁定三消点击路径: ID {tuple(result['最佳路径'])}")
        print(f"锁定三消类型    : {result.get('锁定类型')}")
        print(f"三消后局势评分  : {result['评分']:.2f}")
        return best_card

    if result["决策类型"] == "locked_triple_followup":
        _print_ranked_candidates(result["候选列表"])
        print("\n>>> 分析结论：当前局面进入锁定三消续接模式 <<<")
        print(f"锁定三消类型    : {result.get('锁定类型')}")
        print(f"推荐操作卡牌 ID : {best_card['card_id']}")
        print(f"卡牌类型        : {best_card['card_type']}")
        print(f"图像中心坐标    : {best_card['coords']}")
        print(f"续接收益分      : {result['评分']:.1f}")
        return best_card

    _print_ranked_candidates(result["候选列表"])
    print("\n>>> 分析结论：当前局面最优解（贪心） <<<")
    print(f"推荐操作卡牌 ID : {best_card['card_id']}")
    print(f"卡牌类型        : {best_card['card_type']}")
    print(f"图像中心坐标    : {best_card['coords']}")
    print(f"预期收益分      : {result['评分']:.1f}")
    return best_card


def select_best_action_greedy_detail(
        dag,
        main_game_state,
        slot_game_state,
        slot_max_capacity=7,
        execution_context=None,
):
    """
    返回贪心策略的决策详情，便于固定局面回放脚本复用。

    - 若当前存在锁定中的最高评分三消类型，则优先围绕该类型续接补牌。
    - 若没有锁定类型且存在可由“牌堆 + 卡槽”直接凑成的三消机会，
      则先选出评分最高的锁定三消组合，锁定该组合的 card_type，并返回该组合的第一步。
    - 目标类型完成三消后，自动解除锁定并回到主逻辑。
    - 若无锁定类型且无直三消机会，则回退到单步粗排启发式。
    """
    execution_context = _normalize_execution_context(execution_context)

    locked_followup_result = _select_locked_triple_followup(
        dag,
        main_game_state,
        slot_game_state,
        execution_context,
        slot_max_capacity,
    )
    if locked_followup_result is not None:
        return locked_followup_result

    triple_result = find_best_triple_elimination(dag, main_game_state, slot_game_state, slot_max_capacity)
    best_triple_combo = triple_result.get("最优消除组合")
    if best_triple_combo is not None and best_triple_combo[1]:
        combo_type = best_triple_combo[0]
        cid_list = list(best_triple_combo[1])
        execution_context["locked_triple_type"] = combo_type
        execution_context["lock_progress_started"] = False
        best_card = main_game_state["all_cards"][cid_list[0]]
        return {
            "最佳动作": best_card,
            "最佳路径": cid_list,
            "决策类型": "triple_combo",
            "评分": triple_result["评分结果"]["总评分"],
            "评分说明": "三消组合后的局势评分",
            "评分结果": triple_result["评分结果"],
            "候选列表": [],
            "锁定类型": combo_type,
            "执行上下文": execution_context,
        }

    ranked_candidates = rank_candidate_actions(dag, main_game_state, slot_game_state, slot_max_capacity)
    if not ranked_candidates:
        return {
            "最佳动作": None,
            "最佳路径": [],
            "决策类型": "no_action",
            "评分": 0.0,
            "评分说明": "无可扩展动作",
            "评分结果": None,
            "候选列表": [],
            "锁定类型": execution_context.get("locked_triple_type"),
            "执行上下文": execution_context,
        }

    best_candidate = ranked_candidates[0]
    return {
        "最佳动作": best_candidate["card"],
        "最佳路径": [best_candidate["card"]["card_id"]],
        "决策类型": "heuristic",
        "评分": best_candidate["score"],
        "评分说明": "单步粗排启发式得分",
        "评分结果": None,
        "候选列表": ranked_candidates,
        "锁定类型": execution_context.get("locked_triple_type"),
        "执行上下文": execution_context,
    }
# 分析当前游戏局势下选择哪张卡牌能获得最大收益
def analyze_single_step_detail(
        dag,
        main_game_state,
        slot_game_state,
        slot_max_capacity=7,
        strategy="greedy",
        execution_context=None,
):
    """
    单步求解入口，当前仅保留 greedy 贪心策略。
    :param dag: OcclusionDAG 实例（遮挡关系有向无环图）
    :param main_game_state：主游戏状态字典（含所有卡牌、可操作卡牌数等）
    :param slot_game_state：卡槽状态字典（含卡槽内卡牌列表）
    :param slot_max_capacity: 卡槽最大容量（默认7）
    :param strategy: 求解策略，仅支持 greedy
    :param execution_context: 跨轮执行上下文，用于锁定最高评分三消类型
    :return: 决策详情字典
    """
    print("\n" + "=" * 60)
    print(f"执行当前截图的单步求解分析，策略={strategy}")
    print("=" * 60)

    if not main_game_state or main_game_state.get("operable_cards", 0) == 0:
        print("未检测到牌堆或无可操作卡牌")
        return {
            "最佳动作": None,
            "最佳路径": [],
            "决策类型": "no_action",
            "评分": 0.0,
            "评分说明": "无可操作卡牌",
            "评分结果": None,
            "候选列表": [],
            "锁定类型": None,
            "执行上下文": _normalize_execution_context(execution_context),
        }

    normalized_strategy = (strategy or "greedy").lower()
    if normalized_strategy == "greedy":
        return select_best_action_greedy_detail(
            dag,
            main_game_state,
            slot_game_state,
            slot_max_capacity,
            execution_context=execution_context,
        )

    raise ValueError(f"不支持的求解策略: {strategy}")


def analyze_single_step(
        dag,
        main_game_state,
        slot_game_state,
        slot_max_capacity=7,
        strategy="greedy",
        execution_context=None,
):
    detail = analyze_single_step_detail(
        dag,
        main_game_state,
        slot_game_state,
        slot_max_capacity=slot_max_capacity,
        strategy=strategy,
        execution_context=execution_context,
    )
    return detail["最佳动作"]
