"""
restaurant_pos_full.py
Single-file Restaurant POS (Tkinter + SQLite)
Features:
 - Login (admin/waiter/chef/cashier)
 - Table management
 - Order entry (menu -> order items -> send to kitchen)
 - Kitchen screen (Pending / Cooking / Served / Completed)
 - Cashier / Billing (generate and save bill file)
 - SQLite auto-init + sample data
"""

import os
import sqlite3
import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

DB_FILE = "restaurant_pos.db"
BILLS_DIR = "bills"

# ------------------------------
# Database initialization
# ------------------------------
def init_db():
    os.makedirs(BILLS_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON;")
    c = conn.cursor()

    # Users
    c.execute("""
    CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )""")

    # Tables
    c.execute("""
    CREATE TABLE IF NOT EXISTS tables(
        table_id INTEGER PRIMARY KEY AUTOINCREMENT,
        table_no TEXT UNIQUE,
        status TEXT
    )""")

    # Menu
    c.execute("""
    CREATE TABLE IF NOT EXISTS menu(
        item_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        price REAL
    )""")

    # Orders
    c.execute("""
    CREATE TABLE IF NOT EXISTS orders(
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        table_id INTEGER,
        status TEXT,
        created_at TEXT,
        FOREIGN KEY(table_id) REFERENCES tables(table_id)
    )""")

    # Order items
    c.execute("""
    CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        item_id INTEGER,
        qty INTEGER,
        FOREIGN KEY(order_id) REFERENCES orders(order_id),
        FOREIGN KEY(item_id) REFERENCES menu(item_id)
    )""")

    # Bills
    c.execute("""
    CREATE TABLE IF NOT EXISTS bills(
        bill_id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        total REAL,
        paid REAL,
        balance REAL,
        created_at TEXT,
        FOREIGN KEY(order_id) REFERENCES orders(order_id)
    )""")

    # Insert seed/sample data (use OR IGNORE to avoid duplicates)
    try:
        c.execute("INSERT OR IGNORE INTO users(username,password,role) VALUES ('admin','admin','admin')")
        c.execute("INSERT OR IGNORE INTO users(username,password,role) VALUES ('waiter','1234','waiter')")
        c.execute("INSERT OR IGNORE INTO users(username,password,role) VALUES ('chef','1234','chef')")
        c.execute("INSERT OR IGNORE INTO users(username,password,role) VALUES ('cashier','1234','cashier')")

        # Tables T1..T8
        for i in range(1, 9):
            c.execute("INSERT OR IGNORE INTO tables(table_no,status) VALUES (?, ?)", (f"T{i}", "Available"))

        # Menu items
        sample_menu = [
            ("Margherita Pizza", 250.0),
            ("Veg Burger", 120.0),
            ("Chicken Biryani", 220.0),
            ("Pasta Alfredo", 180.0),
            ("French Fries", 70.0),
            ("Iced Tea", 40.0),
            ("Gulab Jamun (2pc)", 60.0)
        ]
        for name, price in sample_menu:
            c.execute("INSERT OR IGNORE INTO menu(name,price) VALUES (?,?)", (name, price))

        conn.commit()
    finally:
        conn.close()

# ------------------------------
# DB helper
# ------------------------------
def get_conn():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

# ------------------------------
# Application
# ------------------------------
class POSApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Restaurant POS (Tkinter + SQLite)")
        self.root.geometry("1100x650")
        self.conn = get_conn()
        self.user = None  # (user_id, username, role)
        self.current_order_items = []  # used in order entry: list of tuples (item_id, name, price, qty)
        self.auto_refresh_ms = 4000  # kitchen auto-refresh interval (ms)
        self.show_login()

    # --------------------------
    # Login Screen
    # --------------------------
    def show_login(self):
        self.clear_root()
        frm = ttk.Frame(self.root, padding=20)
        frm.pack(expand=True)

        lbl = ttk.Label(frm, text="Restaurant POS — Login", font=("Helvetica", 18, "bold"))
        lbl.grid(row=0, column=0, columnspan=2, pady=(0,12))

        ttk.Label(frm, text="Username:").grid(row=1, column=0, sticky="e", padx=6, pady=6)
        username_entry = ttk.Entry(frm)
        username_entry.grid(row=1, column=1, sticky="w")

        ttk.Label(frm, text="Password:").grid(row=2, column=0, sticky="e", padx=6, pady=6)
        password_entry = ttk.Entry(frm, show="*")
        password_entry.grid(row=2, column=1, sticky="w")

        def attempt_login(event=None):
            username = username_entry.get().strip()
            password = password_entry.get().strip()
            if not username or not password:
                messagebox.showwarning("Login", "Please enter username and password.")
                return
            cur = self.conn.cursor()
            cur.execute("SELECT user_id, username, role FROM users WHERE username=? AND password=?", (username, password))
            row = cur.fetchone()
            if row:
                self.user = row  # (user_id, username, role)
                messagebox.showinfo("Login", f"Welcome {self.user[1]} ({self.user[2]})")
                self.show_main()
            else:
                messagebox.showerror("Login", "Invalid credentials.")

        btn = ttk.Button(frm, text="Login", command=attempt_login)
        btn.grid(row=3, column=0, columnspan=2, pady=12)

        # convenience: sample credentials hint
        hint = ttk.Label(frm, text="Sample: admin/admin  |  waiter/1234  |  chef/1234  |  cashier/1234", foreground="gray")
        hint.grid(row=4, column=0, columnspan=2, pady=(6,0))

        username_entry.focus()
        self.root.bind("<Return>", attempt_login)

    # --------------------------
    # Main Dashboard
    # --------------------------
    def show_main(self):
        self.clear_root()
        top = ttk.Frame(self.root)
        top.pack(fill="x", pady=6)
        ttk.Label(top, text=f"Logged in as: {self.user[1]} ({self.user[2]})", font=("Arial", 11)).pack(side="left", padx=8)
        ttk.Button(top, text="Logout", command=self.logout).pack(side="right", padx=8)

        body = ttk.Frame(self.root, padding=12)
        body.pack(fill="both", expand=True)

        ttk.Label(body, text="Select Module", font=("Helvetica", 16)).pack(pady=8)
        btn_frame = ttk.Frame(body)
        btn_frame.pack(pady=10)

        ttk.Button(btn_frame, text="Table Management", width=22, command=self.show_table_management).grid(row=0, column=0, padx=8, pady=8)
        ttk.Button(btn_frame, text="Order Entry", width=22, command=self.show_order_entry).grid(row=0, column=1, padx=8, pady=8)
        ttk.Button(btn_frame, text="Kitchen Screen", width=22, command=self.show_kitchen_screen).grid(row=1, column=0, padx=8, pady=8)
        ttk.Button(btn_frame, text="Cashier / Billing", width=22, command=self.show_cashier_screen).grid(row=1, column=1, padx=8, pady=8)

        # Admin-only tools
        if self.user[2] == "admin":
            ttk.Button(btn_frame, text="Menu Editor (Admin)", width=22, command=self.show_menu_editor).grid(row=2, column=0, padx=8, pady=8)
            ttk.Button(btn_frame, text="User Editor (Admin)", width=22, command=self.show_user_editor).grid(row=2, column=1, padx=8, pady=8)

    def logout(self):
        self.user = None
        try:
            self.conn.close()
        except:
            pass
        self.conn = get_conn()
        self.show_login()

    # --------------------------
    # Table Management
    # --------------------------
    def show_table_management(self):
        self.clear_root()
        header = ttk.Frame(self.root)
        header.pack(fill="x", pady=6)
        ttk.Button(header, text="Back", command=self.show_main).pack(side="left", padx=6)
        ttk.Label(header, text="Table Management", font=("Helvetica", 14)).pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=12)
        body.pack(fill="both", expand=True)

        canvas = tk.Canvas(body)
        canvas.pack(side="left", fill="both", expand=True)
        frame = ttk.Frame(canvas)
        vsb = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        vsb.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=vsb.set)
        canvas.create_window((0,0), window=frame, anchor='nw')

        def on_config(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
        frame.bind("<Configure>", on_config)

        def load_tables():
            for w in frame.winfo_children():
                w.destroy()
            cur = self.conn.cursor()
            cur.execute("SELECT table_id, table_no, status FROM tables ORDER BY table_no")
            rows = cur.fetchall()
            for i, (tid, tno, status) in enumerate(rows):
                txt = f"{tno}\n{status}"
                btn = tk.Button(frame, text=txt, width=14, height=4, command=lambda tid=tid: toggle(tid))
                btn.grid(row=i//4, column=i%4, padx=8, pady=8)
                if status == "Available":
                    btn.configure(bg="#cbe7c9")
                else:
                    btn.configure(bg="#ffd6a5")

        def toggle(table_id):
            cur = self.conn.cursor()
            cur.execute("SELECT status, table_no FROM tables WHERE table_id=?", (table_id,))
            row = cur.fetchone()
            if not row:
                return
            status, table_no = row
            if status == "Available":
                # open table: set Occupied and create order
                now = datetime.datetime.now().isoformat()
                cur.execute("UPDATE tables SET status=? WHERE table_id=?", ("Occupied", table_id))
                cur.execute("INSERT INTO orders(table_id,status,created_at) VALUES(?,?,?)", (table_id, "Pending", now))
                self.conn.commit()
                messagebox.showinfo("Table Opened", f"{table_no} opened and order created.")
            else:
                # try to close: if unpaid orders exist, prompt
                cur.execute("""
                    SELECT o.order_id FROM orders o
                    LEFT JOIN bills b ON o.order_id=b.order_id
                    WHERE o.table_id=? AND (o.status!='Completed' OR b.bill_id IS NULL)
                """, (table_id,))
                bad = cur.fetchall()
                if bad:
                    ans = messagebox.askyesno("Force Close", f"{table_no} has open/unbilled orders. Force close?")
                    if not ans:
                        return
                cur.execute("UPDATE tables SET status=? WHERE table_id=?", ("Available", table_id))
                self.conn.commit()
                messagebox.showinfo("Table Closed", f"{table_no} set to Available.")
            load_tables()

        load_tables()

    # --------------------------
    # Order Entry
    # --------------------------
    def show_order_entry(self):
        self.clear_root()
        header = ttk.Frame(self.root)
        header.pack(fill="x", pady=6)
        ttk.Button(header, text="Back", command=self.show_main).pack(side="left", padx=6)
        ttk.Label(header, text="Order Entry", font=("Helvetica", 14)).pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=8)
        body.pack(fill="both", expand=True)

        # Left: Tables (select)
        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=6)
        ttk.Label(left, text="Tables").pack()
        tables_tree = ttk.Treeview(left, columns=("status",), show="headings", height=14)
        tables_tree.heading("status", text="Status")
        tables_tree.pack()
        self.refresh_tables_tree(tables_tree)

        # Center: Menu + qty
        center = ttk.Frame(body)
        center.pack(side="left", fill="both", expand=True, padx=6)
        ttk.Label(center, text="Menu").pack()
        menu_tree = ttk.Treeview(center, columns=("price",), show="headings", height=14)
        menu_tree.heading("price", text="Price")
        menu_tree.pack(fill="both", expand=True)
        self.load_menu_into_tree(menu_tree)

        qty_frame = ttk.Frame(center)
        qty_frame.pack(pady=6)
        ttk.Label(qty_frame, text="Qty").grid(row=0, column=0)
        qty_spin = tk.Spinbox(qty_frame, from_=1, to=50, width=6)
        qty_spin.grid(row=0, column=1, padx=6)
        add_btn = ttk.Button(qty_frame, text="Add to Order")
        add_btn.grid(row=0, column=2, padx=6)

        # Right: Current Order Items
        right = ttk.Frame(body)
        right.pack(side="right", fill="y", padx=6)
        ttk.Label(right, text="Current Order").pack()
        order_tree = ttk.Treeview(right, columns=("name","qty","price","total"), show="headings", height=14)
        for c in ("name","qty","price","total"):
            order_tree.heading(c, text=c.title())
        order_tree.pack()
        send_btn = ttk.Button(right, text="Send to Kitchen")
        send_btn.pack(pady=8)
        clear_btn = ttk.Button(right, text="Clear Current Order")
        clear_btn.pack(pady=4)

        # State for current table/order
        state = {"table_id": None, "order_id": None}

        def on_table_select(event):
            sel = tables_tree.selection()
            if not sel:
                return
            tid = int(sel[0])
            state["table_id"] = tid
            cur = self.conn.cursor()
            cur.execute("SELECT order_id, status FROM orders WHERE table_id=? ORDER BY order_id DESC LIMIT 1", (tid,))
            r = cur.fetchone()
            if r:
                state["order_id"] = r[0]
            else:
                # create new order record for table if none exists
                now = datetime.datetime.now().isoformat()
                cur.execute("INSERT INTO orders(table_id,status,created_at) VALUES(?,?,?)", (tid, "Pending", now))
                self.conn.commit()
                state["order_id"] = cur.lastrowid
            # load items for that order into order_tree
            load_order_items_into_tree(state["order_id"], order_tree)

        tables_tree.bind("<<TreeviewSelect>>", on_table_select)

        def load_order_items_into_tree(order_id, tree):
            tree.delete(*tree.get_children())
            cur = self.conn.cursor()
            cur.execute("""SELECT m.name, oi.qty, m.price, (oi.qty * m.price) as total
                           FROM order_items oi JOIN menu m ON oi.item_id = m.item_id
                           WHERE oi.order_id = ?""", (order_id,))
            for name, qty, price, total in cur.fetchall():
                tree.insert("", "end", values=(name, qty, f"{price:.2f}", f"{total:.2f}"))

        def add_to_current_order():
            sel = menu_tree.selection()
            if not sel:
                messagebox.showwarning("Add", "Select a menu item first.")
                return
            if state["order_id"] is None:
                messagebox.showwarning("Table", "Select a table first (create/select an order).")
                return
            item_id = int(sel[0])
            try:
                qty = int(qty_spin.get())
            except:
                qty = 1
            cur = self.conn.cursor()
            # If the same item exists for that order, update qty
            cur.execute("SELECT id, qty FROM order_items WHERE order_id=? AND item_id=?", (state["order_id"], item_id))
            r = cur.fetchone()
            if r:
                new_qty = r[1] + qty
                cur.execute("UPDATE order_items SET qty=? WHERE id=?", (new_qty, r[0]))
            else:
                cur.execute("INSERT INTO order_items(order_id,item_id,qty) VALUES(?,?,?)", (state["order_id"], item_id, qty))
            # ensure order status pending so kitchen sees it
            cur.execute("UPDATE orders SET status=? WHERE order_id=?", ("Pending", state["order_id"]))
            self.conn.commit()
            load_order_items_into_tree(state["order_id"], order_tree)
            # mark table Occupied
            cur.execute("UPDATE tables SET status=? WHERE table_id=?", ("Occupied", state["table_id"]))
            self.conn.commit()
            self.refresh_tables_tree(tables_tree)

        add_btn.config(command=add_to_current_order)

        def send_to_kitchen():
            if state["order_id"] is None:
                messagebox.showwarning("Send", "Select a table/order first.")
                return
            # only send if there are items
            cur = self.conn.cursor()
            cur.execute("SELECT COUNT(*) FROM order_items WHERE order_id=?", (state["order_id"],))
            count = cur.fetchone()[0]
            if count == 0:
                messagebox.showwarning("Send", "No items in the order.")
                return
            cur.execute("UPDATE orders SET status=? WHERE order_id=?", ("Cooking", state["order_id"]))
            self.conn.commit()
            messagebox.showinfo("Kitchen", f"Order {state['order_id']} sent to kitchen.")
            load_order_items_into_tree(state["order_id"], order_tree)

        send_btn.config(command=send_to_kitchen)

        def clear_current_order():
            if state["order_id"] is None:
                return
            ans = messagebox.askyesno("Clear", "Clear all items in the current order? This will delete order items.")
            if not ans:
                return
            cur = self.conn.cursor()
            cur.execute("DELETE FROM order_items WHERE order_id=?", (state["order_id"],))
            self.conn.commit()
            order_tree.delete(*order_tree.get_children())
            messagebox.showinfo("Clear", "Order cleared.")

        clear_btn.config(command=clear_current_order)

    def refresh_tables_tree(self, tree):
        tree.delete(*tree.get_children())
        cur = self.conn.cursor()
        cur.execute("SELECT table_id, table_no, status FROM tables ORDER BY table_no")
        for tid, tno, status in cur.fetchall():
            tree.insert("", "end", iid=tid, values=(f"{tno} | {status}",))

    def load_menu_into_tree(self, tree):
        tree.delete(*tree.get_children())
        cur = self.conn.cursor()
        cur.execute("SELECT item_id, name, price FROM menu ORDER BY name")
        for iid, name, price in cur.fetchall():
            tree.insert("", "end", iid=iid, values=(name, f"{price:.2f}"))

    # --------------------------
    # Kitchen Screen
    # --------------------------
    def show_kitchen_screen(self):
        self.clear_root()
        header = ttk.Frame(self.root)
        header.pack(fill="x", pady=6)
        ttk.Button(header, text="Back", command=self.show_main).pack(side="left", padx=6)
        ttk.Label(header, text="Kitchen Screen", font=("Helvetica", 14)).pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=8)
        body.pack(fill="both", expand=True)

        columns = ("order_id", "table", "status", "items", "created_at")
        tree = ttk.Treeview(body, columns=columns, show="headings")
        tree.heading("order_id", text="Order ID")
        tree.heading("table", text="Table")
        tree.heading("status", text="Status")
        tree.heading("items", text="Items")
        tree.heading("created_at", text="Created")
        tree.pack(fill="both", expand=True)

        btn_frame = ttk.Frame(body)
        btn_frame.pack(pady=6)

        def refresh():
            tree.delete(*tree.get_children())
            cur = self.conn.cursor()
            cur.execute("""SELECT o.order_id, t.table_no, o.status, o.created_at
                           FROM orders o JOIN tables t ON o.table_id = t.table_id
                           WHERE o.status IN ('Pending','Cooking','Served')
                           ORDER BY o.created_at DESC""")
            for oid, tno, status, created in cur.fetchall():
                cur.execute("""SELECT m.name, oi.qty FROM order_items oi
                               JOIN menu m ON oi.item_id = m.item_id
                               WHERE oi.order_id=?""", (oid,))
                items = cur.fetchall()
                items_str = ", ".join([f"{name} x{qty}" for name, qty in items])
                tree.insert("", "end", values=(oid, tno, status, items_str, created))

        def mark_cooking():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Select", "Select order(s) first.")
                return
            cur = self.conn.cursor()
            for s in sel:
                oid = int(tree.item(s)["values"][0])
                cur.execute("UPDATE orders SET status=? WHERE order_id=?", ("Cooking", oid))
            self.conn.commit()
            refresh()

        def mark_served():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Select", "Select order(s) first.")
                return
            cur = self.conn.cursor()
            for s in sel:
                oid = int(tree.item(s)["values"][0])
                cur.execute("UPDATE orders SET status=? WHERE order_id=?", ("Served", oid))
            self.conn.commit()
            refresh()

        def mark_completed():
            sel = tree.selection()
            if not sel:
                messagebox.showwarning("Select", "Select order(s) first.")
                return
            cur = self.conn.cursor()
            for s in sel:
                oid = int(tree.item(s)["values"][0])
                cur.execute("UPDATE orders SET status=? WHERE order_id=?", ("Completed", oid))
                # free table if bill already exists for this order
                cur.execute("SELECT table_id FROM orders WHERE order_id=?", (oid,))
                row = cur.fetchone()
                if row:
                    table_id = row[0]
                    # if there is a bill, free the table
                    cur.execute("SELECT bill_id FROM bills WHERE order_id=?", (oid,))
                    if cur.fetchone():
                        cur.execute("UPDATE tables SET status=? WHERE table_id=?", ("Available", table_id))
            self.conn.commit()
            refresh()

        ttk.Button(btn_frame, text="Refresh", command=refresh).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Mark Cooking", command=mark_cooking).grid(row=0, column=1, padx=6)
        ttk.Button(btn_frame, text="Mark Served", command=mark_served).grid(row=0, column=2, padx=6)
        ttk.Button(btn_frame, text="Mark Completed", command=mark_completed).grid(row=0, column=3, padx=6)

        # auto-refresh
        def auto_refresh():
            try:
                refresh()
            except Exception:
                pass
            self.root.after(self.auto_refresh_ms, auto_refresh)

        refresh()
        auto_refresh()

    # --------------------------
    # Cashier / Billing
    # --------------------------
    def show_cashier_screen(self):
        self.clear_root()
        header = ttk.Frame(self.root)
        header.pack(fill="x", pady=6)
        ttk.Button(header, text="Back", command=self.show_main).pack(side="left", padx=6)
        ttk.Label(header, text="Cashier / Billing", font=("Helvetica", 14)).pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=8)
        body.pack(fill="both", expand=True)

        left = ttk.Frame(body)
        left.pack(side="left", fill="y", padx=6)
        ttk.Label(left, text="Orders to Bill").pack()
        orders_tree = ttk.Treeview(left, columns=("order_id","table","status","total"), show="headings", height=18)
        orders_tree.heading("order_id", text="Order ID")
        orders_tree.heading("table", text="Table")
        orders_tree.heading("status", text="Status")
        orders_tree.heading("total", text="Total")
        orders_tree.pack()

        right = ttk.Frame(body)
        right.pack(side="right", fill="both", expand=True, padx=6)
        ttk.Label(right, text="Order Items / Bill").pack()
        bill_tree = ttk.Treeview(right, columns=("item","qty","price","total"), show="headings", height=14)
        for col in ("item","qty","price","total"):
            bill_tree.heading(col, text=col.title())
        bill_tree.pack(fill="both", expand=True)

        total_var = tk.StringVar(value="0.00")

        def load_orders():
            orders_tree.delete(*orders_tree.get_children())
            cur = self.conn.cursor()
            cur.execute("""SELECT o.order_id, t.table_no, o.status,
                           (SELECT SUM(m.price * oi.qty) FROM order_items oi JOIN menu m ON oi.item_id=m.item_id WHERE oi.order_id=o.order_id) as total
                           FROM orders o JOIN tables t ON o.table_id=t.table_id
                           WHERE o.status IN ('Served','Completed','Cooking','Pending')
                           ORDER BY o.created_at DESC""")
            for oid, tno, status, total in cur.fetchall():
                # skip if already billed
                cur.execute("SELECT bill_id FROM bills WHERE order_id=?", (oid,))
                if cur.fetchone():
                    continue
                orders_tree.insert("", "end", iid=oid, values=(oid, tno, status, f"{(total or 0):.2f}"))

        def on_select_order(event):
            sel = orders_tree.selection()
            if not sel:
                return
            oid = int(sel[0])
            bill_tree.delete(*bill_tree.get_children())
            cur = self.conn.cursor()
            cur.execute("""SELECT m.name, oi.qty, m.price, (oi.qty * m.price) as total
                           FROM order_items oi JOIN menu m ON oi.item_id = m.item_id
                           WHERE oi.order_id = ?""", (oid,))
            total = 0.0
            for name, qty, price, row_total in cur.fetchall():
                bill_tree.insert("", "end", values=(name, qty, f"{price:.2f}", f"{row_total:.2f}"))
                total += row_total
            total_var.set(f"{total:.2f}")

        orders_tree.bind("<<TreeviewSelect>>", on_select_order)

        def make_payment():
            sel = orders_tree.selection()
            if not sel:
                messagebox.showwarning("Payment", "Select an order to bill.")
                return
            oid = int(sel[0])
            total = float(total_var.get())
            if total <= 0:
                messagebox.showwarning("Payment", "Total is zero.")
                return
            paid_str = simpledialog.askstring("Payment", f"Total ₹{total:.2f}\nEnter paid amount:")
            if paid_str is None:
                return
            try:
                paid = float(paid_str)
            except:
                messagebox.showerror("Payment", "Invalid amount.")
                return
            if paid < total:
                proceed = messagebox.askyesno("Partial Payment", "Paid amount is less than total. Continue and record partial payment?")
                if not proceed:
                    return
            balance = paid - total
            now = datetime.datetime.now().isoformat()
            cur = self.conn.cursor()
            cur.execute("INSERT INTO bills(order_id,total,paid,balance,created_at) VALUES(?,?,?,?,?)",
                        (oid, total, paid, balance, now))
            # mark order as Completed/Billed
            cur.execute("UPDATE orders SET status=? WHERE order_id=?", ("Completed", oid))
            # free table now that bill done
            cur.execute("SELECT table_id FROM orders WHERE order_id=?", (oid,))
            row = cur.fetchone()
            if row:
                tid = row[0]
                cur.execute("UPDATE tables SET status=? WHERE table_id=?", ("Available", tid))
            self.conn.commit()
            bill_id = cur.lastrowid
            self.write_bill_file(bill_id)
            messagebox.showinfo("Payment", f"Bill {bill_id} saved. Change: ₹{balance:.2f}")
            load_orders()
            bill_tree.delete(*bill_tree.get_children())
            total_var.set("0.00")

        ttk.Label(right, text="Total: ₹").pack(anchor="e")
        ttk.Label(right, textvariable=total_var, font=("Helvetica", 12, "bold")).pack(anchor="e")
        btn_frame = ttk.Frame(right)
        btn_frame.pack(pady=8)
        ttk.Button(btn_frame, text="Make Payment / Save Bill", command=make_payment).grid(row=0, column=0, padx=6)
        ttk.Button(btn_frame, text="Refresh Orders", command=load_orders).grid(row=0, column=1, padx=6)

        load_orders()

    def write_bill_file(self, bill_id):
        cur = self.conn.cursor()
        cur.execute("""SELECT b.bill_id, b.order_id, b.total, b.paid, b.balance, b.created_at,
                              o.table_id, t.table_no
                       FROM bills b
                       JOIN orders o ON b.order_id=o.order_id
                       JOIN tables t ON o.table_id=t.table_id
                       WHERE b.bill_id=?""", (bill_id,))
        row = cur.fetchone()
        if not row:
            return
        bill_id, order_id, total, paid, balance, created_at, table_id, table_no = row
        cur.execute("""SELECT m.name, oi.qty, m.price FROM order_items oi JOIN menu m ON oi.item_id = m.item_id
                       WHERE oi.order_id=?""", (order_id,))
        items = cur.fetchall()
        lines = []
        lines.append("       RESTAURANT RECEIPT")
        lines.append(f"Bill ID: {bill_id}    Order ID: {order_id}")
        lines.append(f"Table: {table_no}")
        lines.append(f"Date: {created_at}")
        lines.append("-" * 40)
        for name, qty, price in items:
            lines.append(f"{name} x{qty}    ₹{price * qty:.2f}")
        lines.append("-" * 40)
        lines.append(f"TOTAL: ₹{total:.2f}")
        lines.append(f"PAID : ₹{paid:.2f}")
        lines.append(f"CHANGE: ₹{balance:.2f}")
        lines.append("\nThank you! Please visit again.")
        filename = os.path.join(BILLS_DIR, f"bill_{bill_id}.txt")
        with open(filename, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        # Try to open automatically (platform-specific). If fails silently continue.
        try:
            if os.name == "nt":
                os.startfile(filename)  # Windows
            else:
                import subprocess, sys
                if sys.platform == "darwin":
                    subprocess.run(["open", filename])
                else:
                    subprocess.run(["xdg-open", filename])
        except Exception:
            pass

    # --------------------------
    # Menu Editor (Admin)
    # --------------------------
    def show_menu_editor(self):
        if self.user[2] != "admin":
            messagebox.showwarning("Permission", "Only admin can manage menu.")
            return
        self.clear_root()
        header = ttk.Frame(self.root)
        header.pack(fill="x", pady=6)
        ttk.Button(header, text="Back", command=self.show_main).pack(side="left", padx=6)
        ttk.Label(header, text="Menu Editor (Admin)", font=("Helvetica", 14)).pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=8)
        body.pack(fill="both", expand=True)

        tree = ttk.Treeview(body, columns=("name","price"), show="headings")
        tree.heading("name", text="Name")
        tree.heading("price", text="Price")
        tree.pack(fill="both", expand=True)

        def load():
            tree.delete(*tree.get_children())
            cur = self.conn.cursor()
            cur.execute("SELECT item_id, name, price FROM menu ORDER BY name")
            for iid, name, price in cur.fetchall():
                tree.insert("", "end", iid=iid, values=(name, f"{price:.2f}"))

        def add_item():
            name = simpledialog.askstring("Menu", "Item name:")
            if not name:
                return
            price_str = simpledialog.askstring("Menu", "Price:")
            try:
                price = float(price_str)
            except:
                messagebox.showerror("Menu", "Invalid price.")
                return
            cur = self.conn.cursor()
            cur.execute("INSERT INTO menu(name,price) VALUES(?,?)", (name.strip(), price))
            self.conn.commit()
            load()

        def remove_item():
            sel = tree.selection()
            if not sel:
                return
            iid = int(sel[0])
            cur = self.conn.cursor()
            cur.execute("DELETE FROM menu WHERE item_id=?", (iid,))
            self.conn.commit()
            load()

        btns = ttk.Frame(body)
        btns.pack(pady=6)
        ttk.Button(btns, text="Load", command=load).grid(row=0, column=0, padx=6)
        ttk.Button(btns, text="Add Item", command=add_item).grid(row=0, column=1, padx=6)
        ttk.Button(btns, text="Remove Item", command=remove_item).grid(row=0, column=2, padx=6)

        load()

    # --------------------------
    # User Editor (Admin)
    # --------------------------
    def show_user_editor(self):
        if self.user[2] != "admin":
            messagebox.showwarning("Permission", "Only admin can manage users.")
            return
        self.clear_root()
        header = ttk.Frame(self.root)
        header.pack(fill="x", pady=6)
        ttk.Button(header, text="Back", command=self.show_main).pack(side="left", padx=6)
        ttk.Label(header, text="User Editor (Admin)", font=("Helvetica", 14)).pack(side="left", padx=10)

        body = ttk.Frame(self.root, padding=8)
        body.pack(fill="both", expand=True)

        tree = ttk.Treeview(body, columns=("username","role"), show="headings")
        tree.heading("username", text="Username")
        tree.heading("role", text="Role")
        tree.pack(fill="both", expand=True)

        def load():
            tree.delete(*tree.get_children())
            cur = self.conn.cursor()
            cur.execute("SELECT user_id, username, role FROM users ORDER BY username")
            for uid, username, role in cur.fetchall():
                tree.insert("", "end", iid=uid, values=(username, role))

        def add_user():
            username = simpledialog.askstring("User", "Username:")
            password = simpledialog.askstring("User", "Password:")
            role = simpledialog.askstring("User", "Role (admin/cashier/waiter/chef):")
            if not (username and password and role):
                return
            cur = self.conn.cursor()
            try:
                cur.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)", (username.strip(), password.strip(), role.strip()))
                self.conn.commit()
                load()
            except sqlite3.IntegrityError:
                messagebox.showerror("User", "Username already exists.")

        def remove_user():
            sel = tree.selection()
            if not sel:
                return
            uid = int(sel[0])
            cur = self.conn.cursor()
            cur.execute("DELETE FROM users WHERE user_id=?", (uid,))
            self.conn.commit()
            load()

        btns = ttk.Frame(body)
        btns.pack(pady=6)
        ttk.Button(btns, text="Load", command=load).grid(row=0, column=0, padx=6)
        ttk.Button(btns, text="Add User", command=add_user).grid(row=0, column=1, padx=6)
        ttk.Button(btns, text="Remove User", command=remove_user).grid(row=0, column=2, padx=6)

        load()

    # --------------------------
    # Utility: clear root
    # --------------------------
    def clear_root(self):
        for w in self.root.winfo_children():
            w.destroy()

# ------------------------------
# Run the app
# ------------------------------
if __name__ == "__main__":
    init_db()
    root = tk.Tk()
    app = POSApp(root)
    root.mainloop()




# Login: admin / admin (or cashier / 1234, waiter / 1234, chef / 1234).