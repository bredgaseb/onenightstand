"""
Модуль автоматизованих досліджень та експериментів у мережі передачі даних.
Виконує серію з 10+ тестів, аналіз впливу розміру пакета, обсягу повідомлення та BER,
визначає затримку між найвіддаленішими станціями, оптимальний розмір пакета та
граничну інтенсивність запитів від кінцевих вузлів (Завдання 3, 4, 5).
Відповідає пунктам вимог: 12, 13, 14.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np

from model.network_elements import TransmissionMode
from model.routing_engine import RoutingEngine
from model.traffic_simulator import TrafficSimulator, TransmissionResult
from model.topology_manager import TopologyManager


@dataclass
class SingleTestRecord:
    """Один рядок зведеної таблиці серії тестів (10+ експериментів)."""
    test_id: int
    description: str
    src_ws_name: str
    dst_ws_name: str
    mode_name: str
    criterion_name: str
    message_size_bytes: int
    packet_size_bytes: int
    ber: float
    info_packets: int
    control_packets: int
    retransmissions: int
    info_traffic_bytes: int
    control_traffic_bytes: int
    total_traffic_bytes: int
    delivery_time_ms: float
    route_weight: float
    route_hops: int


@dataclass
class PacketSizeSweepPoint:
    """Результати порівняння режимів ВК та дейтаграм при фіксованому розмірі пакета."""
    packet_size_bytes: int
    vc_time_ms: float
    dg_time_ms: float
    vc_info_packets: int
    dg_info_packets: int
    vc_control_packets: int
    dg_control_packets: int
    vc_info_traffic: int
    dg_info_traffic: int
    vc_control_traffic: int
    dg_control_traffic: int
    vc_total_traffic: int
    dg_total_traffic: int


@dataclass
class MessageSizeSweepPoint:
    """Результати порівняння режимів ВК та дейтаграм при фіксованому розмірі повідомлення."""
    message_size_bytes: int
    vc_time_ms: float
    dg_time_ms: float
    vc_info_packets: int
    dg_info_packets: int
    vc_control_packets: int
    dg_control_packets: int
    vc_control_traffic: int
    dg_control_traffic: int
    vc_total_traffic: int
    dg_total_traffic: int


@dataclass
class BerSweepPoint:
    """Залежність службового трафіку та часу доставки від імовірності помилок BER."""
    ber: float
    vc_control_traffic: int
    dg_control_traffic: int
    vc_control_packets: int
    dg_control_packets: int
    vc_retransmissions: int
    dg_retransmissions: int
    vc_time_ms: float
    dg_time_ms: float


@dataclass
class DistantStationsReport:
    """Результати передачі між найбільш територіально віддаленими робочими станціями."""
    src_ws_name: str
    dst_ws_name: str
    src_node_name: str
    dst_node_name: str
    route_weight: float
    route_hops: int
    vc_time_ms: float
    dg_time_ms: float
    vc_control_traffic: int
    dg_control_traffic: int
    vc_total_traffic: int
    dg_total_traffic: int


@dataclass
class OptimalPacketAnalysis:
    """Визначення оптимального розміру інформаційного пакета для поточної мережі."""
    optimal_size_vc_time: int
    optimal_size_vc_balanced: int
    optimal_size_dg_time: int
    optimal_size_dg_balanced: int
    justification: str


@dataclass
class QueueingIntensityResult:
    """
    Результат розрахунку граничної інтенсивності запитів від кінцевих вузлів (Завдання 5).
    Модель системи масового обслуговування M/M/1.
    """
    target_wait_ms: float
    mean_service_ms: float
    service_rate_mu_per_sec: float
    max_total_lambda_per_sec: float
    max_node_lambda_per_sec: float
    active_workstations_count: int
    lambda_grid_per_sec: List[float] = field(default_factory=list)
    wait_time_grid_ms: List[float] = field(default_factory=list)


@dataclass
class ExperimentSuiteReport:
    """Повний звіт автоматизованої серії експериментів."""
    success: bool
    error_message: str = ""
    test_records: List[SingleTestRecord] = field(default_factory=list)
    packet_size_sweep: List[PacketSizeSweepPoint] = field(default_factory=list)
    message_size_sweep: List[MessageSizeSweepPoint] = field(default_factory=list)
    ber_sweep: List[BerSweepPoint] = field(default_factory=list)
    distant_stations: Optional[DistantStationsReport] = None
    optimal_packet: Optional[OptimalPacketAnalysis] = None
    queueing_result: Optional[QueueingIntensityResult] = None
    packet_justification: str = ""

    def export_tests_to_csv(self, filepath: str) -> None:
        """Експортує таблицю 10+ експериментів у файл CSV для вставки в пояснювальну записку."""
        headers = [
            "№ тесту",
            "Опис експерименту",
            "Відправник",
            "Отримувач",
            "Режим передачі",
            "Критерій маршруту",
            "Розмір повідомлення (Б)",
            "Розмір пакета (Б)",
            "BER",
            "Інф. пакетів",
            "Служб. пакетів",
            "Повторів",
            "Інф. трафік (Б)",
            "Служб. трафік (Б)",
            "Загальний трафік (Б)",
            "Час доставки (мс)",
            "Вага маршруту",
            "Ділянок (хопів)",
        ]
        with open(filepath, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(headers)
            for rec in self.test_records:
                writer.writerow([
                    rec.test_id,
                    rec.description,
                    rec.src_ws_name,
                    rec.dst_ws_name,
                    rec.mode_name,
                    rec.criterion_name,
                    rec.message_size_bytes,
                    rec.packet_size_bytes,
                    f"{rec.ber:.1e}",
                    rec.info_packets,
                    rec.control_packets,
                    rec.retransmissions,
                    rec.info_traffic_bytes,
                    rec.control_traffic_bytes,
                    rec.total_traffic_bytes,
                    f"{rec.delivery_time_ms:.3f}",
                    f"{rec.route_weight:.1f}",
                    rec.route_hops,
                ])


class ExperimentRunner:
    """Виконавець серії експериментів та аналітичних розрахунків за Завданнями 3, 4 і 5."""

    PACKET_SIZES_GRID: List[int] = [64, 128, 256, 512, 1024, 1500, 2048]
    MESSAGE_SIZES_GRID: List[int] = [512, 1024, 2048, 4096, 8192, 16384, 32768]
    BER_GRID: List[float] = [1e-7, 1e-6, 5e-6, 1e-5, 2.5e-5, 5e-5, 1e-4]

    def __init__(
        self,
        topology: TopologyManager,
        routing_engine: RoutingEngine,
        simulator: TrafficSimulator,
    ) -> None:
        self.topology = topology
        self.routing_engine = routing_engine
        self.simulator = simulator

    def run_full_suite(
        self,
        base_message_size: int = 8192,
        base_packet_size: int = 512,
        header_size: int = 24,
        control_packet_size: int = 32,
        target_wait_ms: float = 25.0,
    ) -> ExperimentSuiteReport:
        """
        Запускає повний комплекс експериментів (14 тестів + 3 параметричні залежності +
        аналіз найвіддаленіших станцій + пошук оптимального пакета + Завдання 5).
        """
        active_ws = self.topology.get_active_workstations()
        if len(active_ws) < 2:
            return ExperimentSuiteReport(
                success=False,
                error_message="Для проведення досліджень потрібно щонайменше 2 активні робочі станції.",
            )

        # Оновлюємо маршрутні таблиці перед початком серії тестів
        self.routing_engine.compute_all_routing_tables()

        # Зберігаємо стан історії та буферів, щоб внутрішні заміри не засмічували лог користувача
        saved_history = list(self.simulator.history)
        self.topology.reset_all_buffers()

        try:
            # Визначаємо пару найвіддаленіших станцій та пару найближчих станцій
            distant_info = self.topology.find_most_distant_workstations()
            if distant_info is None:
                return ExperimentSuiteReport(
                    success=False,
                    error_message="Активні робочі станції знаходяться в ізольованих підмережах.",
                )

            far_src, far_dst, far_weight, far_hops = distant_info
            near_src = active_ws[0]
            near_dst = active_ws[1] if active_ws[1].id != near_src.id else active_ws[-1]

            # 1. Формування серії з 14 різнопланових тестів (вимога: не менше 10 тестів)
            test_records = self._run_14_tests(
                near_src=near_src,
                near_dst=near_dst,
                far_src=far_src,
                far_dst=far_dst,
                header_size=header_size,
                control_packet_size=control_packet_size,
            )

            # 2. Залежність показників від розміру інформаційного пакета L_пак
            packet_sweep = self._run_packet_size_sweep(
                src_ws_id=far_src.id,
                dst_ws_id=far_dst.id,
                message_size=base_message_size,
                header_size=header_size,
                control_packet_size=control_packet_size,
            )

            # 3. Залежність показників від розміру повідомлення M_пов
            message_sweep = self._run_message_size_sweep(
                src_ws_id=far_src.id,
                dst_ws_id=far_dst.id,
                packet_size=base_packet_size,
                header_size=header_size,
                control_packet_size=control_packet_size,
            )

            # 4. Вплив імовірності помилок BER на службовий трафік і час доставки
            ber_sweep = self._run_ber_sweep(
                src_ws_id=far_src.id,
                dst_ws_id=far_dst.id,
                message_size=base_message_size,
                packet_size=base_packet_size,
                header_size=header_size,
                control_packet_size=control_packet_size,
            )

            # 5. Затримка між найбільш територіально віддаленими робочими станціями
            distant_report = self._evaluate_distant_stations(
                far_src=far_src,
                far_dst=far_dst,
                far_weight=far_weight,
                far_hops=far_hops,
                message_size=base_message_size,
                packet_size=base_packet_size,
                header_size=header_size,
                control_packet_size=control_packet_size,
            )

            # 6. Визначення оптимального розміру інформаційного пакета
            optimal_analysis = self._analyze_optimal_packet_size(packet_sweep)

            # 7. Завдання 5: гранична інтенсивність запитів при часі очікування <= T
            queueing_res = self.calculate_max_request_intensity(
                target_wait_ms=target_wait_ms,
                message_size=base_message_size,
                packet_size=optimal_analysis.optimal_size_vc_balanced,
                header_size=header_size,
                control_packet_size=control_packet_size,
            )

            packet_justification = self._build_packet_size_justification(
                header_size=header_size,
                control_packet_size=control_packet_size,
                optimal_analysis=optimal_analysis,
            )

            return ExperimentSuiteReport(
                success=True,
                test_records=test_records,
                packet_size_sweep=packet_sweep,
                message_size_sweep=message_sweep,
                ber_sweep=ber_sweep,
                distant_stations=distant_report,
                optimal_packet=optimal_analysis,
                queueing_result=queueing_res,
                packet_justification=packet_justification,
            )
        finally:
            self.simulator.history = saved_history
            self.topology.reset_all_buffers()

    # -------------------------------------------------------------------------
    # Серія з 14 базових експериментів (Пункт 12)
    # -------------------------------------------------------------------------

    def _run_14_tests(
        self,
        near_src,
        near_dst,
        far_src,
        far_dst,
        header_size: int,
        control_packet_size: int,
    ) -> List[SingleTestRecord]:
        scenarios = [
            # (Опис, src, dst, mode, criterion, msg_size, pkt_size, ber_override)
            ("Коротке повідомлення (ВК, критерій ваги)", near_src, near_dst, TransmissionMode.VIRTUAL_CIRCUIT, "weight", 512, 256, None),
            ("Коротке повідомлення (Дейтаграми, критерій ваги)", near_src, near_dst, TransmissionMode.DATAGRAM, "weight", 512, 256, None),
            ("Середнє повідомлення (ВК, 512 Б)", near_src, near_dst, TransmissionMode.VIRTUAL_CIRCUIT, "weight", 4096, 512, None),
            ("Середнє повідомлення (Дейтаграми, 512 Б)", near_src, near_dst, TransmissionMode.DATAGRAM, "weight", 4096, 512, None),
            ("Велике повідомлення (ВК, 512 Б)", far_src, far_dst, TransmissionMode.VIRTUAL_CIRCUIT, "weight", 16384, 512, None),
            ("Велике повідомлення (Дейтаграми, 512 Б)", far_src, far_dst, TransmissionMode.DATAGRAM, "weight", 16384, 512, None),
            ("Дрібна фрагментація 128 Б (ВК)", far_src, far_dst, TransmissionMode.VIRTUAL_CIRCUIT, "weight", 8192, 128, None),
            ("Дрібна фрагментація 128 Б (Дейтаграми)", far_src, far_dst, TransmissionMode.DATAGRAM, "weight", 8192, 128, None),
            ("Крупна фрагментація 1500 Б (ВК)", far_src, far_dst, TransmissionMode.VIRTUAL_CIRCUIT, "weight", 8192, 1500, None),
            ("Крупна фрагментація 1500 Б (Дейтаграми)", far_src, far_dst, TransmissionMode.DATAGRAM, "weight", 8192, 1500, None),
            ("Маршрут за мінімумом ділянок (ВК)", far_src, far_dst, TransmissionMode.VIRTUAL_CIRCUIT, "hops", 8192, 512, None),
            ("Маршрут за мінімумом ділянок (Дейтаграми)", far_src, far_dst, TransmissionMode.DATAGRAM, "hops", 8192, 512, None),
            ("Підвищений рівень завад BER=5e-5 (ВК)", far_src, far_dst, TransmissionMode.VIRTUAL_CIRCUIT, "weight", 8192, 1024, 5e-5),
            ("Підвищений рівень завад BER=5e-5 (Дейтаграми)", far_src, far_dst, TransmissionMode.DATAGRAM, "weight", 8192, 1024, 5e-5),
        ]

        records: List[SingleTestRecord] = []
        for idx, (desc, s_ws, d_ws, mode, crit, m_size, p_size, ber_ov) in enumerate(scenarios, start=1):
            self.topology.reset_all_buffers()
            res = self.simulator.send_message(
                src_ws_id=s_ws.id,
                dst_ws_id=d_ws.id,
                message_size_bytes=m_size,
                packet_size_bytes=p_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=mode,
                criterion=crit,
                ber_override=ber_ov,
                record_steps=False,
                deterministic=True,
            )
            eff_ber = ber_ov if ber_ov is not None else 1e-6
            records.append(
                SingleTestRecord(
                    test_id=idx,
                    description=desc,
                    src_ws_name=s_ws.name,
                    dst_ws_name=d_ws.name,
                    mode_name=mode.value,
                    criterion_name="Вага ліній" if crit == "weight" else "Мін. ділянок",
                    message_size_bytes=m_size,
                    packet_size_bytes=p_size,
                    ber=eff_ber,
                    info_packets=res.info_packets_count,
                    control_packets=res.control_packets_count,
                    retransmissions=res.retransmissions_count,
                    info_traffic_bytes=res.info_traffic_bytes,
                    control_traffic_bytes=res.control_traffic_bytes,
                    total_traffic_bytes=res.total_traffic_bytes,
                    delivery_time_ms=res.delivery_time_ms,
                    route_weight=res.route_weight,
                    route_hops=res.route_hops,
                )
            )
        return records

    # -------------------------------------------------------------------------
    # Параметричні розгортки (Пункти 12, 13)
    # -------------------------------------------------------------------------

    def _run_packet_size_sweep(
        self,
        src_ws_id: int,
        dst_ws_id: int,
        message_size: int,
        header_size: int,
        control_packet_size: int,
    ) -> List[PacketSizeSweepPoint]:
        points: List[PacketSizeSweepPoint] = []
        for pkt_size in self.PACKET_SIZES_GRID:
            self.topology.reset_all_buffers()
            vc = self.simulator.send_message(
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                message_size_bytes=message_size,
                packet_size_bytes=pkt_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=TransmissionMode.VIRTUAL_CIRCUIT,
                criterion="weight",
                record_steps=False,
                deterministic=True,
            )
            self.topology.reset_all_buffers()
            dg = self.simulator.send_message(
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                message_size_bytes=message_size,
                packet_size_bytes=pkt_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=TransmissionMode.DATAGRAM,
                criterion="weight",
                record_steps=False,
                deterministic=True,
            )
            points.append(
                PacketSizeSweepPoint(
                    packet_size_bytes=pkt_size,
                    vc_time_ms=vc.delivery_time_ms,
                    dg_time_ms=dg.delivery_time_ms,
                    vc_info_packets=vc.info_packets_count,
                    dg_info_packets=dg.info_packets_count,
                    vc_control_packets=vc.control_packets_count,
                    dg_control_packets=dg.control_packets_count,
                    vc_info_traffic=vc.info_traffic_bytes,
                    dg_info_traffic=dg.info_traffic_bytes,
                    vc_control_traffic=vc.control_traffic_bytes,
                    dg_control_traffic=dg.control_traffic_bytes,
                    vc_total_traffic=vc.total_traffic_bytes,
                    dg_total_traffic=dg.total_traffic_bytes,
                )
            )
        return points

    def _run_message_size_sweep(
        self,
        src_ws_id: int,
        dst_ws_id: int,
        packet_size: int,
        header_size: int,
        control_packet_size: int,
    ) -> List[MessageSizeSweepPoint]:
        points: List[MessageSizeSweepPoint] = []
        for msg_size in self.MESSAGE_SIZES_GRID:
            self.topology.reset_all_buffers()
            vc = self.simulator.send_message(
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                message_size_bytes=msg_size,
                packet_size_bytes=packet_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=TransmissionMode.VIRTUAL_CIRCUIT,
                criterion="weight",
                record_steps=False,
                deterministic=True,
            )
            self.topology.reset_all_buffers()
            dg = self.simulator.send_message(
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                message_size_bytes=msg_size,
                packet_size_bytes=packet_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=TransmissionMode.DATAGRAM,
                criterion="weight",
                record_steps=False,
                deterministic=True,
            )
            points.append(
                MessageSizeSweepPoint(
                    message_size_bytes=msg_size,
                    vc_time_ms=vc.delivery_time_ms,
                    dg_time_ms=dg.delivery_time_ms,
                    vc_info_packets=vc.info_packets_count,
                    dg_info_packets=dg.info_packets_count,
                    vc_control_packets=vc.control_packets_count,
                    dg_control_packets=dg.control_packets_count,
                    vc_control_traffic=vc.control_traffic_bytes,
                    dg_control_traffic=dg.control_traffic_bytes,
                    vc_total_traffic=vc.total_traffic_bytes,
                    dg_total_traffic=dg.total_traffic_bytes,
                )
            )
        return points

    def _run_ber_sweep(
        self,
        src_ws_id: int,
        dst_ws_id: int,
        message_size: int,
        packet_size: int,
        header_size: int,
        control_packet_size: int,
    ) -> List[BerSweepPoint]:
        points: List[BerSweepPoint] = []
        for ber in self.BER_GRID:
            self.topology.reset_all_buffers()
            vc = self.simulator.send_message(
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                message_size_bytes=message_size,
                packet_size_bytes=packet_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=TransmissionMode.VIRTUAL_CIRCUIT,
                criterion="weight",
                ber_override=ber,
                record_steps=False,
                deterministic=True,
            )
            self.topology.reset_all_buffers()
            dg = self.simulator.send_message(
                src_ws_id=src_ws_id,
                dst_ws_id=dst_ws_id,
                message_size_bytes=message_size,
                packet_size_bytes=packet_size,
                header_size_bytes=header_size,
                control_packet_size_bytes=control_packet_size,
                mode=TransmissionMode.DATAGRAM,
                criterion="weight",
                ber_override=ber,
                record_steps=False,
                deterministic=True,
            )
            points.append(
                BerSweepPoint(
                    ber=ber,
                    vc_control_traffic=vc.control_traffic_bytes,
                    dg_control_traffic=dg.control_traffic_bytes,
                    vc_control_packets=vc.control_packets_count,
                    dg_control_packets=dg.control_packets_count,
                    vc_retransmissions=vc.retransmissions_count,
                    dg_retransmissions=dg.retransmissions_count,
                    vc_time_ms=vc.delivery_time_ms,
                    dg_time_ms=dg.delivery_time_ms,
                )
            )
        return points

    # -------------------------------------------------------------------------
    # Аналіз найвіддаленіших станцій та оптимального розміру пакета
    # -------------------------------------------------------------------------

    def _evaluate_distant_stations(
        self,
        far_src,
        far_dst,
        far_weight: float,
        far_hops: int,
        message_size: int,
        packet_size: int,
        header_size: int,
        control_packet_size: int,
    ) -> DistantStationsReport:
        self.topology.reset_all_buffers()
        vc = self.simulator.send_message(
            src_ws_id=far_src.id,
            dst_ws_id=far_dst.id,
            message_size_bytes=message_size,
            packet_size_bytes=packet_size,
            header_size_bytes=header_size,
            control_packet_size_bytes=control_packet_size,
            mode=TransmissionMode.VIRTUAL_CIRCUIT,
            criterion="weight",
            record_steps=False,
            deterministic=True,
        )
        self.topology.reset_all_buffers()
        dg = self.simulator.send_message(
            src_ws_id=far_src.id,
            dst_ws_id=far_dst.id,
            message_size_bytes=message_size,
            packet_size_bytes=packet_size,
            header_size_bytes=header_size,
            control_packet_size_bytes=control_packet_size,
            mode=TransmissionMode.DATAGRAM,
            criterion="weight",
            record_steps=False,
            deterministic=True,
        )
        src_node = self.topology.nodes[far_src.node_id]
        dst_node = self.topology.nodes[far_dst.node_id]
        return DistantStationsReport(
            src_ws_name=far_src.name,
            dst_ws_name=far_dst.name,
            src_node_name=src_node.name,
            dst_node_name=dst_node.name,
            route_weight=far_weight,
            route_hops=far_hops,
            vc_time_ms=vc.delivery_time_ms,
            dg_time_ms=dg.delivery_time_ms,
            vc_control_traffic=vc.control_traffic_bytes,
            dg_control_traffic=dg.control_traffic_bytes,
            vc_total_traffic=vc.total_traffic_bytes,
            dg_total_traffic=dg.total_traffic_bytes,
        )

    @staticmethod
    def _analyze_optimal_packet_size(
        sweep: List[PacketSizeSweepPoint],
    ) -> OptimalPacketAnalysis:
        """
        Знаходить оптимальний розмір пакета за часом доставки та за збалансованим
        інтегральним критерієм (нормований час + нормований загальний трафік).
        """
        sizes = np.array([p.packet_size_bytes for p in sweep], dtype=int)
        vc_times = np.array([p.vc_time_ms for p in sweep], dtype=float)
        dg_times = np.array([p.dg_time_ms for p in sweep], dtype=float)
        vc_traff = np.array([p.vc_total_traffic for p in sweep], dtype=float)
        dg_traff = np.array([p.dg_total_traffic for p in sweep], dtype=float)

        opt_vc_time = int(sizes[int(np.argmin(vc_times))])
        opt_dg_time = int(sizes[int(np.argmin(dg_times))])

        # Збалансований критерій: 0.6 * нормований час + 0.4 * нормований загальний трафік
        vc_score = 0.6 * (vc_times / np.max(vc_times)) + 0.4 * (vc_traff / np.max(vc_traff))
        dg_score = 0.6 * (dg_times / np.max(dg_times)) + 0.4 * (dg_traff / np.max(dg_traff))

        opt_vc_bal = int(sizes[int(np.argmin(vc_score))])
        opt_dg_bal = int(sizes[int(np.argmin(dg_score))])

        justification = (
            f"Для режиму віртуального каналу мінімальний час доставки досягається при "
            f"L_пак = {opt_vc_time} Б, а оптимум за балансом часу та сумарного трафіку — при "
            f"L_пак = {opt_vc_bal} Б. Для дейтаграмного режиму оптимальний розмір становить "
            f"{opt_dg_bal} Б (мінімум часу — {opt_dg_time} Б): зменшення пакета нижче 256 Б "
            f"різко збільшує кількість лавинних розсилань та службовий трафік заголовків, "
            f"а збільшення понад 1500 Б погіршує конвеєризацію та підвищує ймовірність спотворення через BER."
        )
        return OptimalPacketAnalysis(
            optimal_size_vc_time=opt_vc_time,
            optimal_size_vc_balanced=opt_vc_bal,
            optimal_size_dg_time=opt_dg_time,
            optimal_size_dg_balanced=opt_dg_bal,
            justification=justification,
        )

    @staticmethod
    def _build_packet_size_justification(
        header_size: int,
        control_packet_size: int,
        optimal_analysis: OptimalPacketAnalysis,
    ) -> str:
        return (
            f"Розмір службового (управляючого) пакета обрано рівним {control_packet_size} Б "
            f"(достатньо для передачі типу пакета, адрес джерела й отримувача, номера LCN, "
            f"порядкового номера, лічильника TTL та 32-бітної контрольної суми CRC). "
            f"Заголовок інформаційного пакета становить {header_size} Б у дейтаграмному режимі "
            f"та {max(4, header_size - 8)} Б у режимі ВК (за рахунок заміни повних адрес на LCN). "
            f"Оптимальний розмір інформаційного пакета для досліджуваної топології: "
            f"{optimal_analysis.optimal_size_vc_balanced} Б (ВК) та {optimal_analysis.optimal_size_dg_balanced} Б (дейтаграми)."
        )

    # -------------------------------------------------------------------------
    # Завдання 5 (додаткове): гранична середня інтенсивність запитів (Пункт 14)
    # -------------------------------------------------------------------------

    def calculate_max_request_intensity(
        self,
        target_wait_ms: float = 25.0,
        message_size: int = 4096,
        packet_size: int = 512,
        header_size: int = 24,
        control_packet_size: int = 32,
        mode: TransmissionMode = TransmissionMode.VIRTUAL_CIRCUIT,
    ) -> QueueingIntensityResult:
        """
        Визначає середню інтенсивність запитів на передачу повідомлень від кінцевих вузлів
        (робочих станцій), при якій середній час очікування обслуговування W_q не перевищує
        заданий час T (target_wait_ms).

        Використовується модель системи масового обслуговування M/M/1:
            t_s — середній час обслуговування одного повідомлення (визначається на поточній мережі);
            mu = 1 / t_s — інтенсивність обслуговування (запитів/с);
            W_q(lambda) = (lambda * t_s^2) / (1 - lambda * t_s) <= T
            => lambda_max = T / (t_s * (t_s + T)).
        """
        active_ws = self.topology.get_active_workstations()
        ws_count = max(1, len(active_ws))
        target_wait_ms = max(0.1, float(target_wait_ms))

        # Вимірюємо середній час обслуговування повідомлення між активними станціями мережі
        service_times_ms: List[float] = []
        if len(active_ws) >= 2:
            pairs: List[Tuple[int, int]] = []
            for i in range(len(active_ws)):
                for j in range(i + 1, len(active_ws)):
                    pairs.append((active_ws[i].id, active_ws[j].id))
            # Обмежуємо вибірку до 15 пар для швидкого розрахунку
            for s_id, d_id in pairs[:15]:
                self.topology.reset_all_buffers()
                res = self.simulator.send_message(
                    src_ws_id=s_id,
                    dst_ws_id=d_id,
                    message_size_bytes=message_size,
                    packet_size_bytes=packet_size,
                    header_size_bytes=header_size,
                    control_packet_size_bytes=control_packet_size,
                    mode=mode,
                    criterion="weight",
                    record_steps=False,
                    deterministic=True,
                )
                if res.success and res.delivery_time_ms > 0:
                    service_times_ms.append(res.delivery_time_ms)

        mean_service_ms = float(np.mean(service_times_ms)) if service_times_ms else 50.0
        mean_service_sec = mean_service_ms / 1000.0
        target_wait_sec = target_wait_ms / 1000.0

        mu_per_sec = 1.0 / mean_service_sec
        # Максимальна сумарна інтенсивність надходження заявок у систему (запитів/с)
        max_total_lambda = target_wait_sec / (mean_service_sec * (mean_service_sec + target_wait_sec))
        # Середня інтенсивність запитів від одного кінцевого вузла (робочої станції)
        max_node_lambda = max_total_lambda / ws_count

        # Побудова кривої W_q(lambda) для графічного представлення (від 0 до 0.92 * mu)
        lambda_grid = np.linspace(0.0, 0.92 * mu_per_sec, 60)
        wait_grid_ms = (
            (lambda_grid * (mean_service_sec ** 2)) / (1.0 - lambda_grid * mean_service_sec)
        ) * 1000.0

        return QueueingIntensityResult(
            target_wait_ms=round(target_wait_ms, 3),
            mean_service_ms=round(mean_service_ms, 3),
            service_rate_mu_per_sec=round(mu_per_sec, 3),
            max_total_lambda_per_sec=round(max_total_lambda, 4),
            max_node_lambda_per_sec=round(max_node_lambda, 4),
            active_workstations_count=ws_count,
            lambda_grid_per_sec=[round(float(x), 4) for x in lambda_grid],
            wait_time_grid_ms=[round(float(y), 3) for y in wait_grid_ms],
        )