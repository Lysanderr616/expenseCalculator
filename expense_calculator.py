import csv
import json
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
EXPENSES_FILE = BASE / "expenses.csv"
SETTINGS_FILE = BASE / "settings.json"

CURRENCY = "₸"  # при желании замените на "₽", "$" и т.д.
FIELDS = ["id", "name", "amount", "category", "date", "payment"]

CATEGORIES = [
    "Продукты", "Транспорт", "Жильё и коммуналка", "Развлечения",
    "Здоровье", "Одежда", "Образование", "Другое",
]
PAYMENTS = ["Наличные", "Банковская карта", "Перевод", "Электронный кошелёк"]
ALL = "Все"


def fmt(value: float) -> str:
    return f"{value:,.2f}".replace(",", " ") + f" {CURRENCY}"


class ExpenseApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Калькулятор расходов")
        self.root.geometry("1180x760")
        self.root.minsize(980, 640)

        self.expenses = []
        self.budget = 0.0
        self.selected_id = None
        self.sort_state = {}

        self.load_settings()
        self.load_expenses()
        self.build_ui()
        self.refresh_all()

    # ==================== ХРАНЕНИЕ ДАННЫХ ====================

    def load_settings(self):
        try:
            if SETTINGS_FILE.exists():
                data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                self.budget = max(0.0, float(data.get("budget", 0.0)))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать settings.json:\n{e}")

    def save_settings(self):
        try:
            SETTINGS_FILE.write_text(json.dumps({"budget": self.budget}, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить бюджет:\n{e}")

    def load_expenses(self):
        self.expenses = []
        if not EXPENSES_FILE.exists():
            return
        try:
            with open(EXPENSES_FILE, "r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    if not row.get("id") or not row.get("name"):
                        continue
                    self.expenses.append({
                        "id": int(row["id"]),
                        "name": row["name"].strip(),
                        "amount": float(row["amount"]),
                        "category": row.get("category", CATEGORIES[-1]).strip(),
                        "date": row.get("date", "").strip(),
                        "payment": row.get("payment", PAYMENTS[0]).strip(),
                    })
        except Exception as e:
            messagebox.showerror("Ошибка загрузки", f"Файл expenses.csv повреждён или недоступен:\n{e}")
            self.expenses = []

    def save_expenses(self):
        try:
            with open(EXPENSES_FILE, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(self.expenses)
        except Exception as e:
            messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить expenses.csv:\n{e}")

    # ==================== ИНТЕРФЕЙС ====================

    def build_ui(self):
        self.build_summary_panel()
        self.build_form_panel()
        self.build_filter_panel()
        self.build_table()

    def build_summary_panel(self):
        box = ttk.LabelFrame(self.root, text="Бюджет и итоги", padding=8)
        box.pack(fill="x", padx=8, pady=(8, 4))

        self.var_month = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.var_budget = tk.StringVar(value=str(self.budget) if self.budget else "")

        row1 = ttk.Frame(box)
        row1.pack(fill="x")

        ttk.Label(row1, text="Месяц (ГГГГ-ММ):").pack(side="left", padx=4)
        self.cb_month = ttk.Combobox(row1, textvariable=self.var_month, width=10)
        self.cb_month.pack(side="left", padx=4)
        self.cb_month.bind("<<ComboboxSelected>>", lambda _e: self.update_summary())
        self.cb_month.bind("<Return>", lambda _e: self.update_summary())

        ttk.Label(row1, text="Бюджет на месяц:").pack(side="left", padx=(20, 4))
        ttk.Entry(row1, textvariable=self.var_budget, width=14).pack(side="left", padx=4)
        ttk.Button(row1, text="Установить бюджет", command=self.set_budget).pack(side="left", padx=4)

        ttk.Button(row1, text="Статистика по категориям", command=self.open_stats_window).pack(side="right", padx=4)

        row2 = ttk.Frame(box)
        row2.pack(fill="x", pady=(8, 2))
        self.lbl_total = ttk.Label(row2, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_month = ttk.Label(row2, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_left = ttk.Label(row2, text="", font=("Segoe UI", 10, "bold"))
        self.lbl_total.pack(side="left", padx=10)
        self.lbl_month.pack(side="left", padx=10)
        self.lbl_left.pack(side="left", padx=10)

        row3 = ttk.Frame(box)
        row3.pack(fill="x", pady=(4, 0))
        self.pb = ttk.Progressbar(row3, orient="horizontal", mode="determinate", maximum=100)
        self.pb.pack(side="left", fill="x", expand=True, padx=(10, 10))
        self.lbl_warning = ttk.Label(row3, text="", foreground="#c00000", font=("Segoe UI", 10, "bold"))
        self.lbl_warning.pack(side="left", padx=4)

    def build_form_panel(self):
        box = ttk.LabelFrame(self.root, text="Добавление и редактирование операции", padding=8)
        box.pack(fill="x", padx=8, pady=4)

        self.var_name = tk.StringVar()
        self.var_amount = tk.StringVar()
        self.var_category = tk.StringVar(value=CATEGORIES[0])
        self.var_date = tk.StringVar(value=date.today().strftime("%Y-%m-%d"))
        self.var_payment = tk.StringVar(value=PAYMENTS[0])

        ttk.Label(box, text="Название*:").grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(box, textvariable=self.var_name, width=28).grid(row=0, column=1, sticky="ew", padx=4, pady=3)

        ttk.Label(box, text=f"Сумма ({CURRENCY})*:").grid(row=0, column=2, sticky="w", padx=4, pady=3)
        ttk.Entry(box, textvariable=self.var_amount, width=14).grid(row=0, column=3, sticky="ew", padx=4, pady=3)

        ttk.Label(box, text="Категория*:").grid(row=0, column=4, sticky="w", padx=4, pady=3)
        ttk.Combobox(box, textvariable=self.var_category, values=CATEGORIES, state="readonly", width=20).grid(
            row=0, column=5, sticky="ew", padx=4, pady=3)

        ttk.Label(box, text="Дата (ГГГГ-ММ-ДД)*:").grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Entry(box, textvariable=self.var_date, width=14).grid(row=1, column=1, sticky="w", padx=4, pady=3)

        ttk.Label(box, text="Способ оплаты*:").grid(row=1, column=2, sticky="w", padx=4, pady=3)
        ttk.Combobox(box, textvariable=self.var_payment, values=PAYMENTS, state="readonly", width=20).grid(
            row=1, column=3, columnspan=2, sticky="ew", padx=4, pady=3)

        btns = ttk.Frame(box)
        btns.grid(row=1, column=5, sticky="e", pady=3)
        ttk.Button(btns, text="Добавить", command=self.add_expense).pack(side="left", padx=3)
        ttk.Button(btns, text="Сохранить изменения", command=self.update_expense).pack(side="left", padx=3)
        ttk.Button(btns, text="Удалить", command=self.delete_expense).pack(side="left", padx=3)
        ttk.Button(btns, text="Очистить", command=self.clear_form).pack(side="left", padx=3)

        box.columnconfigure(1, weight=1)
        box.columnconfigure(5, weight=1)

    def build_filter_panel(self):
        box = ttk.LabelFrame(self.root, text="Поиск, фильтры и сортировка", padding=8)
        box.pack(fill="x", padx=8, pady=4)

        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_: self.refresh_table())
        self.var_f_cat = tk.StringVar(value=ALL)
        self.var_f_pay = tk.StringVar(value=ALL)
        self.var_f_from = tk.StringVar()
        self.var_f_to = tk.StringVar()
        self.var_f_min = tk.StringVar()

        row1 = ttk.Frame(box)
        row1.pack(fill="x", pady=(0, 4))
        ttk.Label(row1, text="Поиск по названию:").pack(side="left", padx=4)
        ttk.Entry(row1, textvariable=self.var_search, width=22).pack(side="left", padx=4)

        ttk.Label(row1, text="Категория:").pack(side="left", padx=(12, 3))
        ttk.Combobox(row1, textvariable=self.var_f_cat, values=[ALL] + CATEGORIES, state="readonly", width=18).pack(
            side="left", padx=3)

        ttk.Label(row1, text="Оплата:").pack(side="left", padx=(12, 3))
        ttk.Combobox(row1, textvariable=self.var_f_pay, values=[ALL] + PAYMENTS, state="readonly", width=18).pack(
            side="left", padx=3)

        row2 = ttk.Frame(box)
        row2.pack(fill="x")
        ttk.Label(row2, text="Дата с:").pack(side="left", padx=4)
        ttk.Entry(row2, textvariable=self.var_f_from, width=12).pack(side="left", padx=3)
        ttk.Label(row2, text="по:").pack(side="left", padx=3)
        ttk.Entry(row2, textvariable=self.var_f_to, width=12).pack(side="left", padx=3)
        ttk.Label(row2, text="Сумма от:").pack(side="left", padx=(12, 3))
        ttk.Entry(row2, textvariable=self.var_f_min, width=10).pack(side="left", padx=3)

        ttk.Button(row2, text="Применить", command=self.refresh_table).pack(side="left", padx=8)
        ttk.Button(row2, text="Сбросить", command=self.reset_filters).pack(side="left", padx=3)

        ttk.Button(row2, text="По названию", command=lambda: self.sort_by("name")).pack(side="right", padx=3)
        ttk.Button(row2, text="По сумме", command=lambda: self.sort_by("amount")).pack(side="right", padx=3)
        ttk.Button(row2, text="По дате", command=lambda: self.sort_by("date")).pack(side="right", padx=3)
        ttk.Label(row2, text="Сортировка:").pack(side="right", padx=4)

    def build_table(self):
        wrap = ttk.LabelFrame(self.root, text="Операции (выберите запись для редактирования или удаления)", padding=6)
        wrap.pack(fill="both", expand=True, padx=8, pady=(4, 4))

        cols = ("id", "name", "amount", "category", "date", "payment")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="browse")
        headers = {"id": "№", "name": "Название", "amount": "Сумма", "category": "Категория",
                   "date": "Дата", "payment": "Способ оплаты"}
        widths = {"id": 55, "name": 280, "amount": 130, "category": 190, "date": 110, "payment": 180}
        for col in cols:
            self.tree.heading(col, text=headers[col],
                              command=(lambda c=col: self.sort_by(c)))
            self.tree.column(col, width=widths[col], anchor="w" if col in ("name", "category", "payment") else "center")

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        self.lbl_shown = ttk.Label(self.root, text="", font=("Segoe UI", 10))
        self.lbl_shown.pack(anchor="w", padx=12, pady=(0, 8))

    # ==================== БЮДЖЕТ И ИТОГИ ====================

    def set_budget(self):
        raw = self.var_budget.get().strip().replace(",", ".").replace(" ", "")
        try:
            value = float(raw) if raw else 0.0
            if value < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Бюджет должен быть неотрицательным числом.")
            return
        self.budget = round(value, 2)
        self.save_settings()
        self.update_summary()
        if self.budget > 0:
            self.check_budget(self.var_month.get().strip())

    def month_total(self, month: str) -> float:
        return sum(e["amount"] for e in self.expenses if e["date"].startswith(month))

    def check_budget(self, month: str):
        if self.budget > 0 and self.month_total(month) > self.budget:
            over = self.month_total(month) - self.budget
            messagebox.showwarning(
                "Превышен лимит бюджета",
                f"Расходы за {month} превысили бюджет на {fmt(over)}.\n"
                f"Потрачено: {fmt(self.month_total(month))}\nБюджет: {fmt(self.budget)}")

    def update_month_values(self):
        months = {e["date"][:7] for e in self.expenses if len(e["date"]) >= 7}
        months.add(date.today().strftime("%Y-%m"))
        self.cb_month["values"] = sorted(months, reverse=True)

    def update_summary(self):
        self.update_month_values()
        month = self.var_month.get().strip()
        total_all = sum(e["amount"] for e in self.expenses)
        spent = self.month_total(month)

        self.lbl_total.config(text=f"Всего потрачено: {fmt(total_all)}")
        self.lbl_month.config(text=f"За {month}: {fmt(spent)}")

        if self.budget > 0:
            left = self.budget - spent
            pct = min(100.0, spent / self.budget * 100.0)
            self.pb["value"] = pct
            self.lbl_left.config(text=f"Остаток бюджета: {fmt(left)}")
            if left < 0:
                self.lbl_warning.config(text=f"⚠ Лимит превышен на {fmt(-left)}")
            elif pct >= 90:
                self.lbl_warning.config(text="⚠ Потрачено более 90% бюджета")
            else:
                self.lbl_warning.config(text="")
        else:
            self.pb["value"] = 0
            self.lbl_left.config(text="Бюджет не задан")
            self.lbl_warning.config(text="")

    # ==================== ОПЕРАЦИИ (ДОБАВИТЬ / ИЗМЕНИТЬ / УДАЛИТЬ) ====================

    def read_form(self):
        name = self.var_name.get().strip()
        category = self.var_category.get().strip()
        payment = self.var_payment.get().strip()
        d = self.var_date.get().strip()

        if not name or not category or not payment or not d:
            messagebox.showerror("Ошибка", "Заполните все обязательные поля.")
            return None
        try:
            datetime.strptime(d, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Ошибка", "Дата должна быть в формате ГГГГ-ММ-ДД, например 2026-12-18.")
            return None
        try:
            amount = float(self.var_amount.get().strip().replace(",", ".").replace(" ", ""))
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Ошибка", "Сумма должна быть положительным числом.")
            return None

        return {"name": name, "amount": round(amount, 2), "category": category, "date": d, "payment": payment}

    def add_expense(self):
        data = self.read_form()
        if not data:
            return
        data["id"] = max((e["id"] for e in self.expenses), default=0) + 1
        self.expenses.append(data)
        self.save_expenses()
        self.var_month.set(data["date"][:7])
        self.clear_form()
        self.refresh_all()
        self.check_budget(data["date"][:7])

    def update_expense(self):
        if self.selected_id is None:
            messagebox.showwarning("Выбор записи", "Выберите операцию в таблице для редактирования.")
            return
        item = self.get_by_id(self.selected_id)
        if not item:
            return
        data = self.read_form()
        if not data:
            return
        item.update(data)
        self.save_expenses()
        self.var_month.set(data["date"][:7])
        self.clear_form()
        self.refresh_all()
        self.check_budget(data["date"][:7])

    def delete_expense(self):
        if self.selected_id is None:
            messagebox.showwarning("Выбор записи", "Выберите операцию в таблице для удаления.")
            return
        item = self.get_by_id(self.selected_id)
        if not item:
            return
        if not messagebox.askyesno("Подтверждение", f"Удалить операцию «{item['name']}» на {fmt(item['amount'])}?"):
            return
        self.expenses = [e for e in self.expenses if e["id"] != item["id"]]
        self.save_expenses()
        self.clear_form()
        self.refresh_all()

    def get_by_id(self, eid: int):
        for e in self.expenses:
            if e["id"] == eid:
                return e
        return None

    def on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        eid = int(self.tree.item(sel[0], "values")[0])
        item = self.get_by_id(eid)
        if not item:
            return
        self.selected_id = eid
        self.var_name.set(item["name"])
        self.var_amount.set(str(item["amount"]))
        self.var_category.set(item["category"])
        self.var_date.set(item["date"])
        self.var_payment.set(item["payment"])

    def clear_form(self):
        self.selected_id = None
        self.var_name.set("")
        self.var_amount.set("")
        self.var_category.set(CATEGORIES[0])
        self.var_date.set(date.today().strftime("%Y-%m-%d"))
        self.var_payment.set(PAYMENTS[0])
        for iid in self.tree.selection():
            self.tree.selection_remove(iid)

    # ==================== ПОИСК, ФИЛЬТРЫ, СОРТИРОВКА ====================

    def reset_filters(self):
        self.var_search.set("")
        self.var_f_cat.set(ALL)
        self.var_f_pay.set(ALL)
        self.var_f_from.set("")
        self.var_f_to.set("")
        self.var_f_min.set("")
        self.refresh_table()

    def sort_by(self, field: str):
        if field == "id":
            key = lambda e: e["id"]
        elif field == "amount":
            key = lambda e: e["amount"]
        else:
            key = lambda e: str(e[field]).lower()
        reverse = self.sort_state.get(field, False)
        self.sort_state[field] = not reverse
        self.expenses.sort(key=key, reverse=reverse)
        self.refresh_table()

    def refresh_all(self):
        self.refresh_table()
        self.update_summary()

    def refresh_table(self):
        q = self.var_search.get().strip().lower()
        f_cat, f_pay = self.var_f_cat.get(), self.var_f_pay.get()
        d_from, d_to = self.var_f_from.get().strip(), self.var_f_to.get().strip()
        min_raw = self.var_f_min.get().strip().replace(",", ".")

        try:
            if d_from:
                datetime.strptime(d_from, "%Y-%m-%d")
            if d_to:
                datetime.strptime(d_to, "%Y-%m-%d")
            min_amount = float(min_raw) if min_raw else None
        except ValueError:
            messagebox.showerror("Ошибка фильтра", "Даты вводите как ГГГГ-ММ-ДД, а сумму числом.")
            return

        for iid in self.tree.get_children():
            self.tree.delete(iid)

        shown, shown_sum = 0, 0.0
        for e in self.expenses:
            if q and q not in e["name"].lower():
                continue
            if f_cat != ALL and e["category"] != f_cat:
                continue
            if f_pay != ALL and e["payment"] != f_pay:
                continue
            if d_from and e["date"] < d_from:
                continue
            if d_to and e["date"] > d_to:
                continue
            if min_amount is not None and e["amount"] < min_amount:
                continue
            self.tree.insert("", "end", values=(e["id"], e["name"], fmt(e["amount"]), e["category"],
                                                e["date"], e["payment"]))
            shown += 1
            shown_sum += e["amount"]

        self.lbl_shown.config(text=f"Показано операций: {shown} на сумму {fmt(shown_sum)}")

    # ==================== СТАТИСТИКА ПО КАТЕГОРИЯМ ====================

    def open_stats_window(self):
        win = tk.Toplevel(self.root)
        win.title("Статистика по категориям")
        win.geometry("640x620")

        scope = tk.StringVar(value="month")
        top = ttk.Frame(win, padding=10)
        top.pack(fill="x")
        ttk.Radiobutton(top, text="Выбранный месяц", variable=scope, value="month",
                        command=lambda: draw()).pack(side="left", padx=6)
        ttk.Radiobutton(top, text="За всё время", variable=scope, value="all",
                        command=lambda: draw()).pack(side="left", padx=6)
        lbl_title = ttk.Label(win, text="", font=("Segoe UI", 11, "bold"))
        lbl_title.pack(anchor="w", padx=12)

        cols = ("category", "count", "sum", "share")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=9)
        for col, text, w in (("category", "Категория", 210), ("count", "Операций", 90),
                             ("sum", "Сумма", 150), ("share", "Доля", 80)):
            tree.heading(col, text=text)
            tree.column(col, width=w, anchor="w" if col == "category" else "center")
        tree.pack(fill="x", padx=12, pady=8)

        canvas = tk.Canvas(win, height=len(CATEGORIES) * 30 + 20, highlightthickness=0)
        canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        def draw():
            month = self.var_month.get().strip()
            items = self.expenses if scope.get() == "all" else [e for e in self.expenses if e["date"].startswith(month)]
            lbl_title.config(text="За всё время" if scope.get() == "all" else f"Месяц: {month}")

            sums, counts = {}, {}
            for e in items:
                sums[e["category"]] = sums.get(e["category"], 0.0) + e["amount"]
                counts[e["category"]] = counts.get(e["category"], 0) + 1
            total = sum(sums.values())
            ranked = sorted(sums.items(), key=lambda kv: kv[1], reverse=True)

            for iid in tree.get_children():
                tree.delete(iid)
            canvas.delete("all")

            if not ranked:
                canvas.create_text(10, 20, anchor="w", text="Нет данных за выбранный период")
                return

            biggest = ranked[0][1]
            for i, (cat, value) in enumerate(ranked):
                share = value / total * 100 if total else 0
                tree.insert("", "end", values=(cat, counts[cat], fmt(value), f"{share:.1f}%"))
                y = 12 + i * 30
                bar_len = max(2, int(value / biggest * 280))
                canvas.create_text(4, y + 10, anchor="w", text=cat, width=150)
                canvas.create_rectangle(170, y, 170 + bar_len, y + 20, fill="#4a90d9", outline="")
                canvas.create_text(176 + bar_len, y + 10, anchor="w", text=f"{share:.0f}%")
            tree.insert("", "end", values=("ИТОГО", sum(counts.values()), fmt(total), "100%"))

        draw()
        ttk.Button(win, text="Закрыть", command=win.destroy).pack(anchor="e", padx=12, pady=(0, 10))


if __name__ == "__main__":
    root = tk.Tk()
    app = ExpenseApp(root)
    root.mainloop()
