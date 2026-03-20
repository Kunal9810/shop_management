"""
Add a test bill for the current customer
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from modules.firebase_db import init_firebase
from datetime import datetime
import uuid

def add_test_bill():
    """Add a test bill for customer abhishek"""
    try:
        # Initialize Firebase
        db = init_firebase()
        
        # Customer ID for abhishek
        customer_id = "C401502FFB6A"
        
        # Create a test bill
        bill_data = {
            'id': f'BILL{uuid.uuid4().hex[:8].upper()}',
            'customer_id': customer_id,
            'customer_name': 'abhishek',
            'items': [
                {
                    'product_id': 'PROD001',
                    'product_name': 'Cotton T-Shirt',
                    'quantity': 2,
                    'price': 500.0,
                    'total': 1000.0
                },
                {
                    'product_id': 'PROD002', 
                    'product_name': 'Jeans',
                    'quantity': 1,
                    'price': 1500.0,
                    'total': 1500.0
                }
            ],
            'subtotal': 2500.0,
            'discount': 0.0,
            'total': 2500.0,
            'payment_mode': 'Cash',
            'created_at': datetime.now(),
            'updated_at': datetime.now()
        }
        
        # Add to Firebase
        bills_ref = db.collection('bills')
        doc_ref = bills_ref.document(bill_data['id'])
        doc_ref.set(bill_data)
        
        print(f"✅ Test bill created successfully: {bill_data['id']}")
        print(f"   Customer: {bill_data['customer_name']} ({bill_data['customer_id']})")
        print(f"   Total: ₹{bill_data['total']}")
        
    except Exception as e:
        print(f"❌ Error creating test bill: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    add_test_bill()
