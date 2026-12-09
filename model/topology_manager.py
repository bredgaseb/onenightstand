"""
Менеджер топології мережі передачі даних.
Забезпечує побудову еталонного графа Варіанта 11, генерацію випадкових мереж
за заданими політиками та ручне редагування вузлів і каналів.
Відповідає пунктам вимог: 2, 3, 4, 5, 7, 11, 12.
"""

from __future__ import annotations

import math
import random
from collections import deque
from typing import Dict, List, Optional, Tuple

from model.network_elements import (
    ChannelMedium,
    DuplexType,
    Link,
    Node,
    Workstation,
)


class TopologyManager:
    """Клас керування топологією мережі передачі даних."""

    # Константи еталонного Варіанта 11
    VARIANT_11_WEIGHTS: List[float] = [1, 2, 3, 5, 7, 8, 12, 15, 21, 26]
    VARIANT_11_REGIONS: int = 4
    VARIANT_11_NODES_PER_REGION: int = 7
    VARIANT_11_TARGET_DEGREE: float = 2.5
    VARIANT_11_SATELLITE_COUNT: int = 2
    VARIANT_11_WS_STEP: int = 4  # Підключення робочих станцій до кожного i-го вузла (i = 4)

    def __init__(self) -> None:
        self.nodes: Dict[int, Node] = {}
        self.links: Dict[int, Link] = {}
        self.workstations: Dict[int, Workstation] = {}

        self._next_node_id: int = 1
        self._next_link_id: int = 1
        self._next_ws_id: int = 1

        # Одразу ініціалізуємо мережу еталонним Варіантом 11
        self.reset_to_variant_11()

    # -------------------------------------------------------------------------
    # Еталонний Варіант 11 (Пункт 2)
    # -------------------------------------------------------------------------

    def reset_to_variant_11(self) -> None:
        """
        Скидає топологію мережі до еталонної конфігурації Варіанта 11:
        - 4 регіональні мережі по 7 комунікаційних вузлів (N = 28);
        - 35 двосторонніх каналів зв'язку (середній ступінь k = 2 * 35 / 28 = 2.5);
        - 2 супутникові канали з високими вагами (21 та 26);
        - ваги всіх каналів суворо з множини {1, 2, 3, 5, 7, 8, 12, 15, 21, 26};
        - робочі станції підключені до кожного 4-го вузла (R4, R8, R12, R16, R20, R24, R28).
        """
        self._clear_all()

        # Координати центрів 4 регіонів на полотні (умовні пікселі)
        region_centers = {
            1: (230.0, 185.0),   # Північно-західний регіон
            2: (710.0, 185.0),   # Північно-східний регіон
            3: (230.0, 505.0),   # Південно-західний регіон
            4: (710.0, 505.0),   # Південно-східний регіон
        }
        radius = 115.0

        # 1. Створення 28 комунікаційних вузлів (4 регіони по 7 вузлів)
        for region in range(1, self.VARIANT_11_REGIONS + 1):
            cx, cy = region_centers[region]
            for idx in range(self.VARIANT_11_NODES_PER_REGION):
                angle = (2.0 * math.pi * idx / self.VARIANT_11_NODES_PER_REGION) - math.pi / 2.0
                nx = round(cx + radius * math.cos(angle), 1)
                ny = round(cy + radius * math.sin(angle), 1)
                node = self.add_node(
                    x=nx,
                    y=ny,
                    region=region,
                    buffer_capacity=64,
                    attach_workstation=False,
                )
                # Підключення робочої станції до кожного 4-го вузла (i = 4)
                if node.id % self.VARIANT_11_WS_STEP == 0:
                    self.attach_workstation(node.id)

        # 2. Внутрішньорегіональні канали (8 + 8 + 7 + 7 = 30 наземних каналів)
        # Регіон 1 (вузли 1..7): 7-кільце + 1 хорда = 8 каналів
        r1_edges = [
            (1, 2, 2, DuplexType.FULL_DUPLEX),
            (2, 3, 3, DuplexType.FULL_DUPLEX),
            (3, 4, 1, DuplexType.FULL_DUPLEX),
            (4, 5, 5, DuplexType.HALF_DUPLEX),
            (5, 6, 2, DuplexType.FULL_DUPLEX),
            (6, 7, 3, DuplexType.FULL_DUPLEX),
            (7, 1, 7, DuplexType.FULL_DUPLEX),
            (2, 5, 8, DuplexType.HALF_DUPLEX),
        ]
        # Регіон 2 (вузли 8..14): 7-кільце + 1 хорда = 8 каналів
        r2_edges = [
            (8, 9, 3, DuplexType.FULL_DUPLEX),
            (9, 10, 1, DuplexType.FULL_DUPLEX),
            (10, 11, 2, DuplexType.FULL_DUPLEX),
            (11, 12, 5, DuplexType.FULL_DUPLEX),
            (12, 13, 3, DuplexType.HALF_DUPLEX),
            (13, 14, 2, DuplexType.FULL_DUPLEX),
            (14, 8, 8, DuplexType.FULL_DUPLEX),
            (9, 12, 7, DuplexType.HALF_DUPLEX),
        ]
        # Регіон 3 (вузли 15..21): 7-кільце = 7 каналів
        r3_edges = [
            (15, 16, 2, DuplexType.FULL_DUPLEX),
            (16, 17, 5, DuplexType.FULL_DUPLEX),
            (17, 18, 3, DuplexType.HALF_DUPLEX),
            (18, 19, 1, DuplexType.FULL_DUPLEX),
            (19, 20, 2, DuplexType.FULL_DUPLEX),
            (20, 21, 7, DuplexType.FULL_DUPLEX),
            (21, 15, 3, DuplexType.FULL_DUPLEX),
        ]
        # Регіон 4 (вузли 22..28): 7-кільце = 7 каналів
        r4_edges = [
            (22, 23, 3, DuplexType.FULL_DUPLEX),
            (23, 24, 2, DuplexType.HALF_DUPLEX),
            (24, 25, 1, DuplexType.FULL_DUPLEX),
            (25, 26, 5, DuplexType.FULL_DUPLEX),
            (26, 27, 2, DuplexType.FULL_DUPLEX),
            (27, 28, 8, DuplexType.FULL_DUPLEX),
            (28, 22, 3, DuplexType.FULL_DUPLEX),
        ]

        for u, v, w, dup in (r1_edges + r2_edges + r3_edges + r4_edges):
            self.add_link(
                node_a=u,
                node_b=v,
                weight=float(w),
                buffer_capacity=32,
                duplex=dup,
                medium=ChannelMedium.TERRESTRIAL,
                ber=1e-6,
            )

        # 3. Міжрегіональні канали (3 наземних + 2 супутникових = 5 каналів; разом 35 каналів)
        inter_terrestrial = [
            (3, 14, 12),   # Регіон 1 <-> Регіон 2
            (11, 16, 15),  # Регіон 2 <-> Регіон 3
            (19, 28, 12),  # Регіон 3 <-> Регіон 4
        ]
        for u, v, w in inter_terrestrial:
            self.add_link(
                node_a=u,
                node_b=v,
                weight=float(w),
                buffer_capacity=32,
                duplex=DuplexType.FULL_DUPLEX,
                medium=ChannelMedium.TERRESTRIAL,
                ber=2e-6,
            )

        # 2 супутникові канали між віддаленими регіонами (ваги 21 та 26, вищий BER)
        satellite_links = [
            (5, 16, 21),   # Супутниковий канал №1: Регіон 1 <-> Регіон 3
            (10, 26, 26),  # Супутниковий канал №2: Регіон 2 <-> Регіон 4
        ]
        for u, v, w in satellite_links:
            self.add_link(
                node_a=u,
                node_b=v,
                weight=float(w),
                buffer_capacity=24,
                duplex=DuplexType.FULL_DUPLEX,
                medium=ChannelMedium.SATELLITE,
                ber=1.5e-5,
            )

    # -------------------------------------------------------------------------
    # Генератор випадкової топології за політиками (Пункт 3)
    # -------------------------------------------------------------------------

    def generate_random_topology(
        self,
        num_nodes: int = 28,
        target_degree: float = 2.5,
        num_regions: int = 4,
        satellite_count: int = 2,
        weight_policy: str = "constant_set",
        weight_min: float = 1.0,
        weight_max: float = 26.0,
        weight_set: Optional[List[float]] = None,
        buffer_policy: str = "constant_set",
        buffer_min: int = 16,
        buffer_max: int = 64,
        buffer_set: Optional[List[int]] = None,
        duplex_mode: str = "mixed",
        ber_terrestrial: float = 1e-6,
        ber_satellite: float = 1.5e-5,
        ws_step: int = 4,
    ) -> None:
        """
        Генерує випадковий зв'язний граф мережі із заданими параметрами та політиками:
        - weight_policy: 'random_range' (діапазон [weight_min, weight_max]) або
                         'constant_set' (вибір із заданої множини weight_set);
        - buffer_policy: 'random_range' (діапазон [buffer_min, buffer_max]) або
                         'constant_set' (вибір із заданої множини buffer_set);
        - duplex_mode: 'full', 'half' або 'mixed';
        - ws_step: крок i (2, 3 або 4) для підключення робочих станцій до кожного i-го вузла.
        """
        num_nodes = max(4, num_nodes)
        num_regions = max(1, min(num_regions, num_nodes))
        ws_step = max(1, ws_step)

        if not weight_set:
            weight_set = list(self.VARIANT_11_WEIGHTS)
        if not buffer_set:
            buffer_set = [16, 24, 32, 48, 64]

        # Мінімальна кількість ребер для зв'язності = N - 1, максимальна = N*(N-1)/2
        max_possible_edges = num_nodes * (num_nodes - 1) // 2
        desired_edges = int(round((num_nodes * target_degree) / 2.0))
        target_edges = max(num_nodes - 1, min(desired_edges, max_possible_edges))

        self._clear_all()

        # Розподіл вузлів по регіонах та обчислення координат на полотні
        cols = 2 if num_regions > 1 else 1
        rows = math.ceil(num_regions / cols)
        cell_w = 940.0 / cols
        cell_h = 680.0 / rows

        region_nodes: Dict[int, List[int]] = {r: [] for r in range(1, num_regions + 1)}

        for idx in range(num_nodes):
            region = (idx % num_regions) + 1
            r_idx = region - 1
            col = r_idx % cols
            row = r_idx // cols
            cx = (col + 0.5) * cell_w
            cy = (row + 0.5) * cell_h

            # Позиція всередині кластера регіону
            local_i = len(region_nodes[region])
            approx_in_reg = math.ceil(num_nodes / num_regions)
            angle = (2.0 * math.pi * local_i / max(1, approx_in_reg)) + random.uniform(-0.2, 0.2)
            rad = min(cell_w, cell_h) * 0.30 * random.uniform(0.75, 1.05)

            nx = round(max(45.0, min(915.0, cx + rad * math.cos(angle))), 1)
            ny = round(max(45.0, min(645.0, cy + rad * math.sin(angle))), 1)

            node_buf = self._pick_buffer(buffer_policy, buffer_min, buffer_max, buffer_set)
            node = self.add_node(
                x=nx,
                y=ny,
                region=region,
                buffer_capacity=node_buf,
                attach_workstation=False,
            )
            region_nodes[region].append(node.id)

            if node.id % ws_step == 0:
                self.attach_workstation(node.id)

        # Гарантування принаймні 2 робочих станцій у мережі для можливості передачі
        if len(self.workstations) < 2:
            for nid in (1, num_nodes):
                if nid in self.nodes and self.nodes[nid].workstation is None:
                    self.attach_workstation(nid)

        existing_pairs: set[Tuple[int, int]] = set()
        edge_list: List[Tuple[int, int, bool]] = []  # (u, v, is_inter_regional)

        def try_register_edge(u: int, v: int, is_inter: bool) -> bool:
            if u == v or len(edge_list) >= target_edges:
                return False
            pair = (min(u, v), max(u, v))
            if pair in existing_pairs:
                return False
            existing_pairs.add(pair)
            edge_list.append((u, v, is_inter))
            return True

        # Етап 1: Будуємо зв'язне остовне дерево всередині кожного регіону
        for r_nodes in region_nodes.values():
            shuffled = list(r_nodes)
            random.shuffle(shuffled)
            for i in range(len(shuffled) - 1):
                try_register_edge(shuffled[i], shuffled[i + 1], False)

        # Етап 2: Об'єднуємо регіони між собою у зв'язний граф
        for r in range(1, num_regions):
            u = random.choice(region_nodes[r])
            v = random.choice(region_nodes[r + 1])
            try_register_edge(u, v, True)

        # Етап 3: Додаємо випадкові канали (переважно локальні, частину міжрегіональних)
        all_ids = list(self.nodes.keys())
        attempts = 0
        max_attempts = target_edges * 25
        while len(edge_list) < target_edges and attempts < max_attempts:
            attempts += 1
            if num_regions > 1 and random.random() < 0.78:
                r = random.randint(1, num_regions)
                if len(region_nodes[r]) >= 2:
                    u, v = random.sample(region_nodes[r], 2)
                    try_register_edge(u, v, False)
            else:
                u, v = random.sample(all_ids, 2)
                is_inter = self.nodes[u].region != self.nodes[v].region
                try_register_edge(u, v, is_inter)

        # Призначення супутникових каналів (пріоритетно на міжрегіональні лінії)
        inter_indices = [i for i, (_, _, inter) in enumerate(edge_list) if inter]
        other_indices = [i for i, (_, _, inter) in enumerate(edge_list) if not inter]
        random.shuffle(inter_indices)
        random.shuffle(other_indices)
        sat_candidates = (inter_indices + other_indices)[:min(satellite_count, len(edge_list))]
        sat_set = set(sat_candidates)

        # Створення об'єктів Link згідно із заданими політиками
        for idx, (u, v, _) in enumerate(edge_list):
            is_sat = idx in sat_set
            medium = ChannelMedium.SATELLITE if is_sat else ChannelMedium.TERRESTRIAL
            ber = ber_satellite if is_sat else ber_terrestrial

            if is_sat and weight_policy == "constant_set" and weight_set:
                # Для супутникових ліній беремо найбільші ваги з набору
                sorted_w = sorted(weight_set)
                w = float(random.choice(sorted_w[-2:]))
            else:
                w = self._pick_weight(weight_policy, weight_min, weight_max, weight_set)

            buf = self._pick_buffer(buffer_policy, buffer_min, buffer_max, buffer_set)
            duplex = self._pick_duplex(duplex_mode)

            self.add_link(
                node_a=u,
                node_b=v,
                weight=w,
                buffer_capacity=buf,
                duplex=duplex,
                medium=medium,
                ber=ber,
            )

    @staticmethod
    def _pick_weight(policy: str, w_min: float, w_max: float, w_set: List[float]) -> float:
        if policy == "random_range":
            low = min(w_min, w_max)
            high = max(w_min, w_max)
            return float(random.randint(int(round(low)), int(round(high))))
        return float(random.choice(w_set))

    @staticmethod
    def _pick_buffer(policy: str, b_min: int, b_max: int, b_set: List[int]) -> int:
        if policy == "random_range":
            low = max(1, min(b_min, b_max))
            high = max(low, max(b_min, b_max))
            return random.randint(low, high)
        return int(random.choice(b_set))

    @staticmethod
    def _pick_duplex(mode: str) -> DuplexType:
        if mode == "full":
            return DuplexType.FULL_DUPLEX
        if mode == "half":
            return DuplexType.HALF_DUPLEX
        return DuplexType.FULL_DUPLEX if random.random() < 0.75 else DuplexType.HALF_DUPLEX

    # -------------------------------------------------------------------------
    # Ручне редагування елементів мережі (Пункти 4, 5, 7)
    # -------------------------------------------------------------------------

    def add_node(
        self,
        x: float,
        y: float,
        region: int = 1,
        buffer_capacity: int = 64,
        attach_workstation: bool = False,
    ) -> Node:
        """Додає новий комунікаційний вузол у задані координати полотна."""
        nid = self._next_node_id
        self._next_node_id += 1
        node = Node(
            id=nid,
            name=f"R{nid}",
            region=region,
            x=x,
            y=y,
            is_active=True,
            buffer_capacity=max(1, buffer_capacity),
        )
        self.nodes[nid] = node
        if attach_workstation:
            self.attach_workstation(nid)
        return node

    def remove_node(self, node_id: int) -> bool:
        """Видаляє комунікаційний вузол, приєднану робочу станцію та інцидентні канали."""
        node = self.nodes.get(node_id)
        if not node:
            return False

        # Видаляємо робочу станцію, якщо вона підключена до цього вузла
        if node.workstation is not None:
            self.workstations.pop(node.workstation.id, None)

        # Видаляємо всі інцидентні канали зв'язку
        incident_ids = [
            lid for lid, link in self.links.items()
            if link.node_a == node_id or link.node_b == node_id
        ]
        for lid in incident_ids:
            self.links.pop(lid, None)

        self.nodes.pop(node_id, None)
        return True

    def move_node(self, node_id: int, x: float, y: float) -> None:
        """Оновлює координати вузла після перетягування мишею."""
        node = self.nodes.get(node_id)
        if node:
            node.x = x
            node.y = y

    def toggle_node_active(self, node_id: int, active: Optional[bool] = None) -> bool:
        """Вмикає або вимикає обраний комунікаційний вузол (та його робочу станцію)."""
        node = self.nodes.get(node_id)
        if not node:
            return False
        node.is_active = (not node.is_active) if active is None else active
        if node.workstation is not None:
            node.workstation.is_active = node.is_active
        return node.is_active

    def add_link(
        self,
        node_a: int,
        node_b: int,
        weight: float = 5.0,
        buffer_capacity: int = 32,
        duplex: DuplexType = DuplexType.FULL_DUPLEX,
        medium: ChannelMedium = ChannelMedium.TERRESTRIAL,
        ber: float = 1e-6,
    ) -> Optional[Link]:
        """Додає канал зв'язку між двома вузлами, якщо вони існують і ще не з'єднані."""
        if node_a == node_b or node_a not in self.nodes or node_b not in self.nodes:
            return None
        if self.get_link_between(node_a, node_b) is not None:
            return None

        lid = self._next_link_id
        self._next_link_id += 1
        bw = 2048.0 if medium == ChannelMedium.SATELLITE else 10000.0
        link = Link(
            id=lid,
            node_a=node_a,
            node_b=node_b,
            weight=max(0.1, float(weight)),
            duplex=duplex,
            medium=medium,
            ber=max(0.0, float(ber)),
            buffer_capacity=max(1, int(buffer_capacity)),
            is_active=True,
            bandwidth_kbps=bw,
        )
        self.links[lid] = link
        return link

    def remove_link(self, link_id: int) -> bool:
        """Видаляє канал зв'язку за його ідентифікатором."""
        return self.links.pop(link_id, None) is not None

    def toggle_link_active(self, link_id: int, active: Optional[bool] = None) -> bool:
        """Вмикає або вимикає обраний канал зв'язку."""
        link = self.links.get(link_id)
        if not link:
            return False
        link.is_active = (not link.is_active) if active is None else active
        return link.is_active

    def attach_workstation(self, node_id: int) -> Optional[Workstation]:
        """Підключає нову робочу станцію до вказаного комунікаційного вузла."""
        node = self.nodes.get(node_id)
        if not node:
            return None
        if node.workstation is not None:
            return node.workstation

        ws_id = self._next_ws_id
        self._next_ws_id += 1
        ip = f"10.{node.region}.{node.id}.10"
        ws = Workstation(
            id=ws_id,
            name=f"WS{ws_id}",
            node_id=node.id,
            ip_address=ip,
            is_active=node.is_active,
        )
        node.workstation = ws
        self.workstations[ws_id] = ws
        return ws

    def detach_workstation(self, node_id: int) -> bool:
        """Від'єднує робочу станцію від комунікаційного вузла."""
        node = self.nodes.get(node_id)
        if not node or node.workstation is None:
            return False
        self.workstations.pop(node.workstation.id, None)
        node.workstation = None
        return True

    # -------------------------------------------------------------------------
    # Допоміжні методи запитів та статистики
    # -------------------------------------------------------------------------

    def _clear_all(self) -> None:
        self.nodes.clear()
        self.links.clear()
        self.workstations.clear()
        self._next_node_id = 1
        self._next_link_id = 1
        self._next_ws_id = 1

    def get_link_between(self, node_a: int, node_b: int) -> Optional[Link]:
        """Повертає канал між вузлами node_a та node_b (або None)."""
        for link in self.links.values():
            if (link.node_a == node_a and link.node_b == node_b) or (
                link.node_a == node_b and link.node_b == node_a
            ):
                return link
        return None

    def get_node_degree(self, node_id: int, only_active: bool = False) -> int:
        """Повертає локальний ступінь комунікаційного вузла."""
        count = 0
        for link in self.links.values():
            if only_active and not link.is_active:
                continue
            if link.node_a == node_id or link.node_b == node_id:
                count += 1
        return count

    def get_average_degree(self, only_active: bool = False) -> float:
        """Обчислює середній ступінь мережі k = 2M / N."""
        active_nodes = [n for n in self.nodes.values() if not only_active or n.is_active]
        if not active_nodes:
            return 0.0
        active_node_ids = {n.id for n in active_nodes}
        active_links = [
            l for l in self.links.values()
            if (not only_active or l.is_active)
            and l.node_a in active_node_ids
            and l.node_b in active_node_ids
        ]
        return (2.0 * len(active_links)) / len(active_nodes)

    def get_neighbors(self, node_id: int, only_active: bool = True) -> List[Tuple[Node, Link]]:
        """Повертає список кортежів (сусідній_вузол, канал) для заданого вузла."""
        result: List[Tuple[Node, Link]] = []
        src_node = self.nodes.get(node_id)
        if not src_node or (only_active and not src_node.is_active):
            return result

        for link in self.links.values():
            if only_active and not link.is_active:
                continue
            if link.node_a == node_id or link.node_b == node_id:
                other_id = link.get_other_node(node_id)
                other_node = self.nodes.get(other_id)
                if other_node and (not only_active or other_node.is_active):
                    result.append((other_node, link))
        return result

    def get_active_workstations(self) -> List[Workstation]:
        """Повертає відсортований список усіх активних робочих станцій."""
        return sorted(
            [
                ws for ws in self.workstations.values()
                if ws.is_active and ws.node_id in self.nodes and self.nodes[ws.node_id].is_active
            ],
            key=lambda w: w.id,
        )

    def reset_all_buffers(self) -> None:
        """Скидає лічильники поточної завантаженості буферів у всіх вузлах і каналах."""
        for node in self.nodes.values():
            node.buffer_used = 0
        for link in self.links.values():
            link.buffer_used = 0

    def find_most_distant_workstations(
        self,
    ) -> Optional[Tuple[Workstation, Workstation, float, int]]:
        """
        Знаходить пару найбільш територіально/топологічно віддалених активних робочих станцій
        за сумарною вагою маршруту (для Завдання 3).
        Повертає (ws_src, ws_dst, max_weight_distance, hop_count) або None.
        """
        active_ws = self.get_active_workstations()
        if len(active_ws) < 2:
            return None

        best_pair: Optional[Tuple[Workstation, Workstation, float, int]] = None
        best_dist = -1.0

        # Пошук найкоротших шляхів за вагою від кожної активної станції (алгоритм Дейкстри)
        for ws_src in active_ws:
            dist: Dict[int, float] = {nid: float("inf") for nid in self.nodes}
            hops: Dict[int, int] = {nid: 0 for nid in self.nodes}
            dist[ws_src.node_id] = 0.0
            visited: set[int] = set()

            while len(visited) < len(self.nodes):
                u = None
                min_d = float("inf")
                for nid, d in dist.items():
                    if nid not in visited and d < min_d:
                        min_d = d
                        u = nid
                if u is None:
                    break
                visited.add(u)

                for neighbor, link in self.get_neighbors(u, only_active=True):
                    nd = dist[u] + link.weight
                    if nd < dist[neighbor.id]:
                        dist[neighbor.id] = nd
                        hops[neighbor.id] = hops[u] + 1

            for ws_dst in active_ws:
                if ws_src.id == ws_dst.id:
                    continue
                d_val = dist.get(ws_dst.node_id, float("inf"))
                if d_val != float("inf") and d_val > best_dist:
                    best_dist = d_val
                    best_pair = (ws_src, ws_dst, d_val, hops[ws_dst.node_id])

        return best_pair

    def is_connected(self) -> bool:
        """Перевіряє, чи є активна підмережа зв'язною (пошуком у ширину)."""
        active_ids = [nid for nid, n in self.nodes.items() if n.is_active]
        if len(active_ids) <= 1:
            return True
        visited = {active_ids[0]}
        queue = deque([active_ids[0]])
        while queue:
            curr = queue.popleft()
            for neighbor, _ in self.get_neighbors(curr, only_active=True):
                if neighbor.id not in visited:
                    visited.add(neighbor.id)
                    queue.append(neighbor.id)
        return len(visited) == len(active_ids)