import psycopg2
from tkinter import *
from tkinter import ttk, messagebox
import datetime

def подключиться_к_бд():
    try:
        return psycopg2.connect(
            dbname="airport_db",
            user="postgres",
            password="1",
            host="localhost",
            port="5432"
        )
    except Exception as e:
        print("Ошибка подключения к БД:", e)
        return None

# Тема / цвета
BG = "#F5F6FA"
FG = "#1E1E1E"
PANEL = "#FFFFFF"
ENTRY_BG = "#FFFFFF"
ACCENT = "#0078D7"
BTN_BG = "#E1E1E1"

# Уведомления

def _make_parent():
    top = Toplevel()
    top.withdraw()
    top.attributes("-topmost", True)
    return top

def info(title, message):
    p = _make_parent()
    messagebox.showinfo(title, message, parent=p)
    p.destroy()

def error(title, message):
    p = _make_parent()
    messagebox.showerror(title, message, parent=p)
    p.destroy()

def warn(title, message):
    p = _make_parent()
    messagebox.showwarning(title, message, parent=p)
    p.destroy()

def ask_yes_no(title, message):
    p = _make_parent()
    ans = messagebox.askyesno(title, message, parent=p)
    p.destroy()
    return ans


# Журнал операций

def лог(действие, детали):
    conn = подключиться_к_бд()
    if not conn:
        return
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO журнал (действие, детали) VALUES (%s, %s);", (действие, детали))
        conn.commit()
    except Exception:
        conn.rollback()
    finally:
        conn.close()


# главное окно, логика интерфейса, рейсы/места/операции
root = Tk()
root.title("АИС — Авиакасса (кассир)")
root.geometry("1920x1080")
root.configure(bg=BG)

style = ttk.Style()
style.theme_use("clam")
style.configure("Treeview", background=PANEL, foreground=FG, fieldbackground=PANEL, font=("Segoe UI", 11))
style.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 11))
style.configure("TButton", background=BTN_BG, foreground=FG, font=("Segoe UI", 11))
style.map("TButton", background=[("active", ACCENT)])

# глобальная сортировка
sort_state = {"field_sql": "r.рейс_ид", "direction": "ASC", "col_key": "рейс_ид"}

# Функции работы с рейсами и местами

def загрузить_рейсы(tree, откуда_entry, куда_entry):
    conn = подключиться_к_бд()
    if not conn:
        error("БД", "Не удалось подключиться к БД.")
        return
    cur = conn.cursor()
    try:
        поле = sort_state["field_sql"]
        направ = sort_state["direction"]
        query = f"""
            SELECT r.рейс_ид, r.номер_рейса, r.откуда, r.куда,
                   r.дата_вылета, r.время_вылета, r.цена,
                   COUNT(m.место_ид) FILTER (WHERE m.свободно = TRUE) as свободно
            FROM рейс r
            LEFT JOIN место m ON m.рейс_ид = r.рейс_ид
            WHERE (%s = '' OR r.откуда ILIKE %s) AND (%s = '' OR r.куда ILIKE %s)
            GROUP BY r.рейс_ид
            ORDER BY {поле} {направ};
        """
        cur.execute(query, (откуда_entry.get(), f"%{откуда_entry.get()}%", куда_entry.get(), f"%{куда_entry.get()}%"))
        rows = cur.fetchall()
        tree.delete(*tree.get_children())
        for r in rows:
            tree.insert("", END, values=r)
    except Exception as e:
        error("Ошибка загрузки рейсов", str(e))
    finally:
        conn.close()

def get_seats_with_status(рейс_id):
    conn = подключиться_к_бд()
    if not conn:
        return []
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT m.место_ид, m.номер_места, m.свободно,
                   b.бронирование_ид, p.пассажир_ид, p.фио, p.серия_паспорта, p.номер_паспорта, p.загранпаспорт, p.email, p.телефон
            FROM место m
            LEFT JOIN бронирование b ON (m.рейс_ид = b.рейс_ид AND m.место_ид = b.место_ид)
            LEFT JOIN пассажир p ON (b.пассажир_ид = p.пассажир_ид)
            WHERE m.рейс_ид = %s
            ORDER BY m.номер_места;
        """, (рейс_id,))
        return cur.fetchall()
    except Exception as e:
        error("Ошибка мест", str(e))
        return []
    finally:
        conn.close()

def get_flight_info(рейс_id):
    conn = подключиться_к_бд()
    if not conn:
        return None
    cur = conn.cursor()
    try:
        cur.execute("SELECT номер_рейса, откуда, куда, дата_вылета, время_вылета, цена FROM рейс WHERE рейс_ид=%s;", (рейс_id,))
        return cur.fetchone()
    except Exception as e:
        error("Ошибка получения рейса", str(e))
        return None
    finally:
        conn.close()

# Окно оформления (бронь / покупка)

def окно_оформления(рейс_id, место_ид, номер_места, статус, брони, refresh_cb):

    fi = get_flight_info(рейс_id)
    if fi:
        номер_рейса, откуда_, куда_, дата_вылета, время_вылета, цена = fi
        маршрут = f"{откуда_} - {куда_}"
        дата_str = дата_вылета.strftime("%Y-%m-%d") if isinstance(дата_вылета, (datetime.date, datetime.datetime)) else str(дата_вылета)
        try:
            время_str = время_вылета.strftime("%H:%M") if hasattr(время_вылета, "strftime") else str(время_вылета)
        except:
            время_str = str(время_вылета)
    else:
        номер_рейса = маршрут = дата_str = время_str = ""
        цена = 0.0

    modal = Toplevel(root)
    modal.title(f"Место {номер_места} — Рейс {номер_рейса}")
    modal.geometry("720x520")
    modal.configure(bg=BG)
    modal.grab_set()

    nb = ttk.Notebook(modal)
    nb.pack(fill=BOTH, expand=True, padx=10, pady=10)

    fields = [("ФИО*", "fio"),
              ("Серия паспорта*", "pass_series"),
              ("Номер паспорта*", "pass_no"),
              ("Загранпаспорт", "zag"),
              ("E-mail*", "email"),
              ("Телефон*", "tel")]

 # Вкладка: Бронирование
    fr_book = Frame(nb, bg=BG)
    nb.add(fr_book, text="Бронирование")
    Label(fr_book, text=f"Бронирование — {маршрут} {дата_str} {время_str}", bg=BG, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor=W, padx=8, pady=6)
    book_entries = {}
    for label, key in fields:
        Label(fr_book, text=label, bg=BG, fg=FG).pack(anchor=W, padx=10, pady=(6,0))
        e = Entry(fr_book, bg=ENTRY_BG, fg=FG)
        e.pack(fill=X, padx=12, pady=(0,4))
        book_entries[key] = e

    def do_booking():
        fio = book_entries["fio"].get().strip()
        series = book_entries["pass_series"].get().strip()
        pass_no = book_entries["pass_no"].get().strip()
        if not fio or not series or not pass_no or not book_entries["email"].get().strip() or not book_entries["tel"].get().strip():
            warn("Ошибка", "Заполните все обязательные поля (ФИО, серия паспорта, номер паспорта, email, телефон).")
            return
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("SELECT пассажир_ид FROM пассажир WHERE серия_паспорта=%s AND номер_паспорта=%s LIMIT 1;",
                        (series, pass_no))
            r = cur.fetchone()
            if r:
                pid = r[0]
                cur.execute("""UPDATE пассажир SET фио=%s, серия_паспорта=%s, номер_паспорта=%s, загранпаспорт=%s, email=%s, телефон=%s WHERE пассажир_ид=%s;""",
                            (fio, series, pass_no, book_entries["zag"].get().strip() or None, book_entries["email"].get().strip() or None, book_entries["tel"].get().strip() or None, pid))
            else:
                cur.execute("""INSERT INTO пассажир (фио, серия_паспорта, номер_паспорта, загранпаспорт, email, телефон) VALUES (%s,%s,%s,%s,%s,%s) RETURNING пассажир_ид;""",
                            (fio, series, pass_no, book_entries["zag"].get().strip() or None, book_entries["email"].get().strip() or None, book_entries["tel"].get().strip() or None))
                pid = cur.fetchone()[0]
            cur.execute("SELECT бронирование_ид FROM бронирование WHERE рейс_ид=%s AND место_ид=%s LIMIT 1;", (рейс_id, место_ид))
            b = cur.fetchone()
            if b:
                cur.execute("UPDATE бронирование SET пассажир_ид=%s, дата_бронирования=NOW() WHERE бронирование_ид=%s;", (pid, b[0]))
                брони_id = b[0]
            else:
                cur.execute("INSERT INTO бронирование (рейс_ид, место_ид, пассажир_ид) VALUES (%s,%s,%s) RETURNING бронирование_ид;", (рейс_id, место_ид, pid))
                брони_id = cur.fetchone()[0]
            conn.commit()
            лог("Бронирование", f"Рейс {номер_рейса}, место {номер_места}, пассажир {fio}, серия {series}, паспорт {pass_no}")
            info("Готово", f"Место {номер_места} забронировано (ID брони {брони_id}).")
            modal.destroy()
            refresh_cb()
        except Exception as e:
            conn.rollback()
            error("Ошибка бронирования", str(e))
        finally:
            conn.close()

    ttk.Button(fr_book, text="Забронировать", command=do_booking).pack(pady=10)

# Вкладка: Покупка
    fr_buy = Frame(nb, bg=BG)
    nb.add(fr_buy, text="Покупка")
    Label(fr_buy, text=f"Покупка — {маршрут} {дата_str} {время_str}", bg=BG, fg=FG, font=("Segoe UI", 11, "bold")).pack(anchor=W, padx=8, pady=6)
    buy_entries = {}
    for label, key in fields:
        Label(fr_buy, text=label, bg=BG, fg=FG).pack(anchor=W, padx=10, pady=(6,0))
        e = Entry(fr_buy, bg=ENTRY_BG, fg=FG)
        e.pack(fill=X, padx=12, pady=(0,4))
        buy_entries[key] = e

    def load_from_booking_if_any():
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("""
                SELECT p.фио, p.серия_паспорта, p.номер_паспорта, p.загранпаспорт, p.email, p.телефон
                FROM бронирование b
                JOIN пассажир p ON b.пассажир_ид = p.пассажир_ид
                WHERE b.рейс_ид=%s AND b.место_ид=%s
                ORDER BY b.дата_бронирования DESC LIMIT 1;
            """, (рейс_id, место_ид))
            r = cur.fetchone()
            if not r:
                info("Нет брони", "Бронирование по этому месту не найдено.")
                return
            keys = [k for _,k in fields]
            for i,k in enumerate(keys):
                buy_entries[k].delete(0, END)
                buy_entries[k].insert(0, r[i] if r[i] is not None else "")
            info("Данные", "Данные из брони подставлены.")
        except Exception as e:
            error("Ошибка", str(e))
        finally:
            conn.close()

    def do_purchase():
        fio = buy_entries["fio"].get().strip()
        series = buy_entries["pass_series"].get().strip()
        pass_no = buy_entries["pass_no"].get().strip()
        if not fio or not series or not pass_no or not buy_entries["email"].get().strip() or not buy_entries["tel"].get().strip():
            warn("Ошибка", "Заполните все обязательные поля (ФИО, серия паспорта, номер паспорта, email, телефон).")
            return
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("SELECT пассажир_ид FROM пассажир WHERE серия_паспорта=%s AND номер_паспорта=%s LIMIT 1;",
                        (series, pass_no))
            r = cur.fetchone()
            if r:
                pid = r[0]
                cur.execute("""UPDATE пассажир SET фио=%s, серия_паспорта=%s, номер_паспорта=%s, загранпаспорт=%s, email=%s, телефон=%s WHERE пассажир_ид=%s;""",
                            (fio, series, pass_no, buy_entries["zag"].get().strip() or None, buy_entries["email"].get().strip() or None, buy_entries["tel"].get().strip() or None, pid))
            else:
                cur.execute("""INSERT INTO пассажир (фио, серия_паспорта, номер_паспорта, загранпаспорт, email, телефон) VALUES (%s,%s,%s,%s,%s,%s) RETURNING пассажир_ид;""",
                            (fio, series, pass_no, buy_entries["zag"].get().strip() or None, buy_entries["email"].get().strip() or None, buy_entries["tel"].get().strip() or None))
                pid = cur.fetchone()[0]
            cur.execute("""INSERT INTO билет (рейс_ид, место_ид, пассажир_ид, дата_покупки) VALUES (%s,%s,%s,%s) RETURNING билет_ид;""",
                        (рейс_id, место_ид, pid, datetime.datetime.now()))
            bid = cur.fetchone()[0]
            cur.execute("UPDATE место SET свободно=FALSE WHERE место_ид=%s;", (место_ид,))
            cur.execute("DELETE FROM бронирование WHERE рейс_ид=%s AND место_ид=%s;", (рейс_id, место_ид))
            conn.commit()
            лог("Покупка", f"БилетID={bid}, рейс={номер_рейса}, место={номер_места}, пассажир={fio}, серия {series}, паспорт {pass_no}, цена={float(цена):.2f}")
            info("Готово", f"Билет оформлен (ID {bid}).")
            modal.destroy()
            refresh_cb()
        except Exception as e:
            conn.rollback()
            error("Ошибка покупки", str(e))
        finally:
            conn.close()
    ttk.Button(fr_buy, text="Подставить данные из брони (если есть)", command=load_from_booking_if_any).pack(pady=6)
    ttk.Button(fr_buy, text="Оформить покупку", command=do_purchase).pack(pady=6)
    ttk.Button(modal, text="Отмена", command=modal.destroy).pack(side=BOTTOM, pady=8)


# шапка, отчёты, фильтры, таблица рейсов

top_frame = Frame(root, bg=BG)
top_frame.pack(fill=X, pady=6, padx=8)
Label(top_frame, text="Рабочее место кассира", bg=BG, fg=FG, font=("Segoe UI", 18, "bold")).pack(side=LEFT, pady=6)

def открыть_отчеты():
    win = Toplevel(root)
    win.title("Отчёты — кассир")
    win.geometry("720x480")
    win.configure(bg=BG)

    Label(win, text="Отчёты", bg=BG, fg=FG, font=("Segoe UI", 14, "bold")).pack(pady=8)

    def show_sold_tickets():
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("""
                SELECT b.билет_ид, r.номер_рейса, (r.откуда || ' - ' || r.куда) AS маршрут,
                       m.номер_места, p.фио, p.серия_паспорта, p.номер_паспорта, b.дата_покупки, r.цена
                FROM билет b
                JOIN рейс r ON b.рейс_ид = r.рейс_ид
                JOIN место m ON b.место_ид = m.место_ид
                JOIN пассажир p ON b.пассажир_ид = p.пассажир_ид
                ORDER BY b.дата_покупки DESC;
            """)
            rows = cur.fetchall()
        except Exception as e:
            conn.close()
            error("Ошибка", str(e))
            return
        conn.close()

        rep = Toplevel(win)
        rep.title("Проданные билеты")
        rep.geometry("1200x600")
        rep.configure(bg=BG)

        cols = ["ID билета", "Номер рейса", "Маршрут", "Место", "ФИО", "Серия", "Номер пасп.", "Дата покупки", "Цена"]
        tree = ttk.Treeview(rep, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=130, anchor=CENTER)
        for row in rows:
            tree.insert("", END, values=row)
        tree.pack(fill=BOTH, expand=True, padx=10, pady=10)
        ttk.Button(rep, text="Закрыть", command=rep.destroy).pack(pady=8)

    def show_free_seats():
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("""
                SELECT r.номер_рейса, r.откуда, r.куда, m.номер_места
                FROM рейс r JOIN место m ON m.рейс_ид = r.рейс_ид
                WHERE m.свободно = TRUE
                ORDER BY r.рейс_ид;
            """)
            rows = cur.fetchall()
        except Exception as e:
            conn.close()
            error("Ошибка", str(e))
            return
        conn.close()

        rep = Toplevel(win)
        rep.title("Свободные места")
        rep.geometry("800x600")
        rep.configure(bg=BG)

        cols = ["Номер рейса", "Откуда", "Куда", "Место"]
        tree = ttk.Treeview(rep, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=180, anchor=CENTER)
        for row in rows:
            tree.insert("", END, values=row)
        tree.pack(fill=BOTH, expand=True, padx=10, pady=10)
        ttk.Button(rep, text="Закрыть", command=rep.destroy).pack(pady=8)
    def show_log():
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("""
                   SELECT журнал_ид, дата_время, действие, детали
                   FROM журнал
                   ORDER BY дата_время DESC;
               """)
            rows = cur.fetchall()
        except Exception as e:
            conn.close()
            error("Ошибка", str(e))
            return
        conn.close()

        rep = Toplevel(win)
        rep.title("Журнал действий кассира")
        rep.geometry("1100x600")
        rep.configure(bg=BG)

        Label(rep, text="Журнал действий кассира", bg=BG, fg=FG, font=("Segoe UI", 14, "bold")).pack(pady=8)

        cols = ["ID", "Дата и время", "Действие", "Детали"]
        tree = ttk.Treeview(rep, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, anchor=CENTER, width=250)
        for row in rows:
            tree.insert("", END, values=row)
        tree.pack(fill=BOTH, expand=True, padx=10, pady=10)

        ttk.Button(rep, text="Закрыть", command=rep.destroy).pack(pady=8)

    ttk.Button(win, text="Проданные билеты", command=show_sold_tickets).pack(pady=8, padx=12, anchor=W)
    ttk.Button(win, text="Свободные места", command=show_free_seats).pack(pady=8, padx=12, anchor=W)
    ttk.Button(win, text="Журнал действий кассира", command=show_log).pack(pady=8, padx=12, anchor=W)
    ttk.Button(win, text="Закрыть", command=win.destroy).pack(pady=12)

# Панель фильтров

filter_frame = Frame(root, bg=BG)
filter_frame.pack(fill=X, padx=8)

Label(filter_frame, text="Откуда:", bg=BG, fg=FG).pack(side=LEFT, padx=6)
entry_from = Entry(filter_frame, bg=ENTRY_BG, fg=FG)
entry_from.pack(side=LEFT, padx=4)

Label(filter_frame, text="Куда:", bg=BG, fg=FG).pack(side=LEFT, padx=6)
entry_to = Entry(filter_frame, bg=ENTRY_BG, fg=FG)
entry_to.pack(side=LEFT, padx=4)

ttk.Button(
    filter_frame,
    text="Обновить",
    command=lambda: загрузить_рейсы(tree_flights, entry_from, entry_to)
).pack(side=LEFT, padx=8)

# Таблица рейсов

cols = ("рейс_ид", "номер_рейса", "откуда", "куда", "дата", "время", "цена", "свободно")
tree_flights = ttk.Treeview(root, columns=cols, show="headings", height=18)
headers = {
    "рейс_ид": "ID",
    "номер_рейса": "Номер",
    "откуда": "Откуда",
    "куда": "Куда",
    "дата": "Дата",
    "время": "Время",
    "цена": "Цена (₽)",
    "свободно": "Свободно мест"
}
for c in cols:
    tree_flights.heading(c, text=headers[c], command=lambda col=c: on_sort_column(col))
    tree_flights.column(c, anchor=CENTER, width=200)
tree_flights.pack(fill=BOTH, expand=True, padx=10, pady=10)

def on_sort_column(col_key):
    mapping = {
        "рейс_ид": "r.рейс_ид",
        "номер_рейса": "r.номер_рейса",
        "откуда": "r.откуда",
        "куда": "r.куда",
        "дата": "r.дата_вылета",
        "время": "r.время_вылета",
        "цена": "r.цена",
        "свободно": "свободно"
    }
    field = mapping.get(col_key, "r.рейс_ид")
    if sort_state["field_sql"] == field:
        sort_state["direction"] = "DESC" if sort_state["direction"] == "ASC" else "ASC"
    else:
        sort_state["field_sql"] = field
        sort_state["direction"] = "ASC"
    sort_state["col_key"] = col_key
    for c in cols:
        txt = headers[c]
        if c == sort_state["col_key"]:
            txt = txt + (" ▲" if sort_state["direction"] == "ASC" else " ▼")
        tree_flights.heading(c, text=txt, command=lambda col=c: on_sort_column(col))
    загрузить_рейсы(tree_flights, entry_from, entry_to)

# Кнопки управления

btn_frame = Frame(root, bg=BG)
btn_frame.pack(fill=X, padx=8, pady=6)


ttk.Button(btn_frame, text="Отчёты", command=открыть_отчеты).pack(side=LEFT, padx=6, pady=4)
ttk.Button(btn_frame, text="Выход", command=root.destroy).pack(side=RIGHT, padx=6, pady=4)
btn_frame = Frame(root, bg=BG)
ttk.Button(btn_frame, text="Выход", command=root.destroy).pack(side=RIGHT, padx=6)

def on_double_flight(event):
    sel = tree_flights.selection()
    if not sel:
        return
    vals = tree_flights.item(sel[0], "values")
    рейс_id = vals[0]
    show_seats_window(рейс_id)

tree_flights.bind("<Double-1>", on_double_flight)


# Окно мест (с кнопками Отменить бронь и Вернуть билет)

def show_seats_window(рейс_id):
    win = Toplevel(root)
    win.title(f"Места — рейс {рейс_id}")
    win.geometry("820x760")
    win.configure(bg=BG)
    win.grab_set()

    fi = get_flight_info(рейс_id)
    if fi:
        nr, ot, kd, d, t, pric = fi
        lbltxt = f"{ot} → {kd}  {d} {t} ({nr})"
    else:
        lbltxt = f"Рейс {рейс_id}"
    Label(win, text=lbltxt, bg=BG, fg=FG, font=("Segoe UI", 14, "bold")).pack(pady=8)

    cols_s = ("номер", "статус")
    tree_s = ttk.Treeview(win, columns=cols_s, show="headings", height=28)
    tree_s.heading("номер", text="Номер места")
    tree_s.heading("статус", text="Статус")
    tree_s.column("номер", anchor=CENTER, width=360)
    tree_s.column("статус", anchor=CENTER, width=200)
    tree_s.pack(fill=BOTH, expand=True, padx=10, pady=10)

# правая панель действий

    side_frame = Frame(win, bg=BG)
    side_frame.pack(fill=X, padx=12, pady=6)

    lbl_sel = Label(side_frame, text="Выбрано: —", bg=BG, fg=FG)
    lbl_sel.pack(anchor=W, padx=6)

    def load_seats():
        rows = get_seats_with_status(рейс_id)
        tree_s.delete(*tree_s.get_children())
        for r in rows:
            место_id = r[0]; номер = r[1]; свободно = r[2]; брони_id = r[3]
            if not свободно:
                статус = "Продано"
            elif брони_id is not None:
                статус = "Забронировано"
            else:
                статус = "Свободно"
            tree_s.insert("", END, values=(номер, статус), tags=(место_id,))
        lbl_sel.config(text="Выбрано: —")
    load_seats()

    selected_place = {"место_id": None, "номер": None, "статус": None}

    def on_select(event):
        sel = tree_s.selection()
        if not sel:
            return
        item = sel[0]
        vals = tree_s.item(item, "values")
        tags = tree_s.item(item, "tags")
        selected_place["номер"] = vals[0]
        selected_place["статус"] = vals[1]
        selected_place["место_id"] = tags[0] if tags else None
        lbl_sel.config(text=f"Выбрано: {selected_place['номер']} — {selected_place['статус']}")

    tree_s.bind("<<TreeviewSelect>>", on_select)

 # Кнопки действий окно рейсов
    def открыть_окно_оформления_sel():
        if not selected_place["место_id"]:
            warn("Ошибка", "Выберите место")
            return
        rows = get_seats_with_status(рейс_id)
        брони_row = None
        for r in rows:
            if r[0] == int(selected_place["место_id"]):
                брони_row = r
                break
        окно_оформления(рейс_id, int(selected_place["место_id"]), selected_place["номер"], selected_place["статус"], брони_row, load_seats)

    def отмена_брони_sel():
        if not selected_place["место_id"]:
            warn("Ошибка", "Выберите место")
            return
        if selected_place["статус"] != "Забронировано":
            warn("Ошибка", "Для этого места нет брони")
            return
        if not ask_yes_no("Подтвердить", f"Удалить бронь для места {selected_place['номер']}?"):
            return
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("DELETE FROM бронирование WHERE место_ид=%s AND рейс_ид=%s;", (selected_place["место_id"], рейс_id))
            conn.commit()
            лог("Отмена брони", f"Рейс {рейс_id}, место {selected_place['номер']}")
            info("Готово", "Бронь отменена.")
            load_seats()
        except Exception as e:
            conn.rollback()
            error("Ошибка отмены брони", str(e))
        finally:
            conn.close()

    def возврат_билета_sel():
        if not selected_place["место_id"]:
            warn("Ошибка", "Выберите место")
            return
        if selected_place["статус"] != "Продано":
            warn("Ошибка", "Это место не продано")
            return
        conn = подключиться_к_бд()
        if not conn:
            error("БД", "Нет подключения")
            return
        cur = conn.cursor()
        try:
            cur.execute("SELECT билет_ид, пассажир_ид, рейс_ид FROM билет WHERE место_ид=%s AND рейс_ид=%s LIMIT 1;", (selected_place["место_id"], рейс_id))
            r = cur.fetchone()
            if not r:
                warn("Не найдено", "Билет не найден")
                conn.close()
                return
            bid = r[0]
            cur.execute("SELECT номер_рейса, цена FROM рейс WHERE рейс_ид=%s LIMIT 1;", (рейс_id,))
            fr = cur.fetchone()
            nr = fr[0] if fr else ""
            price = float(fr[1]) if fr and fr[1] is not None else 0.0
            if not ask_yes_no("Подтвердить", f"Вернуть билет ID={bid} и освободить место {selected_place['номер']}?"):
                conn.close()
                return
            cur.execute("DELETE FROM билет WHERE билет_ид=%s;", (bid,))
            cur.execute("UPDATE место SET свободно=TRUE WHERE место_ид=%s;", (selected_place["место_id"],))
            conn.commit()
            лог("Возврат", f"БилетID={bid}, рейс={nr}, место={selected_place['номер']}, сумма={price:.2f}")
            info("Готово", f"Билет {bid} возвращён, место освобождено.")
            load_seats()
        except Exception as e:
            conn.rollback()
            error("Ошибка возврата", str(e))
        finally:
            conn.close()

    btns_frame = Frame(win, bg=BG)
    btns_frame.pack(fill=X, padx=10, pady=6)
    ttk.Button(btns_frame, text="Оформить / Бронировать", command=открыть_окно_оформления_sel).pack(side=LEFT, padx=6)
    ttk.Button(btns_frame, text="Отменить бронь", command=отмена_брони_sel).pack(side=LEFT, padx=6)
    ttk.Button(btns_frame, text="Вернуть билет", command=возврат_билета_sel).pack(side=LEFT, padx=6)
    ttk.Button(btns_frame, text="Обновить список", command=load_seats).pack(side=RIGHT, padx=6)
    ttk.Button(win, text="Закрыть", command=win.destroy).pack(pady=8)

загрузить_рейсы(tree_flights, entry_from, entry_to)
root.mainloop()