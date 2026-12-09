"""
Головний контролер програмного комплексу (шар Controller у патерні MVC).
Зв'язує події графічного інтерфейсу (MainWindow, TopologyCanvas, діалоги)
з обчислювальною моделлю (TopologyManager, RoutingEngine, TrafficSimulator, ExperimentRunner).
Відповідає пунктам вимог: 1–14.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import List, Optional

from model.experiments import ExperimentRunner
from model.network_elements import TransmissionMode
from model.routing_engine import RoutingEngine, SimulationStep
from model.topology_manager import TopologyManager
from model.traffic_simulator import TrafficSimulator
from view.charts_window import ChartsWindow
from view.dialogs_and_tables import (
    AddLinkDialog,
    AddNodeDialog,
    NodeRoutingTablesDialog,
    QueueingIntensityDialog,
    RandomTopologyDialog,
)
from view.main_window import MainWindow


class AppController:
    """Контролер керування моделюванням маршрутизації та передачі даних у МПД."""

    AUTOPLAY_INTERVAL_MS: int = 850

    def __init__(
        self,
        root: tk.Tk,
        topology: TopologyManager,
        routing_engine: RoutingEngine,
        simulator: TrafficSimulator,
        experiment_runner: ExperimentRunner,
        view: MainWindow,
    ) -> None:
        self.root = root
        self.topology = topology
        self.routing_engine = routing_engine
        self.simulator = simulator
        self.experiment_runner = experiment_runner
        self.view = view

        # Стан покрокового відтворення алгоритмів (Пункт 10)
        self._steps: List[SimulationStep] = []
        self._current_step_idx: int = -1
        self._is_playing: bool = False
        self._autoplay_after_id: Optional[str] = None

        self._bind_events()
        self._initialize_state()

    # -------------------------------------------------------------------------
    # Ініціалізація та прив'язка подій
    # -------------------------------------------------------------------------

    def _bind_events(self) -> None:
        # Верхня панель керування топологією
        self.view.btn_reset_v11.config(command=self.reset_to_variant_11)
        self.view.btn_gen_random.config(command=self.open_random_topology_dialog)

        # Кнопки режимів редагування графа
        self.view.btn_mode_select.config(command=lambda: self.set_interaction_mode("select"))
        self.view.btn_mode_add_node.config(command=lambda: self.set_interaction_mode("add_node"))
        self.view.btn_mode_add_link.config(command=lambda: self.set_interaction_mode("add_link"))
        self.view.btn_delete_selected.config(command=self.delete_selected_object)
        self.view.btn_toggle_active.config(command=self.toggle_selected_object_active)
        self.view.btn_toggle_ws.config(command=self.toggle_selected_node_workstation)

        # Таблиці маршрутизації та дослідження
        self.view.btn_show_tables.config(command=self.open_routing_tables_dialog)
        self.view.btn_run_experiments.config(command=self.run_experiments_suite)
        self.view.btn_queueing_task5.config(command=self.open_queueing_task5_dialog)

        # Панель покрокового виконання алгоритму
        self.view.btn_step_prev.config(command=self.step_prev)
        self.view.btn_step_next.config(command=self.step_next)
        self.view.btn_step_play.config(command=self.toggle_autoplay)
        self.view.btn_step_reset.config(command=self.reset_steps)

        # Бічна панель маршрутизації, передачі повідомлень та логу
        self.view.btn_discover_routes.config(command=self.discover_routes_from_workstation)
        self.view.btn_send_message.config(command=self.send_single_message)
        self.view.btn_gen_traffic.config(command=self.generate_random_traffic)
        self.view.btn_clear_log.config(command=self.view.clear_log_text)

        # Колбеки інтерактивного полотна мережі
        canvas = self.view.topology_canvas
        canvas.on_selection_changed = self.on_canvas_selection_changed
        canvas.on_node_moved = self.on_canvas_node_moved
        canvas.on_add_node_request = self.on_canvas_add_node
        canvas.on_add_link_request = self.on_canvas_add_link
        canvas.on_node_double_click = self.open_routing_tables_dialog

    def _initialize_state(self) -> None:
        """Розраховує початкові таблиці маршрутизації для Варіанта 11 та оновлює інтерфейс."""
        self.routing_engine.compute_all_routing_tables()
        self._refresh_all_views()
        self.view.append_log(
            "Ініціалізовано еталонну топологію Варіанта 11:\n"
            "• 4 регіональні мережі по 7 комунікаційних вузлів (N = 28)\n"
            "• 35 каналів зв'язку (33 наземних + 2 супутникові), k = 2.50\n"
            "• Алгоритм: лавинна маршрутизація (метод заливки)\n"
            "• Таблиці відстаней та маршрутів сформовано для всіх вузлів."
        )

    def _refresh_all_views(self) -> None:
        """Синхронізує полотно, списки станцій, статистику мережі та картку виділення."""
        canvas = self.view.topology_canvas
        canvas.redraw()
        self.view.refresh_workstation_lists()
        self.view.update_network_summary()
        self.view.update_selected_object_info(canvas.selected_type, canvas.selected_id)

    # -------------------------------------------------------------------------
    # Керування топологією (Пункти 2, 3, 4, 5, 7)
    # -------------------------------------------------------------------------

    def reset_to_variant_11(self) -> None:
        """Скидає граф мережі до еталонної конфігурації Варіанта 11 (Пункт 2)."""
        self.reset_steps()
        self.simulator.clear_history()
        self.topology.reset_to_variant_11()
        self.routing_engine.compute_all_routing_tables()
        self.view.topology_canvas.set_selection(None, None)
        self.set_interaction_mode("select")
        self._refresh_all_views()
        self.view.append_log(
            "Топологію мережі скинуто до еталонного Варіанта 11 "
            "(28 вузлів, 35 каналів, k = 2.50, 2 супутникові лінії)."
        )

    def open_random_topology_dialog(self) -> None:
        """Відкриває діалог генерації випадкової мережі за політиками (Пункт 3)."""
        dialog = RandomTopologyDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result is None:
            return

        self.reset_steps()
        self.simulator.clear_history()
        self.topology.generate_random_topology(**dialog.result)
        self.routing_engine.compute_all_routing_tables()
        self.view.topology_canvas.set_selection(None, None)
        self.set_interaction_mode("select")
        self._refresh_all_views()

        avg_k = self.topology.get_average_degree()
        self.view.append_log(
            f"Згенеровано випадкову топологію мережі:\n"
            f"• Вузлів: {len(self.topology.nodes)}, каналів: {len(self.topology.links)}, "
            f"фактичний сер. ступінь k = {avg_k:.2f}\n"
            f"• Робочих станцій: {len(self.topology.workstations)}"
        )

    def set_interaction_mode(self, mode: str) -> None:
        """Перемикає режим роботи миші на полотні ('select', 'add_node', 'add_link')."""
        self.view.topology_canvas.set_interaction_mode(mode)
        self.view.highlight_interaction_button(mode)

    def on_canvas_selection_changed(
        self, obj_type: Optional[str], obj_id: Optional[int]
    ) -> None:
        self.view.update_selected_object_info(obj_type, obj_id)

    def on_canvas_node_moved(self, _node_id: int, _x: float, _y: float) -> None:
        # Координати вже оновлено під час перетягування; оновлюємо зведення
        self.view.update_network_summary()

    def on_canvas_add_node(self, x: float, y: float) -> None:
        """Створює новий комунікаційний вузол у точці кліку миші (Пункт 4)."""
        dialog = AddNodeDialog(self.root)
        self.root.wait_window(dialog)
        if dialog.result is None:
            self.set_interaction_mode("select")
            return

        node = self.topology.add_node(
            x=round(x, 1),
            y=round(y, 1),
            region=dialog.result["region"],
            buffer_capacity=dialog.result["buffer_capacity"],
            attach_workstation=dialog.result["attach_workstation"],
        )
        self.routing_engine.compute_all_routing_tables()
        self.set_interaction_mode("select")
        self.view.topology_canvas.set_selection("node", node.id)
        self._refresh_all_views()

        ws_msg = f" разом із робочою станцією {node.workstation.name}" if node.workstation else ""
        self.view.append_log(
            f"Додано комунікаційний вузол {node.name} (Регіон №{node.region}, "
            f"буфер {node.buffer_capacity} пак.){ws_msg}."
        )

    def on_canvas_add_link(self, node_a_id: int, node_b_id: int) -> None:
        """Створює новий канал зв'язку між двома обраними вузлами (Пункт 4)."""
        if self.topology.get_link_between(node_a_id, node_b_id) is not None:
            messagebox.showwarning(
                "Канал уже існує",
                f"Між вузлами R{node_a_id} та R{node_b_id} вже прокладено канал зв'язку.",
                parent=self.root,
            )
            self.set_interaction_mode("select")
            return

        na = self.topology.nodes[node_a_id]
        nb = self.topology.nodes[node_b_id]
        dialog = AddLinkDialog(self.root, na.name, nb.name)
        self.root.wait_window(dialog)
        if dialog.result is None:
            self.set_interaction_mode("select")
            return

        link = self.topology.add_link(
            node_a=node_a_id,
            node_b=node_b_id,
            weight=dialog.result["weight"],
            buffer_capacity=dialog.result["buffer_capacity"],
            duplex=dialog.result["duplex"],
            medium=dialog.result["medium"],
            ber=dialog.result["ber"],
        )
        self.routing_engine.compute_all_routing_tables()
        self.set_interaction_mode("select")
        if link is not None:
            self.view.topology_canvas.set_selection("link", link.id)
            self._refresh_all_views()
            self.view.append_log(
                f"Додано канал L{link.id} ({na.name} ↔ {nb.name}): вага={link.weight}, "
                f"{link.medium.value}, {link.duplex.value}, BER={link.ber:.1e}."
            )

    def delete_selected_object(self) -> None:
        """Видаляє виділений вузол або канал зв'язку (Пункт 5)."""
        canvas = self.view.topology_canvas
        obj_type = canvas.selected_type
        obj_id = canvas.selected_id

        if obj_type is None or obj_id is None:
            messagebox.showinfo(
                "Не обрано об'єкт",
                "Спочатку виділіть вузол або канал зв'язку на схемі мережі.",
                parent=self.root,
            )
            return

        self.reset_steps()
        if obj_type == "node":
            node = self.topology.nodes.get(obj_id)
            name = node.name if node else f"R{obj_id}"
            self.topology.remove_node(obj_id)
            self.view.append_log(f"Видалено комунікаційний вузол {name} та інцидентні канали.")
        elif obj_type == "link":
            link = self.topology.links.get(obj_id)
            desc = f"L{obj_id} (R{link.node_a} ↔ R{link.node_b})" if link else f"L{obj_id}"
            self.topology.remove_link(obj_id)
            self.view.append_log(f"Видалено канал зв'язку {desc}.")

        self.routing_engine.compute_all_routing_tables()
        canvas.set_selection(None, None)
        self._refresh_all_views()

    def toggle_selected_object_active(self) -> None:
        """Вмикає або вимикає виділений вузол чи канал зв'язку (Пункт 7)."""
        canvas = self.view.topology_canvas
        obj_type = canvas.selected_type
        obj_id = canvas.selected_id

        if obj_type is None or obj_id is None:
            messagebox.showinfo(
                "Не обрано об'єкт",
                "Виділіть вузол або канал на схемі, щоб змінити його стан.",
                parent=self.root,
            )
            return

        self.reset_steps()
        if obj_type == "node":
            new_state = self.topology.toggle_node_active(obj_id)
            state_str = "УВІМКНЕНО" if new_state else "ВИМКНЕНО"
            self.view.append_log(f"Комунікаційний вузол R{obj_id}: стан змінено на {state_str}.")
        elif obj_type == "link":
            new_state = self.topology.toggle_link_active(obj_id)
            state_str = "УВІМКНЕНО" if new_state else "ВИМКНЕНО"
            self.view.append_log(f"Канал зв'язку L{obj_id}: стан змінено на {state_str}.")

        self.routing_engine.compute_all_routing_tables()
        self._refresh_all_views()

    def toggle_selected_node_workstation(self) -> None:
        """Підключає або відключає робочу станцію до виділеного комунікаційного вузла."""
        canvas = self.view.topology_canvas
        if canvas.selected_type != "node" or canvas.selected_id is None:
            messagebox.showinfo(
                "Оберіть вузол",
                "Виділіть комунікаційний вузол, до якого потрібно підключити або відключити робочу станцію.",
                parent=self.root,
            )
            return

        node = self.topology.nodes.get(canvas.selected_id)
        if node is None:
            return

        if node.workstation is not None:
            ws_name = node.workstation.name
            self.topology.detach_workstation(node.id)
            self.view.append_log(f"Від'єднано робочу станцію {ws_name} від вузла {node.name}.")
        else:
            ws = self.topology.attach_workstation(node.id)
            if ws:
                self.view.append_log(
                    f"Підключено нову робочу станцію {ws.name} ({ws.ip_address}) до вузла {node.name}."
                )

        self._refresh_all_views()

    # -------------------------------------------------------------------------
    # Маршрутизація, передача повідомлень та випадковий трафік (Пункти 1, 8, 9, 10, 11)
    # -------------------------------------------------------------------------

    def open_routing_tables_dialog(self, node_id: Optional[int] = None) -> None:
        """Відкриває вікно таблиць відстаней та маршрутів для вузлів мережі (Пункт 11)."""
        target_id = node_id
        if target_id is None and self.view.topology_canvas.selected_type == "node":
            target_id = self.view.topology_canvas.selected_id
        NodeRoutingTablesDialog(
            parent=self.root,
            topology=self.topology,
            routing_engine=self.routing_engine,
            initial_node_id=target_id,
        )

    def discover_routes_from_workstation(self) -> None:
        """
        Визначає найкоротші маршрути від обраної робочої станції до всіх інших
        за вагою ліній і за кількістю транзитних ділянок, оновлює таблиці вузлів
        та запускає покрокову візуалізацію методу заливки (Пункти 10, 11).
        """
        src_ws_id = self.view.get_selected_ws_id(self.view.var_discover_ws)
        if src_ws_id is None:
            messagebox.showwarning("Немає станцій", "У мережі відсутні активні робочі станції.", parent=self.root)
            return

        src_ws = self.topology.workstations[src_ws_id]
        routes_w, routes_h, steps_w, steps_h = self.routing_engine.find_shortest_paths_from_workstation(
            src_ws_id=src_ws_id,
            record_steps=True,
        )

        # Формуємо звіт по всіх найкоротших маршрутах від цієї станції до інших станцій
        lines = [
            f"Найкоротші маршрути від {src_ws.name} (вузол R{src_ws.node_id}) до інших станцій:"
        ]
        for target_ws in self.topology.get_active_workstations():
            if target_ws.id == src_ws_id:
                continue
            ew = routes_w.get(target_ws.id)
            eh = routes_h.get(target_ws.id)
            if ew and eh:
                path_w_str = "->".join(f"R{x}" for x in ew.path)
                path_h_str = "->".join(f"R{x}" for x in eh.path)
                lines.append(
                    f"  • До {target_ws.name} (R{target_ws.node_id}):\n"
                    f"     За вагою: {path_w_str} (вага={ew.total_weight:.1f}, ділянок={ew.hop_count})\n"
                    f"     За ділянками: {path_h_str} (ділянок={eh.hop_count}, вага={eh.total_weight:.1f})"
                )
            else:
                lines.append(f"  • До {target_ws.name} (R{target_ws.node_id}): НЕДОСЯЖНИЙ")

        self.view.append_log("\n".join(lines))

        # Завантажуємо кроки обраного критерію для покрокової візуалізації
        use_hops = "ділянок" in self.view.var_discover_crit.get()
        chosen_steps = steps_h if use_hops else steps_w
        self._load_steps(chosen_steps)

    def send_single_message(self) -> None:
        """Моделює передачу повідомлення між двома станціями з покроковою візуалізацією (Пункти 1, 8, 10)."""
        src_ws_id = self.view.get_selected_ws_id(self.view.var_src_ws)
        dst_ws_id = self.view.get_selected_ws_id(self.view.var_dst_ws)

        if src_ws_id is None or dst_ws_id is None:
            messagebox.showwarning("Оберіть станції", "Оберіть станцію-відправника та отримувача.", parent=self.root)
            return

        try:
            msg_size = int(self.view.var_msg_size.get().strip())
            pkt_size = int(self.view.var_pkt_size.get().strip())
            hdr_size = int(self.view.var_header_size.get().strip())
            ctrl_size = int(self.view.var_ctrl_size.get().strip())
            if msg_size <= 0 or pkt_size <= hdr_size or hdr_size < 4 or ctrl_size < 8:
                raise ValueError("Перевірте розміри: Пакет > Заголовок >= 4 Б, Повідомлення > 0 Б.")
        except ValueError as exc:
            messagebox.showerror("Помилка параметрів повідомлення", str(exc), parent=self.root)
            return

        mode = (
            TransmissionMode.DATAGRAM
            if self.view.var_tx_mode.get() == TransmissionMode.DATAGRAM.value
            else TransmissionMode.VIRTUAL_CIRCUIT
        )
        criterion = "hops" if "ділянок" in self.view.var_tx_crit.get() else "weight"

        res = self.simulator.send_message(
            src_ws_id=src_ws_id,
            dst_ws_id=dst_ws_id,
            message_size_bytes=msg_size,
            packet_size_bytes=pkt_size,
            header_size_bytes=hdr_size,
            control_packet_size_bytes=ctrl_size,
            mode=mode,
            criterion=criterion,
            record_steps=True,
            deterministic=False,
        )

        if not res.success:
            messagebox.showerror("Помилка передачі", res.error_message, parent=self.root)
            self.view.append_log(f"[ПОМИЛКА] {res.error_message}")
            return

        src_ws = self.topology.workstations[src_ws_id]
        dst_ws = self.topology.workstations[dst_ws_id]
        route_str = " -> ".join(f"R{x}" for x in res.route_nodes)

        self.view.append_log(
            f"Передача {src_ws.name} → {dst_ws.name} [{res.mode.value}]:\n"
            f"• Маршрут: {route_str} (вага={res.route_weight:.1f}, ділянок={res.route_hops})\n"
            f"• Розмір повідомлення: {res.message_size_bytes} Б | Розмір пакета: {res.packet_size_bytes} Б\n"
            f"• Інф. пакетів: {res.info_packets_count} (транзитних передач: {res.info_transmissions_count})\n"
            f"• Служб. пакетів: {res.control_packets_count} | Повторів (BER): {res.retransmissions_count}\n"
            f"• Інф. трафік: {res.info_traffic_bytes} Б | Служб. трафік: {res.control_traffic_bytes} Б\n"
            f"• Загальний трафік: {res.total_traffic_bytes} Б | Час доставки: {res.delivery_time_ms:.2f} мс"
        )

        self._refresh_all_views()
        self._load_steps(res.steps)

    def generate_random_traffic(self) -> None:
        """Генерує серію випадкових повідомлень у мережі (Пункт 9)."""
        try:
            count = int(self.view.var_rand_count.get().strip())
            pkt_size = int(self.view.var_pkt_size.get().strip())
            hdr_size = int(self.view.var_header_size.get().strip())
            ctrl_size = int(self.view.var_ctrl_size.get().strip())
            if count < 1 or count > 100:
                raise ValueError("Кількість випадкових повідомлень має бути від 1 до 100.")
        except ValueError as exc:
            messagebox.showerror("Помилка параметрів", str(exc), parent=self.root)
            return

        mode_txt = self.view.var_rand_mode.get()
        if "віртуальний" in mode_txt:
            mode_choice = "vc"
        elif "дейтаграмний" in mode_txt:
            mode_choice = "datagram"
        else:
            mode_choice = "mixed"

        criterion = "hops" if "ділянок" in self.view.var_tx_crit.get() else "weight"
        results = self.simulator.generate_random_traffic(
            num_messages=count,
            packet_size_bytes=pkt_size,
            header_size_bytes=hdr_size,
            control_packet_size_bytes=ctrl_size,
            mode_choice=mode_choice,
            criterion=criterion,
        )

        if not results:
            messagebox.showwarning(
                "Недостатньо станцій",
                "Для генерації трафіку потрібно щонайменше 2 активні робочі станції.",
                parent=self.root,
            )
            return

        ok_res = [r for r in results if r.success]
        total_bytes = sum(r.total_traffic_bytes for r in ok_res)
        total_ctrl = sum(r.control_traffic_bytes for r in ok_res)
        avg_time = sum(r.delivery_time_ms for r in ok_res) / max(1, len(ok_res))

        lines = [
            f"Згенеровано випадковий потік ({len(ok_res)}/{len(results)} успішних повідомлень):"
        ]
        for idx, r in enumerate(ok_res, start=1):
            s_name = self.topology.workstations[r.src_ws_id].name
            d_name = self.topology.workstations[r.dst_ws_id].name
            short_mode = "ВК" if r.mode == TransmissionMode.VIRTUAL_CIRCUIT else "Дейтагр."
            lines.append(
                f"  {idx}. {s_name}→{d_name} [{short_mode}, {r.message_size_bytes} Б]: "
                f"час={r.delivery_time_ms:.1f} мс, служб.={r.control_traffic_bytes} Б"
            )
        lines.append(
            f"Підсумок потоку: заг. трафік={total_bytes} Б, службовий={total_ctrl} Б, "
            f"середній час доставки={avg_time:.2f} мс."
        )

        self.view.append_log("\n".join(lines))
        self._refresh_all_views()

    # -------------------------------------------------------------------------
    # Комплексні дослідження та Завдання 5 (Пункти 12, 13, 14)
    # -------------------------------------------------------------------------

    def run_experiments_suite(self) -> None:
        """Запускає серію з 14 тестів, будує графіки та таблиці результатів."""
        try:
            msg_size = int(self.view.var_msg_size.get().strip())
            pkt_size = int(self.view.var_pkt_size.get().strip())
            hdr_size = int(self.view.var_header_size.get().strip())
            ctrl_size = int(self.view.var_ctrl_size.get().strip())
        except ValueError:
            msg_size, pkt_size, hdr_size, ctrl_size = 8192, 512, 24, 32

        report = self.experiment_runner.run_full_suite(
            base_message_size=max(1024, msg_size),
            base_packet_size=max(64, pkt_size),
            header_size=max(8, hdr_size),
            control_packet_size=max(16, ctrl_size),
            target_wait_ms=25.0,
        )

        if not report.success:
            messagebox.showerror("Помилка дослідження", report.error_message, parent=self.root)
            return

        opt_str = ""
        if report.optimal_packet:
            opt_str = (
                f" Оптимальний розмір пакета: {report.optimal_packet.optimal_size_vc_balanced} Б (ВК) / "
                f"{report.optimal_packet.optimal_size_dg_balanced} Б (Дейтаграмний)."
            )

        self.view.append_log(
            f"Виконано серію з {len(report.test_records)} експериментів та побудовано графіки.{opt_str}"
        )
        ChartsWindow(self.root, report)

    def open_queueing_task5_dialog(self) -> None:
        """Відкриває вікно розрахунку граничної інтенсивності запитів — Завдання 5 (Пункт 14)."""
        QueueingIntensityDialog(self.root, self.experiment_runner)

    # -------------------------------------------------------------------------
    # Покрокова візуалізація виконання алгоритму (Пункт 10)
    # -------------------------------------------------------------------------

    def _load_steps(self, steps: List[SimulationStep]) -> None:
        self._stop_autoplay()
        self._steps = list(steps)
        if not self._steps:
            self._current_step_idx = -1
            self.view.topology_canvas.clear_simulation_step()
            self.view.update_step_display(0, 0, "Немає кроків для відображення.")
            return

        self._current_step_idx = 0
        self._apply_current_step()

    def _apply_current_step(self) -> None:
        if 0 <= self._current_step_idx < len(self._steps):
            step = self._steps[self._current_step_idx]
            self.view.topology_canvas.set_simulation_step(step)
            self.view.update_step_display(
                self._current_step_idx + 1,
                len(self._steps),
                step.description,
            )

    def step_prev(self) -> None:
        self._stop_autoplay()
        if not self._steps:
            return
        if self._current_step_idx > 0:
            self._current_step_idx -= 1
            self._apply_current_step()

    def step_next(self) -> None:
        if not self._steps:
            return
        if self._current_step_idx + 1 < len(self._steps):
            self._current_step_idx += 1
            self._apply_current_step()
        else:
            self._stop_autoplay()

    def toggle_autoplay(self) -> None:
        if not self._steps:
            return
        if self._is_playing:
            self._stop_autoplay()
        else:
            if self._current_step_idx >= len(self._steps) - 1:
                self._current_step_idx = 0
                self._apply_current_step()
            self._is_playing = True
            self.view.set_autoplay_button_state(True)
            self._schedule_next_tick()

    def _schedule_next_tick(self) -> None:
        if not self._is_playing:
            return
        self._autoplay_after_id = self.root.after(
            self.AUTOPLAY_INTERVAL_MS,
            self._on_autoplay_tick,
        )

    def _on_autoplay_tick(self) -> None:
        self._autoplay_after_id = None
        if not self._is_playing:
            return
        if self._current_step_idx + 1 < len(self._steps):
            self._current_step_idx += 1
            self._apply_current_step()
            self._schedule_next_tick()
        else:
            self._stop_autoplay()

    def _stop_autoplay(self) -> None:
        self._is_playing = False
        if self._autoplay_after_id is not None:
            try:
                self.root.after_cancel(self._autoplay_after_id)
            except tk.TclError:
                pass
            self._autoplay_after_id = None
        self.view.set_autoplay_button_state(False)

    def reset_steps(self) -> None:
        """Зупиняє покрокову анімацію та очищає підсвічування маршруту на схемі."""
        self._stop_autoplay()
        self._steps.clear()
        self._current_step_idx = -1
        self.view.topology_canvas.clear_simulation_step()
        self.view.update_step_display(
            0,
            0,
            "Покроковий режим скинуто. Запустіть пошук маршрутів або передачу повідомлення.",
        )

    def shutdown(self) -> None:
        """Коректно зупиняє таймери контролера перед закриттям програми."""
        self._stop_autoplay()