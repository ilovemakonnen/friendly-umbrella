import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk
import os
import shutil
from database import get_user, get_products, get_orders, add_product, update_product, delete_product, get_product_by_id, get_suppliers, get_manufacturers, get_categories

class ShoeSalesApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Система продаж обуви")
        self.root.geometry("1200x800")
        self.current_user = None
        self.show_login_screen()

    def show_login_screen(self):
        self.clear_window()
        self.root.title("Вход в систему")

        ttk.Label(self.root, text="Логин:").pack(pady=5)
        self.login_entry = ttk.Entry(self.root)
        self.login_entry.pack(pady=5)

        ttk.Label(self.root, text="Пароль:").pack(pady=5)
        self.password_entry = ttk.Entry(self.root, show="*")
        self.password_entry.pack(pady=5)

        ttk.Button(self.root, text="Войти", command=self.login).pack(pady=10)
        ttk.Button(self.root, text="Войти как гость", command=self.login_guest).pack(pady=5)

    def login(self):
        login = self.login_entry.get()
        password = self.password_entry.get()
        user = get_user(login, password)
        if user:
            self.current_user = {'id': user[0], 'role': user[1], 'fio': user[2]}
            self.show_product_list()
        else:
            messagebox.showerror("Ошибка", "Неверный логин или пароль")

    def login_guest(self):
        self.current_user = {'role': 'Гость', 'fio': 'Гость'}
        self.show_product_list()

    def show_product_list(self):
        self.clear_window()
        self.root.title("Список товаров")

        # User info
        user_frame = ttk.Frame(self.root)
        user_frame.pack(fill=tk.X, padx=10, pady=5)
        ttk.Label(user_frame, text=f"Пользователь: {self.current_user['fio']} ({self.current_user['role']})").pack(side=tk.LEFT)
        ttk.Button(user_frame, text="Выход", command=self.show_login_screen).pack(side=tk.RIGHT)

        # Filter for manager/admin
        if self.current_user['role'] in ['Менеджер', 'Администратор']:
            filter_frame = ttk.Frame(self.root)
            filter_frame.pack(fill=tk.X, padx=10, pady=5)
            ttk.Label(filter_frame, text="Поставщик:").pack(side=tk.LEFT)
            self.supplier_var = tk.StringVar()
            supplier_combo = ttk.Combobox(filter_frame, textvariable=self.supplier_var)
            supplier_combo['values'] = ["Все поставщики"] + list(set(p[5] for p in get_products()))
            supplier_combo.current(0)
            supplier_combo.pack(side=tk.LEFT, padx=5)
            supplier_combo.bind("<<ComboboxSelected>>", self.filter_products)

        # Add product button for admin
        if self.current_user['role'] == 'Администратор':
            ttk.Button(self.root, text="Добавить товар", command=self.add_product).pack(pady=5)

        # Products treeview
        columns = ("Фото", "Артикул", "Наименование", "Категория", "Описание", "Производитель", "Поставщик", "Цена", "Ед.изм.", "Кол-во", "Скидка")
        self.tree = ttk.Treeview(self.root, columns=columns, show="headings", height=20)
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=100)

        scrollbar = ttk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.load_products()

        # Bind double-click for admin edit
        if self.current_user['role'] == 'Администратор':
            self.tree.bind("<Double-1>", self.edit_product)

    def load_products(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        products = get_products()
        for product in products:
            article, name, category, description, manufacturer, supplier, price, unit, quantity, discount, photo = product

            # Load image
            img_path = f"import/{photo}" if photo and os.path.exists(f"import/{photo}") else "import/picture.png"
            try:
                img = Image.open(img_path)
                img = img.resize((50, 50), Image.LANCZOS)
                img_tk = ImageTk.PhotoImage(img)
            except:
                img_tk = None

            # Calculate discounted price
            discounted_price = price * (1 - discount / 100) if discount > 0 else price

            values = (img_tk, article, name, category, description, manufacturer, supplier,
                     f"{price:.2f}" if discount == 0 else f"~~{price:.2f}~~ {discounted_price:.2f}",
                     unit, quantity, f"{discount}%")

            item = self.tree.insert("", tk.END, values=values)

            # Highlighting
            if discount > 10:
                self.tree.item(item, tags=("discount",))
            if quantity == 0:
                self.tree.item(item, tags=("out_of_stock",))

        self.tree.tag_configure("discount", background="#2E8B57")
        self.tree.tag_configure("out_of_stock", background="#87CEEB")

    def filter_products(self, event=None):
        supplier = self.supplier_var.get()
        if supplier == "Все поставщики":
            self.load_products()
        else:
            for item in self.tree.get_children():
                values = self.tree.item(item, "values")
                if values[6] != supplier:  # supplier column
                    self.tree.detach(item)
                else:
                    self.tree.reattach(item, "", tk.END)

    def add_product(self):
        self.show_product_form()

    def edit_product(self, event):
        selected_item = self.tree.selection()
        if selected_item:
            item_values = self.tree.item(selected_item[0], "values")
            article = item_values[1]  # Article is in column 1
            # Get product ID from database
            conn = sqlite3.connect('shoe_sales.db')
            cursor = conn.cursor()
            cursor.execute('SELECT id FROM products WHERE article = ?', (article,))
            product_id = cursor.fetchone()[0]
            conn.close()
            self.show_product_form(product_id)

    def show_product_form(self, product_id=None):
        self.form_window = tk.Toplevel(self.root)
        self.form_window.title("Добавить товар" if product_id is None else "Редактировать товар")
        self.form_window.geometry("600x700")

        # Form fields
        ttk.Label(self.form_window, text="Артикул:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=5)
        self.article_entry = ttk.Entry(self.form_window)
        self.article_entry.grid(row=0, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Наименование:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=5)
        self.name_entry = ttk.Entry(self.form_window)
        self.name_entry.grid(row=1, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Категория:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=5)
        self.category_combo = ttk.Combobox(self.form_window, values=get_categories())
        self.category_combo.grid(row=2, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Описание:").grid(row=3, column=0, sticky=tk.W, padx=10, pady=5)
        self.description_text = tk.Text(self.form_window, height=3)
        self.description_text.grid(row=3, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Производитель:").grid(row=4, column=0, sticky=tk.W, padx=10, pady=5)
        self.manufacturer_combo = ttk.Combobox(self.form_window, values=get_manufacturers())
        self.manufacturer_combo.grid(row=4, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Поставщик:").grid(row=5, column=0, sticky=tk.W, padx=10, pady=5)
        self.supplier_entry = ttk.Entry(self.form_window)
        self.supplier_entry.grid(row=5, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Цена:").grid(row=6, column=0, sticky=tk.W, padx=10, pady=5)
        self.price_entry = ttk.Entry(self.form_window)
        self.price_entry.grid(row=6, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Единица измерения:").grid(row=7, column=0, sticky=tk.W, padx=10, pady=5)
        self.unit_entry = ttk.Entry(self.form_window)
        self.unit_entry.grid(row=7, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Количество на складе:").grid(row=8, column=0, sticky=tk.W, padx=10, pady=5)
        self.quantity_entry = ttk.Entry(self.form_window)
        self.quantity_entry.grid(row=8, column=1, padx=10, pady=5, sticky=tk.EW)

        ttk.Label(self.form_window, text="Действующая скидка (%):").grid(row=9, column=0, sticky=tk.W, padx=10, pady=5)
        self.discount_entry = ttk.Entry(self.form_window)
        self.discount_entry.grid(row=9, column=1, padx=10, pady=5, sticky=tk.EW)

        # Photo
        ttk.Label(self.form_window, text="Фото:").grid(row=10, column=0, sticky=tk.W, padx=10, pady=5)
        photo_frame = ttk.Frame(self.form_window)
        photo_frame.grid(row=10, column=1, padx=10, pady=5, sticky=tk.EW)
        self.photo_label = ttk.Label(photo_frame, text="Нет фото")
        self.photo_label.pack(side=tk.LEFT)
        ttk.Button(photo_frame, text="Выбрать фото", command=self.select_photo).pack(side=tk.RIGHT)

        # Buttons
        button_frame = ttk.Frame(self.form_window)
        button_frame.grid(row=11, column=0, columnspan=2, pady=20)

        ttk.Button(button_frame, text="Сохранить", command=lambda: self.save_product(product_id)).pack(side=tk.LEFT, padx=10)
        ttk.Button(button_frame, text="Отмена", command=self.form_window.destroy).pack(side=tk.LEFT, padx=10)

        if product_id:
            ttk.Button(button_frame, text="Удалить", command=lambda: self.delete_product(product_id)).pack(side=tk.LEFT, padx=10)

        # Load data if editing
        if product_id:
            product = get_product_by_id(product_id)
            if product:
                self.article_entry.insert(0, product[1])
                self.name_entry.insert(0, product[2])
                self.category_combo.set(product[7])
                self.description_text.insert(tk.END, product[10] or "")
                self.manufacturer_combo.set(product[6])
                self.supplier_entry.insert(0, product[5])
                self.price_entry.insert(0, str(product[4]))
                self.unit_entry.insert(0, product[3])
                self.quantity_entry.insert(0, str(product[9]))
                self.discount_entry.insert(0, str(product[8]))
                self.photo_path = product[11]
                if self.photo_path:
                    self.photo_label.config(text=os.path.basename(self.photo_path))
        else:
            self.photo_path = None

        # Configure grid weights
        self.form_window.grid_columnconfigure(1, weight=1)

    def select_photo(self):
        file_path = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.jpeg *.png *.gif *.bmp")])
        if file_path:
            self.photo_path = file_path
            self.photo_label.config(text=os.path.basename(file_path))

    def save_product(self, product_id=None):
        try:
            article = self.article_entry.get().strip()
            name = self.name_entry.get().strip()
            category = self.category_combo.get().strip()
            description = self.description_text.get("1.0", tk.END).strip()
            manufacturer = self.manufacturer_combo.get().strip()
            supplier = self.supplier_entry.get().strip()
            price = float(self.price_entry.get())
            unit = self.unit_entry.get().strip()
            quantity = int(self.quantity_entry.get())
            discount = float(self.discount_entry.get())

            if not all([article, name, category, manufacturer, supplier, unit]):
                messagebox.showerror("Ошибка", "Заполните все обязательные поля")
                return

            if price < 0 or quantity < 0 or discount < 0 or discount > 100:
                messagebox.showerror("Ошибка", "Некорректные значения")
                return

            # Handle photo
            photo_filename = None
            if self.photo_path:
                photo_filename = f"{article}_{os.path.basename(self.photo_path)}"
                shutil.copy2(self.photo_path, f"import/{photo_filename}")

            if product_id:
                update_product(product_id, article, name, unit, price, supplier, manufacturer, category, discount, quantity, description, photo_filename)
                messagebox.showinfo("Успех", "Товар обновлен")
            else:
                add_product(article, name, unit, price, supplier, manufacturer, category, discount, quantity, description, photo_filename)
                messagebox.showinfo("Успех", "Товар добавлен")

            self.form_window.destroy()
            self.load_products()

        except ValueError:
            messagebox.showerror("Ошибка", "Некорректные числовые значения")

    def delete_product(self, product_id):
        if messagebox.askyesno("Подтверждение", "Удалить товар?"):
            if delete_product(product_id):
                messagebox.showinfo("Успех", "Товар удален")
                self.form_window.destroy()
                self.load_products()
            else:
                messagebox.showerror("Ошибка", "Невозможно удалить товар, так как он присутствует в заказах")

    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ShoeSalesApp(root)
    root.mainloop()
