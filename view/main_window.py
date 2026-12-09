"""
Головне вікно програмного комплексу моделювання маршрутизації в МПД.
Об'єднує панель керування топологією, інтерактивне полотно мережі, панель
покрокової візуалізації алгоритму заливки, інструменти відправки повідомлень,
генерації випадкового трафіку та запуску експериментів.
Відповідає пунктам вимог: 1–14.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Dict, List, Optional

from model.network_elements import TransmissionMode
from model.topology_manager import TopologyManager
from view.topology_canvas import TopologyCanvas


class MainWindow:
    """Головне вікно графічного інтерфейсу користувача (View)."""

    def __init__(self, root: tk.Tk, topology: TopologyManager) -> None:
        self.root = root
        self.topology = topology

        self.root.title("Моделювання маршрутизації в МПД — Варіант 11 (Лавинна маршрутизація)")
        self.root.geometry("1360x840")
        self.root.minsize(1140, 720)

        self._configure_styles()

        # Внутрішні відображення текстів комбобоксів у ID робочих станцій
        self._ws_label_to_id: Dict[str, int] = {}

        # Змінні параметрів форми на бічній панелі
        self.var_discover_ws = tk.StringVar()
        self.var_discover_crit = tk.StringVar(value="За вагою ліній")

        self.var_src_ws = tk.StringVar()
        self.var_dst_ws = tk.StringVar()
        self.var_msg_size = tk.StringVar(value="4096")
        self.var_pkt_size = tk.StringVar(value="512")
        self.var_header_size = tk.StringVar(value="24")
        self.var_ctrl_size = tk.StringVar(value="32")
        self.var_tx_mode = tk.StringVar(value=TransmissionMode.VIRTUAL_CIRCUIT.value)
        self.var_tx_crit = tk.StringVar(value="За вагою ліній")

        self.var_rand_count = tk.StringVar(value="8")
        self.var_rand_mode = tk.StringVar(value="Змішаний (ВК + Дейтаграми)")

        # Створення всіх секцій інтерфейсу
        self._build_top_toolbar()
        self._build_main_workspace()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        available = style.theme_names()
        if "clam" in available:
            style.theme_use("clam")
        style.configure("Toolbar.TButton", padding=(8, 5), font=("Segoe UI", 9))
        style.configure("ActiveMode.TButton", padding=(8, 5), font=("Segoe UI", 9, "bold"))
        style.configure("Accent.TButton", padding=(10, 6), font=("Segoe UI", 9, "bold"))
        style.configure("TLabelframe.Label", font=("Segoe UI", 9, "bold"), foreground="#1E293B")

    # -------------------------------------------------------------------------
    # Верхня панель інструментів (Пункти 2, 3, 4, 5, 7, 11, 12, 13, 14)
    # -------------------------------------------------------------------------

    def _build_top_toolbar(self) -> None:
        toolbar = ttk.Frame(self.root, padding=(8, 6))
        toolbar.pack(fill=tk.X, side=tk.TOP)

        # Група 1: Топологія (скидання до Варіанта 11 + генератор випадкової мережі)
        self.btn_reset_v11 = ttk.Button(
            toolbar,
            text="Скинути до Варіанта 11",
            style="Toolbar.TButton",
        )
        self.btn_reset_v11.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_gen_random = ttk.Button(
            toolbar,
            text="Генерувати мережу...",
            style="Toolbar.TButton",
        )
        self.btn_gen_random.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=4)

        # Група 2: Режими взаємодії та ручне редагування графа
        self.btn_mode_select = ttk.Button(
            toolbar,
            text="Виділення / Рух",
            style="ActiveMode.TButton",
        )
        self.btn_mode_select.pack(side=tk.LEFT, padx=3)

        self.btn_mode_add_node = ttk.Button(
            toolbar,
            text="+ Вузол",
            style="Toolbar.TButton",
        )
        self.btn_mode_add_node.pack(side=tk.LEFT, padx=3)

        self.btn_mode_add_link = ttk.Button(
            toolbar,
            text="+ Канал",
            style="Toolbar.TButton",
        )
        self.btn_mode_add_link.pack(side=tk.LEFT, padx=3)

        self.btn_delete_selected = ttk.Button(
            toolbar,
            text="Видалити обране",
            style="Toolbar.TButton",
        )
        self.btn_delete_selected.pack(side=tk.LEFT, padx=3)

        self.btn_toggle_active = ttk.Button(
            toolbar,
            text="Увімк./Вимк. об'єкт",
            style="Toolbar.TButton",
        )
        self.btn_toggle_active.pack(side=tk.LEFT, padx=3)

        self.btn_toggle_ws = ttk.Button(
            toolbar,
            text="Підкл./Відкл. станцію",
            style="Toolbar.TButton",
        )
        self.btn_toggle_ws.pack(side=tk.LEFT, padx=(3, 8))

        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=4)

        # Група 3: Таблиці вузлів та аналітика досліджень
        self.btn_show_tables = ttk.Button(
            toolbar,
            text="Таблиці маршрутів вузла",
            style="Toolbar.TButton",
        )
        self.btn_show_tables.pack(side=tk.LEFT, padx=3)

        self.btn_queueing_task5 = ttk.Button(
            toolbar,
            text="Завдання 5 (Інтенсивність)",
            style="Toolbar.TButton",
        )
        self.btn_queueing_task5.pack(side=tk.RIGHT, padx=(4, 0))

        self.btn_run_experiments = ttk.Button(
            toolbar,
            text="14 тестів та графіки",
            style="Accent.TButton",
        )
        self.btn_run_experiments.pack(side=tk.RIGHT, padx=4)

    # -------------------------------------------------------------------------
    # Основна робоча область: Полотно + Покрокова панель + Бічна панель керування
    # -------------------------------------------------------------------------

    def _build_main_workspace(self) -> None:
        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        # Ліва/центральна частина: полотно графа та панель покрокового режиму
        left_area = ttk.Frame(paned)
        paned.add(left_area, weight=3)

        self.topology_canvas = TopologyCanvas(left_area, self.topology)
        self.topology_canvas.pack(fill=tk.BOTH, expand=True)

        self._build_step_playback_bar(left_area)

        # Права бічна панель: телеметрія, маршрутизація, передача повідомлень, лог
        right_area = ttk.Frame(paned, width=390)
        paned.add(right_area, weight=1)

        self._build_right_sidebar(right_area)

    def _build_step_playback_bar(self, parent: ttk.Frame) -> None:
        """Нижня панель покрокового перегляду роботи алгоритмів (Пункт 10)."""
        step_frame = ttk.LabelFrame(
            parent,
            text="Покрокове виконання алгоритму (лавинна маршрутизація / передача пакетів)",
            padding=(8, 6),
        )
        step_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=(6, 0))

        ctrl_row = ttk.Frame(step_frame)
        ctrl_row.pack(fill=tk.X)

        self.btn_step_prev = ttk.Button(ctrl_row, text="◀ Назад", width=10)
        self.btn_step_prev.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_step_next = ttk.Button(ctrl_row, text="Вперед ▶", width=10)
        self.btn_step_next.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_step_play = ttk.Button(ctrl_row, text="▶ Авто", width=10)
        self.btn_step_play.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_step_reset = ttk.Button(ctrl_row, text="⏹ Скинути", width=10)
        self.btn_step_reset.pack(side=tk.LEFT, padx=(0, 12))

        self.lbl_step_counter = ttk.Label(
            ctrl_row,
            text="Крок: 0 / 0",
            font=("Segoe UI", 9, "bold"),
            foreground="#0F172A",
        )
        self.lbl_step_counter.pack(side=tk.LEFT)

        self.lbl_step_desc = ttk.Label(
            step_frame,
            text="Оберіть дію (пошук маршрутів або відправку повідомлення), щоб переглянути виконання покроково.",
            wraplength=880,
            foreground="#334155",
            font=("Segoe UI", 9),
        )
        self.lbl_step_desc.pack(fill=tk.X, pady=(5, 0))

    def _build_right_sidebar(self, parent: ttk.Frame) -> None:
        # 1. Зведення по топології та виділеному об'єкту
        info_frame = ttk.LabelFrame(parent, text="Параметри мережі та виділений об'єкт", padding=8)
        info_frame.pack(fill=tk.X, pady=(0, 6))

        self.lbl_net_stats = ttk.Label(
            info_frame,
            text="",
            justify=tk.LEFT,
            font=("Segoe UI", 9),
            foreground="#0F172A",
        )
        self.lbl_net_stats.pack(fill=tk.X)

        ttk.Separator(info_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=5)

        self.lbl_selected_info = ttk.Label(
            info_frame,
            text="Виділений об'єкт: не обрано (натисніть на вузол або канал на схемі).",
            justify=tk.LEFT,
            wraplength=365,
            font=("Segoe UI", 8),
            foreground="#334155",
        )
        self.lbl_selected_info.pack(fill=tk.X)

        # 2. Пошук найкоротших маршрутів від робочої станції (Пункт 11)
        disc_frame = ttk.LabelFrame(parent, text="Пошук маршрутів від станції (Метод заливки)", padding=8)
        disc_frame.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(disc_frame, text="Початкова станція:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.cb_discover_ws = ttk.Combobox(
            disc_frame,
            textvariable=self.var_discover_ws,
            state="readonly",
            width=22,
        )
        self.cb_discover_ws.grid(row=0, column=1, sticky=tk.E, pady=2)

        ttk.Label(disc_frame, text="Критерій анімації:").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(
            disc_frame,
            textvariable=self.var_discover_crit,
            values=["За вагою ліній", "За кількістю ділянок"],
            state="readonly",
            width=22,
        ).grid(row=1, column=1, sticky=tk.E, pady=2)

        self.btn_discover_routes = ttk.Button(
            disc_frame,
            text="Визначити маршрути до всіх станцій",
            style="Toolbar.TButton",
        )
        self.btn_discover_routes.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=(6, 0))
        disc_frame.columnconfigure(0, weight=1)

        # 3. Відправка повідомлення між станціями (Пункти 1, 8, 10)
        send_frame = ttk.LabelFrame(parent, text="Передача повідомлення між робочими станціями", padding=8)
        send_frame.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(send_frame, text="Відправник:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.cb_src_ws = ttk.Combobox(send_frame, textvariable=self.var_src_ws, state="readonly", width=22)
        self.cb_src_ws.grid(row=0, column=1, sticky=tk.E, pady=2)

        ttk.Label(send_frame, text="Отримувач:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.cb_dst_ws = ttk.Combobox(send_frame, textvariable=self.var_dst_ws, state="readonly", width=22)
        self.cb_dst_ws.grid(row=1, column=1, sticky=tk.E, pady=2)

        ttk.Label(send_frame, text="Режим передачі:").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(
            send_frame,
            textvariable=self.var_tx_mode,
            values=[TransmissionMode.VIRTUAL_CIRCUIT.value, TransmissionMode.DATAGRAM.value],
            state="readonly",
            width=22,
        ).grid(row=2, column=1, sticky=tk.E, pady=2)

        ttk.Label(send_frame, text="Критерій маршруту:").grid(row=3, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(
            send_frame,
            textvariable=self.var_tx_crit,
            values=["За вагою ліній", "За кількістю ділянок"],
            state="readonly",
            width=22,
        ).grid(row=3, column=1, sticky=tk.E, pady=2)

        # Компактна сітка розмірів повідомлення та пакетів
        sizes_grid = ttk.Frame(send_frame)
        sizes_grid.grid(row=4, column=0, columnspan=2, sticky=tk.EW, pady=(4, 2))

        ttk.Label(sizes_grid, text="Повід. (Б):").grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(sizes_grid, textvariable=self.var_msg_size, width=8).grid(row=0, column=1, padx=(3, 8))

        ttk.Label(sizes_grid, text="Пакет (Б):").grid(row=0, column=2, sticky=tk.W)
        ttk.Entry(sizes_grid, textvariable=self.var_pkt_size, width=8).grid(row=0, column=3, padx=(3, 0))

        ttk.Label(sizes_grid, text="Загол. (Б):").grid(row=1, column=0, sticky=tk.W, pady=(3, 0))
        ttk.Entry(sizes_grid, textvariable=self.var_header_size, width=8).grid(row=1, column=1, padx=(3, 8), pady=(3, 0))

        ttk.Label(sizes_grid, text="Служб. (Б):").grid(row=1, column=2, sticky=tk.W, pady=(3, 0))
        ttk.Entry(sizes_grid, textvariable=self.var_ctrl_size, width=8).grid(row=1, column=3, padx=(3, 0), pady=(3, 0))

        self.btn_send_message = ttk.Button(
            send_frame,
            text="Надіслати повідомлення",
            style="Accent.TButton",
        )
        self.btn_send_message.grid(row=5, column=0, columnspan=2, sticky=tk.EW, pady=(6, 0))
        send_frame.columnconfigure(0, weight=1)

        # 4. Генерація випадкового трафіку повідомлень (Пункт 9)
        rand_frame = ttk.LabelFrame(parent, text="Генератор випадкового трафіку повідомлень", padding=8)
        rand_frame.pack(fill=tk.X, pady=(0, 6))

        top_rand = ttk.Frame(rand_frame)
        top_rand.pack(fill=tk.X)
        ttk.Label(top_rand, text="Кількість:").pack(side=tk.LEFT)
        ttk.Entry(top_rand, textvariable=self.var_rand_count, width=5).pack(side=tk.LEFT, padx=(4, 8))
        ttk.Combobox(
            top_rand,
            textvariable=self.var_rand_mode,
            values=["Змішаний (ВК + Дейтаграми)", "Тільки віртуальний канал", "Тільки дейтаграмний"],
            state="readonly",
            width=23,
        ).pack(side=tk.RIGHT, fill=tk.X, expand=True)

        self.btn_gen_traffic = ttk.Button(
            rand_frame,
            text="Згенерувати та передати потік повідомлень",
            style="Toolbar.TButton",
        )
        self.btn_gen_traffic.pack(fill=tk.X, pady=(6, 0))

        # 5. Журнал результатів моделювання
        log_frame = ttk.LabelFrame(parent, text="Журнал результатів моделювання", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True)

        log_top = ttk.Frame(log_frame)
        log_top.pack(fill=tk.X, pady=(0, 3))
        self.btn_clear_log = ttk.Button(log_top, text="Очистити журнал", width=16)
        self.btn_clear_log.pack(side=tk.RIGHT)

        text_wrap = ttk.Frame(log_frame)
        text_wrap.pack(fill=tk.BOTH, expand=True)

        self.txt_log = tk.Text(
            text_wrap,
            wrap=tk.WORD,
            font=("Consolas", 8),
            bg="#0F172A",
            fg="#E2E8F0",
            padx=6,
            pady=6,
            state=tk.DISABLED,
        )
        scroll_log = ttk.Scrollbar(text_wrap, orient=tk.VERTICAL, command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=scroll_log.set)

        self.txt_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_log.pack(side=tk.RIGHT, fill=tk.Y)

    # -------------------------------------------------------------------------
    # Публічні методи оновлення стану інтерфейсу для Controller
    # -------------------------------------------------------------------------

    def refresh_workstation_lists(self) -> None:
        """Оновлює випадаючі списки активних робочих станцій на бічній панелі."""
        active_ws = self.topology.get_active_workstations()
        self._ws_label_to_id.clear()
        labels: List[str] = []

        for ws in active_ws:
            node = self.topology.nodes.get(ws.node_id)
            node_name = node.name if node else f"R{ws.node_id}"
            lbl = f"{ws.name} ({node_name}, {ws.ip_address})"
            self._ws_label_to_id[lbl] = ws.id
            labels.append(lbl)

        for cb in (self.cb_discover_ws, self.cb_src_ws, self.cb_dst_ws):
            cb["values"] = labels

        if labels:
            if self.var_discover_ws.get() not in self._ws_label_to_id:
                self.var_discover_ws.set(labels[0])
            if self.var_src_ws.get() not in self._ws_label_to_id:
                self.var_src_ws.set(labels[0])
            if self.var_dst_ws.get() not in self._ws_label_to_id:
                self.var_dst_ws.set(labels[-1] if len(labels) > 1 else labels[0])
        else:
            self.var_discover_ws.set("")
            self.var_src_ws.set("")
            self.var_dst_ws.set("")

    def get_selected_ws_id(self, var: tk.StringVar) -> Optional[int]:
        """Повертає ID робочої станції за поточним текстом у Combobox."""
        return self._ws_label_to_id.get(var.get())

    def update_network_summary(self) -> None:
        """Оновлює зведені статистичні параметри поточної топології мережі."""
        n_total = len(self.topology.nodes)
        n_active = sum(1 for n in self.topology.nodes.values() if n.is_active)
        m_total = len(self.topology.links)
        m_active = sum(1 for l in self.topology.links.values() if l.is_active)
        avg_k = self.topology.get_average_degree(only_active=False)
        ws_active = len(self.topology.get_active_workstations())
        conn_str = "Зв'язна" if self.topology.is_connected() else "Є ізольовані вузли!"

        self.lbl_net_stats.config(
            text=(
                f"Вузлів: {n_active}/{n_total} | Каналів: {m_active}/{m_total} | "
                f"Сер. ступінь k = {avg_k:.2f}\n"
                f"Активних робочих станцій: {ws_active} | Топологія: {conn_str}"
            )
        )

    def update_selected_object_info(self, obj_type: Optional[str], obj_id: Optional[int]) -> None:
        """Оновлює інформаційну картку виділеного вузла або каналу на бічній панелі."""
        if obj_type == "node" and obj_id in self.topology.nodes:
            node = self.topology.nodes[obj_id]
            deg = self.topology.get_node_degree(obj_id)
            self.lbl_selected_info.config(text=node.get_tooltip_info(degree=deg))
        elif obj_type == "link" and obj_id in self.topology.links:
            link = self.topology.links[obj_id]
            self.lbl_selected_info.config(text=link.get_tooltip_info())
        else:
            self.lbl_selected_info.config(
                text="Виділений об'єкт: не обрано (натисніть на вузол або канал на схемі)."
            )

    def highlight_interaction_button(self, mode: str) -> None:
        """Підсвічує активний режим курсора на верхній панелі."""
        mapping = {
            "select": self.btn_mode_select,
            "add_node": self.btn_mode_add_node,
            "add_link": self.btn_mode_add_link,
        }
        for m, btn in mapping.items():
            btn.configure(style="ActiveMode.TButton" if m == mode else "Toolbar.TButton")

    def update_step_display(self, current_idx: int, total_steps: int, description: str) -> None:
        """Оновлює лічильник та опис поточного кроку алгоритму."""
        self.lbl_step_counter.config(text=f"Крок: {current_idx} / {total_steps}")
        self.lbl_step_desc.config(text=description)

    def set_autoplay_button_state(self, is_playing: bool) -> None:
        """Змінює напис на кнопці автопрогравання кроків."""
        self.btn_step_play.config(text="⏸ Пауза" if is_playing else "▶ Авто")

    def append_log(self, message: str) -> None:
        """Додає новий запис до журналу результатів та прокручує вниз."""
        self.txt_log.config(state=tk.NORMAL)
        self.txt_log.insert(tk.END, message.strip() + "\n" + "-" * 48 + "\n")
        self.txt_log.see(tk.END)
        self.txt_log.config(state=tk.DISABLED)

    def clear_log_text(self) -> None:
        """Очищає текстовий віджет журналу."""
        self.txt_log.config(state=tk.NORMAL)
        self.txt_log.delete("1.0", tk.END)
        self.txt_log.config(state=tk.DISABLED)