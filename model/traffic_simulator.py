"""
Симулятор передачі повідомлень у режимі віртуального каналу та дейтаграмному режимі.
Враховує фрагментацію повідомлень, встановлення та розрив віртуального каналу (LCN),
лавинну маршрутизацію дейтаграм, бітові помилки BER з повторними передачами (ACK/NACK),
завантаження буферів та генерацію випадкового трафіку.
Відповідає пунктам вимог: 1, 8, 9, 10, 12.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from model.network_elements import (
    Link,
    PacketType,
    RoutingEntry,
    TransmissionMode,
)
from model.routing_engine import RoutingEngine, SimulationStep
from model.topology_manager import TopologyManager


@dataclass
class TransmissionResult:
    """Повна статистика та результати моделювання передачі одного повідомлення."""
    success: bool
    error_message: str = ""
    mode: TransmissionMode = TransmissionMode.VIRTUAL_CIRCUIT
    criterion: str = "weight"
    src_ws_id: int = 0
    dst_ws_id: int = 0
    message_size_bytes: int = 0
    packet_size_bytes: int = 512
    header_size_bytes: int = 24
    control_packet_size_bytes: int = 32

    # Кількісні показники пакетів
    info_packets_count: int = 0          # Кількість фрагментів повідомлення N_інф
    info_transmissions_count: int = 0    # Сумарна кількість транзитних передач інф. пакетів каналами
    control_packets_count: int = 0       # Сумарна кількість службових пакетів (CALL_REQ/ACC/CLR, ACK, NACK)
    retransmissions_count: int = 0       # Кількість повторних передач через помилки BER

    # Обсяги трафіку (у байтах)
    info_traffic_bytes: int = 0          # Обсяг інформаційного трафіку
    control_traffic_bytes: int = 0       # Обсяг службового (управляючого) трафіку
    total_traffic_bytes: int = 0         # Загальний обсяг трафіку в мережі

    # Часові та маршрутні показники
    delivery_time_ms: float = 0.0        # Повний час доставки повідомлення, мс
    route_nodes: List[int] = field(default_factory=list)
    route_weight: float = 0.0
    route_hops: int = 0

    # Покрокові кадри для візуалізації процесу передачі
    steps: List[SimulationStep] = field(default_factory=list)


class TrafficSimulator:
    """Клас імітаційного моделювання передачі повідомлень у МПД."""

    MAX_RETRIES_PER_PACKET: int = 15

    def __init__(self, topology: TopologyManager, routing_engine: RoutingEngine) -> None:
        self.topology = topology
        self.routing_engine = routing_engine
        self._next_msg_id: int = 1
        self._next_lcn: int = 100

        # Накопичена статистика по всіх переданих повідомленнях за сеанс
        self.history: List[TransmissionResult] = []

    def clear_history(self) -> None:
        """Очищає історію передач і скидає буфери мережі."""
        self.history.clear()
        self.topology.reset_all_buffers()

    def send_message(
        self,
        src_ws_id: int,
        dst_ws_id: int,
        message_size_bytes: int = 4096,
        packet_size_bytes: int = 512,
        header_size_bytes: int = 24,
        control_packet_size_bytes: int = 32,
        mode: TransmissionMode = TransmissionMode.VIRTUAL_CIRCUIT,
        criterion: str = "weight",
        ber_override: Optional[float] = None,
        record_steps: bool = True,
        deterministic: bool = False,
    ) -> TransmissionResult:
        """
        Моделює передачу повідомлення заданого розміру між двома робочими станціями
        в режимі віртуального каналу або дейтаграмному режимі.

        Параметри:
            src_ws_id, dst_ws_id: ID робочих станцій відправника та отримувача;
            message_size_bytes: розмір повідомлення, байт;
            packet_size_bytes: повний розмір інформаційного пакета L_пак, байт;
            header_size_bytes: розмір службового заголовка L_заг, байт;
            control_packet_size_bytes: розмір керуючого пакета (ACK/NACK/CALL_*), байт;
            mode: VIRTUAL_CIRCUIT або DATAGRAM;
            criterion: 'weight' (за вагою) або 'hops' (за мінімумом ділянок);
            ber_override: якщо задано, тимчасово підмінює BER усіх каналів для тестування;
            record_steps: чи зберігати покрокові кадри візуалізації;
            deterministic: якщо True, використовує математичне сподівання повторних передач
                           (для гладких графіків у серії експериментів).
        """
        src_ws = self.topology.workstations.get(src_ws_id)
        dst_ws = self.topology.workstations.get(dst_ws_id)

        if not src_ws or not dst_ws:
            return TransmissionResult(
                success=False,
                error_message="Обрана робоча станція не існує.",
                mode=mode,
                criterion=criterion,
            )
        if src_ws_id == dst_ws_id:
            return TransmissionResult(
                success=False,
                error_message="Станція-відправник і станція-отримувач не можуть збігатися.",
                mode=mode,
                criterion=criterion,
            )
        if not src_ws.is_active or not dst_ws.is_active:
            return TransmissionResult(
                success=False,
                error_message="Одна з обраних робочих станцій або її вузол вимкнені.",
                mode=mode,
                criterion=criterion,
            )

        src_node_id = src_ws.node_id
        dst_node_id = dst_ws.node_id

        # Пошук маршруту та вимірювання витрат на лавинне зондування
        discovery = self.routing_engine.flood_from_node(
            src_node_id=src_node_id,
            criterion=criterion,
            target_node_id=dst_node_id,
            record_steps=False,
        )

        if dst_node_id not in discovery.entries:
            return TransmissionResult(
                success=False,
                error_message=(
                    f"Маршрут між {src_ws.name} (R{src_node_id}) та {dst_ws.name} (R{dst_node_id}) "
                    "відсутній: мережа розділена на ізольовані компоненти."
                ),
                mode=mode,
                criterion=criterion,
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
            )

        route_entry: RoutingEntry = discovery.entries[dst_node_id]
        route_nodes = route_entry.path
        route_links = self._extract_route_links(route_nodes)

        # Обчислення фрагментації повідомлення за формулою (1.3)
        message_size_bytes = max(1, int(message_size_bytes))
        header_size_bytes = max(4, int(header_size_bytes))
        packet_size_bytes = max(header_size_bytes + 1, int(packet_size_bytes))
        control_packet_size_bytes = max(8, int(control_packet_size_bytes))

        payload_capacity = packet_size_bytes - header_size_bytes
        n_info_packets = math.ceil(message_size_bytes / payload_capacity)

        msg_id = self._next_msg_id
        self._next_msg_id += 1

        if mode == TransmissionMode.VIRTUAL_CIRCUIT:
            result = self._simulate_virtual_circuit(
                msg_id=msg_id,
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                route_entry=route_entry,
                route_links=route_links,
                flood_probe_transmissions=discovery.total_probe_transmissions,
                message_size_bytes=message_size_bytes,
                packet_size_bytes=packet_size_bytes,
                header_size_bytes=header_size_bytes,
                control_packet_size_bytes=control_packet_size_bytes,
                n_info_packets=n_info_packets,
                criterion=criterion,
                ber_override=ber_override,
                record_steps=record_steps,
                deterministic=deterministic,
            )
        else:
            result = self._simulate_datagram(
                msg_id=msg_id,
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                route_entry=route_entry,
                route_links=route_links,
                single_flood_transmissions=discovery.total_probe_transmissions,
                message_size_bytes=message_size_bytes,
                packet_size_bytes=packet_size_bytes,
                header_size_bytes=header_size_bytes,
                control_packet_size_bytes=control_packet_size_bytes,
                n_info_packets=n_info_packets,
                criterion=criterion,
                ber_override=ber_override,
                record_steps=record_steps,
                deterministic=deterministic,
            )

        self.history.append(result)
        return result

    # -------------------------------------------------------------------------
    # Режим віртуального каналу (Virtual Circuit)
    # -------------------------------------------------------------------------

    def _simulate_virtual_circuit(
        self,
        msg_id: int,
        src_ws_id: int,
        dst_ws_id: int,
        route_entry: RoutingEntry,
        route_links: List[Link],
        flood_probe_transmissions: int,
        message_size_bytes: int,
        packet_size_bytes: int,
        header_size_bytes: int,
        control_packet_size_bytes: int,
        n_info_packets: int,
        criterion: str,
        ber_override: Optional[float],
        record_steps: bool,
        deterministic: bool,
    ) -> TransmissionResult:
        route_nodes = route_entry.path
        hops = len(route_links)
        lcn = self._next_lcn
        self._next_lcn += 1

        steps: List[SimulationStep] = []
        step_idx = 1

        # 1. Фаза встановлення з'єднання:
        # CALL_REQUEST поширюється лавиною (flood_probe_transmissions передач),
        # CALL_ACCEPT повертається вздовж знайденого маршруту (hops передач).
        setup_control_packets = flood_probe_transmissions + hops
        one_way_ctrl_ms = self._calc_path_delay_ms(route_links, control_packet_size_bytes)
        setup_time_ms = 2.0 * one_way_ctrl_ms

        # Записуємо LCN у таблиці комутації вузлів маршруту
        for i, nid in enumerate(route_nodes):
            node = self.topology.nodes[nid]
            in_lid = route_links[i - 1].id if i > 0 else None
            out_lid = route_links[i].id if i < len(route_links) else None
            next_nid = route_nodes[i + 1] if i + 1 < len(route_nodes) else None
            node.vc_table[lcn] = (in_lid, out_lid, next_nid)

        if record_steps:
            steps.append(
                SimulationStep(
                    step_index=step_idx,
                    description=(
                        f"[ВК Фаза 1 — Встановлення] Запит CALL_REQ (лавина: {flood_probe_transmissions} "
                        f"передач) знайшов шлях {' -> '.join(f'R{n}' for n in route_nodes)}. "
                        f"Відповідь CALL_ACC зарезервувала логічний канал LCN={lcn} ({setup_time_ms:.2f} мс)."
                    ),
                    active_nodes=route_nodes,
                    active_links=[(l.node_a, l.node_b, f"LCN={lcn}") for l in route_links],
                    highlighted_path=route_nodes,
                    packet_type=PacketType.CALL_REQUEST,
                )
            )
            step_idx += 1

        # 2. Фаза передачі інформаційних пакетів уздовж зафіксованого віртуального каналу
        # Службовий заголовок у режимі ВК компактніший за рахунок LCN (економія ~8 байт на адресу)
        effective_header = max(4, header_size_bytes - 8)
        effective_pkt_size = max(effective_header + 1, packet_size_bytes - 8)

        # Обчислення ймовірності успішної доставки одного пакета через усі ланки маршруту
        p_success_route = self._calc_route_success_prob(route_links, effective_pkt_size, ber_override)

        # Час проходження першого пакета конвеєром через H ділянок + час вузького місця для решти
        hop_delays = [
            self._calc_link_delay_with_queue(link, effective_pkt_size)
            for link in route_links
        ]
        first_packet_ms = sum(hop_delays)
        bottleneck_ms = max(hop_delays) if hop_delays else 0.0

        # Імітація передачі всіх фрагментів із урахуванням помилок BER та ACK/NACK
        total_attempts = 0
        retransmissions = 0
        ack_nack_packets = 0

        if deterministic:
            # Математичне сподівання спроб доставки одного пакета: E[attempts] = 1 / P_success
            exp_attempts_per_pkt = min(
                float(self.MAX_RETRIES_PER_PACKET),
                1.0 / max(p_success_route, 1.0 / self.MAX_RETRIES_PER_PACKET),
            )
            total_attempts = int(round(n_info_packets * exp_attempts_per_pkt))
            total_attempts = max(n_info_packets, total_attempts)
            retransmissions = total_attempts - n_info_packets
            # Кожна невдала спроба породжує NACK вздовж маршруту, а успішна — ACK
            ack_nack_packets = total_attempts * hops
        else:
            for _ in range(n_info_packets):
                attempts = 0
                while attempts < self.MAX_RETRIES_PER_PACKET:
                    attempts += 1
                    total_attempts += 1
                    if random.random() <= p_success_route:
                        # Успішний прийом -> надсилається ACK маршрутом назад
                        ack_nack_packets += hops
                        break
                    else:
                        # Спотворення пакета -> NACK + повторна передача
                        retransmissions += 1
                        ack_nack_packets += hops

        # Оновлюємо індикатор завантаження буферів уздовж маршруту
        self._update_buffers_for_path(route_nodes, route_links, n_info_packets)

        # Час фази передачі даних: конвеєрна передача + затримка підтверджень + повторні передачі
        data_transfer_ms = (
            first_packet_ms
            + max(0, n_info_packets - 1) * bottleneck_ms
            + retransmissions * (first_packet_ms + one_way_ctrl_ms)
            + one_way_ctrl_ms
        )

        if record_steps:
            # Додаємо наочні кроки руху пакетів по встановленому маршруту
            sample_indices = self._pick_sample_packet_indices(n_info_packets)
            for pkt_num in sample_indices:
                steps.append(
                    SimulationStep(
                        step_index=step_idx,
                        description=(
                            f"[ВК Фаза 2 — Передача] Інформаційний пакет №{pkt_num}/{n_info_packets} "
                            f"({effective_pkt_size} Б) прямує за міткою LCN={lcn} по маршруту "
                            f"{' -> '.join(f'R{n}' for n in route_nodes)} без лавинного дублювання."
                        ),
                        active_nodes=route_nodes,
                        active_links=[(l.node_a, l.node_b, f"DATA #{pkt_num}") for l in route_links],
                        highlighted_path=route_nodes,
                        packet_type=PacketType.DATA,
                    )
                )
                step_idx += 1

            if retransmissions > 0:
                steps.append(
                    SimulationStep(
                        step_index=step_idx,
                        description=(
                            f"[ВК — Контроль помилок BER] Зафіксовано спотворень пакетів: {retransmissions}. "
                            f"Виконано локальну повторну передачу вздовж віртуального каналу LCN={lcn}."
                        ),
                        active_nodes=route_nodes,
                        active_links=[(l.node_a, l.node_b, "NACK/RETRY") for l in route_links],
                        highlighted_path=route_nodes,
                        packet_type=PacketType.NACK,
                    )
                )
                step_idx += 1

        # 3. Фаза розриву віртуального каналу (CALL_CLEAR)
        teardown_control_packets = hops
        teardown_time_ms = one_way_ctrl_ms

        for nid in route_nodes:
            self.topology.nodes[nid].vc_table.pop(lcn, None)

        if record_steps:
            steps.append(
                SimulationStep(
                    step_index=step_idx,
                    description=(
                        f"[ВК Фаза 3 — Розрив] Пакет CALL_CLR звільнив ресурси та записи LCN={lcn} "
                        f"на {len(route_nodes)} вузлах маршруту ({teardown_time_ms:.2f} мс)."
                    ),
                    active_nodes=route_nodes,
                    active_links=[(l.node_a, l.node_b, "CALL_CLR") for l in route_links],
                    highlighted_path=route_nodes,
                    packet_type=PacketType.CALL_CLEAR,
                )
            )

        # Підрахунок підсумкових показників
        info_transmissions = total_attempts * hops
        total_control_packets = setup_control_packets + ack_nack_packets + teardown_control_packets

        info_traffic_bytes = info_transmissions * effective_pkt_size
        control_traffic_bytes = total_control_packets * control_packet_size_bytes
        total_traffic_bytes = info_traffic_bytes + control_traffic_bytes
        total_time_ms = setup_time_ms + data_transfer_ms + teardown_time_ms

        return TransmissionResult(
            success=True,
            mode=TransmissionMode.VIRTUAL_CIRCUIT,
            criterion=criterion,
            src_ws_id=src_ws_id,
            dst_ws_id=dst_ws_id,
            message_size_bytes=message_size_bytes,
            packet_size_bytes=packet_size_bytes,
            header_size_bytes=effective_header,
            control_packet_size_bytes=control_packet_size_bytes,
            info_packets_count=n_info_packets,
            info_transmissions_count=info_transmissions,
            control_packets_count=total_control_packets,
            retransmissions_count=retransmissions,
            info_traffic_bytes=info_traffic_bytes,
            control_traffic_bytes=control_traffic_bytes,
            total_traffic_bytes=total_traffic_bytes,
            delivery_time_ms=round(total_time_ms, 3),
            route_nodes=route_nodes,
            route_weight=route_entry.total_weight,
            route_hops=route_entry.hop_count,
            steps=steps,
        )

    # -------------------------------------------------------------------------
    # Дейтаграмний режим (Datagram Mode із методом заливки)
    # -------------------------------------------------------------------------

    def _simulate_datagram(
        self,
        msg_id: int,
        src_ws_id: int,
        dst_ws_id: int,
        route_entry: RoutingEntry,
        route_links: List[Link],
        single_flood_transmissions: int,
        message_size_bytes: int,
        packet_size_bytes: int,
        header_size_bytes: int,
        control_packet_size_bytes: int,
        n_info_packets: int,
        criterion: str,
        ber_override: Optional[float],
        record_steps: bool,
        deterministic: bool,
    ) -> TransmissionResult:
        route_nodes = route_entry.path
        hops = len(route_links)

        steps: List[SimulationStep] = []
        step_idx = 1

        if record_steps:
            steps.append(
                SimulationStep(
                    step_index=step_idx,
                    description=(
                        f"[Дейтаграмний режим] Попереднє з'єднання не встановлюється. "
                        f"Повідомлення ({message_size_bytes} Б) розбито на {n_info_packets} дейтаграм "
                        f"по {packet_size_bytes} Б; кожна дейтаграма поширюється методом заливки."
                    ),
                    active_nodes=[route_nodes[0]],
                    active_links=[],
                    packet_type=PacketType.DATA,
                )
            )
            step_idx += 1

        p_success_route = self._calc_route_success_prob(route_links, packet_size_bytes, ber_override)

        # Кожна дейтаграма створює хвилю заливки по всій мережі, що підвищує завантаження буферів
        flood_congestion_factor = 1.0 + 0.04 * min(n_info_packets, 25)
        hop_delays = [
            self._calc_link_delay_with_queue(link, packet_size_bytes) * flood_congestion_factor
            for link in route_links
        ]
        first_dgram_ms = sum(hop_delays)
        bottleneck_ms = max(hop_delays) if hop_delays else 0.0
        one_way_ack_ms = self._calc_path_delay_ms(route_links, control_packet_size_bytes)

        total_attempts = 0
        retransmissions = 0
        ack_nack_packets = 0

        if deterministic:
            exp_attempts_per_pkt = min(
                float(self.MAX_RETRIES_PER_PACKET),
                1.0 / max(p_success_route, 1.0 / self.MAX_RETRIES_PER_PACKET),
            )
            total_attempts = max(n_info_packets, int(round(n_info_packets * exp_attempts_per_pkt)))
            retransmissions = total_attempts - n_info_packets
            ack_nack_packets = total_attempts * hops
        else:
            for _ in range(n_info_packets):
                attempts = 0
                while attempts < self.MAX_RETRIES_PER_PACKET:
                    attempts += 1
                    total_attempts += 1
                    if random.random() <= p_success_route:
                        ack_nack_packets += hops
                        break
                    else:
                        retransmissions += 1
                        ack_nack_packets += hops

        # У дейтаграмному режимі кожна спроба передачі дейтаграми (включно з повторними)
        # породжує лавинне розсилання копій по всій мережі (single_flood_transmissions передач)!
        info_transmissions = total_attempts * single_flood_transmissions

        # Оновлюємо завантаження буферів по всій мережі (оскільки заливка зачіпає всі канали)
        self._update_buffers_network_wide(n_info_packets)

        if record_steps:
            all_active_links = [
                (l.node_a, l.node_b, "FLOOD")
                for l in self.topology.links.values()
                if l.is_active
            ]
            steps.append(
                SimulationStep(
                    step_index=step_idx,
                    description=(
                        f"[Дейтаграмний режим — Лавинне розсилання] {n_info_packets} дейтаграм "
                        f"сформували {info_transmissions} транзитних копій по каналах мережі "
                        f"(по {single_flood_transmissions} передач на кожну спробу заливки)."
                    ),
                    active_nodes=[n.id for n in self.topology.nodes.values() if n.is_active],
                    active_links=all_active_links[:45],
                    highlighted_path=route_nodes,
                    packet_type=PacketType.DATA,
                )
            )
            step_idx += 1

            if retransmissions > 0:
                steps.append(
                    SimulationStep(
                        step_index=step_idx,
                        description=(
                            f"[Дейтаграмний режим — Помилки BER] Втрачено дейтаграм: {retransmissions}. "
                            f"Кожна повторна передача ініціювала додаткову хвилю заливки по мережі."
                        ),
                        active_nodes=route_nodes,
                        active_links=[(l.node_a, l.node_b, "NACK") for l in route_links],
                        highlighted_path=route_nodes,
                        packet_type=PacketType.NACK,
                    )
                )
                step_idx += 1

            steps.append(
                SimulationStep(
                    step_index=step_idx,
                    description=(
                        f"[Дейтаграмний режим — Підтвердження] Отримувач надіслав {n_info_packets} "
                        f"підтверджень ACK вздовж зворотного шляху {' -> '.join(f'R{n}' for n in reversed(route_nodes))}."
                    ),
                    active_nodes=route_nodes,
                    active_links=[(l.node_a, l.node_b, "ACK") for l in route_links],
                    highlighted_path=route_nodes,
                    packet_type=PacketType.ACK,
                )
            )

        # Загальний час доставки дейтаграм (без фази setup/teardown, але з вищою чергою на вузлах)
        total_time_ms = (
            first_dgram_ms
            + max(0, n_info_packets - 1) * bottleneck_ms
            + retransmissions * (first_dgram_ms + one_way_ack_ms)
            + one_way_ack_ms
        )

        # У дейтаграмному режимі службовий трафік складається з ACK/NACK та дублікатів заголовків у копіях
        info_traffic_bytes = info_transmissions * packet_size_bytes
        control_traffic_bytes = (
            ack_nack_packets * control_packet_size_bytes
            + max(0, info_transmissions - n_info_packets * hops) * header_size_bytes
        )
        total_traffic_bytes = info_traffic_bytes + control_traffic_bytes

        return TransmissionResult(
            success=True,
            mode=TransmissionMode.DATAGRAM,
            criterion=criterion,
            src_ws_id=src_ws_id,
            dst_ws_id=dst_ws_id,
            message_size_bytes=message_size_bytes,
            packet_size_bytes=packet_size_bytes,
            header_size_bytes=header_size_bytes,
            control_packet_size_bytes=control_packet_size_bytes,
            info_packets_count=n_info_packets,
            info_transmissions_count=info_transmissions,
            control_packets_count=ack_nack_packets,
            retransmissions_count=retransmissions,
            info_traffic_bytes=info_traffic_bytes,
            control_traffic_bytes=control_traffic_bytes,
            total_traffic_bytes=total_traffic_bytes,
            delivery_time_ms=round(total_time_ms, 3),
            route_nodes=route_nodes,
            route_weight=route_entry.total_weight,
            route_hops=route_entry.hop_count,
            steps=steps,
        )

    # -------------------------------------------------------------------------
    # Генератор випадкового трафіку повідомлень (Пункт 9)
    # -------------------------------------------------------------------------

    def generate_random_traffic(
        self,
        num_messages: int = 8,
        packet_size_bytes: int = 512,
        header_size_bytes: int = 24,
        control_packet_size_bytes: int = 32,
        mode_choice: str = "mixed",
        criterion: str = "weight",
    ) -> List[TransmissionResult]:
        """
        Генерує серію випадкових повідомлень між довільними активними робочими станціями
        із випадковими обсягами даних (від 512 Б до 16384 Б).
        """
        active_ws = self.topology.get_active_workstations()
        if len(active_ws) < 2:
            return []

        results: List[TransmissionResult] = []
        sample_sizes = [512, 1024, 2048, 4096, 8192, 12288, 16384]

        for _ in range(max(1, num_messages)):
            ws_a, ws_b = random.sample(active_ws, 2)
            msg_size = random.choice(sample_sizes)

            if mode_choice == "vc":
                mode = TransmissionMode.VIRTUAL_CIRCUIT
            elif mode_choice == "datagram":
                mode = TransmissionMode.DATAGRAM
            else:
                mode = random.choice([TransmissionMode.VIRTUAL_CIRCUIT, TransmissionMode.DATAGRAM])

            res = self.send_message(
                src_ws_id=ws_a.id,
                dst_ws_id=ws_b.id,
                message_size_bytes=msg_size,
                packet_size_bytes=packet_size_bytes,
                header_size_bytes=header_size_bytes,
                control_packet_size_bytes=control_packet_size_bytes,
                mode=mode,
                criterion=criterion,
                record_steps=False,
                deterministic=False,
            )
            results.append(res)

        return results

    # -------------------------------------------------------------------------
    # Допоміжні розрахункові методи
    # -------------------------------------------------------------------------

    def _extract_route_links(self, route_nodes: List[int]) -> List[Link]:
        links: List[Link] = []
        for i in range(len(route_nodes) - 1):
            link = self.topology.get_link_between(route_nodes[i], route_nodes[i + 1])
            if link is not None:
                links.append(link)
        return links

    @staticmethod
    def _calc_path_delay_ms(route_links: List[Link], packet_size_bytes: int) -> float:
        return sum(link.calc_transmission_time_ms(packet_size_bytes) for link in route_links)

    def _calc_link_delay_with_queue(self, link: Link, packet_size_bytes: int) -> float:
        base_delay = link.calc_transmission_time_ms(packet_size_bytes)
        queue_penalty = 1.0 + 0.5 * (link.buffer_load_percent / 100.0)
        return base_delay * queue_penalty

    @staticmethod
    def _calc_route_success_prob(
        route_links: List[Link],
        packet_size_bytes: int,
        ber_override: Optional[float],
    ) -> float:
        p_ok = 1.0
        bits = 8 * packet_size_bytes
        for link in route_links:
            ber = link.ber if ber_override is None else ber_override
            ber = max(0.0, min(1.0, ber))
            p_hop_err = 1.0 - ((1.0 - ber) ** bits)
            p_ok *= max(0.05, 1.0 - p_hop_err)
        return p_ok

    def _update_buffers_for_path(
        self,
        route_nodes: List[int],
        route_links: List[Link],
        packet_count: int,
    ) -> None:
        delta = max(1, min(packet_count, 8))
        for nid in route_nodes:
            node = self.topology.nodes.get(nid)
            if node:
                node.buffer_used = min(node.buffer_capacity, (node.buffer_used // 2) + delta)
        for link in route_links:
            link.buffer_used = min(link.buffer_capacity, (link.buffer_used // 2) + delta)

    def _update_buffers_network_wide(self, packet_count: int) -> None:
        delta = max(2, min(packet_count * 2, 16))
        for node in self.topology.nodes.values():
            if node.is_active:
                node.buffer_used = min(node.buffer_capacity, (node.buffer_used // 2) + delta)
        for link in self.topology.links.values():
            if link.is_active:
                link.buffer_used = min(link.buffer_capacity, (link.buffer_used // 2) + delta)

    @staticmethod
    def _pick_sample_packet_indices(n_packets: int) -> List[int]:
        if n_packets <= 3:
            return list(range(1, n_packets + 1))
        return [1, (n_packets + 1) // 2, n_packets]