import streamlit as st
import pandas as pd
import sqlite3
import plotly.express as px
from datetime import datetime
from fpdf import FPDF
import base64

# --- CONFIGURATION ---
st.set_page_config(page_title="PharmaTrack Pro 2.0", page_icon="💊", layout="wide")

# --- DATABASE MANAGEMENT ---
def init_db():
    conn = sqlite3.connect('pharma.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT,
                  category TEXT,
                  buy_price REAL,
                  sell_price REAL,
                  stock INTEGER,
                  expiry_date TEXT)''')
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

# --- PDF GENERATOR CLASS ---
class PDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 16)
        self.cell(0, 10, 'PHARMA LIFE STORE', 0, 1, 'C')
        self.set_font('Arial', 'I', 10)
        self.cell(0, 10, 'City Center, Main Road, India | GST: 12ABCDE3456F', 0, 1, 'C')
        self.line(10, 30, 200, 30)
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.cell(0, 10, f'Page {self.page_no()}', 0, 0, 'C')

def create_pdf(cart_items, grand_total, inv_date):
    pdf = PDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    
    # Invoice Info
    pdf.cell(0, 10, f"Date: {inv_date}", 0, 1)
    pdf.cell(0, 10, f"Invoice #: {datetime.now().strftime('%Y%m%d%H%M')}", 0, 1)
    pdf.ln(5)
    
    # Table Header
    pdf.set_font("Arial", 'B', 12)
    pdf.cell(80, 10, "Medicine Name", 1)
    pdf.cell(30, 10, "Qty", 1)
    pdf.cell(40, 10, "Price", 1)
    pdf.cell(40, 10, "Total", 1)
    pdf.ln()
    
    # Table Rows
    pdf.set_font("Arial", size=12)
    for item in cart_items:
        pdf.cell(80, 10, item['name'], 1)
        pdf.cell(30, 10, str(item['qty']), 1)
        pdf.cell(40, 10, f"{item['price']:.2f}", 1)
        pdf.cell(40, 10, f"{item['total']:.2f}", 1)
        pdf.ln()
        
    # Grand Total
    pdf.ln(5)
    pdf.set_font("Arial", 'B', 14)
    pdf.cell(0, 10, f"GRAND TOTAL: Rs {grand_total:.2f}", 0, 1, 'R')
    
    pdf.set_font("Arial", 'I', 10)
    pdf.cell(0, 10, "Thank you for your visit! Get Well Soon.", 0, 1, 'C')
    
    return pdf.output(dest='S').encode('latin-1')

# --- SIDEBAR NAVIGATION ---
st.sidebar.title("💊 PharmaTrack Pro")
menu = st.sidebar.radio("Navigation", ["Dashboard & Reports", "Inventory", "Point of Sale (POS)"])

# Initialize DB
init_db()

# --- PAGE 1: DASHBOARD & ANALYTICS ---
if menu == "Dashboard & Reports":
    st.title("📊 Business Intelligence Dashboard")
    
    conn = get_connection()
    df_sales = pd.read_sql("SELECT * FROM sales", conn)
    df_products = pd.read_sql("SELECT * FROM products", conn)
    conn.close()

    if not df_sales.empty:
        # 1. KPI Cards
        total_revenue = df_sales['total_amount'].sum()
        total_profit = df_sales['profit'].sum()
        
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Revenue", f"₹{total_revenue:,.2f}", delta="Lifetime")
        c2.metric("Net Profit", f"₹{total_profit:,.2f}", delta_color="normal")
        c3.metric("Total Sales Count", len(df_sales))
        c4.metric("Products in Stock", len(df_products))
        
        st.markdown("---")
        
        # 2. Advanced Charts
        col_charts1, col_charts2 = st.columns(2)
        
        with col_charts1:
            st.subheader("🔥 Top 5 Best-Selling Medicines")
            top_sellers = df_sales.groupby('product_name')['quantity'].sum().nlargest(5).reset_index()
            fig_top = px.bar(top_sellers, x='product_name', y='quantity', color='quantity', title="Units Sold")
            st.plotly_chart(fig_top, use_container_width=True)
            
        with col_charts2:
            st.subheader("🕓 Busy Hours Analysis")
            df_sales['date_obj'] = pd.to_datetime(df_sales['date'])
            df_sales['hour'] = df_sales['date_obj'].dt.hour
            busy_hours = df_sales.groupby('hour')['total_amount'].count().reset_index()
            fig_busy = px.line(busy_hours, x='hour', y='total_amount', markers=True, title="Sales by Hour of Day")
            st.plotly_chart(fig_busy, use_container_width=True)

        # 3. Export Data Section
        st.markdown("---")
        st.subheader("📥 Export Reports")
        c_exp1, c_exp2 = st.columns(2)
        
        # Convert to CSV for download
        csv = df_sales.to_csv(index=False).encode('utf-8')
        c_exp1.download_button(
            label="📄 Download Sales Report (CSV)",
            data=csv,
            file_name='sales_report.csv',
            mime='text/csv',
        )
        
        st.caption("Give this file to your accountant for monthly audits.")

    else:
        st.info("No sales data available yet. Go to POS to record transactions.")

# --- PAGE 2: INVENTORY ---
elif menu == "Inventory":
    st.title("📦 Inventory Management")
    
    # Add Product Form
    with st.expander("➕ Add New Medicine"):
        with st.form("add_product_form"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Medicine Name")
            category = c2.selectbox("Category", ["Tablets", "Syrup", "Injections", "Surgical", "Others"])
            c3, c4 = st.columns(2)
            buy_price = c3.number_input("Buying Price (₹)", 0.0)
            sell_price = c4.number_input("Selling Price (₹)", 0.0)
            c5, c6 = st.columns(2)
            stock = c5.number_input("Stock", 1, step=1)
            expiry = c6.date_input("Expiry Date")
            
            if st.form_submit_button("Add to Stock"):
                conn = get_connection()
                c = conn.cursor()
                c.execute("INSERT INTO products (name, category, buy_price, sell_price, stock, expiry_date) VALUES (?,?,?,?,?,?)",
                          (name, category, buy_price, sell_price, stock, expiry))
                conn.commit()
                conn.close()
                st.success(f"{name} added!")
                st.rerun()

    # View Inventory
    conn = get_connection()
    df = pd.read_sql("SELECT * FROM products", conn)
    conn.close()
    st.data_editor(df, num_rows="dynamic", use_container_width=True)

# --- PAGE 3: POS WITH PDF ---
elif menu == "Point of Sale (POS)":
    st.title("🛒 Professional POS")

    if 'cart' not in st.session_state:
        st.session_state.cart = []

    conn = get_connection()
    df_products = pd.read_sql("SELECT * FROM products", conn)
    conn.close()

    if df_products.empty:
        st.warning("Inventory Empty")
    else:
        # Search & Add
        df_products['label'] = df_products.apply(lambda x: f"{x['name']} (Exp: {x['expiry_date']}) - ₹{x['sell_price']}", axis=1)
        selected_label = st.selectbox("Search Medicine", df_products['label'].unique())
        product = df_products[df_products['label'] == selected_label].iloc[0]

        c1, c2, c3 = st.columns(3)
        c1.metric("Stock Available", product['stock'])
        c2.metric("Price", f"₹{product['sell_price']}")
        qty = c3.number_input("Qty", 1, int(product['stock']))

        if st.button("Add to Bill"):
            item_total = qty * product['sell_price']
            profit = (product['sell_price'] - product['buy_price']) * qty
            st.session_state.cart.append({
                "id": int(product['id']),
                "name": product['name'],
                "qty": qty,
                "price": product['sell_price'],
                "total": item_total,
                "profit": profit
            })
            st.success("Item Added")

        # Cart Display
        if st.session_state.cart:
            st.markdown("---")
            cart_df = pd.DataFrame(st.session_state.cart)
            st.table(cart_df[['name', 'qty', 'price', 'total']])
            
            grand_total = cart_df['total'].sum()
            st.markdown(f"### 💰 Total to Pay: ₹{grand_total:,.2f}")
            
            col_act1, col_act2 = st.columns(2)
            
            if col_act1.button("🗑️ Clear Bill"):
                st.session_state.cart = []
                st.rerun()
                
            if col_act2.button("✅ Checkout & Print"):
                # 1. Update DB
                conn = get_connection()
                c = conn.cursor()
                for item in st.session_state.cart:
                    c.execute("INSERT INTO sales (product_id, product_name, quantity, total_amount, profit, date) VALUES (?,?,?,?,?,?)",
                              (item['id'], item['name'], item['qty'], item['total'], item['profit'], datetime.now()))
                    
                    # Update Stock
                    c.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (item['qty'], item['id']))
                conn.commit()
                conn.close()
                
                # 2. Generate PDF
                pdf_bytes = create_pdf(st.session_state.cart, grand_total, datetime.now().strftime("%Y-%m-%d %H:%M"))
                
                # 3. Show Download Button
                st.success("Sale Saved! Download Invoice below:")
                st.download_button(
                    label="📄 Download PDF Invoice",
                    data=pdf_bytes,
                    file_name="invoice.pdf",
                    mime="application/pdf"
                )
                
                # Clear cart logic
                st.session_state.cart = []

# --- RESET BUTTON (Bottom Sidebar) ---
st.sidebar.markdown("---")
if st.sidebar.button("Reset App Data"):
    if st.sidebar.text_input("Password") == "DELETE":
        conn = get_connection()
        c = conn.cursor()
        c.execute("DROP TABLE IF EXISTS products")
        c.execute("DROP TABLE IF EXISTS sales")
        conn.commit()
        conn.close()
        st.rerun()