# occlusion_analysis.py
# 遮挡关系与层级分析
# 邻接表、DAG、解锁依赖等
from collections import defaultdict, deque
from utils import calculate_distance, is_cluster_occluded, get_cluster_center


def build_global_cluster_adjacency(all_clusters, adjacency_threshold):
    adjacency = defaultdict(list)
    cluster_centers = [get_cluster_center(c) for c in all_clusters]
    total_clusters = len(all_clusters)

    # 计算聚类中心距离，小于阈值则判定为邻接
    for i in range(total_clusters):
        center_i = cluster_centers[i]
        for j in range(total_clusters):
            if i == j: continue
            center_j = cluster_centers[j]
            if calculate_distance(center_i, center_j) < adjacency_threshold:
                adjacency[i].append(j)

    print("\n=== 全局聚类邻接关系详情（跨符号） ===")
    for cluster_idx in sorted(adjacency.keys()):
        neighbor_indices = adjacency[cluster_idx]
        if neighbor_indices:
            neighbor_str = ", ".join([f"聚类{idx + 1}" for idx in neighbor_indices])
            print(f"聚类{cluster_idx + 1} 的邻接聚类：{neighbor_str}")
        else:
            print(f"聚类{cluster_idx + 1} 无邻接聚类")

    all_cluster_indices = set(range(total_clusters))
    isolated_indices = all_cluster_indices - set(adjacency.keys())
    for idx in sorted(isolated_indices):
        print(f"聚类{idx + 1} 无邻接聚类")

    return adjacency


def calculate_global_cluster_levels(all_clusters, global_adjacency):
    levels = [-1] * len(all_clusters)
    queue = deque()

    # 拓扑排序，顶层（无遮挡）为0，下层逐层+1
    for i in range(len(all_clusters)):
        if not is_cluster_occluded(all_clusters[i]):
            levels[i] = 0
            queue.append(i)

    while queue:
        current_idx = queue.popleft()
        for neighbor_idx in global_adjacency[current_idx]:
            if levels[neighbor_idx] == -1:
                levels[neighbor_idx] = levels[current_idx] + 1
                queue.append(neighbor_idx)

    for i in range(len(levels)):
        if levels[i] == -1:
            levels[i] = -10
    return levels


class OcclusionDAG:
    def __init__(self):
        self.nodes = set()
        self.edges = defaultdict(list)  # 出边：u → v 列表
        self.in_edges = defaultdict(list)  # 入边：v ← u 列表
        self.in_degree = defaultdict(int)  # 入度计数

    def add_node(self, u):
        self.nodes.add(u)
        if u not in self.in_degree:
            self.in_degree[u] = 0

    def add_edge(self, u, v):
        self.add_node(u)
        self.add_node(v)
        if v not in self.edges[u]:
            self.edges[u].append(v)
            self.in_edges[v].append(u)
            self.in_degree[v] += 1

    def get_occluded_by(self, u):
        return self.in_edges.get(u, [])

    def get_occludes(self, u):
        return self.edges.get(u, [])

    def __deepcopy__(self, memo):
        new_dag = OcclusionDAG()
        # 拷贝所有节点和边
        new_dag.nodes = set(self.nodes)
        new_dag.edges = defaultdict(list, {k: v.copy() for k, v in self.edges.items()})
        new_dag.in_edges = defaultdict(list, {k: v.copy() for k, v in self.in_edges.items()})
        new_dag.in_degree = defaultdict(int, {k: v for k, v in self.in_degree.items()})
        return new_dag


    def get_operable_nodes(self):
        return [n for n in self.nodes if self.in_degree[n] == 0]


def get_unlock_dependencies(dag, target_card_id):
    if target_card_id not in dag.nodes:
        return set()
    dependencies = set()
    queue = [target_card_id]
    visited = {target_card_id}
    while queue:
        current_id = queue.pop(0)
        occluded_by = dag.get_occluded_by(current_id)
        for parent_id in occluded_by:
            if parent_id not in visited:
                visited.add(parent_id)
                dependencies.add(parent_id)
                queue.append(parent_id)
    return dependencies


def _refresh_game_state_stats(main_game_state, slot_game_state):
    """刷新牌堆和卡槽的统计字段。"""
    main_game_state["card_type_total"] = defaultdict(int)
    main_game_state["card_type_operable"] = defaultdict(int)
    main_game_state["operable_cards"] = 0
    main_game_state["isolated_cards"] = 0

    for card in main_game_state["all_cards"].values():
        ctype = card["card_type"]
        main_game_state["card_type_total"][ctype] += 1
        if card["is_operable"]:
            main_game_state["card_type_operable"][ctype] += 1
            main_game_state["operable_cards"] += 1
        if card.get("layer") == -10:
            main_game_state["isolated_cards"] += 1

    main_game_state["card_type_total"] = dict(main_game_state["card_type_total"])
    main_game_state["card_type_operable"] = dict(main_game_state["card_type_operable"])
    main_game_state["total_cards"] = len(main_game_state["all_cards"])

    slot_game_state["card_type_total"] = defaultdict(int)
    slot_game_state["card_type_operable"] = defaultdict(int)
    slot_game_state["operable_cards"] = 0
    slot_game_state["total_cards"] = len(slot_game_state["all_cards"])

    for card in slot_game_state["all_cards"].values():
        ctype = card["card_type"]
        slot_game_state["card_type_total"][ctype] += 1
        if card["is_operable"] and not card["is_eliminated"]:
            slot_game_state["card_type_operable"][ctype] += 1
            slot_game_state["operable_cards"] += 1

    slot_game_state["card_type_total"] = dict(slot_game_state["card_type_total"])
    slot_game_state["card_type_operable"] = dict(slot_game_state["card_type_operable"])


def apply_remove(dag, u, main_game_state, slot_game_state):
    """
    原地模拟移除卡牌 u，并返回可用于回滚的日志。
    """
    if u not in main_game_state["all_cards"]:
        print(f"警告：牌堆中不存在卡牌ID {u}，跳过模拟移除")
        return main_game_state, slot_game_state, None

    u_card = main_game_state["all_cards"][u]
    if u_card["is_eliminated"]:
        print(f"警告：卡牌ID {u} 已被消除，跳过模拟移除")
        return main_game_state, slot_game_state, None

    if not u_card["is_operable"]:
        print(f"警告：卡牌ID {u} 不可操作，无法移除")
        return main_game_state, slot_game_state, None

    undo_log = {
        "main_card_states": {},
        "slot_card_states": {},
        "dag_in_degree": {},
        "added_slot_card_id": None,
        "main_stats": {
            "card_type_total": dict(main_game_state.get("card_type_total", {})),
            "card_type_operable": dict(main_game_state.get("card_type_operable", {})),
            "operable_cards": main_game_state.get("operable_cards", 0),
            "isolated_cards": main_game_state.get("isolated_cards", 0),
            "total_cards": main_game_state.get("total_cards", len(main_game_state["all_cards"])),
        },
        "slot_stats": {
            "card_type_total": dict(slot_game_state.get("card_type_total", {})),
            "card_type_operable": dict(slot_game_state.get("card_type_operable", {})),
            "operable_cards": slot_game_state.get("operable_cards", 0),
            "total_cards": slot_game_state.get("total_cards", len(slot_game_state["all_cards"])),
        }
    }

    undo_log["main_card_states"][u] = {
        "is_eliminated": u_card["is_eliminated"],
        "is_operable": u_card["is_operable"],
    }

    # ========== 更新牌堆状态：标记u为已消除 + 解锁被u遮挡的卡牌 ==========
    u_card["is_eliminated"] = True
    u_card["is_operable"] = False

    occluded_cards = dag.get_occludes(u)
    for v in occluded_cards:
        if v not in main_game_state["all_cards"]:
            continue

        v_card = main_game_state["all_cards"][v]
        if v not in undo_log["main_card_states"]:
            undo_log["main_card_states"][v] = {
                "is_eliminated": v_card["is_eliminated"],
                "is_operable": v_card["is_operable"],
            }
        if v not in undo_log["dag_in_degree"]:
            undo_log["dag_in_degree"][v] = dag.in_degree[v]

        dag.in_degree[v] -= 1
        if dag.in_degree[v] == 0 and not v_card["is_eliminated"]:
            v_card["is_operable"] = True
        else:
            v_card["is_operable"] = False

    # ========== 更新卡槽状态：添加u到卡槽 + 处理3张同类型消除逻辑 ==========
    card_type = u_card["card_type"]
    slot_card_id = max(slot_game_state["all_cards"].keys(), default=99) + 1
    undo_log["added_slot_card_id"] = slot_card_id

    slot_game_state["all_cards"][slot_card_id] = {
        "card_id": slot_card_id,
        "card_type": card_type,
        "coords": u_card["coords"],
        "is_eliminated": False,
        "is_operable": True,
        "occludes": [],
        "occluded_by": []
    }

    type_count = 0
    type_cards = []
    for sc_id, sc_card in slot_game_state["all_cards"].items():
        if sc_card["card_type"] == card_type and not sc_card["is_eliminated"]:
            type_count += 1
            type_cards.append(sc_id)

    if type_count >= 3:
        print(f"卡槽中{card_type}类型卡牌达到{type_count}张，触发消除")
        for sc_id in type_cards[:3]:
            if sc_id != slot_card_id and sc_id not in undo_log["slot_card_states"]:
                original = slot_game_state["all_cards"][sc_id]
                undo_log["slot_card_states"][sc_id] = {
                    "is_eliminated": original["is_eliminated"],
                    "is_operable": original["is_operable"],
                }
            slot_game_state["all_cards"][sc_id]["is_eliminated"] = True
            slot_game_state["all_cards"][sc_id]["is_operable"] = False

    _refresh_game_state_stats(main_game_state, slot_game_state)

    print(f"模拟移除牌堆卡牌ID {u}（类型：{card_type}）完成")
    print(f"更新后牌堆可操作卡牌数：{main_game_state['operable_cards']}")
    print(f"更新后卡槽有效卡牌数：{slot_game_state['operable_cards']}")
    return main_game_state, slot_game_state, undo_log


def rollback_remove(dag, main_game_state, slot_game_state, undo_log):
    """回滚 apply_remove 造成的状态修改。"""
    if not undo_log:
        return main_game_state, slot_game_state

    for card_id, old_in_degree in undo_log["dag_in_degree"].items():
        dag.in_degree[card_id] = old_in_degree

    added_slot_card_id = undo_log["added_slot_card_id"]
    if added_slot_card_id is not None:
        slot_game_state["all_cards"].pop(added_slot_card_id, None)

    for sc_id, state in undo_log["slot_card_states"].items():
        if sc_id in slot_game_state["all_cards"]:
            slot_game_state["all_cards"][sc_id]["is_eliminated"] = state["is_eliminated"]
            slot_game_state["all_cards"][sc_id]["is_operable"] = state["is_operable"]

    for card_id, state in undo_log["main_card_states"].items():
        if card_id in main_game_state["all_cards"]:
            main_game_state["all_cards"][card_id]["is_eliminated"] = state["is_eliminated"]
            main_game_state["all_cards"][card_id]["is_operable"] = state["is_operable"]

    main_stats = undo_log["main_stats"]
    main_game_state["card_type_total"] = dict(main_stats["card_type_total"])
    main_game_state["card_type_operable"] = dict(main_stats["card_type_operable"])
    main_game_state["operable_cards"] = main_stats["operable_cards"]
    main_game_state["isolated_cards"] = main_stats["isolated_cards"]
    main_game_state["total_cards"] = main_stats["total_cards"]

    slot_stats = undo_log["slot_stats"]
    slot_game_state["card_type_total"] = dict(slot_stats["card_type_total"])
    slot_game_state["card_type_operable"] = dict(slot_stats["card_type_operable"])
    slot_game_state["operable_cards"] = slot_stats["operable_cards"]
    slot_game_state["total_cards"] = slot_stats["total_cards"]
    return main_game_state, slot_game_state


def simulate_remove(dag, u, main_game_state, slot_game_state):
    """
    模拟移除卡牌u，同步更新牌堆状态和卡槽状态
    :param dag: OcclusionDAG 实例（核心依赖，替代原类内self）
    :param u: 要移除的牌堆卡牌ID
    :param main_game_state: 牌堆游戏状态字典（需可修改）
    :param slot_game_state: 卡槽游戏状态字典（需可修改）
    :return: 更新后的main_game_state, slot_game_state
    """
    main_game_state, slot_game_state, _ = apply_remove(
        dag=dag,
        u=u,
        main_game_state=main_game_state,
        slot_game_state=slot_game_state
    )
    return main_game_state, slot_game_state


def print_unlock_dependencies(dag, cards, card_type_label="牌堆"):
    print("\n" + "=" * 80)
    print(f"{card_type_label}每张卡牌的解锁依赖分析（Ancestor Set & 操作步数）- 调试专用")
    print("=" * 80)
    for card_id in sorted(cards.keys()):
        card = cards[card_id]
        unlock_deps = get_unlock_dependencies(dag, card_id)
        unlock_steps = len(unlock_deps)
        print(f"\n【{card_type_label}卡牌ID: {card_id} | 类型: {card['card_type']} | 层级: {card['layer']}】")
        print(f"  解锁需移除的上层卡牌ID集合: {sorted(unlock_deps) if unlock_deps else '无'}")
        print(f"  解锁所需操作步数: {unlock_steps} 步")
        if unlock_deps:
            dep_details = [
                f"ID:{dep_id}({cards.get(dep_id, {}).get('card_type', 'unknown')}, L{cards.get(dep_id, {}).get('layer', 'unknown')})"
                for dep_id in sorted(unlock_deps)]
            print(f"  依赖卡牌详情: {', '.join(dep_details)}")
        if unlock_steps == 0:
            print(f"  该卡牌为顶层卡牌，可直接操作")
