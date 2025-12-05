import sqlite3
import pandas as pd
import os

def create_database():
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()

    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            fio TEXT NOT NULL,
            login TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    # Create suppliers table (to normalize)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')

    # Create manufacturers table (to normalize)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS manufacturers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')

    # Create categories table (to normalize)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')

    # Create products table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            unit TEXT NOT NULL,
            price REAL NOT NULL CHECK(price >= 0),
            supplier_id INTEGER,
            manufacturer_id INTEGER,
            category_id INTEGER,
            discount REAL DEFAULT 0 CHECK(discount >= 0 AND discount <= 100),
            quantity INTEGER NOT NULL CHECK(quantity >= 0),
            description TEXT,
            photo TEXT,
            FOREIGN KEY (supplier_id) REFERENCES suppliers (id),
            FOREIGN KEY (manufacturer_id) REFERENCES manufacturers (id),
            FOREIGN KEY (category_id) REFERENCES categories (id)
        )
    ''')

    # Create pickup_points table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pickup_points (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            address TEXT UNIQUE NOT NULL
        )
    ''')

    # Create orders table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number INTEGER UNIQUE NOT NULL,
            order_date TEXT NOT NULL,
            delivery_date TEXT,
            pickup_point_id INTEGER,
            client_fio TEXT NOT NULL,
            pickup_code TEXT,
            status TEXT NOT NULL,
            FOREIGN KEY (pickup_point_id) REFERENCES pickup_points (id)
        )
    ''')

    # Create order_items table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')

    conn.commit()
    return conn

def populate_database(conn):
    cursor = conn.cursor()

    # Load data from Excel
    users_df = pd.read_excel('import/user_import.xlsx')
    products_df = pd.read_excel('import/Tovar.xlsx')
    orders_df = pd.read_excel('import/Заказ_import.xlsx')
    pickup_df = pd.read_excel('import/Пункты выдачи_import.xlsx')

    # Populate suppliers
    suppliers = products_df['Поставщик'].unique()
    for sup in suppliers:
        cursor.execute('INSERT OR IGNORE INTO suppliers (name) VALUES (?)', (sup,))

    # Populate manufacturers
    manufacturers = products_df['Производитель'].unique()
    for man in manufacturers:
        cursor.execute('INSERT OR IGNORE INTO manufacturers (name) VALUES (?)', (man,))

    # Populate categories
    categories = products_df['Категория товара'].unique()
    for cat in categories:
        cursor.execute('INSERT OR IGNORE INTO categories (name) VALUES (?)', (cat,))

    # Populate users
    for _, row in users_df.iterrows():
        cursor.execute('INSERT OR IGNORE INTO users (role, fio, login, password) VALUES (?, ?, ?, ?)',
                       (row['Роль сотрудника'], row['ФИО'], row['Логин'], row['Пароль']))

    # Populate products
    for _, row in products_df.iterrows():
        sup_id = cursor.execute('SELECT id FROM suppliers WHERE name = ?', (row['Поставщик'],)).fetchone()[0]
        man_id = cursor.execute('SELECT id FROM manufacturers WHERE name = ?', (row['Производитель'],)).fetchone()[0]
        cat_id = cursor.execute('SELECT id FROM categories WHERE name = ?', (row['Категория товара'],)).fetchone()[0]
        cursor.execute('''
            INSERT OR IGNORE INTO products (article, name, unit, price, supplier_id, manufacturer_id, category_id, discount, quantity, description, photo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (row['Артикул'], row['Наименование товара'], row['Единица измерения'], row['Цена'],
              sup_id, man_id, cat_id, row['Действующая скидка'], row['Кол-во на складе'],
              row['Описание товара'], row['Фото']))

    # Populate pickup_points
    for addr in pickup_df.iloc[:, 0]:
        cursor.execute('INSERT OR IGNORE INTO pickup_points (address) VALUES (?)', (addr,))

    # Populate orders and order_items
    for _, row in orders_df.iterrows():
        pickup_id = cursor.execute('SELECT id FROM pickup_points WHERE address = ?', (row['Адрес пункта выдачи'],)).fetchone()
        pickup_id = pickup_id[0] if pickup_id else None
        cursor.execute('''
            INSERT OR IGNORE INTO orders (order_number, order_date, delivery_date, pickup_point_id, client_fio, pickup_code, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (row['Номер заказа'], str(row['Дата заказа']), str(row['Дата доставки']),
              pickup_id, row['ФИО авторизированного клиента'], row['Код для получения'], row['Статус заказа']))

        order_id = cursor.lastrowid
        articles_str = row['Артикул заказа']
        # Parse articles like "А112Т4, 2, F635R4, 2"
        parts = articles_str.split(', ')
        for i in range(0, len(parts), 2):
            art = parts[i]
            qty = int(parts[i+1])
            prod_id = cursor.execute('SELECT id FROM products WHERE article = ?', (art,)).fetchone()[0]
            cursor.execute('INSERT INTO order_items (order_id, product_id, quantity) VALUES (?, ?, ?)',
                           (order_id, prod_id, qty))

    conn.commit()

def get_user(login, password):
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, role, fio FROM users WHERE login = ? AND password = ?', (login, password))
    user = cursor.fetchone()
    conn.close()
    return user

def get_products():
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT p.article, p.name, c.name as category, p.description, m.name as manufacturer, s.name as supplier,
               p.price, p.unit, p.quantity, p.discount, p.photo
        FROM products p
        JOIN categories c ON p.category_id = c.id
        JOIN manufacturers m ON p.manufacturer_id = m.id
        JOIN suppliers s ON p.supplier_id = s.id
    ''')
    products = cursor.fetchall()
    conn.close()
    return products

def get_orders():
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT o.order_number, o.order_date, o.delivery_date, pp.address, o.client_fio, o.pickup_code, o.status
        FROM orders o
        LEFT JOIN pickup_points pp ON o.pickup_point_id = pp.id
    ''')
    orders = cursor.fetchall()
    conn.close()
    return orders

def add_product(article, name, unit, price, supplier_name, manufacturer_name, category_name, discount, quantity, description, photo):
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()

    # Get or create supplier
    cursor.execute('INSERT OR IGNORE INTO suppliers (name) VALUES (?)', (supplier_name,))
    sup_id = cursor.execute('SELECT id FROM suppliers WHERE name = ?', (supplier_name,)).fetchone()[0]

    # Get or create manufacturer
    cursor.execute('INSERT OR IGNORE INTO manufacturers (name) VALUES (?)', (manufacturer_name,))
    man_id = cursor.execute('SELECT id FROM manufacturers WHERE name = ?', (manufacturer_name,)).fetchone()[0]

    # Get or create category
    cursor.execute('INSERT OR IGNORE INTO categories (name) VALUES (?)', (category_name,))
    cat_id = cursor.execute('SELECT id FROM categories WHERE name = ?', (category_name,)).fetchone()[0]

    cursor.execute('''
        INSERT INTO products (article, name, unit, price, supplier_id, manufacturer_id, category_id, discount, quantity, description, photo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (article, name, unit, price, sup_id, man_id, cat_id, discount, quantity, description, photo))

    conn.commit()
    conn.close()

def update_product(product_id, article, name, unit, price, supplier_name, manufacturer_name, category_name, discount, quantity, description, photo):
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()

    # Get or create supplier
    cursor.execute('INSERT OR IGNORE INTO suppliers (name) VALUES (?)', (supplier_name,))
    sup_id = cursor.execute('SELECT id FROM suppliers WHERE name = ?', (supplier_name,)).fetchone()[0]

    # Get or create manufacturer
    cursor.execute('INSERT OR IGNORE INTO manufacturers (name) VALUES (?)', (manufacturer_name,))
    man_id = cursor.execute('SELECT id FROM manufacturers WHERE name = ?', (manufacturer_name,)).fetchone()[0]

    # Get or create category
    cursor.execute('INSERT OR IGNORE INTO categories (name) VALUES (?)', (category_name,))
    cat_id = cursor.execute('SELECT id FROM categories WHERE name = ?', (category_name,)).fetchone()[0]

    cursor.execute('''
        UPDATE products SET article=?, name=?, unit=?, price=?, supplier_id=?, manufacturer_id=?, category_id=?, discount=?, quantity=?, description=?, photo=?
        WHERE id=?
    ''', (article, name, unit, price, sup_id, man_id, cat_id, discount, quantity, description, photo, product_id))

    conn.commit()
    conn.close()

def delete_product(product_id):
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()

    # Check if product is in any orders
    cursor.execute('SELECT COUNT(*) FROM order_items WHERE product_id = ?', (product_id,))
    count = cursor.fetchone()[0]

    if count > 0:
        conn.close()
        return False  # Cannot delete

    cursor.execute('DELETE FROM products WHERE id = ?', (product_id,))
    conn.commit()
    conn.close()
    return True

def get_product_by_id(product_id):
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('''
        SELECT p.id, p.article, p.name, p.unit, p.price, s.name, m.name, c.name, p.discount, p.quantity, p.description, p.photo
        FROM products p
        JOIN suppliers s ON p.supplier_id = s.id
        JOIN manufacturers m ON p.manufacturer_id = m.id
        JOIN categories c ON p.category_id = c.id
        WHERE p.id = ?
    ''', (product_id,))
    product = cursor.fetchone()
    conn.close()
    return product

def get_suppliers():
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM suppliers')
    suppliers = [row[0] for row in cursor.fetchall()]
    conn.close()
    return suppliers

def get_manufacturers():
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM manufacturers')
    manufacturers = [row[0] for row in cursor.fetchall()]
    conn.close()
    return manufacturers

def get_categories():
    conn = sqlite3.connect('shoe_sales.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM categories')
    categories = [row[0] for row in cursor.fetchall()]
    conn.close()
    return categories

if __name__ == '__main__':
    conn = create_database()
    populate_database(conn)
    conn.close()
    print("Database created and populated.")
