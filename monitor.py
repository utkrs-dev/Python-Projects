
from flask import Flask, render_template_string, redirect, url_for
import requests
import sqlite3
import time
from datetime import datetime

app = Flask(__name__)

API_URL = "https://jsonplaceholder.typicode.com/posts/1"


# Database connection
def get_connection():
    return sqlite3.connect("monitor.db")


# Create database
def create_database():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS api_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            status TEXT,
            response_time REAL,
            date TEXT
        )
    """)

    conn.commit()
    conn.close()


# Check API performance
def check_api():

    start_time = time.time()

    try:
        response = requests.get(API_URL, timeout=10)

        end_time = time.time()

        response_time = round(
            (end_time - start_time) * 1000, 2
        )

        if 200 <= response.status_code < 300:
            status = "Success"
        else:
            status = "Failed"

    except requests.RequestException:

        response_time = 0
        status = "Error"

    # Save result
    conn = get_connection()

    conn.execute("""
        INSERT INTO api_logs
        (status, response_time, date)
        VALUES (?, ?, ?)
    """, (
        status,
        response_time,
        datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    ))

    conn.commit()
    conn.close()


# Dashboard HTML
HTML = """
<!DOCTYPE html>
<html>
<head>

<title>API Performance Monitor</title>

<style>

body {
    font-family: Arial;
    background: #f1f5f9;
    margin: 0;
    padding: 20px;
    text-align: center;
}

h1 {
    color: #1e293b;
}

.dashboard {
    display: flex;
    justify-content: center;
    gap: 20px;
    flex-wrap: wrap;
    margin: 30px auto;
}

.card {
    background: white;
    padding: 25px;
    width: 190px;
    border-radius: 10px;
    box-shadow: 0 2px 8px #ccc;
}

.card h2 {
    font-size: 30px;
    margin: 10px;
}

.total {
    color: #2563eb;
}

.success {
    color: green;
}

.failed {
    color: red;
}

.average {
    color: #9333ea;
}

button {
    background: #2563eb;
    color: white;
    padding: 12px 25px;
    border: none;
    border-radius: 5px;
    cursor: pointer;
    font-size: 15px;
}

button:hover {
    background: #1d4ed8;
}

table {
    width: 90%;
    margin: 25px auto;
    border-collapse: collapse;
    background: white;
}

th, td {
    border: 1px solid #ddd;
    padding: 12px;
}

th {
    background: #bfdbfe;
}

.status-success {
    color: green;
    font-weight: bold;
}

.status-failed, .status-error {
    color: red;
    font-weight: bold;
}

</style>

</head>

<body>

<h1>API Performance Monitor</h1>

<p>Monitor API Status and Performance</p>

<form action="/check" method="POST">
    <button type="submit">Check API</button>
</form>


<div class="dashboard">

    <div class="card">
        <h3>Total Checks</h3>
        <h2 class="total">{{ total }}</h2>
    </div>

    <div class="card">
        <h3>Successful Checks</h3>
        <h2 class="success">{{ successful }}</h2>
    </div>

    <div class="card">
        <h3>Failed Checks</h3>
        <h2 class="failed">{{ failed }}</h2>
    </div>

    <div class="card">
        <h3>Average Time</h3>
        <h2 class="average">{{ average }} ms</h2>
    </div>

</div>


<h2>API Monitoring History</h2>

<table>

<tr>
    <th>ID</th>
    <th>Status</th>
    <th>Response Time (ms)</th>
    <th>Date</th>
</tr>

{% for row in records %}

<tr>
    <td>{{ row[0] }}</td>

    <td class="status-{{ row[1]|lower }}">
        {{ row[1] }}
    </td>

    <td>{{ row[2] }} ms</td>

    <td>{{ row[3] }}</td>
</tr>

{% endfor %}

</table>

</body>
</html>
"""


# Home page
@app.route("/")
def home():

    conn = get_connection()

    records = conn.execute("""
        SELECT * FROM api_logs
        ORDER BY id DESC
    """).fetchall()

    total = conn.execute("""
        SELECT COUNT(*) FROM api_logs
    """).fetchone()[0]

    successful = conn.execute("""
        SELECT COUNT(*) FROM api_logs
        WHERE status = 'Success'
    """).fetchone()[0]

    failed = conn.execute("""
        SELECT COUNT(*) FROM api_logs
        WHERE status IN ('Failed', 'Error')
    """).fetchone()[0]

    average = conn.execute("""
        SELECT AVG(response_time) FROM api_logs
        WHERE status = 'Success'
    """).fetchone()[0]

    conn.close()

    if average is None:
        average = 0
    else:
        average = round(average, 2)

    return render_template_string(
        HTML,
        records=records,
        total=total,
        successful=successful,
        failed=failed,
        average=average
    )


# Check API button
@app.route("/check", methods=["POST"])
def check():

    check_api()

    return redirect(url_for("home"))


# Run application
if __name__ == "__main__":

    create_database()

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False,
        use_reloader=False
    )
