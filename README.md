# Personal Expense Tracker (Python Flask + MySQL)

A complete college-ready full-stack web application built with Python Flask, MySQL, HTML/CSS/JavaScript, and Chart.js.

## 1. Setup MySQL in MySQL Workbench
1. Open **MySQL Workbench** and connect to your local MySQL server.
2. Open `schema.sql` and execute the script to create the `expense_tracker` database along with the `users` and `expenses` tables.

## 2. Configure Environment in VS Code
Create a `.env` file in `Personal_Expense_Tracker/`:
```env
SECRET_KEY=replace-with-a-random-secret-key
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=expense_tracker
```

## 3. Install Dependencies & Run
```bash
cd Personal_Expense_Tracker
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000` in your browser.
