import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from datetime import datetime

# --- CONFIGURATION ---
st.set_page_config(page_title="PharmaTrack Pro", page_icon="💊", layout="wide")

# --- DATABASE MANAGEMENT ---
def init_db():
    conn = sqlite3.connect('pharma.db')
    c = conn.cursor()
    
    # Products Table
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT,
                  category TEXT,
                  buy_price REAL,
                  sell_price REAL,
                  stock INTEGER,
                  expiry_date TEXT)''')
    
    # Sales Table
    c.execute('''CREATE TABLE IF NOT EXISTS sales
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  product_id INTEGER,
                  product_name TEXT,
                  quantity INTEGER,
                  total_amount REAL,
                  profit REAL,
                  date TEXT)''')
    conn.commit()
    conn.close()

def get_connection():
    return sqlite3.connect('pharma.db')

# --- SIDEBAR NAVIGATION ---
st.sidebar.title("💊 PharmaTrack")
menu = st.sidebar.radio("Navigation", ["Dashboard", "Inventory Management", "Point of Sale (POS)"])

# Initialize DB
init_db()

# --- PAGE 1: DASHBOARD (ANALYTICS) ---
if menu == "Dashboard":
    st.title("📊 Business Analytics & Overview")
    
    conn = get_connection()
    df_sales = pd.read_sql("SELECT * FROM sales", conn)
    df_products = pd.read_sql("SELECT * FROM products", conn)
    conn.close()

    if not df_sales.empty:
        # Top KPI Metrics
        total_revenue = df_sales['total_amount'].sum()
        total_profit = df_sales['profit'].sum()
        total_transactions = len(df_sales)
        
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Revenue", f"₹{total_revenue:,.2f}")
        col2.metric("Net Profit", f"₹{total_profit:,.2f}")
        col3.metric("Transactions", total_transactions)
        col4.metric("Total Products", len(df_products))

        st.markdown("---")

        # Layout for Charts
        c1, c2 = st.columns(2)

        with c1:
            st.subheader("Sales Trends")
            df_sales['date'] = pd.to_datetime(df_sales['date'])
            sales_by_date = df_sales.groupby(df_sales['date'].dt.date)['total_amount'].sum().reset_index()
            fig_trend = px.line(sales_by_date, x='date', y='total_amount', title="Daily Revenue (₹)")
            st.plotly_chart(fig_trend, use_container_width=True)

        with c2:
            st.subheader("Category Performance")
            if not df_products.empty:
                # Merge sales with products to get categories
                merged_df = df_sales.merge(df_products, left_on='product_id', right_on='id', suffixes=('_sale', '_prod'))
                cat_sales = merged_df.groupby('category')['total_amount'].sum().reset_index()
                fig_cat = px.pie(cat_sales, values='total_amount', names='category', title="Sales by Category")
                st.plotly_chart(fig_cat, use_container_width=True)

        # Low Stock Alert
        st.subheader("⚠️ Low Stock Alerts (Below 10 units)")
        low_stock = df_products[df_products['stock'] < 10]
        if not low_stock.empty:
            st.dataframe(low_stock[['name', 'stock', 'category']], use_container_width=True)
        else:
            st.success("All stock levels are healthy.")
            
    else:
        st.info("No sales data available yet. Go to POS to record transactions.")

# --- PAGE 2: INVENTORY MANAGEMENT ---
elif menu == "Inventory Management":
    st.title("📦 Inventory Management")
    
    # Form to Add Product
    with st.expander("➕ Add New Medicine"):
        with st.form("add_product_form"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Medicine Name")
            category = c2.selectbox("Category", ["Antibiotics", "Painkillers", "Vitamins", "First Aid", "Others"])
            
            c3, c4 = st.columns(2)
            buy_price = c3.number_input("Buying Price (₹)", min_value=0.0, format="%.2f")
            sell_price = c4.number_input("Selling Price (₹)", min_value=0.0, format="%.2f")
            
            c5, c6 = st.columns(2)
            stock = c5.number_input("Stock Quantity", min_value=1, step=1)
            expiry = c6.date_input("Expiry Date")
            
            submitted = st.form_submit_button("Add Product")
            
            if submitted:
                conn = get_connection()
                c = conn.cursor()
                c.execute("INSERT INTO products (name, category, buy_price, sell_price, stock, expiry_date) VALUES (?,?,?,?,?,?)",
                          (name, category, buy_price, sell_price, stock, expiry))
                conn.commit()
                conn.close()
                st.success(f"{name} added successfully!")

    # View Current Inventory
    st.subheader("Current Stock")
    conn = get_connection()
    df = pd.read_sql("SELECT * FROM products", conn)
    conn.close()
    
    # Editable Dataframe
    edited_df = st.data_editor(df, num_rows="dynamic", use_container_width=True)

# --- PAGE 3: POINT OF SALE (POS) ---
elif menu == "Point of Sale (POS)":
    st.title("🛒 Record Sale")
    
    conn = get_connection()
    df_products = pd.read_sql("SELECT * FROM products", conn)
    conn.close()
    
    if df_products.empty:
        st.warning("No products in inventory. Please add products first.")
    else:
        # Product Selection
        product_list = df_products['name'].tolist()
        selected_product_name = st.selectbox("Select Medicine", product_list)
        
        # Get details of selected product
        product_details = df_products[df_products['name'] == selected_product_name].iloc[0]
        
        col1, col2, col3 = st.columns(3)
        col1.info(f"Price: ₹{product_details['sell_price']}")
        col2.info(f"Available Stock: {product_details['stock']}")
        col3.info(f"Expiry: {product_details['expiry_date']}")
        
        qty = st.number_input("Quantity", min_value=1, max_value=int(product_details['stock']), step=1)
        
        total_price = qty * product_details['sell_price']
        profit_margin = (product_details['sell_price'] - product_details['buy_price']) * qty
        
        st.subheader(f"Total: ₹{total_price:.2f}")
        
        if st.button("Confirm Sale"):
            if qty > product_details['stock']:
                st.error("Insufficient Stock!")
            else:
                conn = get_connection()
                c = conn.cursor()
                
                # Record Sale
                c.execute("INSERT INTO sales (product_id, product_name, quantity, total_amount, profit, date) VALUES (?,?,?,?,?,?)",
                          (int(product_details['id']), selected_product_name, qty, total_price, profit_margin, datetime.now()))
                
                # Update Stock
                new_stock = int(product_details['stock'] - qty)
                c.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, int(product_details['id'])))
                
                conn.commit()
                conn.close()
                st.success("Sale recorded successfully!")
                st.rerun()

              