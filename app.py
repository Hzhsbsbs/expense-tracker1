import streamlit as st
import sqlite3
from datetime import datetime
import pandas as pd
import plotly.express as px

# ---------------- CONFIG ----------------
st.set_page_config(page_title="Expense Tracker", page_icon="💸", layout="wide")

# ---------------- STYLE ----------------
st.markdown("""
<style>
body { background-color: #0f172a; color: white; }
.card {
    background: linear-gradient(145deg, #1e293b, #0f172a);
    padding: 20px;
    border-radius: 16px;
    box-shadow: 0 8px 25px rgba(0,0,0,0.3);
    margin-bottom: 15px;
}
.stButton>button {
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
    color: white;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)

# ---------------- DATABASE ----------------
conn = sqlite3.connect("expenses.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER,
    amount REAL,
    type TEXT,
    description TEXT,
    date TEXT,
    month TEXT
)
""")

for acc in ["Bank", "Cash"]:
    cursor.execute("INSERT OR IGNORE INTO accounts (name) VALUES (?)", (acc,))
conn.commit()

# ---------------- FUNCTIONS ----------------
def get_account_id(name):
    cursor.execute("SELECT id FROM accounts WHERE name=?", (name,))
    return cursor.fetchone()[0]

def add_transaction(account, amount, desc, t_type):
    acc_id = get_account_id(account)
    now = datetime.now()
    month = now.strftime("%Y-%m")

    if t_type == "Expense":
        amount = -abs(amount)

    cursor.execute("""
    INSERT INTO transactions (account_id, amount, type, description, date, month)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (acc_id, amount, t_type, desc, now.strftime("%Y-%m-%d"), month))

    conn.commit()

# ✅ NEW: lifetime balance (carry forward)
def get_total_balance():
    cursor.execute("SELECT SUM(amount) FROM transactions")
    result = cursor.fetchone()[0]
    return result if result else 0

# per account lifetime balance
def get_account_balance(account):
    acc_id = get_account_id(account)
    cursor.execute("SELECT SUM(amount) FROM transactions WHERE account_id=?", (acc_id,))
    result = cursor.fetchone()[0]
    return result if result else 0

def get_transactions_df():
    cursor.execute("""
    SELECT t.date, a.name as account, t.amount, t.description, t.type, t.month
    FROM transactions t
    JOIN accounts a ON t.account_id = a.id
    ORDER BY t.date DESC
    """)
    return pd.DataFrame(cursor.fetchall(), columns=["date","account","amount","desc","type","month"])

# ---------------- HEADER ----------------
st.markdown("<h1 style='text-align:center;'>💸 Expense Tracker</h1>", unsafe_allow_html=True)

# ---------------- TABS ----------------
tab1, tab2, tab3 = st.tabs(["➕ Add", "🔄 Transfer", "📊 Dashboard"])

# ---------------- ADD ----------------
with tab1:
    account = st.selectbox("Account", ["Bank", "Cash"])
    amount = st.number_input("Amount", min_value=0.0)
    t_type = st.selectbox("Type", ["Income", "Expense"])
    desc = st.text_input("Description")

    if st.button("Add Transaction"):
        add_transaction(account, amount, desc, t_type)
        st.success("Added!")

# ---------------- TRANSFER ----------------
with tab2:
    from_acc = st.selectbox("From", ["Bank", "Cash"])
    to_acc = st.selectbox("To", ["Cash", "Bank"])
    amount = st.number_input("Transfer Amount", min_value=0.0)

    if st.button("Transfer"):
        add_transaction(from_acc, amount, f"Transfer to {to_acc}", "Expense")
        add_transaction(to_acc, amount, f"Transfer from {from_acc}", "Income")
        st.success("Transferred!")

# ---------------- DASHBOARD ----------------
with tab3:

    df = get_transactions_df()

    if df.empty:
        st.info("No data yet")
    else:
        df["date"] = pd.to_datetime(df["date"])

        # -------- FILTERS --------
        st.sidebar.header("Filters")

        selected_month = st.sidebar.selectbox(
            "Select Month",
            sorted(df["month"].unique(), reverse=True)
        )

        selected_account = st.sidebar.selectbox(
            "Account",
            ["All"] + list(df["account"].unique())
        )

        df_filtered = df[df["month"] == selected_month]

        if selected_account != "All":
            df_filtered = df_filtered[df_filtered["account"] == selected_account]

        # -------- LIFETIME BALANCES --------
        total_balance = get_total_balance()
        bank_balance = get_account_balance("Bank")
        cash_balance = get_account_balance("Cash")

        st.markdown("## 💰 Overall Balance (Carry Forward)")
        col1, col2, col3 = st.columns(3)
        col1.metric("💰 Total", f"₹{total_balance:.2f}")
        col2.metric("🏦 Bank", f"₹{bank_balance:.2f}")
        col3.metric("💵 Cash", f"₹{cash_balance:.2f}")

        # -------- MONTHLY STATS --------
        income = df_filtered[df_filtered["amount"] > 0]["amount"].sum()
        expense = abs(df_filtered[df_filtered["amount"] < 0]["amount"].sum())
        net = income - expense

        st.markdown("## 📊 This Month")
        col1, col2, col3 = st.columns(3)
        col1.metric("📈 Income", f"₹{income:.2f}")
        col2.metric("📉 Expense", f"₹{expense:.2f}")
        col3.metric("💵 Net", f"₹{net:.2f}")

        # -------- CHARTS --------
        st.subheader("📊 Income vs Expense")
        bar_df = pd.DataFrame({
            "Type": ["Income", "Expense"],
            "Amount": [income, expense]
        })
        st.plotly_chart(px.bar(bar_df, x="Type", y="Amount", color="Type"))

        st.subheader("🥧 Spending Breakdown")
        exp_df = df_filtered[df_filtered["amount"] < 0]
        if not exp_df.empty:
            pie = exp_df.groupby("desc")["amount"].sum().abs().reset_index()
            st.plotly_chart(px.pie(pie, names="desc", values="amount"))
        else:
            st.info("No expense data")

        st.subheader("📈 Daily Trend")
        trend = df_filtered.groupby("date")["amount"].sum().reset_index()
        st.plotly_chart(px.line(trend, x="date", y="amount"))

        # -------- INSIGHTS --------
        st.subheader("🧠 Insights")

        if expense > income:
            st.warning("⚠️ You're spending more than you earn this month")
        else:
            st.success("✅ You're saving money this month")

        if not exp_df.empty:
            top = exp_df.groupby("desc")["amount"].sum().idxmin()
            st.info(f"💸 Highest spending: {top}")