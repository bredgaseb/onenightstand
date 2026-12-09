"""
Інтерактивне полотно візуалізації топології мережі передачі даних.
Забезпечує відображення вузлів, робочих станцій, каналів зв'язку, покрокової
анімації алгоритму заливки, виділення, перетягування елементів та спливаючих
підказок при наведенні/захопленні об'єкта мишею.
Відповідає пунктам вимог: 4, 5, 6, 7, 10.
"""

from __future__ import annotations

import math
import tkinter as tk
from typing import Callable, Dict, List, Optional, Tuple

from model.network_elements import ChannelMedium, DuplexType, Link, Node, Workstation
from model.routing_engine import SimulationStep
from model.topology_manager import TopologyManager


class TopologyCanvas(tk.Frame):
    """Віджет інтерактивного графа мережі передачі даних."""

    NODE_RADIUS: int = 18
    WS_WIDTH: int = 44
    WS_HEIGHT: int = 18
    LINK_HIT_TOLERANCE: float = 8.0

    # Палітра кольорів для 4 регіональних мереж
    REGION_PALETTE: Dict[int, Tuple[str, str]] = {
        1: ("#DBEAFE", "#1D4ED8"),  # Синій відтінок (Регіон 1)
        2: ("#CCFBF1", "#0F766E"),  # Бірюзовий відтінок (Регіон 2)
        3: ("#FEF3C7", "#B45309"),  # Бурштиновий відтінок (Регіон 3)
        4: ("#FCE7F3", "#BE185D"),  # Малиновий відтінок (Регіон 4)
    }

    def __init__(
        self,
        parent: tk.Widget,
        topology: TopologyManager,
        on_selection_changed: Optional[Callable[[Optional[str], Optional[int]], None]] = None,
        on_node_moved: Optional[Callable[[int, float, float], None]] = None,
        on_add_node_request: Optional[Callable[[float, float], None]] = None,
        on_add_link_request: Optional[Callable[[int, int], None]] = None,
        on_node_double_click: Optional[Callable[[int], None]] = None,
    ) -> None:
        super().__init__(parent, bg="#F8FAFC")
        self.topology = topology

        # Колбеки для передачі подій у Controller
        self.on_selection_changed = on_selection_changed
        self.on_node_moved = on_node_moved
        self.on_add_node_request = on_add_node_request
        self.on_add_link_request = on_add_link_request
        self.on_node_double_click = on_node_double_click

        # Стан взаємодії користувача з полотном
        self.interaction_mode: str = "select"  # "select", "add_node", "add_link"
        self.selected_type: Optional[str] = None  # "node" або "link"
        self.selected_id: Optional[int] = None
        self.pending_link_node_id: Optional[int] = None

        # Стан перетягування вузла мишею
        self._dragging_node_id: Optional[int] = None
        self._drag_offset_x: float = 0.0
        self._drag_offset_y: float = 0.0

        # Поточний кадр покрокової візуалізації алгоритму
        self.current_step: Optional[SimulationStep] = None

        # Створення полотна
        self.canvas = tk.Canvas(
            self,
            bg="#FFFFFF",
            highlightthickness=1,
            highlightbackground="#CBD5E1",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Нижня панель умовних позначень (легенда)
        self._build_legend()

        # Вбудована спливаюча підказка (не перехоплює фокус у IDLE/Tkinter)
        self.tooltip_label = tk.Label(
            self.canvas,
            text="",
            justify=tk.LEFT,
            bg="#1E293B",
            fg="#F8FAFC",
            font=("Segoe UI", 9),
            padx=9,
            pady=6,
            relief=tk.SOLID,
            borderwidth=1,
        )

        # Прив'язка подій миші
        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Leave>", lambda _e: self._hide_tooltip())
        self.canvas.bind("<Configure>", lambda _e: self.redraw())

    def _build_legend(self) -> None:
        """Формує компактну панель легенди під полотном графа."""
        legend = tk.Frame(self, bg="#F1F5F9", height=26)
        legend.pack(fill=tk.X, side=tk.BOTTOM)

        items = [
            ("● R1..R28 — Вузол", "#1D4ED8"),
            ("■ WS — Робоча станція", "#0F172A"),
            ("— Наземний канал (FD/HD)", "#475569"),
            ("- - Супутниковий канал", "#7C3AED"),
            ("— Вимкнений елемент", "#94A3B8"),
            ("➔ Хвиля заливки", "#EA580C"),
            ("— Знайдений маршрут", "#059669"),
        ]
        for text, color in items:
            lbl = tk.Label(
                legend,
                text=text,
                fg=color,
                bg="#F1F5F9",
                font=("Segoe UI", 8, "bold"),
                padx=8,
                pady=3,
            )
            lbl.pack(side=tk.LEFT)

    # -------------------------------------------------------------------------
    # Публічні методи керування станом полотна
    # -------------------------------------------------------------------------

    def set_interaction_mode(self, mode: str) -> None:
        """Встановлює режим курсора: 'select', 'add_node' або 'add_link'."""
        self.interaction_mode = mode
        self.pending_link_node_id = None
        cursor = "crosshair" if mode in ("add_node", "add_link") else "arrow"
        self.canvas.config(cursor=cursor)
        self.redraw()

    def set_selection(self, obj_type: Optional[str], obj_id: Optional[int]) -> None:
        """Програмно встановлює виділений вузол або канал."""
        self.selected_type = obj_type
        self.selected_id = obj_id
        self.redraw()
        if self.on_selection_changed:
            self.on_selection_changed(self.selected_type, self.selected_id)

    def set_simulation_step(self, step: Optional[SimulationStep]) -> None:
        """Встановлює поточний крок алгоритму для підсвічування на полотні."""
        self.current_step = step
        self.redraw()

    def clear_simulation_step(self) -> None:
        """Знімає підсвічування кроків алгоритму."""
        self.current_step = None
        self.redraw()

    # -------------------------------------------------------------------------
    # Відмальовування графа мережі
    # -------------------------------------------------------------------------

    def redraw(self) -> None:
        """Повністю перемальовує регіони, канали, вузли та робочі станції."""
        self.canvas.delete("all")

        self._draw_region_clusters()
        self._draw_links()
        self._draw_nodes_and_workstations()

    def _draw_region_clusters(self) -> None:
        """Малює фонові контури регіональних мереж для наочної структуризації."""
        region_nodes: Dict[int, List[Node]] = {}
        for node in self.topology.nodes.values():
            region_nodes.setdefault(node.region, []).append(node)

        for region, r_nodes in sorted(region_nodes.items()):
            if len(r_nodes) < 2:
                continue
            xs = [n.x for n in r_nodes]
            ys = [n.y for n in r_nodes]
            pad = 46.0
            x1, y1 = min(xs) - pad, min(ys) - pad - 10.0
            x2, y2 = max(xs) + pad, max(ys) + pad

            fill_col, border_col = self.REGION_PALETTE.get(
                ((region - 1) % 4) + 1, ("#F1F5F9", "#64748B")
            )
            self.canvas.create_rectangle(
                x1,
                y1,
                x2,
                y2,
                fill="#FAFCFF",
                outline=border_col,
                width=1,
                dash=(4, 4),
            )
            self.canvas.create_text(
                x1 + 8,
                y1 + 11,
                text=f"Регіональна мережа №{region}",
                anchor=tk.W,
                fill=border_col,
                font=("Segoe UI", 8, "bold"),
            )

    def _draw_links(self) -> None:
        """Малює всі канали зв'язку з урахуванням середовища, дуплексу, стану та анімації."""
        # Визначаємо множину ребер, що входять у підсвічений фінальний шлях
        highlighted_pairs: set[Tuple[int, int]] = set()
        active_wave_map: Dict[Tuple[int, int], Tuple[int, int, str]] = {}

        if self.current_step is not None:
            hp = self.current_step.highlighted_path
            for i in range(len(hp) - 1):
                pair = (min(hp[i], hp[i + 1]), max(hp[i], hp[i + 1]))
                highlighted_pairs.add(pair)

            for u, v, lbl in self.current_step.active_links:
                pair = (min(u, v), max(u, v))
                active_wave_map[pair] = (u, v, lbl)

        for link in self.topology.links.values():
            node_a = self.topology.nodes.get(link.node_a)
            node_b = self.topology.nodes.get(link.node_b)
            if not node_a or not node_b:
                continue

            pair = (min(link.node_a, link.node_b), max(link.node_a, link.node_b))
            is_selected = (self.selected_type == "link" and self.selected_id == link.id)
            is_path = pair in highlighted_pairs
            wave_info = active_wave_map.get(pair)
            effectively_active = link.is_active and node_a.is_active and node_b.is_active

            # Базовий стиль лінії
            color = "#475569"
            width = 2.0
            dash: Optional[Tuple[int, int]] = None

            if not effectively_active:
                color = "#CBD5E1"
                width = 1.5
                dash = (3, 3)
            elif link.medium == ChannelMedium.SATELLITE:
                color = "#7C3AED"
                width = 2.4
                dash = (8, 4)
            elif link.duplex == DuplexType.HALF_DUPLEX:
                color = "#B45309"
                width = 2.0

            if is_path:
                color = "#059669"
                width = 4.5
                dash = None
            elif wave_info is not None:
                color = "#EA580C"
                width = 3.5
                dash = None

            if is_selected:
                # Ореол виділення під лінією
                self.canvas.create_line(
                    node_a.x,
                    node_a.y,
                    node_b.x,
                    node_b.y,
                    fill="#38BDF8",
                    width=width + 5,
                )

            line_kwargs = {"fill": color, "width": width}
            if dash is not None:
                line_kwargs["dash"] = dash

            self.canvas.create_line(node_a.x, node_a.y, node_b.x, node_b.y, **line_kwargs)

            # Напрямлена стрілка поширення пакета під час покрокової анімації
            if wave_info is not None:
                u_id, v_id, wave_lbl = wave_info
                u_node = self.topology.nodes[u_id]
                v_node = self.topology.nodes[v_id]
                self._draw_directional_pulse(u_node, v_node, wave_lbl)

            # Мітка з вагою та характеристикою каналу посередині лінії
            mx = (node_a.x + node_b.x) / 2.0
            my = (node_a.y + node_b.y) / 2.0
            w_str = f"{int(link.weight)}" if link.weight.is_integer() else f"{link.weight:.1f}"
            tags = [w_str]
            if link.medium == ChannelMedium.SATELLITE:
                tags.append("SAT")
            if link.duplex == DuplexType.HALF_DUPLEX:
                tags.append("HD")
            if not link.is_active:
                tags.append("OFF")
            badge_text = "|".join(tags)

            # Прямокутна підкладка під міткою каналу для читабельності
            tw = len(badge_text) * 6 + 6
            self.canvas.create_rectangle(
                mx - tw / 2,
                my - 8,
                mx + tw / 2,
                my + 8,
                fill="#FFFFFF" if effectively_active else "#F8FAFC",
                outline=color,
                width=1,
            )
            self.canvas.create_text(
                mx,
                my,
                text=badge_text,
                fill=color if effectively_active else "#94A3B8",
                font=("Segoe UI", 8, "bold"),
            )

    def _draw_directional_pulse(self, u_node: Node, v_node: Node, label: str) -> None:
        """Малює стрілку напрямку передачі пакета вздовж активного ребра на поточному кроці."""
        dx = v_node.x - u_node.x
        dy = v_node.y - u_node.y
        dist = math.hypot(dx, dy)
        if dist < 2 * self.NODE_RADIUS + 8:
            return
        ux, uy = dx / dist, dy / dist
        start_x = u_node.x + ux * (self.NODE_RADIUS + 2)
        start_y = u_node.y + uy * (self.NODE_RADIUS + 2)
        end_x = v_node.x - ux * (self.NODE_RADIUS + 4)
        end_y = v_node.y - uy * (self.NODE_RADIUS + 4)

        self.canvas.create_line(
            start_x,
            start_y,
            end_x,
            end_y,
            fill="#EA580C",
            width=3,
            arrow=tk.LAST,
            arrowshape=(10, 12, 4),
        )
        # Невеликий підпис пакету зі зміщенням перпендикулярно ребру
        px = (start_x + end_x) / 2.0 - uy * 12
        py = (start_y + end_y) / 2.0 + ux * 12
        self.canvas.create_text(
            px,
            py,
            text=label,
            fill="#C2410C",
            font=("Segoe UI", 8, "bold"),
        )

    def _draw_nodes_and_workstations(self) -> None:
        """Малює всі комунікаційні вузли та приєднані до них робочі станції."""
        step_active_nodes = set(self.current_step.active_nodes) if self.current_step else set()
        step_path_nodes = set(self.current_step.highlighted_path) if self.current_step else set()

        for node in self.topology.nodes.values():
            # 1. Спочатку малюємо приєднану робочу станцію (якщо є)
            if node.workstation is not None:
                self._draw_workstation(node, node.workstation)

            # 2. Визначаємо кольори комунікаційного вузла
            is_selected = (self.selected_type == "node" and self.selected_id == node.id)
            is_pending_link = (self.pending_link_node_id == node.id)
            is_in_path = node.id in step_path_nodes
            is_wave_active = node.id in step_active_nodes

            if not node.is_active:
                fill_col = "#E2E8F0"
                outline_col = "#94A3B8"
                text_col = "#64748B"
            else:
                fill_col, outline_col = self.REGION_PALETTE.get(
                    ((node.region - 1) % 4) + 1, ("#E0F2FE", "#0369A1")
                )
                text_col = "#0F172A"

            if is_in_path:
                fill_col = "#A7F3D0"
                outline_col = "#059669"
            elif is_wave_active:
                fill_col = "#FED7AA"
                outline_col = "#EA580C"

            r = self.NODE_RADIUS

            # Зовнішнє кільце виділення або очікування з'єднання
            if is_selected or is_pending_link:
                ring_col = "#0284C7" if is_selected else "#F59E0B"
                self.canvas.create_oval(
                    node.x - r - 5,
                    node.y - r - 5,
                    node.x + r + 5,
                    node.y + r + 5,
                    outline=ring_col,
                    width=2.5,
                )

            # Основне коло маршрутизатора
            self.canvas.create_oval(
                node.x - r,
                node.y - r,
                node.x + r,
                node.y + r,
                fill=fill_col,
                outline=outline_col,
                width=2.2,
            )
            self.canvas.create_text(
                node.x,
                node.y,
                text=node.name,
                fill=text_col,
                font=("Segoe UI", 9, "bold"),
            )

            # Позначка вимкненого стану
            if not node.is_active:
                self.canvas.create_text(
                    node.x,
                    node.y + r + 9,
                    text="OFF",
                    fill="#EF4444",
                    font=("Segoe UI", 7, "bold"),
                )

    def _draw_workstation(self, node: Node, ws: Workstation) -> None:
        """Малює значок робочої станції поруч із її комунікаційним вузлом."""
        ws_x, ws_y = self._get_workstation_coords(node)
        hw = self.WS_WIDTH / 2.0
        hh = self.WS_HEIGHT / 2.0

        active = ws.is_active and node.is_active
        line_col = "#334155" if active else "#CBD5E1"
        box_fill = "#0F172A" if active else "#94A3B8"

        # Лінія підключення робочої станції до маршрутизатора
        self.canvas.create_line(node.x, node.y, ws_x, ws_y, fill=line_col, width=1.8)

        # Прямокутний значок терміналу робочої станції
        self.canvas.create_rectangle(
            ws_x - hw,
            ws_y - hh,
            ws_x + hw,
            ws_y + hh,
            fill=box_fill,
            outline="#FFFFFF",
            width=1,
        )
        self.canvas.create_text(
            ws_x,
            ws_y,
            text=ws.name,
            fill="#FFFFFF",
            font=("Segoe UI", 8, "bold"),
        )

    def _get_workstation_coords(self, node: Node) -> Tuple[float, float]:
        """Обчислює позицію значка робочої станції відносно вузла."""
        offset_y = -32.0 if node.y > 55.0 else 32.0
        return node.x, node.y + offset_y

    # -------------------------------------------------------------------------
    # Пошук об'єктів під курсором миші (Hit-Testing)
    # -------------------------------------------------------------------------

    def _find_node_at(self, x: float, y: float) -> Optional[Node]:
        """Повертає вузол, якщо координати (x, y) потрапляють у його коло."""
        for node in reversed(list(self.topology.nodes.values())):
            if math.hypot(x - node.x, y - node.y) <= self.NODE_RADIUS + 3:
                return node
        return None

    def _find_workstation_at(self, x: float, y: float) -> Optional[Workstation]:
        """Повертає робочу станцію, якщо курсор наведено на її значок."""
        hw = self.WS_WIDTH / 2.0 + 2
        hh = self.WS_HEIGHT / 2.0 + 2
        for node in self.topology.nodes.values():
            if node.workstation is None:
                continue
            wx, wy = self._get_workstation_coords(node)
            if abs(x - wx) <= hw and abs(y - wy) <= hh:
                return node.workstation
        return None

    def _find_link_at(self, x: float, y: float) -> Optional[Link]:
        """Повертає канал зв'язку, найближчий до точки (x, y) у межах допуску."""
        best_link: Optional[Link] = None
        best_dist = self.LINK_HIT_TOLERANCE

        for link in self.topology.links.values():
            na = self.topology.nodes.get(link.node_a)
            nb = self.topology.nodes.get(link.node_b)
            if not na or not nb:
                continue
            dist = self._point_to_segment_distance(x, y, na.x, na.y, nb.x, nb.y)
            if dist <= best_dist:
                best_dist = dist
                best_link = link
        return best_link

    @staticmethod
    def _point_to_segment_distance(
        px: float, py: float, x1: float, y1: float, x2: float, y2: float
    ) -> float:
        """Обчислює відстань від точки (px, py) до відрізка [(x1, y1), (x2, y2)]."""
        dx = x2 - x1
        dy = y2 - y1
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq == 0:
            return math.hypot(px - x1, py - y1)
        t = ((px - x1) * dx + (py - y1) * dy) / seg_len_sq
        t = max(0.0, min(1.0, t))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy
        return math.hypot(px - proj_x, py - proj_y)

    # -------------------------------------------------------------------------
    # Обробники подій миші та спливаючих підказок
    # -------------------------------------------------------------------------

    def _on_mouse_down(self, event: tk.Event) -> None:
        x, y = float(event.x), float(event.y)

        # Режим додавання нового вузла
        if self.interaction_mode == "add_node":
            if self.on_add_node_request:
                self.on_add_node_request(x, y)
            return

        # Режим додавання каналу між двома вузлами
        if self.interaction_mode == "add_link":
            clicked_node = self._find_node_at(x, y)
            if clicked_node is None:
                return
            if self.pending_link_node_id is None:
                self.pending_link_node_id = clicked_node.id
                self.set_selection("node", clicked_node.id)
            elif self.pending_link_node_id != clicked_node.id:
                first_id = self.pending_link_node_id
                self.pending_link_node_id = None
                if self.on_add_link_request:
                    self.on_add_link_request(first_id, clicked_node.id)
                self.redraw()
            return

        # Стандартний режим: виділення та захоплення об'єкта мишею
        ws = self._find_workstation_at(x, y)
        if ws is not None:
            self.set_selection("node", ws.node_id)
            self._show_tooltip(ws.get_tooltip_info(), x, y)
            return

        node = self._find_node_at(x, y)
        if node is not None:
            self.set_selection("node", node.id)
            self._dragging_node_id = node.id
            self._drag_offset_x = node.x - x
            self._drag_offset_y = node.y - y
            deg = self.topology.get_node_degree(node.id)
            self._show_tooltip(node.get_tooltip_info(degree=deg), x, y)
            return

        link = self._find_link_at(x, y)
        if link is not None:
            self.set_selection("link", link.id)
            self._show_tooltip(link.get_tooltip_info(), x, y)
            return

        # Клік по порожньому місцю знімає виділення
        self.set_selection(None, None)
        self._hide_tooltip()

    def _on_mouse_drag(self, event: tk.Event) -> None:
        if self._dragging_node_id is None:
            return

        w = max(100, self.canvas.winfo_width())
        h = max(100, self.canvas.winfo_height())
        new_x = max(28.0, min(float(w - 28), float(event.x) + self._drag_offset_x))
        new_y = max(38.0, min(float(h - 28), float(event.y) + self._drag_offset_y))

        self.topology.move_node(self._dragging_node_id, round(new_x, 1), round(new_y, 1))
        self.redraw()

        # Під час захоплення і перетягування вузла мишею оновлюємо інформаційну підказку
        node = self.topology.nodes.get(self._dragging_node_id)
        if node is not None:
            deg = self.topology.get_node_degree(node.id)
            self._show_tooltip(node.get_tooltip_info(degree=deg), float(event.x), float(event.y))

    def _on_mouse_up(self, _event: tk.Event) -> None:
        if self._dragging_node_id is not None:
            moved_id = self._dragging_node_id
            self._dragging_node_id = None
            node = self.topology.nodes.get(moved_id)
            if node and self.on_node_moved:
                self.on_node_moved(moved_id, node.x, node.y)

    def _on_double_click(self, event: tk.Event) -> None:
        x, y = float(event.x), float(event.y)
        node = self._find_node_at(x, y)
        if node is None:
            ws = self._find_workstation_at(x, y)
            if ws is not None:
                node = self.topology.nodes.get(ws.node_id)
        if node is not None and self.on_node_double_click:
            self.on_node_double_click(node.id)

    def _on_mouse_move(self, event: tk.Event) -> None:
        if self._dragging_node_id is not None:
            return
        x, y = float(event.x), float(event.y)

        ws = self._find_workstation_at(x, y)
        if ws is not None:
            self._show_tooltip(ws.get_tooltip_info(), x, y)
            return

        node = self._find_node_at(x, y)
        if node is not None:
            deg = self.topology.get_node_degree(node.id)
            self._show_tooltip(node.get_tooltip_info(degree=deg), x, y)
            return

        link = self._find_link_at(x, y)
        if link is not None:
            self._show_tooltip(link.get_tooltip_info(), x, y)
            return

        self._hide_tooltip()

    def _show_tooltip(self, text: str, cursor_x: float, cursor_y: float) -> None:
        """Відображає інформаційну картку об'єкта біля курсора без виходу за межі полотна."""
        self.tooltip_label.config(text=text)
        self.tooltip_label.update_idletasks()

        cw = max(200, self.canvas.winfo_width())
        ch = max(200, self.canvas.winfo_height())
        tw = self.tooltip_label.winfo_reqwidth()
        th = self.tooltip_label.winfo_reqheight()

        px = int(cursor_x + 16)
        py = int(cursor_y + 16)
        if px + tw > cw - 8:
            px = max(8, int(cursor_x - tw - 14))
        if py + th > ch - 8:
            py = max(8, int(cursor_y - th - 14))

        self.tooltip_label.place(x=px, y=py)
        self.tooltip_label.lift()

    def _hide_tooltip(self) -> None:
        """Приховує спливаючу підказку."""
        self.tooltip_label.place_forget()