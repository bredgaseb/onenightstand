"""
Двигун маршрутизації на основі алгоритму лавинної маршрутизації (методу заливки).
Виконує пошук найкоротших шляхів за вагою ліній та за кількістю транзитних ділянок,
формує таблиці відстаней і маршрутизації у кожному комунікаційному вузлі та
записує покрокові кадри виконання алгоритму.
Відповідає пунктам вимог: 1, 10, 11.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from model.network_elements import PacketType, RoutingEntry
from model.topology_manager import TopologyManager


@dataclass
class SimulationStep:
    """Один крок виконання алгоритму маршрутизації або передачі пакета для візуалізації."""
    step_index: int
    description: str
    active_nodes: List[int] = field(default_factory=list)
    active_links: List[Tuple[int, int, str]] = field(default_factory=list)
    highlighted_path: List[int] = field(default_factory=list)
    packet_type: Optional[PacketType] = None


@dataclass
class FloodingDiscoveryResult:
    """Результат роботи алгоритму лавинної маршрутизації від одного джерела."""
    src_node_id: int
    criterion: str  # "weight" або "hops"
    entries: Dict[int, RoutingEntry]
    total_probe_transmissions: int
    dropped_duplicates: int
    steps: List[SimulationStep] = field(default_factory=list)


class RoutingEngine:
    """
    Клас маршрутизації методом заливки (Flooding) з обмеженням TTL
    та придушенням дублікатів пакетів.
    """

    def __init__(self, topology: TopologyManager) -> None:
        self.topology = topology

    def compute_all_routing_tables(self) -> None:
        """
        Обчислює та записує таблиці відстаней і маршрутів (за вагою ліній та за кількістю
        транзитних ділянок) для КОЖНОГО активного комунікаційного вузла мережі (Пункт 11).
        """
        for node in self.topology.nodes.values():
            node.clear_tables()

        active_nodes = [n for n in self.topology.nodes.values() if n.is_active]
        for src_node in active_nodes:
            res_weight = self.flood_from_node(src_node.id, criterion="weight", record_steps=False)
            res_hops = self.flood_from_node(src_node.id, criterion="hops", record_steps=False)

            for target_id, entry_w in res_weight.entries.items():
                src_node.distance_table_weight[target_id] = entry_w.total_weight
                src_node.routing_table_weight[target_id] = entry_w

            for target_id, entry_h in res_hops.entries.items():
                src_node.distance_table_hops[target_id] = entry_h.hop_count
                src_node.routing_table_hops[target_id] = entry_h

    def find_shortest_paths_from_workstation(
        self,
        src_ws_id: int,
        record_steps: bool = True,
    ) -> Tuple[
        Dict[int, RoutingEntry],
        Dict[int, RoutingEntry],
        List[SimulationStep],
        List[SimulationStep],
    ]:
        """
        Визначає найкоротші маршрути між заданою робочою станцією та всіма іншими
        активними робочими станціями мережі за вагою ліній та за кількістю ділянок (Пункт 11).

        Повертає:
            (routes_by_weight, routes_by_hops, steps_weight, steps_hops),
            де ключами словників є ID цільових робочих станцій.
        """
        self.compute_all_routing_tables()

        src_ws = self.topology.workstations.get(src_ws_id)
        if not src_ws or not src_ws.is_active:
            return {}, {}, [], []

        src_node = self.topology.nodes.get(src_ws.node_id)
        if not src_node or not src_node.is_active:
            return {}, {}, [], []

        res_w = self.flood_from_node(src_node.id, criterion="weight", record_steps=record_steps)
        res_h = self.flood_from_node(src_node.id, criterion="hops", record_steps=record_steps)

        ws_routes_weight: Dict[int, RoutingEntry] = {}
        ws_routes_hops: Dict[int, RoutingEntry] = {}

        for ws in self.topology.get_active_workstations():
            if ws.id == src_ws_id:
                continue
            if ws.node_id in res_w.entries:
                ws_routes_weight[ws.id] = res_w.entries[ws.node_id]
            if ws.node_id in res_h.entries:
                ws_routes_hops[ws.id] = res_h.entries[ws.node_id]

        return ws_routes_weight, ws_routes_hops, res_w.steps, res_h.steps

    def flood_from_node(
        self,
        src_node_id: int,
        criterion: str = "weight",
        target_node_id: Optional[int] = None,
        record_steps: bool = False,
    ) -> FloodingDiscoveryResult:
        """
        Виконує лавинну маршрутизацію (метод заливки) від вузла src_node_id.
        - Якщо criterion == 'hops': класична хвильова заливка (перша копія визначає мінімум ділянок).
        - Якщо criterion == 'weight': зважена заливка з релаксацією метрики та придушенням гірших копій.
        - Якщо задано target_node_id: у покроковій візуалізації підсвічується знайдений шлях до цілі.
        """
        src_node = self.topology.nodes.get(src_node_id)
        if not src_node or not src_node.is_active:
            return FloodingDiscoveryResult(src_node_id, criterion, {}, 0, 0, [])

        active_count = sum(1 for n in self.topology.nodes.values() if n.is_active)
        max_ttl = max(1, active_count - 1)

        best_weight: Dict[int, float] = {src_node_id: 0.0}
        best_hops: Dict[int, int] = {src_node_id: 0}
        best_path: Dict[int, List[int]] = {src_node_id: [src_node_id]}

        # Елемент черги фронту хвилі: (current_node, incoming_node, acc_weight, hops, ttl, path)
        queue: deque[Tuple[int, Optional[int], float, int, int, List[int]]] = deque()
        queue.append((src_node_id, None, 0.0, 0, max_ttl, [src_node_id]))

        total_transmissions = 0
        dropped_duplicates = 0
        steps: List[SimulationStep] = []
        step_counter = 1

        probe_type = PacketType.PROBE_WEIGHT if criterion == "weight" else PacketType.PROBE_HOPS
        crit_label = "за вагою каналів" if criterion == "weight" else "за кількістю транзитних ділянок"

        if record_steps:
            steps.append(
                SimulationStep(
                    step_index=step_counter,
                    description=(
                        f"Старт лавинної маршрутизації ({crit_label}) від вузла {src_node.name}. "
                        f"Встановлено лічильник TTL = {max_ttl}."
                    ),
                    active_nodes=[src_node_id],
                    active_links=[],
                    packet_type=probe_type,
                )
            )
            step_counter += 1

        # Обробка поширення хвилі лавинної маршрутизації по рівнях (тіках)
        while queue:
            wave_size = len(queue)
            wave_links: List[Tuple[int, int, str]] = []
            wave_nodes: set[int] = set()
            wave_dropped = 0

            for _ in range(wave_size):
                curr_id, prev_id, acc_w, hops, ttl, path = queue.popleft()
                if ttl <= 0:
                    continue

                neighbors = self.topology.get_neighbors(curr_id, only_active=True)
                for neighbor, link in neighbors:
                    # Правило заливки: не повертаємо пакет у канал, з якого він щойно прийшов
                    if neighbor.id == prev_id:
                        continue

                    total_transmissions += 1
                    new_w = acc_w + link.weight
                    new_h = hops + 1
                    new_path = path + [neighbor.id]

                    # Захист від циклів у межах одного маршруту
                    if neighbor.id in path:
                        dropped_duplicates += 1
                        wave_dropped += 1
                        continue

                    accepted = False
                    if criterion == "hops":
                        # Перша копія, що досягла вузла при хвильовій заливці, має мінімум хопів
                        if neighbor.id not in best_hops:
                            best_hops[neighbor.id] = new_h
                            best_weight[neighbor.id] = new_w
                            best_path[neighbor.id] = new_path
                            accepted = True
                    else:
                        # При пошуку за вагою пропускаємо копію, лише якщо вона покращує метрику
                        old_w = best_weight.get(neighbor.id, float("inf"))
                        if new_w < old_w - 1e-9:
                            best_weight[neighbor.id] = new_w
                            best_hops[neighbor.id] = new_h
                            best_path[neighbor.id] = new_path
                            accepted = True

                    if accepted:
                        wave_nodes.add(neighbor.id)
                        lbl = f"+{int(link.weight)}" if criterion == "weight" else f"h={new_h}"
                        wave_links.append((curr_id, neighbor.id, lbl))
                        queue.append((neighbor.id, curr_id, new_w, new_h, ttl - 1, new_path))
                    else:
                        dropped_duplicates += 1
                        wave_dropped += 1

            if record_steps and wave_links:
                nodes_str = ", ".join(f"R{nid}" for nid in sorted(wave_nodes))
                steps.append(
                    SimulationStep(
                        step_index=step_counter,
                        description=(
                            f"Хвиля заливки ({crit_label}): активних передач — {len(wave_links)}, "
                            f"відкинуто дублікатів — {wave_dropped}. Оновлено вузли: {nodes_str}."
                        ),
                        active_nodes=sorted(wave_nodes),
                        active_links=wave_links,
                        packet_type=probe_type,
                    )
                )
                step_counter += 1

        # Формування підсумкових записів RoutingEntry для всіх досяжних вузлів
        entries: Dict[int, RoutingEntry] = {}
        for target_id, path in best_path.items():
            if target_id == src_node_id:
                entries[target_id] = RoutingEntry(
                    target_node_id=target_id,
                    next_hop_id=None,
                    out_link_id=None,
                    total_weight=0.0,
                    hop_count=0,
                    path=[src_node_id],
                )
            else:
                next_hop = path[1]
                out_link = self.topology.get_link_between(src_node_id, next_hop)
                entries[target_id] = RoutingEntry(
                    target_node_id=target_id,
                    next_hop_id=next_hop,
                    out_link_id=out_link.id if out_link else None,
                    total_weight=best_weight[target_id],
                    hop_count=best_hops[target_id],
                    path=path,
                )

        if record_steps:
            final_path = (
                entries[target_node_id].path
                if (target_node_id is not None and target_node_id in entries)
                else []
            )
            path_info = (
                f" Знайдено маршрут до R{target_node_id}: {' -> '.join(f'R{x}' for x in final_path)} "
                f"(вага={entries[target_node_id].total_weight:.1f}, ділянок={entries[target_node_id].hop_count})."
                if final_path
                else f" Досяжно вузлів: {len(entries) - 1}."
            )
            steps.append(
                SimulationStep(
                    step_index=step_counter,
                    description=(
                        f"Завершення лавинної маршрутизації. Всього транзитних передач зондів: "
                        f"{total_transmissions}, відкинуто дублікатів: {dropped_duplicates}.{path_info}"
                    ),
                    active_nodes=final_path,
                    active_links=[],
                    highlighted_path=final_path,
                    packet_type=probe_type,
                )
            )

        return FloodingDiscoveryResult(
            src_node_id=src_node_id,
            criterion=criterion,
            entries=entries,
            total_probe_transmissions=total_transmissions,
            dropped_duplicates=dropped_duplicates,
            steps=steps,
        )