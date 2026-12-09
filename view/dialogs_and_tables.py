"""
Діалогові вікна параметрів топології, додавання елементів, перегляду таблиць
відстаней і маршрутизації у комунікаційних вузлах та розрахунку граничної
інтенсивності запитів (Завдання 5).
Відповідає пунктам вимог: 3, 4, 8, 11, 14.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, List, Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from model.experiments import ExperimentRunner, QueueingIntensityResult
from model.network_elements import ChannelMedium, DuplexType, RoutingEntry, TransmissionMode
from model.routing_engine import RoutingEngine
from model.topology_manager import TopologyManager


# =============================================================================
# 1. Діалог генерації випадкової топології мережі за політиками (Пункт 3)
# =============================================================================

class RandomTopologyDialog(tk.Toplevel):
    """Модальне вікно налаштування параметрів випадкової генерації графа мережі."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent)
        self.title("Генерація випадкової топології мережі")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.result: Optional[Dict[str, Any]] = None
        self._build_ui()
        self._center_window()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=14)
        container.pack(fill=tk.BOTH, expand=True)

        # --- Блок 1: Загальна структура мережі ---
        struct_frame = ttk.LabelFrame(container, text="Структура та зв'язність мережі", padding=10)
        struct_frame.pack(fill=tk.X, pady=(0, 8))

        self.var_nodes = tk.StringVar(value="28")
        self.var_degree = tk.StringVar(value="2.5")
        self.var_regions = tk.StringVar(value="4")
        self.var_satellites = tk.StringVar(value="2")
        self.var_ws_step = tk.StringVar(value="4")

        rows_struct = [
            ("Кількість комунікаційних вузлів (n):", self.var_nodes),
            ("Середній ступінь мережі (k):", self.var_degree),
            ("Кількість регіональних мереж:", self.var_regions),
            ("Кількість супутникових каналів:", self.var_satellites),
            ("Крок підключення робочих станцій (i = 2, 3 або 4):", self.var_ws_step),
        ]
        for r_idx, (label_text, var) in enumerate(rows_struct):
            ttk.Label(struct_frame, text=label_text).grid(row=r_idx, column=0, sticky=tk.W, pady=3)
            ttk.Entry(struct_frame, textvariable=var, width=14).grid(
                row=r_idx, column=1, sticky=tk.E, padx=(12, 0), pady=3
            )
        struct_frame.columnconfigure(0, weight=1)

        # --- Блок 2: Політика вибору ваги каналів ---
        w_frame = ttk.LabelFrame(container, text="Політика ваг каналів зв'язку", padding=10)
        w_frame.pack(fill=tk.X, pady=(0, 8))

        self.var_w_policy = tk.StringVar(value="constant_set")
        self.var_w_set = tk.StringVar(value="1, 2, 3, 5, 7, 8, 12, 15, 21, 26")
        self.var_w_min = tk.StringVar(value="1")
        self.var_w_max = tk.StringVar(value="26")

        ttk.Radiobutton(
            w_frame,
            text="Константне значення із заданої множини:",
            variable=self.var_w_policy,
            value="constant_set",
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W)
        ttk.Entry(w_frame, textvariable=self.var_w_set, width=36).grid(
            row=1, column=0, columnspan=2, sticky=tk.EW, pady=(2, 6)
        )

        ttk.Radiobutton(
            w_frame,
            text="Випадковий вибір у заданих межах (мін / макс):",
            variable=self.var_w_policy,
            value="random_range",
        ).grid(row=2, column=0, columnspan=2, sticky=tk.W)
        range_w = ttk.Frame(w_frame)
        range_w.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(2, 0))
        ttk.Label(range_w, text="Мін:").pack(side=tk.LEFT)
        ttk.Entry(range_w, textvariable=self.var_w_min, width=8).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(range_w, text="Макс:").pack(side=tk.LEFT)
        ttk.Entry(range_w, textvariable=self.var_w_max, width=8).pack(side=tk.LEFT, padx=(4, 0))

        # --- Блок 3: Політика вибору буферів каналів і вузлів ---
        b_frame = ttk.LabelFrame(container, text="Політика ємності буферів (пакетів)", padding=10)
        b_frame.pack(fill=tk.X, pady=(0, 8))

        self.var_b_policy = tk.StringVar(value="constant_set")
        self.var_b_set = tk.StringVar(value="16, 24, 32, 48, 64")
        self.var_b_min = tk.StringVar(value="16")
        self.var_b_max = tk.StringVar(value="64")

        ttk.Radiobutton(
            b_frame,
            text="Константне значення із заданої множини:",
            variable=self.var_b_policy,
            value="constant_set",
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W)
        ttk.Entry(b_frame, textvariable=self.var_b_set, width=36).grid(
            row=1, column=0, columnspan=2, sticky=tk.EW, pady=(2, 6)
        )

        ttk.Radiobutton(
            b_frame,
            text="Випадковий вибір у заданих межах (мін / макс):",
            variable=self.var_b_policy,
            value="random_range",
        ).grid(row=2, column=0, columnspan=2, sticky=tk.W)
        range_b = ttk.Frame(b_frame)
        range_b.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(2, 0))
        ttk.Label(range_b, text="Мін:").pack(side=tk.LEFT)
        ttk.Entry(range_b, textvariable=self.var_b_min, width=8).pack(side=tk.LEFT, padx=(4, 12))
        ttk.Label(range_b, text="Макс:").pack(side=tk.LEFT)
        ttk.Entry(range_b, textvariable=self.var_b_max, width=8).pack(side=tk.LEFT, padx=(4, 0))

        # --- Блок 4: Дуплексність та рівень бітових помилок BER ---
        phys_frame = ttk.LabelFrame(container, text="Фізичні параметри каналів", padding=10)
        phys_frame.pack(fill=tk.X, pady=(0, 10))

        self.var_duplex = tk.StringVar(value="Змішаний (FD + HD)")
        self.var_ber_terr = tk.StringVar(value="1e-6")
        self.var_ber_sat = tk.StringVar(value="1.5e-5")

        ttk.Label(phys_frame, text="Тип каналів за дуплексністю:").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(
            phys_frame,
            textvariable=self.var_duplex,
            values=["Змішаний (FD + HD)", "Тільки повний дуплекс", "Тільки напівдуплекс"],
            state="readonly",
            width=22,
        ).grid(row=0, column=1, sticky=tk.E, pady=2)

        ttk.Label(phys_frame, text="BER наземних каналів:").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Entry(phys_frame, textvariable=self.var_ber_terr, width=14).grid(row=1, column=1, sticky=tk.E, pady=2)

        ttk.Label(phys_frame, text="BER супутникових каналів:").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Entry(phys_frame, textvariable=self.var_ber_sat, width=14).grid(row=2, column=1, sticky=tk.E, pady=2)
        phys_frame.columnconfigure(0, weight=1)

        # Кнопки підтвердження
        btn_row = ttk.Frame(container)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="Скасувати", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Згенерувати мережу", command=self._on_submit).pack(side=tk.RIGHT)

    def _on_submit(self) -> None:
        try:
            num_nodes = int(self.var_nodes.get().strip())
            target_degree = float(self.var_degree.get().strip().replace(",", "."))
            num_regions = int(self.var_regions.get().strip())
            sat_count = int(self.var_satellites.get().strip())
            ws_step = int(self.var_ws_step.get().strip())

            w_set = [
                float(x.strip())
                for x in self.var_w_set.get().split(",")
                if x.strip()
            ]
            w_min = float(self.var_w_min.get().strip())
            w_max = float(self.var_w_max.get().strip())

            b_set = [
                int(x.strip())
                for x in self.var_b_set.get().split(",")
                if x.strip()
            ]
            b_min = int(self.var_b_min.get().strip())
            b_max = int(self.var_b_max.get().strip())

            ber_terr = float(self.var_ber_terr.get().strip())
            ber_sat = float(self.var_ber_sat.get().strip())

            if num_nodes < 4 or num_nodes > 120:
                raise ValueError("Кількість вузлів має бути в межах від 4 до 120.")
            if target_degree < 1.0 or target_degree > num_nodes - 1:
                raise ValueError("Некоректний середній ступінь мережі.")
            if self.var_w_policy.get() == "constant_set" and not w_set:
                raise ValueError("Множина ваг каналів не може бути порожньою.")
            if self.var_b_policy.get() == "constant_set" and not b_set:
                raise ValueError("Множина значень буфера не може бути порожньою.")

            dup_text = self.var_duplex.get()
            if "повний" in dup_text:
                duplex_mode = "full"
            elif "напівдуплекс" in dup_text:
                duplex_mode = "half"
            else:
                duplex_mode = "mixed"

            self.result = {
                "num_nodes": num_nodes,
                "target_degree": target_degree,
                "num_regions": num_regions,
                "satellite_count": sat_count,
                "weight_policy": self.var_w_policy.get(),
                "weight_min": w_min,
                "weight_max": w_max,
                "weight_set": w_set,
                "buffer_policy": self.var_b_policy.get(),
                "buffer_min": b_min,
                "buffer_max": b_max,
                "buffer_set": b_set,
                "duplex_mode": duplex_mode,
                "ber_terrestrial": ber_terr,
                "ber_satellite": ber_sat,
                "ws_step": ws_step,
            }
            self.destroy()
        except ValueError as exc:
            messagebox.showerror("Помилка вхідних даних", str(exc), parent=self)

    def _center_window(self) -> None:
        self.update_idletasks()
        pw = self.master.winfo_width()
        ph = self.master.winfo_height()
        px = self.master.winfo_rootx()
        py = self.master.winfo_rooty()
        w = self.winfo_width()
        h = self.winfo_height()
        self.geometry(f"+{px + (pw - w) // 2}+{py + (ph - h) // 2}")


# =============================================================================
# 2. Діалоги ручного створення вузла та каналу зв'язку (Пункт 4)
# =============================================================================

class AddNodeDialog(tk.Toplevel):
    """Діалог задання параметрів нового комунікаційного вузла при ручному створенні."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent)
        self.title("Додавання комунікаційного вузла")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.result: Optional[Dict[str, Any]] = None
        self._build_ui()
        self._center_window()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        self.var_region = tk.StringVar(value="1")
        self.var_buffer = tk.StringVar(value="64")
        self.var_attach_ws = tk.BooleanVar(value=True)

        ttk.Label(frame, text="Номер регіональної мережі:").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            frame,
            textvariable=self.var_region,
            values=["1", "2", "3", "4", "5", "6"],
            width=10,
        ).grid(row=0, column=1, sticky=tk.E, padx=(10, 0), pady=4)

        ttk.Label(frame, text="Ємність буфера вузла (пакетів):").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Entry(frame, textvariable=self.var_buffer, width=12).grid(
            row=1, column=1, sticky=tk.E, padx=(10, 0), pady=4
        )

        ttk.Checkbutton(
            frame,
            text="Підключити робочу станцію до вузла",
            variable=self.var_attach_ws,
        ).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=(6, 10))

        btns = ttk.Frame(frame)
        btns.grid(row=3, column=0, columnspan=2, sticky=tk.EW)
        ttk.Button(btns, text="Скасувати", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Створити вузол", command=self._on_submit).pack(side=tk.RIGHT)

    def _on_submit(self) -> None:
        try:
            region = int(self.var_region.get().strip())
            buf = int(self.var_buffer.get().strip())
            if region < 1 or buf < 1:
                raise ValueError("Номер регіону та буфер мають бути додатними цілими числами.")
            self.result = {
                "region": region,
                "buffer_capacity": buf,
                "attach_workstation": self.var_attach_ws.get(),
            }
            self.destroy()
        except ValueError as exc:
            messagebox.showerror("Помилка", str(exc), parent=self)

    def _center_window(self) -> None:
        self.update_idletasks()
        px, py = self.master.winfo_rootx(), self.master.winfo_rooty()
        pw, ph = self.master.winfo_width(), self.master.winfo_height()
        self.geometry(f"+{px + (pw - self.winfo_width()) // 2}+{py + (ph - self.winfo_height()) // 2}")


class AddLinkDialog(tk.Toplevel):
    """Діалог задання параметрів нового каналу зв'язку між двома вузлами."""

    def __init__(self, parent: tk.Widget, node_a_name: str, node_b_name: str) -> None:
        super().__init__(parent)
        self.title(f"Новий канал: {node_a_name} ↔ {node_b_name}")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.node_a_name = node_a_name
        self.node_b_name = node_b_name
        self.result: Optional[Dict[str, Any]] = None

        self._build_ui()
        self._center_window()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text=f"З'єднання вузлів: {self.node_a_name} ↔ {self.node_b_name}",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 8))

        self.var_weight = tk.StringVar(value="5")
        self.var_buffer = tk.StringVar(value="32")
        self.var_duplex = tk.StringVar(value=DuplexType.FULL_DUPLEX.value)
        self.var_medium = tk.StringVar(value=ChannelMedium.TERRESTRIAL.value)
        self.var_ber = tk.StringVar(value="1e-6")

        ttk.Label(frame, text="Вага лінії зв'язку:").grid(row=1, column=0, sticky=tk.W, pady=3)
        ttk.Combobox(
            frame,
            textvariable=self.var_weight,
            values=["1", "2", "3", "5", "7", "8", "12", "15", "21", "26"],
            width=16,
        ).grid(row=1, column=1, sticky=tk.E, padx=(10, 0), pady=3)

        ttk.Label(frame, text="Ємність буфера каналу (пакетів):").grid(row=2, column=0, sticky=tk.W, pady=3)
        ttk.Entry(frame, textvariable=self.var_buffer, width=18).grid(
            row=2, column=1, sticky=tk.E, padx=(10, 0), pady=3
        )

        ttk.Label(frame, text="Тип передачі (дуплексність):").grid(row=3, column=0, sticky=tk.W, pady=3)
        ttk.Combobox(
            frame,
            textvariable=self.var_duplex,
            values=[DuplexType.FULL_DUPLEX.value, DuplexType.HALF_DUPLEX.value],
            state="readonly",
            width=16,
        ).grid(row=3, column=1, sticky=tk.E, padx=(10, 0), pady=3)

        ttk.Label(frame, text="Середовище передачі:").grid(row=4, column=0, sticky=tk.W, pady=3)
        medium_cb = ttk.Combobox(
            frame,
            textvariable=self.var_medium,
            values=[ChannelMedium.TERRESTRIAL.value, ChannelMedium.SATELLITE.value],
            state="readonly",
            width=16,
        )
        medium_cb.grid(row=4, column=1, sticky=tk.E, padx=(10, 0), pady=3)
        medium_cb.bind("<<ComboboxSelected>>", self._on_medium_changed)

        ttk.Label(frame, text="Імовірність бітової помилки (BER):").grid(row=5, column=0, sticky=tk.W, pady=3)
        ttk.Entry(frame, textvariable=self.var_ber, width=18).grid(
            row=5, column=1, sticky=tk.E, padx=(10, 0), pady=3
        )

        btns = ttk.Frame(frame)
        btns.grid(row=6, column=0, columnspan=2, sticky=tk.EW, pady=(12, 0))
        ttk.Button(btns, text="Скасувати", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Створити канал", command=self._on_submit).pack(side=tk.RIGHT)

    def _on_medium_changed(self, _event: tk.Event) -> None:
        if self.var_medium.get() == ChannelMedium.SATELLITE.value:
            self.var_weight.set("21")
            self.var_ber.set("1.5e-5")
        else:
            self.var_weight.set("5")
            self.var_ber.set("1e-6")

    def _on_submit(self) -> None:
        try:
            w = float(self.var_weight.get().strip().replace(",", "."))
            buf = int(self.var_buffer.get().strip())
            ber = float(self.var_ber.get().strip())
            if w <= 0 or buf < 1 or ber < 0 or ber >= 1:
                raise ValueError("Перевірте коректність ваги (>0), буфера (>=1) та BER (0..1).")

            duplex = (
                DuplexType.HALF_DUPLEX
                if self.var_duplex.get() == DuplexType.HALF_DUPLEX.value
                else DuplexType.FULL_DUPLEX
            )
            medium = (
                ChannelMedium.SATELLITE
                if self.var_medium.get() == ChannelMedium.SATELLITE.value
                else ChannelMedium.TERRESTRIAL
            )
            self.result = {
                "weight": w,
                "buffer_capacity": buf,
                "duplex": duplex,
                "medium": medium,
                "ber": ber,
            }
            self.destroy()
        except ValueError as exc:
            messagebox.showerror("Помилка параметрів каналу", str(exc), parent=self)

    def _center_window(self) -> None:
        self.update_idletasks()
        px, py = self.master.winfo_rootx(), self.master.winfo_rooty()
        pw, ph = self.master.winfo_width(), self.master.winfo_height()
        self.geometry(f"+{px + (pw - self.winfo_width()) // 2}+{py + (ph - self.winfo_height()) // 2}")


# =============================================================================
# 3. Вікно таблиць відстаней та маршрутів у комунікаційному вузлі (Пункт 11)
# =============================================================================

class NodeRoutingTablesDialog(tk.Toplevel):
    """
    Відображає таблиці відстаней та маршрутів за вагою ліній і за кількістю
    транзитних ділянок для кожного комунікаційного вузла мережі.
    """

    def __init__(
        self,
        parent: tk.Widget,
        topology: TopologyManager,
        routing_engine: RoutingEngine,
        initial_node_id: Optional[int] = None,
    ) -> None:
        super().__init__(parent)
        self.title("Таблиці відстаней та маршрутизації комунікаційних вузлів")
        self.geometry("860x520")
        self.transient(parent)

        self.topology = topology
        self.routing_engine = routing_engine

        # Актуалізуємо маршрутні таблиці у всіх вузлах мережі
        self.routing_engine.compute_all_routing_tables()

        self._node_map: Dict[str, int] = {}
        self._build_ui(initial_node_id)

    def _build_ui(self, initial_node_id: Optional[int]) -> None:
        top_bar = ttk.Frame(self, padding=10)
        top_bar.pack(fill=tk.X)

        ttk.Label(
            top_bar,
            text="Комунікаційний вузол:",
            font=("Segoe UI", 10, "bold"),
        ).pack(side=tk.LEFT)

        node_labels: List[str] = []
        selected_label = ""
        for nid in sorted(self.topology.nodes.keys()):
            node = self.topology.nodes[nid]
            ws_tag = f" [{node.workstation.name}]" if node.workstation else ""
            state_tag = "" if node.is_active else " (ВИМКНЕНО)"
            lbl = f"{node.name} (Регіон {node.region}){ws_tag}{state_tag}"
            node_labels.append(lbl)
            self._node_map[lbl] = nid
            if initial_node_id == nid:
                selected_label = lbl

        if not selected_label and node_labels:
            selected_label = node_labels[0]

        self.var_node = tk.StringVar(value=selected_label)
        cb = ttk.Combobox(
            top_bar,
            textvariable=self.var_node,
            values=node_labels,
            state="readonly",
            width=36,
        )
        cb.pack(side=tk.LEFT, padx=(8, 14))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._populate_tables())

        self.lbl_summary = ttk.Label(top_bar, text="", foreground="#334155")
        self.lbl_summary.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Вкладки для двох критеріїв оптимізації маршрутів
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        tab_weight = ttk.Frame(notebook, padding=6)
        tab_hops = ttk.Frame(notebook, padding=6)
        notebook.add(tab_weight, text="1. Таблиця відстаней і маршрутів за вагою ліній")
        notebook.add(tab_hops, text="2. Таблиця відстаней і маршрутів за кількістю транзитних ділянок")

        self.tree_weight = self._create_tree(
            tab_weight,
            dist_col_title="Відстань (вага)",
            alt_col_title="Транзитних ділянок",
        )
        self.tree_hops = self._create_tree(
            tab_hops,
            dist_col_title="Відстань (ділянок)",
            alt_col_title="Сумарна вага",
        )

        self._populate_tables()

    @staticmethod
    def _create_tree(parent: ttk.Frame, dist_col_title: str, alt_col_title: str) -> ttk.Treeview:
        columns = ("target", "ws", "dist", "next_hop", "out_link", "alt", "path")
        tree = ttk.Treeview(parent, columns=columns, show="headings", height=16)

        headings = {
            "target": ("Вузол призначення", 120),
            "ws": ("Робоча станція", 110),
            "dist": (dist_col_title, 125),
            "next_hop": ("Наступний вузол", 120),
            "out_link": ("Вихідний канал", 110),
            "alt": (alt_col_title, 125),
            "path": ("Повний маршрут", 220),
        }
        for col, (title, width) in headings.items():
            tree.heading(col, text=title)
            tree.column(col, width=width, anchor=tk.CENTER if col != "path" else tk.W)

        scroll_y = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll_y.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        return tree

    def _populate_tables(self) -> None:
        for tree in (self.tree_weight, self.tree_hops):
            for item in tree.get_children():
                tree.delete(item)

        nid = self._node_map.get(self.var_node.get())
        if nid is None:
            return
        node = self.topology.nodes.get(nid)
        if node is None:
            return

        deg = self.topology.get_node_degree(nid)
        self.lbl_summary.config(
            text=(
                f"Ступінь вузла: {deg} | Буфер: {node.buffer_used}/{node.buffer_capacity} пак. | "
                f"Статус: {'Активний' if node.is_active else 'Вимкнений'}"
            )
        )

        for target_id in sorted(self.topology.nodes.keys()):
            target_node = self.topology.nodes[target_id]
            ws_name = target_node.workstation.name if target_node.workstation else "—"

            # Заповнення таблиці за вагою ліній
            entry_w: Optional[RoutingEntry] = node.routing_table_weight.get(target_id)
            if entry_w is not None:
                nh = f"R{entry_w.next_hop_id}" if entry_w.next_hop_id else "Локальний"
                ol = f"L{entry_w.out_link_id}" if entry_w.out_link_id else "—"
                path_str = " -> ".join(f"R{x}" for x in entry_w.path)
                self.tree_weight.insert(
                    "",
                    tk.END,
                    values=(
                        target_node.name,
                        ws_name,
                        f"{entry_w.total_weight:.1f}",
                        nh,
                        ol,
                        entry_w.hop_count,
                        path_str,
                    ),
                )
            else:
                self.tree_weight.insert(
                    "",
                    tk.END,
                    values=(target_node.name, ws_name, "∞", "Недосяжний", "—", "—", "—"),
                )

            # Заповнення таблиці за кількістю транзитних ділянок
            entry_h: Optional[RoutingEntry] = node.routing_table_hops.get(target_id)
            if entry_h is not None:
                nh = f"R{entry_h.next_hop_id}" if entry_h.next_hop_id else "Локальний"
                ol = f"L{entry_h.out_link_id}" if entry_h.out_link_id else "—"
                path_str = " -> ".join(f"R{x}" for x in entry_h.path)
                self.tree_hops.insert(
                    "",
                    tk.END,
                    values=(
                        target_node.name,
                        ws_name,
                        entry_h.hop_count,
                        nh,
                        ol,
                        f"{entry_h.total_weight:.1f}",
                        path_str,
                    ),
                )
            else:
                self.tree_hops.insert(
                    "",
                    tk.END,
                    values=(target_node.name, ws_name, "∞", "Недосяжний", "—", "—", "—"),
                )


# =============================================================================
# 4. Вікно розрахунку граничної інтенсивності запитів — Завдання 5 (Пункт 14)
# =============================================================================

class QueueingIntensityDialog(tk.Toplevel):
    """
    Розраховує середню інтенсивність запитів на передачу повідомлень від кінцевих вузлів,
    при якій час очікування обслуговування не перевищує заданий поріг T.
    """

    def __init__(self, parent: tk.Widget, experiment_runner: ExperimentRunner) -> None:
        super().__init__(parent)
        self.title("Завдання 5: Розрахунок допустимої інтенсивності запитів")
        self.geometry("760x560")
        self.transient(parent)

        self.runner = experiment_runner
        self._fig: Optional[Figure] = None
        self._canvas_agg: Optional[FigureCanvasTkAgg] = None

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()
        self._calculate()

    def _build_ui(self) -> None:
        top = ttk.LabelFrame(self, text="Параметри системи обслуговування та запитів", padding=10)
        top.pack(fill=tk.X, padx=10, pady=(10, 6))

        self.var_target_t = tk.StringVar(value="25.0")
        self.var_msg_size = tk.StringVar(value="4096")
        self.var_pkt_size = tk.StringVar(value="512")
        self.var_mode = tk.StringVar(value=TransmissionMode.VIRTUAL_CIRCUIT.value)

        ttk.Label(top, text="Макс. допустимий час очікування T (мс):").grid(row=0, column=0, sticky=tk.W, pady=3)
        ttk.Entry(top, textvariable=self.var_target_t, width=12).grid(row=0, column=1, padx=(6, 18), pady=3)

        ttk.Label(top, text="Середній розмір повідомлення (Б):").grid(row=0, column=2, sticky=tk.W, pady=3)
        ttk.Entry(top, textvariable=self.var_msg_size, width=12).grid(row=0, column=3, padx=(6, 0), pady=3)

        ttk.Label(top, text="Розмір інформаційного пакета (Б):").grid(row=1, column=0, sticky=tk.W, pady=3)
        ttk.Entry(top, textvariable=self.var_pkt_size, width=12).grid(row=1, column=1, padx=(6, 18), pady=3)

        ttk.Label(top, text="Режим передачі:").grid(row=1, column=2, sticky=tk.W, pady=3)
        ttk.Combobox(
            top,
            textvariable=self.var_mode,
            values=[TransmissionMode.VIRTUAL_CIRCUIT.value, TransmissionMode.DATAGRAM.value],
            state="readonly",
            width=18,
        ).grid(row=1, column=3, padx=(6, 0), pady=3)

        ttk.Button(top, text="Розрахувати інтенсивність", command=self._calculate).grid(
            row=2, column=0, columnspan=4, sticky=tk.E, pady=(8, 0)
        )

        # Блок виведення числових результатів
        res_frame = ttk.LabelFrame(self, text="Результати розрахунку (модель СМО M/M/1)", padding=10)
        res_frame.pack(fill=tk.X, padx=10, pady=6)

        self.lbl_results = ttk.Label(
            res_frame,
            text="",
            justify=tk.LEFT,
            font=("Segoe UI", 10),
        )
        self.lbl_results.pack(fill=tk.X)

        # Контейнер для графіка Matplotlib W_q(lambda)
        self.plot_frame = ttk.Frame(self)
        self.plot_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

    def _calculate(self) -> None:
        try:
            target_t = float(self.var_target_t.get().strip().replace(",", "."))
            msg_size = int(self.var_msg_size.get().strip())
            pkt_size = int(self.var_pkt_size.get().strip())
            if target_t <= 0 or msg_size <= 0 or pkt_size <= 32:
                raise ValueError("Введіть коректні додатні значення параметрів.")

            mode = (
                TransmissionMode.DATAGRAM
                if self.var_mode.get() == TransmissionMode.DATAGRAM.value
                else TransmissionMode.VIRTUAL_CIRCUIT
            )
            res: QueueingIntensityResult = self.runner.calculate_max_request_intensity(
                target_wait_ms=target_t,
                message_size=msg_size,
                packet_size=pkt_size,
                mode=mode,
            )

            self.lbl_results.config(
                text=(
                    f"• Середній час обслуговування одного повідомлення в мережі (t_s): {res.mean_service_ms:.2f} мс\n"
                    f"• Пропускна інтенсивність обслуговування мережі (μ = 1 / t_s): {res.service_rate_mu_per_sec:.2f} запитів/с\n"
                    f"• Максимальна сумарна інтенсивність запитів у мережі (λ_max): {res.max_total_lambda_per_sec:.3f} запитів/с\n"
                    f"• Гранична середня інтенсивність запитів від ОДНОГО кінцевого вузла "
                    f"(при {res.active_workstations_count} активних станціях): "
                    f"λ_вуз = {res.max_node_lambda_per_sec:.4f} запитів/с ({res.max_node_lambda_per_sec * 60:.2f} запитів/хв)"
                )
            )
            self._render_plot(res)
        except ValueError as exc:
            messagebox.showerror("Помилка вхідних даних", str(exc), parent=self)

    def _render_plot(self, res: QueueingIntensityResult) -> None:
        if self._canvas_agg is not None:
            self._canvas_agg.get_tk_widget().destroy()
        if self._fig is not None:
            import matplotlib.pyplot as plt
            plt.close(self._fig)

        self._fig = Figure(figsize=(7.0, 3.2), dpi=100)
        ax = self._fig.add_subplot(111)

        ax.plot(
            res.lambda_grid_per_sec,
            res.wait_time_grid_ms,
            color="#1D4ED8",
            linewidth=2.2,
            label="Середній час очікування W_q(λ)",
        )
        ax.axhline(
            y=res.target_wait_ms,
            color="#DC2626",
            linestyle="--",
            linewidth=1.5,
            label=f"Заданий поріг T = {res.target_wait_ms:.1f} мс",
        )
        ax.scatter(
            [res.max_total_lambda_per_sec],
            [res.target_wait_ms],
            color="#059669",
            zorder=5,
            s=55,
            label=f"λ_max = {res.max_total_lambda_per_sec:.3f} зап./с",
        )

        # Обмежуємо верхню межу осі Y для наочності біля порогу T
        y_cap = max(res.target_wait_ms * 3.0, res.mean_service_ms * 2.0)
        ax.set_ylim(0, y_cap)
        ax.set_xlabel("Сумарна інтенсивність запитів λ, запитів/с", fontsize=9)
        ax.set_ylabel("Середній час очікування W_q, мс", fontsize=9)
        ax.set_title("Залежність часу очікування обслуговування від інтенсивності запитів", fontsize=10)
        ax.grid(True, linestyle=":", alpha=0.65)
        ax.legend(loc="upper left", fontsize=8)
        self._fig.tight_layout()

        self._canvas_agg = FigureCanvasTkAgg(self._fig, master=self.plot_frame)
        self._canvas_agg.draw()
        self._canvas_agg.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _on_close(self) -> None:
        if self._fig is not None:
            import matplotlib.pyplot as plt
            plt.close(self._fig)
        self.destroy()