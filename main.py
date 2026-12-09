"""
Точка входу програми моделювання маршрутизації в мережі передачі даних (КП з КМ, Варіант 11).
Запускається у середовищі IDLE Python 3.11 (Run -> Run Module або F5).
"""

from __future__ import annotations

import os
import sys
import tkinter as tk

import matplotlib.pyplot as plt

# Гарантуємо, що коренева директорія проєкту присутня у sys.path при запуску з IDLE
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from controller.app_controller import AppController
from model.experiments import ExperimentRunner
from model.routing_engine import RoutingEngine
from model.topology_manager import TopologyManager
from model.traffic_simulator import TrafficSimulator
from view.main_window import MainWindow


def main() -> None:
    """Ініціалізує компоненти архітектури MVC та запускає головне вікно застосунку."""
    root = tk.Tk()

    # 1. Ініціалізація шару Model
    topology = TopologyManager()
    routing_engine = RoutingEngine(topology)
    simulator = TrafficSimulator(topology, routing_engine)
    experiment_runner = ExperimentRunner(topology, routing_engine, simulator)

    # 2. Ініціалізація шару View
    view = MainWindow(root, topology)

    # 3. Ініціалізація шару Controller
    controller = AppController(
        root=root,
        topology=topology,
        routing_engine=routing_engine,
        simulator=simulator,
        experiment_runner=experiment_runner,
        view=view,
    )

    def on_closing() -> None:
        controller.shutdown()
        plt.close("all")
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()