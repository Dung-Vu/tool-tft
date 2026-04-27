"""Desktop launcher for the TFT bot."""

from __future__ import annotations

import json
import os
import queue
import re
import subprocess
import sys
import threading
from collections.abc import Iterable
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except ModuleNotFoundError:
    tk = None
    messagebox = None
    ttk = None

import config


COMP_DIR = "comps"
BUY_RULES_PATH = os.path.join(COMP_DIR, "buy_rules.json")
BOT_SCRIPT = "main.py"
PROCESS_EXIT_MARKER = "__PROCESS_EXIT__"


def normalize_champion_entries(raw_text: str, known_champions: Iterable[str] | None = None) -> tuple[list[str], list[str]]:
    known_lookup = {
        config.normalize_champion_name(champion_name).lower(): config.normalize_champion_name(champion_name)
        for champion_name in (known_champions or [])
    }
    champions: list[str] = []
    unknown: list[str] = []

    def add_champion(raw_name: str) -> bool:
        champion_name = config.normalize_champion_name(raw_name)
        if not champion_name:
            return True
        if known_lookup:
            canonical_name = known_lookup.get(champion_name.lower())
            if canonical_name is None:
                return False
            champion_name = canonical_name
        if champion_name not in champions:
            champions.append(champion_name)
        return True

    for raw_entry in re.split(r"[,;\n|]+", raw_text):
        raw_entry = raw_entry.strip()
        if not raw_entry:
            continue

        if add_champion(raw_entry):
            continue

        words = raw_entry.split()
        if len(words) <= 1:
            unknown.append(raw_entry)
            continue

        index = 0
        while index < len(words):
            matched = False
            for end in range(len(words), index, -1):
                candidate = " ".join(words[index:end])
                if add_champion(candidate):
                    index = end
                    matched = True
                    break
            if not matched:
                unknown.append(words[index])
                index += 1

    return champions, unknown


_TkBase = tk.Tk if tk is not None else object


class BotLauncherUI(_TkBase):
    def __init__(self) -> None:
        if tk is None:
            raise RuntimeError("tkinter is required to run launcher_ui.py")
        super().__init__()
        self.title("TFT Bot V5 - Dieu Khien")
        self.geometry("1200x700")
        self.minsize(1024, 600)

        self.process: subprocess.Popen | None = None
        self.output_queue: queue.Queue[str] = queue.Queue()

        self.all_champions = sorted(
            config.CHAMPION_COSTS.keys(),
            key=lambda name: (config.CHAMPION_COSTS.get(name, 9), name),
        )

        self.status_var = tk.StringVar(value="Trang thai: San sang")
        self.dry_run_var = tk.BooleanVar(value=False)
        self.mode_var = tk.StringVar(value="replace")
        self.auto_positioning_var = tk.BooleanVar(value=True)
        self.shop_ocr_only_var = tk.BooleanVar(value=False)
        self.full_monitor_capture_var = tk.BooleanVar(value=True)
        self.search_var = tk.StringVar()
        self.quick_targets_var = tk.StringVar()

        self._build_layout()
        self._load_buy_rules_file()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(120, self._drain_output_queue)

    def _build_layout(self) -> None:
        root = ttk.Frame(self, padding=4)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=2)
        root.rowconfigure(3, weight=2)

        control = ttk.LabelFrame(root, text="Dieu Khien Bot", padding=6)
        control.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        control.columnconfigure(1, weight=1)

        ttk.Checkbutton(
            control,
            text="Dry-run (khong gui input that)",
            variable=self.dry_run_var,
        ).grid(row=0, column=0, sticky="w")

        ttk.Checkbutton(
            control,
            text="Auto Positioning (bot se tu xep doi hinh)",
            variable=self.auto_positioning_var,
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))
        ttk.Checkbutton(
            control,
            text="OCR-only shop (dung khi template bi sai)",
            variable=self.shop_ocr_only_var,
        ).grid(row=0, column=1, sticky="w", padx=(12, 0))
        ttk.Checkbutton(
            control,
            text="Full monitor capture (khuyen nghi)",
            variable=self.full_monitor_capture_var,
        ).grid(row=1, column=1, sticky="w", padx=(12, 0), pady=(2, 0))

        button_bar = ttk.Frame(control)
        button_bar.grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(button_bar, text="Start", command=self.start_bot).pack(side="left", padx=(0, 2))
        ttk.Button(button_bar, text="Stop", command=self.stop_bot).pack(side="left", padx=2)
        ttk.Button(button_bar, text="Luu danh sach", command=self.save_buy_rules_file).pack(side="left", padx=2)

        ttk.Label(control, textvariable=self.status_var).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))

        buy_rules = ttk.LabelFrame(root, text="Danh Sach Auto-Buy", padding=6)
        buy_rules.grid(row=1, column=0, sticky="nsew", pady=(0, 4))
        buy_rules.columnconfigure(0, weight=1)
        buy_rules.columnconfigure(1, weight=0)
        buy_rules.columnconfigure(2, weight=1)
        buy_rules.rowconfigure(0, weight=1)

        available_frame = ttk.Frame(buy_rules)
        available_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        available_frame.columnconfigure(0, weight=1)
        available_frame.rowconfigure(2, weight=1)
        ttk.Label(available_frame, text="Tuong co the mua").grid(row=0, column=0, sticky="w")
        search_entry = ttk.Entry(available_frame, textvariable=self.search_var)
        search_entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 4))
        search_entry.bind("<KeyRelease>", lambda _event: self.refresh_available_list())

        self.available_listbox = tk.Listbox(
            available_frame,
            selectmode="extended",
            exportselection=False,
            height=12,
            font=("Segoe UI", 9),
        )
        self.available_listbox.grid(row=2, column=0, sticky="nsew")
        self.available_listbox.bind("<Double-Button-1>", lambda _event: self.add_selected_to_auto_buy())
        self.available_listbox.bind("<Return>", lambda _event: self.add_selected_to_auto_buy())
        available_scroll = ttk.Scrollbar(available_frame, orient="vertical", command=self.available_listbox.yview)
        available_scroll.grid(row=2, column=1, sticky="ns")
        self.available_listbox.config(yscrollcommand=available_scroll.set)

        controls_frame = ttk.Frame(buy_rules)
        controls_frame.grid(row=0, column=1, sticky="ns")
        ttk.Button(controls_frame, text="Them >", command=self.add_selected_to_auto_buy).pack(fill="x")
        ttk.Button(controls_frame, text="< Xoa", command=self.remove_selected_from_auto_buy).pack(fill="x", pady=(2, 0))
        ttk.Button(controls_frame, text="Xoa het", command=self.clear_auto_buy).pack(fill="x", pady=(2, 0))
        ttk.Separator(controls_frame, orient="horizontal").pack(fill="x", pady=(6, 6))
        ttk.Button(controls_frame, text="Len", command=lambda: self.move_auto_buy_selection(-1)).pack(fill="x")
        ttk.Button(controls_frame, text="Xuong", command=lambda: self.move_auto_buy_selection(1)).pack(fill="x", pady=(2, 0))

        auto_buy_frame = ttk.Frame(buy_rules)
        auto_buy_frame.grid(row=0, column=2, sticky="nsew")
        auto_buy_frame.columnconfigure(0, weight=1)
        auto_buy_frame.rowconfigure(1, weight=1)
        ttk.Label(auto_buy_frame, text="Danh sach auto-buy").grid(row=0, column=0, sticky="w")

        self.auto_buy_listbox = tk.Listbox(
            auto_buy_frame,
            selectmode="extended",
            exportselection=False,
            height=12,
            font=("Segoe UI", 9),
        )
        self.auto_buy_listbox.grid(row=1, column=0, sticky="nsew")
        self.auto_buy_listbox.bind("<Delete>", lambda _event: self.remove_selected_from_auto_buy())
        self.auto_buy_listbox.bind("<BackSpace>", lambda _event: self.remove_selected_from_auto_buy())
        auto_buy_scroll = ttk.Scrollbar(auto_buy_frame, orient="vertical", command=self.auto_buy_listbox.yview)
        auto_buy_scroll.grid(row=1, column=1, sticky="ns")
        self.auto_buy_listbox.config(yscrollcommand=auto_buy_scroll.set)

        quick_frame = ttk.Frame(root)
        quick_frame.grid(row=2, column=0, sticky="ew", pady=(0, 4))
        quick_frame.columnconfigure(1, weight=1)
        ttk.Label(quick_frame, text="Nhap nhanh").grid(row=0, column=0, sticky="w", padx=(0, 4))
        quick_entry = ttk.Entry(quick_frame, textvariable=self.quick_targets_var)
        quick_entry.grid(row=0, column=1, sticky="ew", padx=(0, 4))
        quick_entry.bind("<Return>", lambda _event: self.apply_quick_targets(replace=True))
        ttk.Button(quick_frame, text="Ap dung", command=lambda: self.apply_quick_targets(replace=True)).grid(row=0, column=2, padx=(0, 2))
        ttk.Button(quick_frame, text="Them", command=lambda: self.apply_quick_targets(replace=False)).grid(row=0, column=3)
        ttk.Button(quick_frame, text="1-2 cost", command=lambda: self.apply_cost_preset((1, 2))).grid(row=0, column=4, padx=(8, 2))
        ttk.Button(quick_frame, text="3-4 cost", command=lambda: self.apply_cost_preset((3, 4))).grid(row=0, column=5, padx=2)
        ttk.Button(quick_frame, text="5 cost", command=lambda: self.apply_cost_preset((5,))).grid(row=0, column=6, padx=2)

        self.refresh_available_list()

        log_frame = ttk.LabelFrame(root, text="Log Runtime", padding=4)
        log_frame.grid(row=3, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(1, weight=1)

        log_toolbar = ttk.Frame(log_frame)
        log_toolbar.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Button(log_toolbar, text="Xoa log", command=self.clear_log).pack(side="left")

        self.log_text = tk.Text(
            log_frame,
            wrap="none",
            height=18,
            font=("Consolas", 10),
        )
        self.log_text.grid(row=1, column=0, sticky="nsew")
        self.log_text.configure(state="disabled")
        log_scroll_y = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scroll_y.grid(row=1, column=1, sticky="ns")
        log_scroll_x = ttk.Scrollbar(log_frame, orient="horizontal", command=self.log_text.xview)
        log_scroll_x.grid(row=2, column=0, sticky="ew")
        self.log_text.config(yscrollcommand=log_scroll_y.set, xscrollcommand=log_scroll_x.set)

    @staticmethod
    def _listbox_items(listbox: tk.Listbox) -> list[str]:
        return [str(value) for value in listbox.get(0, "end")]

    @staticmethod
    def _set_listbox_items(listbox: tk.Listbox, items: list[str]) -> None:
        listbox.delete(0, "end")
        for item in items:
            listbox.insert("end", item)

    @staticmethod
    def _selected_indices(listbox: tk.Listbox) -> list[int]:
        return list(listbox.curselection())

    def refresh_available_list(self) -> None:
        query = config.normalize_champion_name(self.search_var.get()).lower()
        self.available_listbox.delete(0, "end")
        for champion_name in self.all_champions:
            if not query or query in champion_name.lower():
                self.available_listbox.insert("end", champion_name)

    def add_selected_to_auto_buy(self) -> None:
        selected = [self.available_listbox.get(idx) for idx in self._selected_indices(self.available_listbox)]
        if not selected:
            return

        self.mode_var.set("replace")

        current = self._listbox_items(self.auto_buy_listbox)
        for champion_name in selected:
            champion_key = config.normalize_champion_name(champion_name)
            if champion_key and champion_key not in current:
                current.append(champion_key)
        self._set_listbox_items(self.auto_buy_listbox, current)
        self.append_log(f"[ui] Da them {len(selected)} tuong vao danh sach auto-buy")
        self._autosave_buy_rules_file()

    def remove_selected_from_auto_buy(self) -> None:
        selected_indices = set(self._selected_indices(self.auto_buy_listbox))
        if not selected_indices:
            messagebox.showinfo("Thong bao", "Hay chon tuong can xoa khoi danh sach auto-buy.")
            return

        current = self._listbox_items(self.auto_buy_listbox)
        updated = [value for idx, value in enumerate(current) if idx not in selected_indices]
        removed_count = len(current) - len(updated)
        self._set_listbox_items(self.auto_buy_listbox, updated)
        self.append_log(f"[ui] Da xoa {removed_count} tuong khoi danh sach auto-buy")
        self._autosave_buy_rules_file()

    def clear_auto_buy(self) -> None:
        if not self._listbox_items(self.auto_buy_listbox):
            return
        if not messagebox.askyesno("Xac nhan", "Xoa toan bo danh sach auto-buy?"):
            return

        self.auto_buy_listbox.delete(0, "end")
        self.append_log("[ui] Da xoa toan bo danh sach auto-buy")
        self._autosave_buy_rules_file()

    def move_auto_buy_selection(self, delta: int) -> None:
        indices = self._selected_indices(self.auto_buy_listbox)
        if len(indices) != 1:
            messagebox.showinfo("Thong bao", "Hay chon dung 1 tuong de doi uu tien len/xuong.")
            return

        index = indices[0]
        target = index + delta
        items = self._listbox_items(self.auto_buy_listbox)
        if target < 0 or target >= len(items):
            return

        items[index], items[target] = items[target], items[index]
        self._set_listbox_items(self.auto_buy_listbox, items)
        self.auto_buy_listbox.selection_set(target)
        self._autosave_buy_rules_file()

    def apply_quick_targets(self, replace: bool) -> None:
        champions, unknown = normalize_champion_entries(self.quick_targets_var.get(), self.all_champions)
        if unknown:
            messagebox.showerror("Khong nhan dien duoc tuong", ", ".join(unknown))
            return
        if not champions:
            return

        self.mode_var.set("replace")
        current = [] if replace else self._listbox_items(self.auto_buy_listbox)
        for champion_name in champions:
            if champion_name not in current:
                current.append(champion_name)

        self._set_listbox_items(self.auto_buy_listbox, current)
        action = "Doi danh sach" if replace else "Them nhanh"
        self.append_log(f"[ui] {action}: {', '.join(champions)}")
        self._autosave_buy_rules_file()

    def apply_cost_preset(self, costs: tuple[int, ...]) -> None:
        champions = [
            champion_name
            for champion_name in self.all_champions
            if config.CHAMPION_COSTS.get(champion_name) in costs
        ]
        self.mode_var.set("replace")
        self._set_listbox_items(self.auto_buy_listbox, champions)
        cost_label = ",".join(str(cost) for cost in costs)
        self.append_log(f"[ui] Doi danh sach theo cost {cost_label}: {len(champions)} tuong")
        self._autosave_buy_rules_file()

    def save_buy_rules_file(self) -> bool:
        return self._write_buy_rules_file(allow_empty_prompt=True)

    def _autosave_buy_rules_file(self) -> None:
        self._write_buy_rules_file(allow_empty_prompt=False, autosave=True)

    def _write_buy_rules_file(self, allow_empty_prompt: bool, autosave: bool = False) -> bool:
        champions = self._listbox_items(self.auto_buy_listbox)
        mode = self.mode_var.get().strip().lower() or "replace"

        if mode not in {"comp", "merge", "replace"}:
            messagebox.showerror("Mode khong hop le", "Mode phai la comp / merge / replace.")
            return False

        if allow_empty_prompt and mode == "replace" and not champions:
            if not messagebox.askyesno("Xac nhan", "Danh sach auto-buy rong. Bot se khong mua tuong nao. Tiep tuc?"):
                return False

        if mode == "comp":
            self.append_log("[ui] Luu y: mode='comp' se mua theo comp, bo qua danh sach auto-buy.")

        rules = {
            "mode": mode,
            "champions": champions,
            "exclude": [],
            "priority": champions,
        }

        os.makedirs(COMP_DIR, exist_ok=True)
        temp_path = f"{BUY_RULES_PATH}.tmp"
        with open(temp_path, "w", encoding="utf-8") as output:
            json.dump(rules, output, ensure_ascii=False, indent=4)
        os.replace(temp_path, BUY_RULES_PATH)

        prefix = "Auto-save" if autosave else "Da luu"
        self.append_log(f"[ui] {prefix} buy-rules ({mode}): {', '.join(champions) if champions else 'khong co'}")
        if self.process and self.process.poll() is None:
            self.append_log("[ui] Bot dang chay se tu nap lai danh sach moi trong vai tick.")
        return True

    def _load_buy_rules_file(self) -> None:
        if not os.path.exists(BUY_RULES_PATH):
            return

        try:
            rules = config.load_buy_rules(BUY_RULES_PATH)
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            self.append_log("[ui] Khong doc duoc buy-rules hien tai, bo qua.")
            return

        mode = rules.get("mode", "replace")
        self.mode_var.set(mode)
        champions = rules.get("champions", []) or rules.get("priority", [])
        self._set_listbox_items(self.auto_buy_listbox, list(champions))
        self.append_log(f"[ui] Buy-rules loaded: mode={mode} | champions={len(champions)}")

    def start_bot(self) -> None:
        if self.process and self.process.poll() is None:
            messagebox.showinfo("Thong bao", "Bot dang chay. Hay stop truoc khi start lai.")
            return

        if not self.save_buy_rules_file():
            return

        command = [sys.executable, BOT_SCRIPT, "--comp", "comps/custom_comp.json", "--auto-start"]
        if self.dry_run_var.get():
            command.append("--dry-run")
        command.append("--shop-ocr-only" if self.shop_ocr_only_var.get() else "--no-shop-ocr-only")
        command.append("--full-monitor-capture" if self.full_monitor_capture_var.get() else "--no-full-monitor-capture")
        if not self.auto_positioning_var.get():
            command.append("--no-positioning")

        self.append_log(f"[ui] Start: {' '.join(command)}")
        try:
            self.process = subprocess.Popen(
                command,
                cwd=os.getcwd(),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except OSError as exc:
            messagebox.showerror("Start that bai", str(exc))
            return

        self.status_var.set(f"Trang thai: Dang chay (pid={self.process.pid})")
        self.append_log("[ui] Bot da bat AUTO MODE. Hay dua cua so TFT len foreground de bot mua tuong.")
        self.iconify()
        threading.Thread(target=self._read_process_output, daemon=True).start()

    def stop_bot(self) -> None:
        if not self.process or self.process.poll() is not None:
            self.status_var.set("Trang thai: San sang")
            return

        self.append_log("[ui] Dang stop bot...")
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.status_var.set("Trang thai: Da dung")

    def _read_process_output(self) -> None:
        process = self.process
        if process is None or process.stdout is None:
            return

        for line in process.stdout:
            self.output_queue.put(line.rstrip("\n"))

        exit_code = process.wait()
        self.output_queue.put(f"[ui] Bot thoat voi ma {exit_code}")
        self.output_queue.put(PROCESS_EXIT_MARKER)

    def _drain_output_queue(self) -> None:
        while True:
            try:
                line = self.output_queue.get_nowait()
            except queue.Empty:
                break

            if line == PROCESS_EXIT_MARKER:
                self.status_var.set("Trang thai: San sang")
                continue
            self.append_log(line)

        self.after(120, self._drain_output_queue)

    def append_log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def on_close(self) -> None:
        if self.process and self.process.poll() is None:
            self.stop_bot()
        self.destroy()


def main() -> None:
    if tk is None:
        raise SystemExit("tkinter is required to run launcher_ui.py")
    app = BotLauncherUI()
    app.mainloop()


__all__ = ["BotLauncherUI", "main", "normalize_champion_entries"]


if __name__ == "__main__":
    main()
