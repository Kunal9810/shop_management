from modules.firebase_db import get_db
from datetime import datetime, timedelta

def check_sales_data():
    try:
        db = get_db()
        print('🔍 Checking Firebase sales data...')
        
        # Check sales collection
        sales_ref = db.collection('sales')
        sales_docs = list(sales_ref.limit(10).stream())
        
        print(f'📊 Found {len(sales_docs)} sales in Firebase')
        
        total_sales = 0
        for i, doc in enumerate(sales_docs):
            data = doc.to_dict()
            total_amount = data.get('total_amount', 0)
            created_at = data.get('created_at')
            debt_amount = data.get('debt_amount', 0)
            
            total_sales += total_amount
            
            print(f'Sale {i+1}:')
            print(f'  ID: {doc.id}')
            print(f'  Total: ₹{total_amount}')
            print(f'  Date: {created_at}')
            print(f'  Debt: ₹{debt_amount}')
            print('---')
        
        print(f'\n💰 Total Sales Found: ₹{total_sales}')
        
        # Check date range for last 12 months
        today = datetime.now()
        start_date = today - timedelta(days=365)
        
        print(f'\n📅 Checking sales from {start_date.date()} to {today.date()}')
        
        recent_sales = sales_ref.where('created_at', '>=', start_date).stream()
        recent_count = 0
        recent_total = 0
        
        for sale in recent_sales:
            recent_count += 1
            recent_total += sale.to_dict().get('total_amount', 0)
        
        print(f'📈 Recent Sales (12 months): {recent_count} sales, Total: ₹{recent_total}')
        
    except Exception as e:
        print(f'❌ Error: {e}')

if __name__ == '__main__':
    check_sales_data()
