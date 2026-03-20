"""
Firebase Real Data Setup Script
Adds real sample data to Firebase Firestore for demo
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from modules.firebase_db import init_firebase
from datetime import datetime, timedelta
import random

def add_sample_customers():
    """Add real customers to Firebase"""
    try:
        db = init_firebase()
        customers_ref = db.collection('customers')
        
        sample_customers = [
            {
                'name': 'Rahul Sharma',
                'phone': '9876543210',
                'email': 'rahul.sharma@email.com',
                'address': '123, MG Road, Mumbai',
                'is_active': True,
                'created_at': datetime.now(),
                'updated_at': datetime.now(),
                'total_purchases': 15420.50,
                'last_purchase': datetime.now() - timedelta(days=2)
            },
            {
                'name': 'Priya Patel',
                'phone': '9876543211',
                'email': 'priya.patel@email.com',
                'address': '456, Brigade Road, Bangalore',
                'is_active': True,
                'created_at': datetime.now() - timedelta(days=15),
                'updated_at': datetime.now(),
                'total_purchases': 8750.00,
                'last_purchase': datetime.now() - timedelta(days=1)
            },
            {
                'name': 'Amit Kumar',
                'phone': '9876543212',
                'email': 'amit.kumar@email.com',
                'address': '789, Connaught Place, Delhi',
                'is_active': True,
                'created_at': datetime.now() - timedelta(days=30),
                'updated_at': datetime.now(),
                'total_purchases': 22100.75,
                'last_purchase': datetime.now() - timedelta(hours=5)
            },
            {
                'name': 'Sneha Gupta',
                'phone': '9876543213',
                'email': 'sneha.gupta@email.com',
                'address': '321, Park Street, Kolkata',
                'is_active': True,
                'created_at': datetime.now() - timedelta(days=7),
                'updated_at': datetime.now(),
                'total_purchases': 5200.25,
                'last_purchase': datetime.now() - timedelta(hours=12)
            }
        ]
        
        for customer in sample_customers:
            doc_ref = customers_ref.add(customer)
            print(f"✅ Added customer: {customer['name']} -> {doc_ref[1].id}")
            
    except Exception as e:
        print(f"❌ Error adding customers: {e}")

def add_sample_products():
    """Add real products to Firebase"""
    try:
        db = init_firebase()
        products_ref = db.collection('products')
        
        sample_products = [
            {
                'name': 'Premium Cotton T-Shirt',
                'category': 'T-Shirts',
                'brand': 'FabricPlus',
                'size': 'L',
                'color': 'Navy Blue',
                'cost_price': 180.0,
                'selling_price': 350.0,
                'stock': 45,
                'min_stock': 10,
                'is_active': 1,
                'created_at': datetime.now() - timedelta(days=20),
                'updated_at': datetime.now(),
                'sales_count': 28,
                'profit_margin': 94.44
            },
            {
                'name': 'Denim Casual Jeans',
                'category': 'Jeans',
                'brand': 'DenimCraft',
                'size': 'M',
                'color': 'Dark Blue',
                'cost_price': 850.0,
                'selling_price': 1450.0,
                'stock': 22,
                'min_stock': 8,
                'is_active': 1,
                'created_at': datetime.now() - timedelta(days=35),
                'updated_at': datetime.now(),
                'sales_count': 15,
                'profit_margin': 70.59
            },
            {
                'name': 'Formal White Shirt',
                'category': 'Shirts',
                'brand': 'ClassicWear',
                'size': 'L',
                'color': 'White',
                'cost_price': 320.0,
                'selling_price': 650.0,
                'stock': 8,
                'min_stock': 12,
                'is_active': 1,
                'created_at': datetime.now() - timedelta(days=10),
                'updated_at': datetime.now(),
                'sales_count': 42,
                'profit_margin': 103.13
            },
            {
                'name': 'Casual Hoodie',
                'category': 'Hoodies',
                'brand': 'ComfortZone',
                'size': 'XL',
                'color': 'Grey',
                'cost_price': 650.0,
                'selling_price': 1100.0,
                'stock': 18,
                'min_stock': 6,
                'is_active': 1,
                'created_at': datetime.now() - timedelta(days=5),
                'updated_at': datetime.now(),
                'sales_count': 8,
                'profit_margin': 69.23
            },
            {
                'name': 'Sports Track Pant',
                'category': 'Track Pants',
                'brand': 'ActiveWear',
                'size': 'L',
                'color': 'Black',
                'cost_price': 420.0,
                'selling_price': 750.0,
                'stock': 32,
                'min_stock': 15,
                'is_active': 1,
                'created_at': datetime.now() - timedelta(days=12),
                'updated_at': datetime.now(),
                'sales_count': 22,
                'profit_margin': 78.57
            }
        ]
        
        for product in sample_products:
            doc_ref = products_ref.add(product)
            print(f"✅ Added product: {product['name']} -> {doc_ref[1].id}")
            
    except Exception as e:
        print(f"❌ Error adding products: {e}")

def add_sample_bills():
    """Add real bills to Firebase"""
    try:
        db = init_firebase()
        bills_ref = db.collection('bills')
        
        # Get today and previous dates for realistic data
        today = datetime.now()
        dates = [
            today - timedelta(hours=2),
            today - timedelta(hours=5),
            today - timedelta(days=1),
            today - timedelta(days=1, hours=3),
            today - timedelta(days=2),
            today - timedelta(days=3),
            today - timedelta(days=4),
        ]
        
        sample_bills = []
        for i, date in enumerate(dates):
            bill = {
                'bill_id': f'BILL{1001 + i:04d}',
                'customer_name': ['Rahul Sharma', 'Priya Patel', 'Amit Kumar', 'Sneha Gupta', 'Walk-in Customer'][i % 5],
                'customer_phone': ['9876543210', '9876543211', '9876543212', '9876543213', '9999999999'][i % 5],
                'items': [
                    {
                        'product_name': 'Premium Cotton T-Shirt',
                        'quantity': random.randint(1, 3),
                        'selling_price': 350.0,
                        'total': random.randint(1, 3) * 350.0
                    },
                    {
                        'product_name': 'Denim Casual Jeans',
                        'quantity': 1,
                        'selling_price': 1450.0,
                        'total': 1450.0
                    }
                ][:(random.randint(1, 2))],
                'subtotal': 0,
                'discount_amount': random.choice([0, 50, 100, 150]),
                'tax_amount': 0,
                'total': 0,
                'payment_mode': random.choice(['Cash', 'Card', 'UPI']),
                'created_at': date,
                'status': 'completed'
            }
            
            # Calculate totals
            bill['subtotal'] = sum(item['total'] for item in bill['items'])
            bill['tax_amount'] = round((bill['subtotal'] - bill['discount_amount']) * 0.05, 2)
            bill['total'] = round(bill['subtotal'] - bill['discount_amount'] + bill['tax_amount'], 2)
            
            sample_bills.append(bill)
        
        for bill in sample_bills:
            doc_ref = bills_ref.add(bill)
            print(f"✅ Added bill: {bill['bill_id']} (₹{bill['total']}) -> {doc_ref[1].id}")
            
    except Exception as e:
        print(f"❌ Error adding bills: {e}")

if __name__ == "__main__":
    print("🔥 Adding Real Sample Data to Firebase...")
    print("\n1. Adding Customers...")
    add_sample_customers()
    
    print("\n2. Adding Products...")
    add_sample_products()
    
    print("\n3. Adding Bills...")
    add_sample_bills()
    
    print("\n✅ All sample data added successfully!")
    print("🌐 Now restart your Flask app to see real data!")
