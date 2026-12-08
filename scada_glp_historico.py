"""
SCADA DIDÁTICO GLP — COM REGISTRO HISTÓRICO
Python 3 + Tkinter + SQLite (biblioteca padrão).

Uso exclusivamente educacional. Não se conecta a PLC, sensores ou equipamentos reais.
Valores, alarmes e dinâmica são fictícios, sem validade para operação industrial.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import sqlite3
import csv
import random
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).with_name("historico_glp.db")
INTERVAL_MS = 1000

class HistoricoGLP:
    def __init__(self, root):
        self.root = root
        root.title("SCADA didático GLP — Histórico de dados")
        root.geometry("1180x800")
        self.paused = False
        self.db = sqlite3.connect(DB_PATH)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS amostras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                tanque TEXT NOT NULL,
                pressao REAL NOT NULL,
                nivel REAL NOT NULL,
                temperatura REAL NOT NULL,
                compressor INTEGER NOT NULL
            )
        """)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                tipo TEXT NOT NULL,
                descricao TEXT NOT NULL
            )
        """)
        self.db.commit()

        self.tanks = {
            "T-101": {"P": 4.0, "L": 55.0, "T": 22.0},
            "T-102": {"P": 3.6, "L": 42.0, "T": 21.5},
            "T-103": {"P": 3.2, "L": 35.0, "T": 21.0},
            "T-104": {"P": 3.8, "L": 48.0, "T": 22.5},
        }
        self.valves = {f"V-{n}": False for n in range(101, 113)}
        self.compressor = False
        self.last_alarm_state = set()
        self._build_ui()
        self._log_event("SISTEMA", "Sessão de simulação iniciada")
        self._sample()
        self._refresh()
        self.tick()

    def _build_ui(self):
        top = tk.Frame(self.root, bg="#17344a", padx=12, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="SCADA GLP • HISTÓRICO DE DADOS SIMULADOS",
                 bg="#17344a", fg="white", font=("TkDefaultFont", 16, "bold")).pack(side="left")
        tk.Label(top, text="SIMULAÇÃO — NÃO INDUSTRIAL", bg="#17344a", fg="#ffcf70",
                 font=("TkDefaultFont", 10, "bold")).pack(side="right")

        controls = ttk.Frame(self.root, padding=8)
        controls.pack(fill="x")
        self.state_label = ttk.Label(controls, text="Simulação em execução")
        self.state_label.pack(side="left")
        ttk.Button(controls, text="Pausar / retomar", command=self.pause).pack(side="right")
        ttk.Button(controls, text="Compressor virtual: ligar/desligar", command=self.toggle_compressor).pack(side="right", padx=5)
        ttk.Button(controls, text="Exportar CSV", command=self.export_csv).pack(side="right", padx=5)
        ttk.Button(controls, text="Atualizar histórico", command=self.refresh_history).pack(side="right", padx=5)

        inst = ttk.LabelFrame(self.root, text="Valores atuais", padding=8)
        inst.pack(fill="x", padx=10, pady=4)
        self.current = ttk.Treeview(inst, columns=("tag","p","l","t","comp"), show="headings", height=4)
        for col, label, width in [
            ("tag","Tanque",90), ("p","Pressão (unid. fictícias)",190),
            ("l","Nível (%)",120), ("t","Temperatura (°C simulados)",210),
            ("comp","Compressor virtual",180)]:
            self.current.heading(col, text=label)
            self.current.column(col, width=width, anchor="center")
        self.current.pack(fill="x")

        hist = ttk.LabelFrame(self.root, text="Consulta ao histórico armazenado no SQLite", padding=8)
        hist.pack(fill="both", expand=True, padx=10, pady=4)
        filters = ttk.Frame(hist)
        filters.pack(fill="x", pady=(0,6))
        self.tank_filter = tk.StringVar(value="Todos")
        self.limit_filter = tk.StringVar(value="100")
        ttk.Label(filters, text="Tanque:").pack(side="left")
        ttk.Combobox(filters, textvariable=self.tank_filter,
                     values=["Todos", "T-101", "T-102", "T-103", "T-104"],
                     state="readonly", width=10).pack(side="left", padx=5)
        ttk.Label(filters, text="Quantidade de registros:").pack(side="left", padx=(12,0))
        ttk.Combobox(filters, textvariable=self.limit_filter,
                     values=["50","100","250","500","1000"], state="readonly", width=8).pack(side="left", padx=5)
        ttk.Button(filters, text="Consultar", command=self.refresh_history).pack(side="left", padx=5)
        ttk.Button(filters, text="Ver eventos", command=self.show_events).pack(side="left", padx=5)

        cols = ("id","timestamp","tanque","p","l","t","comp")
        self.history = ttk.Treeview(hist, columns=cols, show="headings", height=13)
        headers = [
            ("id","ID",55), ("timestamp","Data/hora",165), ("tanque","Tanque",80),
            ("p","Pressão",100), ("l","Nível (%)",90), ("t","Temperatura",110),
            ("comp","Compressor",110)
        ]
        for col, title, width in headers:
            self.history.heading(col, text=title)
            self.history.column(col, width=width, anchor="center")
        scroll = ttk.Scrollbar(hist, orient="vertical", command=self.history.yview)
        self.history.configure(yscrollcommand=scroll.set)
        self.history.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        footer = ttk.Label(self.root,
            text=f"Banco local: {DB_PATH.name} • Registra amostras a cada segundo enquanto a simulação está ativa.",
            foreground="#555", wraplength=1100)
        footer.pack(fill="x", padx=12, pady=6)
        ttk.Label(self.root,
            text="Dados e alarmes são fictícios. Não usar como registro operacional de uma planta real de GLP.",
            foreground="#a11").pack(pady=(0,8))

    def _log_event(self, kind, description):
        self.db.execute("INSERT INTO eventos(timestamp,tipo,descricao) VALUES(?,?,?)",
                        (datetime.now().isoformat(timespec="seconds"), kind, description))
        self.db.commit()

    def _sample(self):
        now = datetime.now().isoformat(timespec="seconds")
        for tag, s in self.tanks.items():
            self.db.execute(
                "INSERT INTO amostras(timestamp,tanque,pressao,nivel,temperatura,compressor) VALUES(?,?,?,?,?,?)",
                (now, tag, s["P"], s["L"], s["T"], int(self.compressor)))
        self.db.commit()

    def _alarms(self, tag, s):
        alarms = []
        if s["P"] > 8: alarms.append("Pressão alta (limite fictício)")
        if s["P"] < 1: alarms.append("Pressão baixa (limite fictício)")
        if s["L"] > 90: alarms.append("Nível alto (limite fictício)")
        if s["L"] < 10: alarms.append("Nível baixo (limite fictício)")
        if s["T"] > 40: alarms.append("Temperatura alta (limite fictício)")
        if s["T"] < 0: alarms.append("Temperatura baixa (limite fictício)")
        return alarms

    def _refresh(self):
        for item in self.current.get_children():
            self.current.delete(item)
        for tag, s in self.tanks.items():
            self.current.insert("", "end", values=(
                tag, f'{s["P"]:.2f}', f'{s["L"]:.1f}', f'{s["T"]:.1f}',
                "LIGADO" if self.compressor else "DESLIGADO"))
        self.refresh_history()

    def refresh_history(self):
        for item in self.history.get_children():
            self.history.delete(item)
        limit = int(self.limit_filter.get())
        tank = self.tank_filter.get()
        if tank == "Todos":
            rows = self.db.execute(
                "SELECT id,timestamp,tanque,pressao,nivel,temperatura,compressor "
                "FROM amostras ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = self.db.execute(
                "SELECT id,timestamp,tanque,pressao,nivel,temperatura,compressor "
                "FROM amostras WHERE tanque=? ORDER BY id DESC LIMIT ?", (tank, limit)).fetchall()
        for row in rows:
            rid, ts, tag, p, level, temp, comp = row
            self.history.insert("", "end", values=(
                rid, ts.replace("T", " "), tag, f"{p:.2f}", f"{level:.1f}", f"{temp:.1f}",
                "LIGADO" if comp else "DESLIGADO"))

    def show_events(self):
        rows = self.db.execute(
            "SELECT timestamp,tipo,descricao FROM eventos ORDER BY id DESC LIMIT 300").fetchall()
        win = tk.Toplevel(self.root)
        win.title("Histórico de eventos")
        win.geometry("800x500")
        text = tk.Text(win, wrap="word")
        text.pack(fill="both", expand=True)
        for ts, kind, desc in rows:
            text.insert("end", f"{ts.replace('T',' ')} | {kind} | {desc}\n")
        text.config(state="disabled")

    def export_csv(self):
        filename = filedialog.asksaveasfilename(
            title="Exportar histórico para CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile="historico_glp.csv")
        if not filename:
            return
        rows = self.db.execute(
            "SELECT id,timestamp,tanque,pressao,nivel,temperatura,compressor "
            "FROM amostras ORDER BY id").fetchall()
        try:
            with open(filename, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["id","data_hora","tanque","pressao_unidade_ficticia",
                                 "nivel_percentual","temperatura_c_simulada","compressor_virtual"])
                writer.writerows(rows)
            messagebox.showinfo("Exportação concluída", f"CSV salvo em:\n{filename}")
        except OSError as exc:
            messagebox.showerror("Erro ao exportar", str(exc))

    def toggle_compressor(self):
        self.compressor = not self.compressor
        self._log_event("SISTEMA", "Compressor virtual ligado" if self.compressor else "Compressor virtual desligado")
        self._refresh()

    def pause(self):
        self.paused = not self.paused
        self.state_label.config(text="Simulação pausada" if self.paused else "Simulação em execução")
        self._log_event("SISTEMA", "Simulação pausada" if self.paused else "Simulação retomada")

    def tick(self):
        if not self.paused:
            for tag, s in self.tanks.items():
                s["P"] = max(.2, min(9.8, s["P"] + random.uniform(-.08,.08)))
                s["L"] = max(0, min(100, s["L"] + random.uniform(-.12,.12)))
                s["T"] = max(-5, min(55, s["T"] + random.uniform(-.2,.2)))
            self._sample()
            alarm_set = set()
            for tag, s in self.tanks.items():
                for alarm in self._alarms(tag, s):
                    alarm_set.add(f"{tag}: {alarm}")
            for alarm in alarm_set - self.last_alarm_state:
                self._log_event("ALARME DIDÁTICO", alarm)
            self.last_alarm_state = alarm_set
            self._refresh()
        self.root.after(INTERVAL_MS, self.tick)

    def close(self):
        self.db.close()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("clam")
    except tk.TclError:
        pass
    app = HistoricoGLP(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()
