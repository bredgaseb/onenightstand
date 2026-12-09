"""
Вікно графічного та табличного представлення результатів досліджень.
Відображає зведену таблицю 14 експериментів, серію графіків порівняння режимів
віртуального каналу та дейтаграмного режиму, вплив BER, визначення оптимального
розміру пакета та експорт даних у CSV і PNG для пояснювальної записки.
Відповідає пунктам вимог: 12, 13.
"""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from model.experiments import ExperimentSuiteReport


class ChartsWindow(tk.Toplevel):
    """Вікно результатів серії тестів, порівняльних графіків та аналітичних висновків."""

    def __init__(self, parent: tk.Widget, report: ExperimentSuiteReport) -> None:
        super().__init__(parent)
        self.title("Результати експериментальних досліджень (Завдання 3, 4, 5)")
        self.geometry("1160x760")
        self.minsize(960, 640)
        self.transient(parent)

        self.report = report
        self._figures: List[Figure] = []
        self._canvases: List[FigureCanvasTkAgg] = []

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_ui()

    def _build_ui(self) -> None:
        # Верхня панель дій (експорт для звіту)
        toolbar = ttk.Frame(self, padding=(10, 8))
        toolbar.pack(fill=tk.X)

        ttk.Label(
            toolbar,
            text="Комплексне дослідження режимів маршрутизації та передачі пакетів",
            font=("Segoe UI", 11, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Button(
            toolbar,
            text="Зберегти всі графіки (PNG)",
            command=self._export_all_png,
        ).pack(side=tk.RIGHT, padx=(6, 0))

        ttk.Button(
            toolbar,
            text="Експортувати таблицю тестів (CSV)",
            command=self._export_csv,
        ).pack(side=tk.RIGHT, padx=(6, 0))

        # Основні вкладки результатів
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        tab_table = ttk.Frame(self.notebook, padding=8)
        tab_pkt = ttk.Frame(self.notebook, padding=6)
        tab_msg = ttk.Frame(self.notebook, padding=6)
        tab_ber = ttk.Frame(self.notebook, padding=6)

        self.notebook.add(tab_table, text="1. Зведена таблиця тестів (14) та висновки")
        self.notebook.add(tab_pkt, text="2. Залежність від розміру пакета L_пак")
        self.notebook.add(tab_msg, text="3. Залежність від розміру повідомлення M_пов")
        self.notebook.add(tab_ber, text="4. Вплив помилок BER та Завдання 5")

        self._build_table_and_summary_tab(tab_table)
        self._build_packet_sweep_charts(tab_pkt)
        self._build_message_sweep_charts(tab_msg)
        self._build_ber_and_queueing_charts(tab_ber)

    # -------------------------------------------------------------------------
    # Вкладка 1: Таблиця 14 експериментів + блок ключових висновків
    # -------------------------------------------------------------------------

    def _build_table_and_summary_tab(self, parent: ttk.Frame) -> None:
        table_container = ttk.Frame(parent)
        table_container.pack(fill=tk.BOTH, expand=True)

        columns = (
            "id", "desc", "pair", "mode", "crit", "msg_b", "pkt_b", "ber",
            "info_p", "ctrl_p", "retry", "info_tr", "ctrl_tr", "tot_tr", "time_ms", "w_h"
        )
        tree = ttk.Treeview(table_container, columns=columns, show="headings", height=14)

        col_specs = {
            "id": ("№", 36),
            "desc": ("Сценарій тесту", 230),
            "pair": ("Маршрут станцій", 105),
            "mode": ("Режим", 125),
            "crit": ("Критерій", 90),
            "msg_b": ("Повід., Б", 72),
            "pkt_b": ("Пакет, Б", 68),
            "ber": ("BER", 68),
            "info_p": ("Інф. пак.", 66),
            "ctrl_p": ("Служб. пак.", 76),
            "retry": ("Повторів", 65),
            "info_tr": ("Інф. трафік, Б", 95),
            "ctrl_tr": ("Служб. трафік, Б", 105),
            "tot_tr": ("Заг. трафік, Б", 98),
            "time_ms": ("Час, мс", 75),
            "w_h": ("Вага / Діл.", 78),
        }

        for col, (title, width) in col_specs.items():
            tree.heading(col, text=title)
            anchor = tk.W if col in ("desc", "mode") else tk.CENTER
            tree.column(col, width=width, anchor=anchor, minwidth=40)

        for rec in self.report.test_records:
            tree.insert(
                "",
                tk.END,
                values=(
                    rec.test_id,
                    rec.description,
                    f"{rec.src_ws_name} → {rec.dst_ws_name}",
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
                    f"{rec.delivery_time_ms:.2f}",
                    f"{rec.route_weight:.0f} / {rec.route_hops}",
                ),
            )

        scroll_y = ttk.Scrollbar(table_container, orient=tk.VERTICAL, command=tree.yview)
        scroll_x = ttk.Scrollbar(table_container, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        table_container.rowconfigure(0, weight=1)
        table_container.columnconfigure(0, weight=1)

        # Нижня панель узагальнених аналітичних результатів
        summary_frame = ttk.LabelFrame(
            parent,
            text="Аналітичні висновки за результатами серії досліджень (Завдання 3, 4, 5)",
            padding=10,
        )
        summary_frame.pack(fill=tk.X, pady=(8, 0))

        lines: List[str] = []
        if self.report.distant_stations is not None:
            ds = self.report.distant_stations
            lines.append(
                f"1. Найбільш територіально віддалені робочі станції: {ds.src_ws_name} ({ds.src_node_name}) ↔ "
                f"{ds.dst_ws_name} ({ds.dst_node_name}) | Вага маршруту: {ds.route_weight:.1f}, транзитних ділянок: {ds.route_hops}. "
                f"Затримка доставки: ВК = {ds.vc_time_ms:.2f} мс (служб. трафік {ds.vc_control_traffic} Б), "
                f"Дейтаграмний режим = {ds.dg_time_ms:.2f} мс (служб. трафік {ds.dg_control_traffic} Б)."
            )

        if self.report.optimal_packet is not None:
            lines.append(f"2. Оптимальний розмір пакета: {self.report.optimal_packet.justification}")

        if self.report.packet_justification:
            lines.append(f"3. Обґрунтування форматів пакетів: {self.report.packet_justification}")

        if self.report.queueing_result is not None:
            qr = self.report.queueing_result
            lines.append(
                f"4. Завдання 5 (інтенсивність запитів при часі очікування T ≤ {qr.target_wait_ms:.1f} мс): "
                f"середній час обслуговування t_s = {qr.mean_service_ms:.2f} мс, гранична сумарна інтенсивність "
                f"λ_max = {qr.max_total_lambda_per_sec:.3f} зап./с, допустима середня інтенсивність від одного "
                f"кінцевого вузла (станції) λ_вуз = {qr.max_node_lambda_per_sec:.4f} зап./с."
            )

        summary_text = tk.Text(
            summary_frame,
            height=7,
            wrap=tk.WORD,
            font=("Segoe UI", 9),
            bg="#F8FAFC",
            fg="#0F172A",
            relief=tk.FLAT,
            padx=6,
            pady=4,
        )
        summary_text.insert("1.0", "\n".join(lines))
        summary_text.config(state=tk.DISABLED)
        summary_text.pack(fill=tk.X)

    # -------------------------------------------------------------------------
    # Вкладка 2: Графіки залежностей від розміру пакета L_пак
    # -------------------------------------------------------------------------

    def _build_packet_sweep_charts(self, parent: ttk.Frame) -> None:
        sweep = self.report.packet_size_sweep
        if not sweep:
            return

        sizes = [p.packet_size_bytes for p in sweep]
        x_idx = np.arange(len(sizes))

        fig = Figure(figsize=(10.8, 6.4), dpi=100)
        axes = fig.subplots(2, 2)

        # 1) Час доставки від розміру пакета
        ax1 = axes[0, 0]
        ax1.plot(sizes, [p.vc_time_ms for p in sweep], "o-", color="#059669", lw=2, label="Віртуальний канал")
        ax1.plot(sizes, [p.dg_time_ms for p in sweep], "s--", color="#EA580C", lw=2, label="Дейтаграмний режим")
        ax1.set_title("Час доставки повідомлення від розміру пакета", fontsize=10, fontweight="bold")
        ax1.set_xlabel("Розмір інформаційного пакета L_пак, Б", fontsize=9)
        ax1.set_ylabel("Час доставки, мс", fontsize=9)
        ax1.grid(True, linestyle=":", alpha=0.65)
        ax1.legend(fontsize=8)

        # 2) Залежність службового трафіку від розміру інформаційного пакета
        ax2 = axes[0, 1]
        ax2.plot(sizes, [p.vc_control_traffic / 1024.0 for p in sweep], "o-", color="#1D4ED8", lw=2, label="Віртуальний канал")
        ax2.plot(sizes, [p.dg_control_traffic / 1024.0 for p in sweep], "s--", color="#DC2626", lw=2, label="Дейтаграмний режим")
        ax2.set_title("Службовий трафік від розміру інформаційного пакета", fontsize=10, fontweight="bold")
        ax2.set_xlabel("Розмір інформаційного пакета L_пак, Б", fontsize=9)
        ax2.set_ylabel("Службовий трафік, КБ", fontsize=9)
        ax2.grid(True, linestyle=":", alpha=0.65)
        ax2.legend(fontsize=8)

        # 3) Кількість інформаційних та службових пакетів
        ax3 = axes[1, 0]
        w = 0.28
        ax3.bar(x_idx - w, [p.vc_info_packets for p in sweep], width=w, color="#10B981", label="Інф. пакети (фрагменти)")
        ax3.bar(x_idx, [p.vc_control_packets for p in sweep], width=w, color="#3B82F6", label="Служб. пакети (ВК)")
        ax3.bar(x_idx + w, [p.dg_control_packets for p in sweep], width=w, color="#F97316", label="Служб. пакети (Дейтагр.)")
        ax3.set_xticks(x_idx)
        ax3.set_xticklabels([str(s) for s in sizes], fontsize=8)
        ax3.set_title("Кількість інформаційних та службових пакетів", fontsize=10, fontweight="bold")
        ax3.set_xlabel("Розмір інформаційного пакета L_пак, Б", fontsize=9)
        ax3.set_ylabel("Кількість пакетів, шт.", fontsize=9)
        ax3.grid(True, axis="y", linestyle=":", alpha=0.65)
        ax3.legend(fontsize=8)

        # 4) Загальний обсяг трафіку в мережі (КБ)
        ax4 = axes[1, 1]
        ax4.plot(sizes, [p.vc_total_traffic / 1024.0 for p in sweep], "o-", color="#0F766E", lw=2, label="Заг. трафік (ВК)")
        ax4.plot(sizes, [p.dg_total_traffic / 1024.0 for p in sweep], "s--", color="#9333EA", lw=2, label="Заг. трафік (Дейтагр.)")
        ax4.set_title("Загальний мережевий трафік від розміру пакета", fontsize=10, fontweight="bold")
        ax4.set_xlabel("Розмір інформаційного пакета L_пак, Б", fontsize=9)
        ax4.set_ylabel("Загальний трафік, КБ", fontsize=9)
        ax4.grid(True, linestyle=":", alpha=0.65)
        ax4.legend(fontsize=8)

        fig.tight_layout()
        self._embed_figure(fig, parent)

    # -------------------------------------------------------------------------
    # Вкладка 3: Графіки залежностей від розміру повідомлення M_пов
    # -------------------------------------------------------------------------

    def _build_message_sweep_charts(self, parent: ttk.Frame) -> None:
        sweep = self.report.message_size_sweep
        if not sweep:
            return

        msg_kb = [p.message_size_bytes / 1024.0 for p in sweep]

        fig = Figure(figsize=(10.8, 6.4), dpi=100)
        axes = fig.subplots(2, 2)

        # 1) Час доставки повідомлень різного розміру
        ax1 = axes[0, 0]
        ax1.plot(msg_kb, [p.vc_time_ms for p in sweep], "o-", color="#059669", lw=2, label="Віртуальний канал")
        ax1.plot(msg_kb, [p.dg_time_ms for p in sweep], "s--", color="#EA580C", lw=2, label="Дейтаграмний режим")
        ax1.set_title("Час доставки від обсягу повідомлення", fontsize=10, fontweight="bold")
        ax1.set_xlabel("Розмір повідомлення M_пов, КБ", fontsize=9)
        ax1.set_ylabel("Час доставки, мс", fontsize=9)
        ax1.grid(True, linestyle=":", alpha=0.65)
        ax1.legend(fontsize=8)

        # 2) Загальний трафік (КБ) від обсягу повідомлення
        ax2 = axes[0, 1]
        ax2.plot(msg_kb, [p.vc_total_traffic / 1024.0 for p in sweep], "o-", color="#1D4ED8", lw=2, label="Віртуальний канал")
        ax2.plot(msg_kb, [p.dg_total_traffic / 1024.0 for p in sweep], "s--", color="#DC2626", lw=2, label="Дейтаграмний режим")
        ax2.set_title("Загальний трафік (інф. + служб.) від розміру повідомлення", fontsize=10, fontweight="bold")
        ax2.set_xlabel("Розмір повідомлення M_пов, КБ", fontsize=9)
        ax2.set_ylabel("Загальний трафік, КБ", fontsize=9)
        ax2.grid(True, linestyle=":", alpha=0.65)
        ax2.legend(fontsize=8)

        # 3) Службовий трафік (КБ) від обсягу повідомлення
        ax3 = axes[1, 0]
        ax3.plot(msg_kb, [p.vc_control_traffic / 1024.0 for p in sweep], "o-", color="#0F766E", lw=2, label="Служб. трафік (ВК)")
        ax3.plot(msg_kb, [p.dg_control_traffic / 1024.0 for p in sweep], "s--", color="#B45309", lw=2, label="Служб. трафік (Дейтагр.)")
        ax3.set_title("Обсяг службового трафіку від розміру повідомлення", fontsize=10, fontweight="bold")
        ax3.set_xlabel("Розмір повідомлення M_пов, КБ", fontsize=9)
        ax3.set_ylabel("Службовий трафік, КБ", fontsize=9)
        ax3.grid(True, linestyle=":", alpha=0.65)
        ax3.legend(fontsize=8)

        # 4) Кількість управляючих пакетів при різному розмірі повідомлення
        ax4 = axes[1, 1]
        ax4.plot(msg_kb, [p.vc_control_packets for p in sweep], "o-", color="#2563EB", lw=2, label="Управляючі пакети (ВК)")
        ax4.plot(msg_kb, [p.dg_control_packets for p in sweep], "s--", color="#E11D48", lw=2, label="Управляючі пакети (Дейтагр.)")
        ax4.plot(msg_kb, [p.vc_info_packets for p in sweep], "^:", color="#059669", lw=1.8, label="Інформаційні пакети")
        ax4.set_title("Кількість інформаційних і управляючих пакетів", fontsize=10, fontweight="bold")
        ax4.set_xlabel("Розмір повідомлення M_пов, КБ", fontsize=9)
        ax4.set_ylabel("Кількість пакетів, шт.", fontsize=9)
        ax4.grid(True, linestyle=":", alpha=0.65)
        ax4.legend(fontsize=8)

        fig.tight_layout()
        self._embed_figure(fig, parent)

    # -------------------------------------------------------------------------
    # Вкладка 4: Вплив імовірності помилок BER + Завдання 5
    # -------------------------------------------------------------------------

    def _build_ber_and_queueing_charts(self, parent: ttk.Frame) -> None:
        ber_sweep = self.report.ber_sweep
        if not ber_sweep:
            return

        bers = [p.ber for p in ber_sweep]

        fig = Figure(figsize=(10.8, 6.4), dpi=100)
        axes = fig.subplots(2, 2)

        # 1) Вплив BER на розмір службового трафіку
        ax1 = axes[0, 0]
        ax1.plot(bers, [p.vc_control_traffic / 1024.0 for p in ber_sweep], "o-", color="#1D4ED8", lw=2, label="Віртуальний канал")
        ax1.plot(bers, [p.dg_control_traffic / 1024.0 for p in ber_sweep], "s--", color="#DC2626", lw=2, label="Дейтаграмний режим")
        ax1.set_xscale("log")
        ax1.set_title("Вплив імовірності помилок BER на службовий трафік", fontsize=10, fontweight="bold")
        ax1.set_xlabel("Коефіцієнт бітових помилок BER (лог. шкала)", fontsize=9)
        ax1.set_ylabel("Службовий трафік, КБ", fontsize=9)
        ax1.grid(True, which="both", linestyle=":", alpha=0.65)
        ax1.legend(fontsize=8)

        # 2) Вплив BER на час доставки повідомлення
        ax2 = axes[0, 1]
        ax2.plot(bers, [p.vc_time_ms for p in ber_sweep], "o-", color="#059669", lw=2, label="Віртуальний канал")
        ax2.plot(bers, [p.dg_time_ms for p in ber_sweep], "s--", color="#EA580C", lw=2, label="Дейтаграмний режим")
        ax2.set_xscale("log")
        ax2.set_title("Вплив імовірності помилок BER на час доставки", fontsize=10, fontweight="bold")
        ax2.set_xlabel("Коефіцієнт бітових помилок BER (лог. шкала)", fontsize=9)
        ax2.set_ylabel("Час доставки, мс", fontsize=9)
        ax2.grid(True, which="both", linestyle=":", alpha=0.65)
        ax2.legend(fontsize=8)

        # 3) Кількість повторних передач через спотворення пакетів
        ax3 = axes[1, 0]
        ax3.plot(bers, [p.vc_retransmissions for p in ber_sweep], "o-", color="#0F766E", lw=2, label="Повтори (ВК)")
        ax3.plot(bers, [p.dg_retransmissions for p in ber_sweep], "s--", color="#9333EA", lw=2, label="Повтори (Дейтагр.)")
        ax3.set_xscale("log")
        ax3.set_title("Кількість повторних передач пакетів при рості BER", fontsize=10, fontweight="bold")
        ax3.set_xlabel("Коефіцієнт бітових помилок BER (лог. шкала)", fontsize=9)
        ax3.set_ylabel("Кількість повторних передач, шт.", fontsize=9)
        ax3.grid(True, which="both", linestyle=":", alpha=0.65)
        ax3.legend(fontsize=8)

        # 4) Завдання 5: залежність часу очікування від інтенсивності запитів
        ax4 = axes[1, 1]
        qr = self.report.queueing_result
        if qr is not None and qr.lambda_grid_per_sec:
            ax4.plot(qr.lambda_grid_per_sec, qr.wait_time_grid_ms, color="#1D4ED8", lw=2, label="Час очікування W_q(λ)")
            ax4.axhline(y=qr.target_wait_ms, color="#DC2626", linestyle="--", lw=1.4, label=f"Поріг T = {qr.target_wait_ms:.1f} мс")
            ax4.scatter([qr.max_total_lambda_per_sec], [qr.target_wait_ms], color="#059669", zorder=5, s=50,
                        label=f"λ_max = {qr.max_total_lambda_per_sec:.3f} зап./с")
            y_cap = max(qr.target_wait_ms * 3.0, qr.mean_service_ms * 2.0)
            ax4.set_ylim(0, y_cap)
            ax4.set_title("Завдання 5: час очікування від інтенсивності запитів", fontsize=10, fontweight="bold")
            ax4.set_xlabel("Сумарна інтенсивність запитів λ, запитів/с", fontsize=9)
            ax4.set_ylabel("Середній час очікування W_q, мс", fontsize=9)
            ax4.grid(True, linestyle=":", alpha=0.65)
            ax4.legend(fontsize=8)

        fig.tight_layout()
        self._embed_figure(fig, parent)

    def _embed_figure(self, fig: Figure, parent: ttk.Frame) -> None:
        self._figures.append(fig)
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        self._canvases.append(canvas)

    # -------------------------------------------------------------------------
    # Експорт у CSV та PNG
    # -------------------------------------------------------------------------

    def _export_csv(self) -> None:
        filepath = filedialog.asksaveasfilename(
            parent=self,
            title="Зберегти таблицю результатів експериментів у CSV",
            defaultextension=".csv",
            filetypes=[("CSV файли (*.csv)", "*.csv"), ("Усі файли", "*.*")],
            initialfile="results_variant11_tests.csv",
        )
        if not filepath:
            return
        try:
            self.report.export_tests_to_csv(filepath)
            messagebox.showinfo(
                "Експорт завершено",
                f"Таблицю результатів успішно збережено:\n{filepath}",
                parent=self,
            )
        except OSError as exc:
            messagebox.showerror("Помилка збереження", str(exc), parent=self)

    def _export_all_png(self) -> None:
        folder = filedialog.askdirectory(
            parent=self,
            title="Оберіть папку для збереження графіків дослідження (PNG)",
        )
        if not folder:
            return
        names = [
            "chart_1_packet_size_dependencies.png",
            "chart_2_message_size_dependencies.png",
            "chart_3_ber_and_queueing_dependencies.png",
        ]
        try:
            saved_paths: List[str] = []
            for idx, fig in enumerate(self._figures):
                fname = names[idx] if idx < len(names) else f"chart_{idx + 1}.png"
                full_path = os.path.join(folder, fname)
                fig.savefig(full_path, dpi=200, bbox_inches="tight")
                saved_paths.append(full_path)

            messagebox.showinfo(
                "Графіки збережено",
                "Усі графіки збережено у високій роздільній здатності (200 DPI):\n"
                + "\n".join(saved_paths),
                parent=self,
            )
        except OSError as exc:
            messagebox.showerror("Помилка збереження", str(exc), parent=self)

    def _on_close(self) -> None:
        for fig in self._figures:
            plt.close(fig)
        self._figures.clear()
        self.destroy()