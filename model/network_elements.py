"""
Базові структури даних та сутності моделі мережі передачі даних (МПД).
Відповідає пунктам вимог: 1, 3, 4, 6, 7, 8, 11.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class TransmissionMode(Enum):
    """Режими передачі повідомлень у мережі."""
    VIRTUAL_CIRCUIT = "Віртуальний канал"
    DATAGRAM = "Дейтаграмний режим"


class DuplexType(Enum):
    """Тип каналу зв'язку за напрямком передачі."""
    FULL_DUPLEX = "Повний дуплекс"
    HALF_DUPLEX = "Напівдуплекс"


class ChannelMedium(Enum):
    """Фізичне середовище каналу зв'язку."""
    TERRESTRIAL = "Наземний"
    SATELLITE = "Супутниковий"


class PacketType(Enum):
    """Типи інформаційних та службових (управляючих) пакетів."""
    DATA = "DATA"                  # Інформаційний пакет із корисним навантаженням
    CALL_REQUEST = "CALL_REQ"      # Запит на встановлення віртуального каналу
    CALL_ACCEPT = "CALL_ACC"       # Підтвердження встановлення віртуального каналу
    CALL_CLEAR = "CALL_CLR"        # Запит на розрив віртуального каналу
    ACK = "ACK"                    # Позитивне підтвердження прийому пакета
    NACK = "NACK"                  # Негативне підтвердження (запит повторної передачі)
    PROBE_WEIGHT = "PROBE_W"       # Службовий зонд пошуку найкоротшого шляху за вагою
    PROBE_HOPS = "PROBE_H"         # Службовий зонд пошуку шляху за кількістю ділянок


@dataclass
class RoutingEntry:
    """Запис у таблиці маршрутизації та відстаней комунікаційного вузла."""
    target_node_id: int
    next_hop_id: Optional[int]
    out_link_id: Optional[int]
    total_weight: float
    hop_count: int
    path: List[int] = field(default_factory=list)


@dataclass
class Workstation:
    """Кінцева робоча станція, підключена до комунікаційного вузла."""
    id: int
    name: str
    node_id: int
    ip_address: str
    is_active: bool = True

    def get_tooltip_info(self) -> str:
        """Повертає стислу інформацію про станцію при наведенні/захопленні мишею."""
        status = "Активна" if self.is_active else "Вимкнена"
        return (
            f"Робоча станція: {self.name} (ID: {self.id})\n"
            f"IP-адреса: {self.ip_address}\n"
            f"Підключена до вузла: R{self.node_id}\n"
            f"Стан: {status}"
        )


@dataclass
class Node:
    """Комунікаційний вузол (маршрутизатор) мережі передачі даних."""
    id: int
    name: str
    region: int
    x: float
    y: float
    is_active: bool = True
    buffer_capacity: int = 64      # Ємність буфера вузла (у пакетах)
    buffer_used: int = 0           # Поточна кількість пакетів у черзі вузла
    workstation: Optional[Workstation] = None

    # Таблиці відстаней та маршрутизації за композитною вагою каналів
    distance_table_weight: Dict[int, float] = field(default_factory=dict)
    routing_table_weight: Dict[int, RoutingEntry] = field(default_factory=dict)

    # Таблиці відстаней та маршрутизації за мінімальною кількістю транзитних ділянок
    distance_table_hops: Dict[int, int] = field(default_factory=dict)
    routing_table_hops: Dict[int, RoutingEntry] = field(default_factory=dict)

    # Таблиця комутації віртуальних каналів: LCN -> (in_link_id, out_link_id, next_node_id)
    vc_table: Dict[int, Tuple[Optional[int], Optional[int], Optional[int]]] = field(default_factory=dict)

    @property
    def buffer_load_percent(self) -> float:
        """Відсоток завантаження буфера вузла."""
        if self.buffer_capacity <= 0:
            return 0.0
        return min(100.0, (self.buffer_used / self.buffer_capacity) * 100.0)

    def clear_tables(self) -> None:
        """Очищає маршрутні таблиці та таблицю віртуальних каналів вузла."""
        self.distance_table_weight.clear()
        self.routing_table_weight.clear()
        self.distance_table_hops.clear()
        self.routing_table_hops.clear()
        self.vc_table.clear()

    def get_tooltip_info(self, degree: int = 0) -> str:
        """Повертає інформацію про комунікаційний вузол при наведенні/захопленні мишею."""
        status = "Увімкнено" if self.is_active else "Вимкнено"
        ws_info = (
            f"{self.workstation.name} ({self.workstation.ip_address})"
            if self.workstation else "Не підключена"
        )
        return (
            f"Комунікаційний вузол: {self.name} (ID: {self.id})\n"
            f"Регіональна мережа: №{self.region}\n"
            f"Стан: {status} | Ступінь (каналів): {degree}\n"
            f"Буфер вузла: {self.buffer_used}/{self.buffer_capacity} пак. ({self.buffer_load_percent:.1f}%)\n"
            f"Робоча станція: {ws_info}\n"
            f"Записів у таблиці маршрутів: {len(self.routing_table_weight)}"
        )


@dataclass
class Link:
    """Канал зв'язку між двома комунікаційними вузлами."""
    id: int
    node_a: int
    node_b: int
    weight: float
    duplex: DuplexType = DuplexType.FULL_DUPLEX
    medium: ChannelMedium = ChannelMedium.TERRESTRIAL
    ber: float = 1e-6              # Коефіцієнт бітових помилок (Bit Error Rate)
    buffer_capacity: int = 32      # Ємність буфера каналу (у пакетах)
    buffer_used: int = 0           # Поточна завантаженість буфера каналу
    is_active: bool = True
    bandwidth_kbps: float = 10000.0  # Пропускна здатність каналу, кбіт/с

    @property
    def buffer_load_percent(self) -> float:
        """Відсоток завантаження буфера каналу."""
        if self.buffer_capacity <= 0:
            return 0.0
        return min(100.0, (self.buffer_used / self.buffer_capacity) * 100.0)

    def get_other_node(self, node_id: int) -> int:
        """Повертає ID протилежного вузла на кінці каналу."""
        if node_id == self.node_a:
            return self.node_b
        if node_id == self.node_b:
            return self.node_a
        raise ValueError(f"Вузол {node_id} не інцидентний каналу {self.id}")

    def calc_packet_error_prob(self, packet_size_bytes: int) -> float:
        """
        Обчислює ймовірність спотворення пакета довжиною L байтів
        за формулою: P_пом = 1 - (1 - BER)^(8 * L).
        """
        if self.ber <= 0.0 or packet_size_bytes <= 0:
            return 0.0
        if self.ber >= 1.0:
            return 1.0
        bits = 8 * packet_size_bytes
        return 1.0 - ((1.0 - self.ber) ** bits)

    def calc_transmission_time_ms(self, packet_size_bytes: int) -> float:
        """
        Обчислює затримку передачі пакета каналом (мс):
        час серіалізації + затримка поширення, пропорційна вазі та типу середовища.
        """
        bits = packet_size_bytes * 8.0
        serialization_ms = (bits / max(self.bandwidth_kbps, 1.0))
        # Супутниковий канал має базову затримку геостаціонарного стрибка ~250 мс + вага
        base_prop_ms = 250.0 if self.medium == ChannelMedium.SATELLITE else 1.5
        propagation_ms = base_prop_ms + self.weight * 1.2
        # Напівдуплексний режим додає накладні витрати на зміну напрямку передачі
        duplex_factor = 1.35 if self.duplex == DuplexType.HALF_DUPLEX else 1.0
        return (serialization_ms + propagation_ms) * duplex_factor

    def get_tooltip_info(self) -> str:
        """Повертає інформацію про канал зв'язку при наведенні/захопленні мишею."""
        status = "Активний" if self.is_active else "Вимкнений"
        p_err_512 = self.calc_packet_error_prob(512) * 100.0
        return (
            f"Канал зв'язку: L{self.id} (R{self.node_a} ↔ R{self.node_b})\n"
            f"Середовище: {self.medium.value} | Тип: {self.duplex.value}\n"
            f"Вага лінії: {self.weight} | Стан: {status}\n"
            f"Буфер каналу: {self.buffer_used}/{self.buffer_capacity} пак. ({self.buffer_load_percent:.1f}%)\n"
            f"BER: {self.ber:.1e} (P_пом для 512 Б: {p_err_512:.2f}%)"
        )


@dataclass
class Packet:
    """Модель інформаційного або службового пакета в мережі."""
    packet_id: int
    msg_id: int
    seq_num: int
    total_packets: int
    packet_type: PacketType
    mode: TransmissionMode
    src_ws_id: int
    dst_ws_id: int
    src_node_id: int
    dst_node_id: int
    size_bytes: int
    header_bytes: int
    payload_bytes: int
    ttl: int
    accumulated_weight: float = 0.0
    hop_count: int = 0
    path: List[int] = field(default_factory=list)
    lcn: Optional[int] = None
    is_corrupted: bool = False

    @property
    def is_control(self) -> bool:
        """Чи є пакет службовим (управляючим)."""
        return self.packet_type != PacketType.DATA