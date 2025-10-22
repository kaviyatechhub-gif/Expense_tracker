from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from datetime import datetime
from dotenv import load_dotenv
import os

# Load .env if present
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev_secret_key")

DB = 'expenses.db'

def init_db():
    conn = sqlite3.connect(DB)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,             -- 'Income' or 'Expense'
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,             -- stored as YYYY-MM-DD
            description TEXT
        )
    ''')
    conn.close()

init_db()

def get_db_connection():
    return sqlite3.connect(DB)

@app.route('/', methods=['GET'])
def index():
    # filters: category, start_date, end_date
    category = request.args.get('category', '').strip()
    start_date = request.args.get('start_date', '').strip()
    end_date = request.args.get('end_date', '').strip()

    query = "SELECT * FROM transactions WHERE 1=1"
    params = []

    if category:
        query += " AND category = ?"
        params.append(category)

    if start_date:
        query += " AND date >= ?"
        params.append(start_date)

    if end_date:
        query += " AND date <= ?"
        params.append(end_date)

    query += " ORDER BY date DESC, id DESC"

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(query, params)
    transactions = cur.fetchall()

    # compute totals
    cur.execute("SELECT SUM(amount) FROM transactions WHERE type = 'Income'")
    income_total = cur.fetchone()[0] or 0.0
    cur.execute("SELECT SUM(amount) FROM transactions WHERE type = 'Expense'")
    expense_total = cur.fetchone()[0] or 0.0
    balance = income_total - expense_total

    # category list for filter dropdown
    cur.execute("SELECT DISTINCT category FROM transactions ORDER BY category")
    categories = [r[0] for r in cur.fetchall()]

    conn.close()

    return render_template('index.html',
                           transactions=transactions,
                           income_total=income_total,
                           expense_total=expense_total,
                           balance=balance,
                           categories=categories,
                           selected_category=category,
                           start_date=start_date,
                           end_date=end_date)

@app.route('/add', methods=['GET', 'POST'])
def add():
    if request.method == 'POST':
        t_type = request.form['type']
        amount_raw = request.form['amount']
        category = request.form['category'].strip() or "Uncategorized"
        date = request.form['date']
        description = request.form.get('description', '').strip()

        # basic validation
        try:
            amount = float(amount_raw)
        except ValueError:
            flash("Please enter a valid number for amount.", "danger")
            return redirect(url_for('add'))

        # normalize date: if empty, use today
        if not date:
            date = datetime.now().strftime("%Y-%m-%d")

        conn = get_db_connection()
        conn.execute("INSERT INTO transactions (type, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
                     (t_type, amount, category, date, description))
        conn.commit()
        conn.close()
        flash("Transaction added successfully.", "success")
        return redirect(url_for('index'))

    return render_template('add.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions WHERE id=?", (id,))
    tx = cur.fetchone()
    conn.close()

    if not tx:
        flash("Transaction not found.", "danger")
        return redirect(url_for('index'))

    if request.method == 'POST':
        t_type = request.form['type']
        amount_raw = request.form['amount']
        category = request.form['category'].strip() or "Uncategorized"
        date = request.form['date']
        description = request.form.get('description', '').strip()

        try:
            amount = float(amount_raw)
        except ValueError:
            flash("Please enter a valid number for amount.", "danger")
            return redirect(url_for('edit', id=id))

        if not date:
            date = datetime.now().strftime("%Y-%m-%d")

        conn = get_db_connection()
        conn.execute("UPDATE transactions SET type=?, amount=?, category=?, date=?, description=? WHERE id=?",
                     (t_type, amount, category, date, description, id))
        conn.commit()
        conn.close()
        flash("Transaction updated.", "success")
        return redirect(url_for('index'))

    # tx columns: (id, type, amount, category, date, description)
    return render_template('edit.html', tx=tx)

@app.route('/delete/<int:id>')
def delete(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM transactions WHERE id=?", (id,))
    conn.commit()
    conn.close()
    flash("Transaction deleted.", "warning")
    return redirect(url_for('index'))

# optional: seed sample data (call via /seed if you want)
@app.route('/seed')
def seed():
    sample = [
        ('Income', 20000, 'Salary', '2025-10-01', 'October salary'),
        ('Expense', 1500, 'Food', '2025-10-02', 'Groceries'),
        ('Expense', 400, 'Transport', '2025-10-03', 'Taxi'),
        ('Income', 5000, 'Freelance', '2025-09-25', 'Project payment'),
        ('Expense', 1200, 'Utilities', '2025-10-05', 'Electricity bill'),
    ]
    conn = get_db_connection()
    conn.executemany("INSERT INTO transactions (type, amount, category, date, description) VALUES (?, ?, ?, ?, ?)", sample)
    conn.commit()
    conn.close()
    return "Seeded sample data. <a href='/'>Go to home</a>"

if __name__ == '__main__':
    app.run(debug=True)
