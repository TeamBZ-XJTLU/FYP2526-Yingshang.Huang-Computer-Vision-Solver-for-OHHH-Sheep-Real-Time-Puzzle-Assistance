# data_structures.py
# 卡牌 / 游戏状态构建
# 结构化数据、状态打印等
from collections import defaultdict
from utils import get_cluster_center
from occlusion_analysis import OcclusionDAG

def build_card_objects(all_clusters, all_cluster_levels, all_symbol_mapping, global_adjacency, card_base_id=1):
    cards = {}
    dag = OcclusionDAG()

    for cluster_idx in range(len(all_clusters)):
        cluster = all_clusters[cluster_idx]
        card_id = cluster_idx + card_base_id
        dag.add_node(card_id)
        card_type = all_symbol_mapping.get(cluster_idx, "unknown")
        coords = tuple(get_cluster_center(cluster))
        layer = all_cluster_levels[cluster_idx]

        cards[card_id] = {
            "card_id": card_id,
            "card_type": card_type,
            "coords": coords,
            "layer": layer,
            "is_eliminated": False
        }

    # 遍历邻接表，仅当层级差=1时，建立“上层→下层”的遮挡边
    for cluster_a_idx in global_adjacency:
        card_a_id = cluster_a_idx + card_base_id
        layer_a = all_cluster_levels[cluster_a_idx]
        for cluster_b_idx in global_adjacency[cluster_a_idx]:
            card_b_id = cluster_b_idx + card_base_id
            layer_b = all_cluster_levels[cluster_b_idx]
            if layer_b == layer_a + 1:  # B是A的下层（层级差=1）
                dag.add_edge(card_a_id, card_b_id)  # A遮挡B → 边：A→B

    for card_id in cards:
        cards[card_id]["occludes"] = sorted(dag.get_occludes(card_id))
        cards[card_id]["occluded_by"] = sorted(dag.get_occluded_by(card_id))
        layer = cards[card_id]["layer"]
        cards[card_id]["is_operable"] = (dag.in_degree[card_id] == 0) and (layer == 0)

    return cards, dag

def build_slot_card_objects(all_clusters, all_symbol_mapping, card_base_id=100):
    cards = {}
    for cluster_idx in range(len(all_clusters)):
        cluster = all_clusters[cluster_idx]
        card_id = cluster_idx + card_base_id
        card_type = all_symbol_mapping.get(cluster_idx, "unknown")
        coords = tuple(get_cluster_center(cluster))
        cards[card_id] = {
            "card_id": card_id,
            "card_type": card_type,
            "coords": coords,
            "is_eliminated": False,
            "is_operable": True,
            "occludes": [],
            "occluded_by": []
        }
    return cards

def build_game_state(cards, dag=None, card_type_label="牌堆"):
    game_state = {
        "card_type_label": card_type_label,
        "all_cards": cards,
        "dag": dag,
        "card_type_total": defaultdict(int),
        "card_type_operable": defaultdict(int),
        "total_cards": len(cards),
        "operable_cards": 0,
        "isolated_cards": 0
    }

    for card_id, card in cards.items():
        card_type = card["card_type"]
        game_state["card_type_total"][card_type] += 1
        if card["is_operable"]:
            game_state["card_type_operable"][card_type] += 1
        if card_type_label == "牌堆" and card.get("layer") == -10:
            game_state["isolated_cards"] += 1


    game_state["operable_cards"] = sum(1 for card in cards.values() if card["is_operable"])

    game_state["card_type_total"] = dict(game_state["card_type_total"])
    game_state["card_type_operable"] = dict(game_state["card_type_operable"])
    return game_state

def print_game_state(game_state):
    card_type_label = game_state["card_type_label"]
    print("\n" + "=" * 60)
    print(f"{card_type_label}牌局全局状态")
    print("=" * 60)

    print(f"\n【基础统计】\n  总卡牌数：{game_state['total_cards']} 张\n  可操作卡牌数：{game_state['operable_cards']} 张")
    if card_type_label == "牌堆":
        print(f"  孤立卡牌数（无遮挡关系）：{game_state['isolated_cards']} 张")

    print("\n【各图案卡牌总数】")
    for card_type, count in sorted(game_state["card_type_total"].items()):
        print(f"  {card_type}: {count} 张")

    print("\n【各图案可操作卡牌数】")
    for card_type, count in sorted(game_state["card_type_operable"].items()):
        print(f"  {card_type}: {count} 张")

    print("\n【全卡牌详情】")
    for card_id in sorted(game_state["all_cards"]):
        card = game_state["all_cards"][card_id]
        print(f"\n{card_type_label}卡牌ID: {card_id} | 类型: {card['card_type']}")
        print(f"  中心坐标: {card['coords']}\n  是否可操作: {card['is_operable']}\n  是否已消除: {card['is_eliminated']}")
        if card_type_label == "牌堆":
            print(f"  层级: {card['layer']}")
        print(f"  遮挡的卡牌: {card['occludes'] if card['occludes'] else '无'}")
        print(f"  被遮挡的卡牌: {card['occluded_by'] if card['occluded_by'] else '无'}")