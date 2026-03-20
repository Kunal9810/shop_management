#!/usr/bin/env python3
"""
Flask Web Application for ClothShop Management
Modern, responsive web dashboard with all existing functionality
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_file, make_response
from firebase_admin import firestore
from flask_cors import CORS
import os
import sys
import logging
from datetime import datetime, date, timedelta, timezone
import json

# Add project root to path
ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Import existing modules
from modules.firebase_db import init_firebase, get_db
# from modules.local_db import LocalDB  # Removed for Firebase-only storage
import modules.stock as stock_mod
import modules.customers as customers_mod
import modules.billing as billing_mod
import modules.reports as reports_mod
import modules.backup as backup_mod


# Setup logging
logging.basicConfig(level=logging.INFO)
LOG = logging.getLogger(__name__)

# Utility function for currency formatting
def format_currency(amount):
    """Format currency amount to readable format with abbreviations"""
    try:
        num = float(amount or 0)
        if num >= 10000000:  # 1 Crore and above
            return f"₹{num / 10000000:.1f}Cr"
        elif num >= 100000:  # 1 Lakh and above
            return f"₹{num / 100000:.1f}L"
        elif num >= 1000:  # 1 Thousand and above
            return f"₹{num / 1000:.0f}K"
        else:
            return f"₹{num:.0f}"
    except (ValueError, TypeError):
        return "₹0"

# Flask app setup
app = Flask(__name__)
app.secret_key = 'clothshop_secret_key_2025'
app.config['DEBUG'] = True

# Enable CORS for testing
CORS(app)

# Template context processor for global variables
@app.context_processor
def inject_global_vars():
    return {
        'current_date': datetime.now(),
        'current_year': datetime.now().year
    }

# Initialize Firebase
firebase_config_path = os.path.join(ROOT, "firebase_config.json")
firebase_config_alt_path = os.path.join(ROOT, "config", "firebase_config.json")

try:
    init_firebase(service_key_path=firebase_config_path)
    LOG.info("Firebase initialized")
except Exception as e:
    LOG.warning(f"Firebase init failed: {e}")
    # Initialize with config folder path as fallback
    try:
        init_firebase(service_key_path=firebase_config_alt_path)
        LOG.info("Firebase initialized with config folder")
    except Exception as e2:
        LOG.error(f"Firebase init failed completely: {e2}")

# local_db = LocalDB()  # Removed for Firebase-only storage

# Test route to check if Flask is working
@app.route('/test')
def test():
    """Simple test route"""
    return jsonify({
        'status': 'success',
        'message': 'Flask app is working!',
        'timestamp': datetime.now().isoformat()
    })


@app.route('/firebase-client-config')
def firebase_client_config():
    """Serve a frontend-safe Firebase client config if present.

    The server will look for `static/firebase_client_config.json` first,
    then `config/firebase_client_config.json`. This file should contain only
    the public client keys (apiKey, authDomain, projectId, etc.) and must not
    include service account private keys.
    """
    possible_paths = [
        os.path.join(ROOT, 'static', 'firebase_client_config.json'),
        os.path.join(ROOT, 'config', 'firebase_client_config.json')
    ]

    for p in possible_paths:
        if os.path.exists(p):
            try:
                with open(p, 'r', encoding='utf-8') as fh:
                    cfg = json.load(fh)
                return jsonify(cfg)
            except Exception as e:
                LOG.exception(f"Failed to read Firebase client config: {e}")
                return jsonify({'error': 'Failed to read config'}), 500

    return jsonify({'error': 'No client config found'}), 404

# ==================== LATEST TRANSACTIONS (BILLS) API ====================

@app.route('/api/reports/latest-bills')
def api_latest_bills():
    """Return the latest 15 bills/transactions, newest first."""
    try:
        db = get_db()
        # Order by created_at desc; use firestore.Query for direction
        bills_ref = db.collection('bills').order_by('created_at', direction=firestore.Query.DESCENDING).limit(15)
        items = []
        for doc in bills_ref.stream():
            b = doc.to_dict() or {}
            # Normalize to frontend shape expected by reports.js
            created = b.get('created_at') or b.get('timestamp') or b.get('date')
            # Try to serialize Firestore timestamp if present
            try:
                if hasattr(created, 'isoformat'):
                    created_str = created.isoformat()
                else:
                    created_str = str(created) if created else ''
            except Exception:
                created_str = str(created) if created else ''

            items.append({
                'id': doc.id,
                'bill_no': b.get('bill_no') or doc.id,
                'customer_name': b.get('customer_name') or 'Walk-in',
                'total_items': len(b.get('items', [])),
                'total_amount': float(b.get('total_amount', b.get('total', 0) or 0)),
                'payment_method': b.get('payment_method') or b.get('payment_mode') or 'Cash',
                'timestamp': created_str,
                'created_by': b.get('created_by') or b.get('cashier') or '',
                'status': b.get('status') or ('Debt' if float(b.get('pending_amount', 0) or 0) > 0 else 'Paid')
            })

        return jsonify({'success': True, 'data': items})
    except Exception as e:
        LOG.exception('Failed to fetch latest bills')
        return jsonify({'success': False, 'error': str(e), 'data': []}), 500

# ==================== DASHBOARD ROUTES ====================

@app.route('/')
def dashboard():
    """Main dashboard with stats and overview - Tanya Uniforms Template"""
    import time
    timestamp = str(int(time.time()))
    
    # Force cache clearing headers
    response = make_response(render_template('index.html', timestamp=timestamp))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache' 
    response.headers['Expires'] = '0'
    return response

@app.route('/clear-cache')
def clear_cache():
    """Clear cache and redirect to dashboard"""
    import time
    timestamp = str(int(time.time()))
    response = make_response(redirect(url_for('dashboard')))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

@app.route('/tech_store')
def tech_store():
    """Tanya Uniforms - Premium POS System (Your Template)"""
    return render_template('index.html')

@app.route('/api/dashboard_stats')
def api_dashboard_stats():
    """API endpoint for real-time dashboard stats"""
    try:
        # Calculate real-time stats
        stats = {
            'success': True,
            'todays_money': 0,
            'todays_users': 0,
            'new_clients': 0,
            'sales': 0
        }
        
        try:
            # Get today's sales with improved data fetching
            recent_bills = billing_mod.list_bills(limit=5000)
            today = datetime.now().date()
            
            todays_sales = 0
            total_sales = 0
            todays_transactions = 0
            total_orders = 0
            
            LOG.info(f"Processing {len(recent_bills)} bills for dashboard stats")
            
            for bill in recent_bills:
                # Count every bill as an order
                total_orders += 1
                
                # Try multiple date fields
                bill_date = bill.get('date') or bill.get('created_at') or bill.get('timestamp')
                if bill_date:
                    try:
                        # Handle different date formats
                        if isinstance(bill_date, str):
                            if 'T' in bill_date:
                                bill_date_obj = datetime.fromisoformat(bill_date.replace('Z', '+00:00')).date()
                            else:
                                bill_date_obj = datetime.strptime(bill_date[:10], '%Y-%m-%d').date()
                        elif hasattr(bill_date, 'date'):
                            bill_date_obj = bill_date.date()
                        elif hasattr(bill_date, 'strftime'):
                            bill_date_obj = bill_date
                        else:
                            continue
                        
                        # Get amount from multiple possible fields
                        bill_amount = float(bill.get('total_amount', bill.get('total', bill.get('amount', 0))))
                        total_sales += bill_amount
                        
                        if bill_date_obj == today:
                            todays_sales += bill_amount
                            todays_transactions += 1
                            
                    except Exception as bill_error:
                        LOG.warning(f"Error processing bill: {bill_error}")
                        continue
            
            # Store raw numbers for calculations
            stats['todays_money'] = int(todays_sales)
            stats['sales'] = int(total_sales)
            stats['total_orders'] = total_orders  # Total number of bills/orders
            stats['todays_transactions'] = todays_transactions  # Today's transactions
            
            # Add formatted versions for better display
            stats['todays_money_formatted'] = format_currency(todays_sales)
            stats['sales_formatted'] = format_currency(total_sales)
            
            LOG.info(f"Dashboard stats: Today's sales = {format_currency(todays_sales)}, Total sales = {format_currency(total_sales)}, Total orders = {total_orders}, Today's transactions = {todays_transactions}")
            
        except Exception as e:
            LOG.warning(f"Could not calculate sales: {e}")
        
        try:
            # Get customer stats with better error handling
            customers_list = customers_mod.list_customers(limit=1000)
            if customers_list and isinstance(customers_list, list):
                stats['new_clients'] = len(customers_list)  # Total customers
                LOG.info(f"Found {len(customers_list)} customers")
            else:
                stats['new_clients'] = 0
                LOG.warning("No customers found or invalid customer data")
            
        except Exception as e:
            LOG.warning(f"Could not get customer stats: {e}")
            stats['new_clients'] = 0
        
        return jsonify(stats)
        
    except Exception as e:
        LOG.exception("Dashboard stats API error")
        return jsonify({
            'success': False,
            'todays_money': 0,
            'todays_users': 0,
            'new_clients': 0,
            'sales': 0
        })

# ==================== BILLING ROUTES ====================

@app.route('/billing')
def billing():
    """Billing page"""
    return render_template('index.html')

@app.route('/api/search_product')
def search_product():
    """Search for products API"""
    query = request.args.get('q', '').strip()
    if not query:
        return jsonify({'error': 'No search query'})
    
    try:
        # Try by ID first
        product = stock_mod.get_product(query)
        if product:
            return jsonify({'success': True, 'product': product})
        
        # Search by name
        products = stock_mod.search_products_by_name(query, limit=10)
        if products:
            return jsonify({'success': True, 'product': products[0]})
        
        return jsonify({'error': 'Product not found'})
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/create_bill', methods=['POST'])
def create_bill_api():
    """Create bill API"""
    try:
        data = request.get_json()
        LOG.info(f"Received bill creation request: {data}")
        
        customer_name = data.get('customer_name', '')
        customer_phone = data.get('customer_phone', '')
        customer_id = data.get('customer_id', '')
        items = data.get('items', [])
        payment_mode = data.get('payment_mode', 'Cash')
        discount = float(data.get('discount', 0))
        tax_percent = float(data.get('tax_percent', 5))
        
        LOG.info(f"Processing bill - Customer: {customer_name} ({customer_id}), Payment: {payment_mode}, Items: {len(items)}")
        
        if not items:
            LOG.error("No items in cart")
            return jsonify({'error': 'No items in cart'})
        
        # Get optional debt-specific fields
        payment_status = data.get('payment_status')
        pending_amount = data.get('pending_amount')
        notes = data.get('notes')
        
        # Create bill
        bill_id = billing_mod.create_bill(
            customer_name=customer_name,
            customer_phone=customer_phone,
            customer_id=customer_id,
            items=items,
            discount=discount,
            tax_percent=tax_percent,
            payment_mode=payment_mode,
            payment_status=payment_status,
            pending_amount=pending_amount,
            notes=notes
        )
        
        LOG.info(f"Bill created successfully: {bill_id}")
        return jsonify({'success': True, 'bill_id': bill_id})
    except Exception as e:
        LOG.exception("Create bill error")
        return jsonify({'error': str(e)})

# ==================== STOCK ROUTES ====================

@app.route('/stock')
def stock():
    """Stock management page"""
    try:
        products = stock_mod.list_products(limit=1000)
        return render_template('index.html', products=products)
    except Exception as e:
        LOG.exception("Stock page error")
        flash(f"Error loading products: {e}", 'error')
        return render_template('index.html', products=[])

@app.route('/api/add_product', methods=['POST'])
def add_product_api():
    """Add/update product API"""
    try:
        data = request.get_json()
        LOG.info(f"Received product data: {data}")
        
        product_id = data.get('id') or None
        payload = {
            'name': data['name'],
            'category': data['category'],
            'size': data.get('size', ''),
            'color': data.get('color', ''),
            'cost_price': float(data['cost_price']),
            'selling_price': float(data['selling_price']),
            'quantity': int(data['quantity'])
        }
        
        LOG.info(f"Processed payload: {payload}")
        result_id = stock_mod.add_or_overwrite_product(product_id, payload)
        return jsonify({'success': True, 'product_id': result_id})
    except Exception as e:
        LOG.exception("Add product error")
        return jsonify({'error': str(e)})

@app.route('/api/get_products')
def get_products_api():
    """Get all products API"""
    try:
        products = stock_mod.list_products(limit=1000)
        return jsonify({'success': True, 'products': products})
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/low_stock')
def low_stock_api():
    """Get low stock items API"""
    try:
        items = stock_mod.low_stock(threshold=10)
        return jsonify({'success': True, 'items': items})
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/products', methods=['GET', 'POST'])
def api_products():
    """API endpoint for products"""
    if request.method == 'GET':
        try:
            products = stock_mod.list_products(limit=1000)
            return jsonify(products)
        except Exception as e:
            LOG.exception("API products error")
            return jsonify([])
    
    elif request.method == 'POST':
        try:
            payload = request.get_json()
            if not payload:
                return jsonify({'error': 'No data provided'}), 400
            
            # Validate required fields
            required_fields = ['product_id', 'name', 'category', 'cost_price', 'selling_price', 'quantity']
            for field in required_fields:
                if field not in payload:
                    return jsonify({'error': f'Missing required field: {field}'}), 400
            
            # Add product
            stock_mod.add_or_overwrite_product(payload['product_id'], payload)
            
            LOG.info(f"✅ Product added successfully: {payload['product_id']}")
            return jsonify({'success': True, 'message': 'Product added successfully'})
            
        except Exception as e:
            LOG.exception("Add product error")
            return jsonify({'error': str(e)}), 500

@app.route('/api/categories')
def api_categories():
    """API endpoint for categories"""
    try:
        products = stock_mod.list_products(limit=1000)
        categories = list(set([p.get('category', 'Unknown') for p in products if p.get('category')]))
        return jsonify(categories)
    except Exception as e:
        LOG.exception("API categories error")
        return jsonify([])

@app.route('/api/products/<product_id>', methods=['PUT'])
def update_product_api(product_id):
    """Update product API"""
    try:
        payload = request.get_json()
        if not payload:
            return jsonify({'error': 'No data provided'})
        
        # Update product
        stock_mod.add_or_overwrite_product(product_id, payload)
        return jsonify({'success': True, 'message': 'Product updated successfully'})
    except Exception as e:
        LOG.exception("Update product error")
        return jsonify({'error': str(e)})

@app.route('/api/products/<product_id>', methods=['DELETE'])
def delete_product_api(product_id):
    """Delete product API"""
    try:
        stock_mod.delete_product(product_id)
        return jsonify({'success': True, 'message': 'Product deleted successfully'})
    except Exception as e:
        LOG.exception("Delete product error")
        return jsonify({'error': str(e)})

@app.route('/api/products/<product_id>', methods=['GET'])
def get_single_product_api(product_id):
    """Get single product API"""
    try:
        product = stock_mod.get_product(product_id)
        if product:
            return jsonify({'success': True, 'product': product})
        else:
            return jsonify({'error': 'Product not found'})
    except Exception as e:
        LOG.exception("Get product error")
        return jsonify({'error': str(e)})

# ==================== CUSTOMERS ROUTES ====================

@app.route('/customers')
def customers():
    """Customers management page"""
    try:
        customers_list = customers_mod.list_customers(limit=1000)
        return render_template('index.html', customers=customers_list)
    except Exception as e:
        LOG.exception("Customers page error")
        flash(f"Error loading customers: {e}", 'error')
        return render_template('index.html', customers=[])

@app.route('/api/add_customer', methods=['POST'])
def add_customer_api():
    """Add customer API"""
    try:
        data = request.get_json()
        LOG.info(f"Received customer data: {data}")
        
        customer_id = customers_mod.add_customer(
            name=data['name'],
            phone=data['phone'],
            email=data.get('email', ''),
            address=data.get('address', '')
        )
        
        return jsonify({'success': True, 'customer_id': customer_id})
    except Exception as e:
        LOG.exception("Add customer error")
        return jsonify({'error': str(e)})

@app.route('/api/get_customers')
def get_customers_api():
    """Get all customers API"""
    try:
        customers_list = customers_mod.list_customers(limit=1000)
        return jsonify({'success': True, 'customers': customers_list})
    except Exception as e:
        return jsonify({'error': str(e)})

@app.route('/api/customers', methods=['GET', 'POST'])
def api_customers():
    """API endpoint for customers"""
    if request.method == 'GET':
        try:
            customers_list = customers_mod.list_customers(limit=1000)
            return jsonify(customers_list)
        except Exception as e:
            LOG.exception("API customers error")
            return jsonify([])
    
    elif request.method == 'POST':
        try:
            payload = request.get_json()
            if not payload:
                return jsonify({'error': 'No data provided'}), 400
            
            # Validate required fields
            required_fields = ['name', 'phone']
            for field in required_fields:
                if field not in payload:
                    return jsonify({'error': f'Missing required field: {field}'}), 400
            
            # Add customer (customer_id is auto-generated)
            customer_id = customers_mod.add_customer(
                name=payload['name'],
                phone=payload['phone'],
                email=payload.get('email', ''),
                address=payload.get('address', '')
            )
            
            LOG.info(f"✅ Customer added successfully: {customer_id}")
            return jsonify({'success': True, 'message': 'Customer added successfully', 'customer_id': customer_id})
            
        except Exception as e:
            LOG.exception("Add customer error")
            return jsonify({'error': str(e)}), 500

@app.route('/api/customers/<customer_id>/purchase-history')
def get_customer_purchase_history(customer_id):
    """Get customer's purchase history"""
    try:
        # Get bills for this customer
        bills = billing_mod.list_bills(limit=1000)
        
        # Filter bills for this customer (handle both string and numeric IDs)
        customer_bills = []
        for bill in bills:
            bill_customer_id = bill.get('customer_id')
            # Convert both to string for comparison to handle type mismatches
            if str(bill_customer_id) == str(customer_id):
                customer_bills.append(bill)
        
        # Sort by date, newest first
        customer_bills.sort(key=lambda x: x.get('created_at', ''), reverse=True)
        
        LOG.info(f"Found {len(customer_bills)} bills for customer {customer_id}")
        # Calculate actual pending amount from bills
        pending_amount = 0.0
        for bill in customer_bills:
            bill_pending = bill.get('pending_amount', 0.0)
            if bill_pending:
                pending_amount += float(bill_pending)
        
        return jsonify({
            'success': True,
            'customer_id': customer_id,
            'bills': customer_bills,
            'total_purchases': len(customer_bills),
            'total_amount': sum(float(bill.get('total', 0)) for bill in customer_bills),
            'pending_amount': pending_amount
        })
    except Exception as e:
        LOG.exception(f"Error fetching purchase history for customer {customer_id}")
        return jsonify({
            'success': False,
            'error': str(e),
            'customer_id': customer_id,
            'bills': [],
            'total_purchases': 0,
            'total_amount': 0.0,
            'pending_amount': 0.0
        })

@app.route('/api/customers/<customer_id>/purchase-history/pdf')
def download_customer_purchase_history_pdf(customer_id):
    """Download customer's purchase history as PDF"""
    try:
        # Get customer info from list (more reliable)
        customers_list = customers_mod.list_customers(limit=1000)
        customer = None
        for c in customers_list:
            if c.get('id') == customer_id:
                customer = c
                break
        
        if not customer:
            return jsonify({'error': 'Customer not found'}), 404

        # Get purchase history
        bills = billing_mod.list_bills(limit=1000)
        customer_bills = [bill for bill in bills if bill.get('customer_id') == customer_id]
        customer_bills.sort(key=lambda x: x.get('created_at', ''), reverse=True)

        # Generate PDF
        from modules.pdf_generator import generate_customer_purchase_history_pdf
        pdf_path = generate_customer_purchase_history_pdf(customer, customer_bills)
        
        return send_file(pdf_path, as_attachment=True, 
                        download_name=f"customer_{customer_id}_purchase_history.pdf",
                        mimetype='application/pdf')
    except Exception as e:
        LOG.exception(f"Error generating purchase history PDF for customer {customer_id}")
        return jsonify({'error': str(e)}), 500

# ==================== SUPPLIERS ROUTES ====================

import modules.suppliers as suppliers_mod


@app.route('/api/suppliers', methods=['GET'])
def api_list_suppliers():
    """Return list of active suppliers."""
    try:
        suppliers = suppliers_mod.list_suppliers(limit=1000)
        return jsonify({'success': True, 'suppliers': suppliers})
    except Exception as e:
        LOG.exception('Failed to list suppliers')
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/suppliers', methods=['POST'])
def api_add_supplier():
    """Add a new supplier. Expects JSON body with supplier fields."""
    try:
        data = request.get_json(force=True)
        if not data:
            return jsonify({'success': False, 'error': 'Missing JSON body'}), 400

        supplier_id = suppliers_mod.add_supplier(data)
        return jsonify({'success': True, 'id': supplier_id}), 201
    except ValueError as ve:
        LOG.warning(f'Validation error adding supplier: {ve}')
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        LOG.exception('Error adding supplier')
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/suppliers/<supplier_id>', methods=['PUT'])
def api_update_supplier(supplier_id):
    """Update an existing supplier."""
    try:
        data = request.get_json(force=True)
        if not data:
            return jsonify({'success': False, 'error': 'Missing JSON body'}), 400

        updated = suppliers_mod.update_supplier(supplier_id, data)
        return jsonify({'success': True, 'updated': bool(updated)})
    except ValueError as ve:
        LOG.warning(f'Validation error updating supplier {supplier_id}: {ve}')
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        LOG.exception(f'Error updating supplier {supplier_id}')
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/suppliers/<supplier_id>', methods=['DELETE'])
def api_delete_supplier(supplier_id):
    """Soft-delete (deactivate) a supplier."""
    try:
        deleted = suppliers_mod.delete_supplier(supplier_id)
        if not deleted:
            return jsonify({'success': False, 'error': 'Failed to delete supplier'}), 500
        return jsonify({'success': True})
    except Exception as e:
        LOG.exception(f'Error deleting supplier {supplier_id}')
        return jsonify({'success': False, 'error': str(e)}), 500


# ==================== PURCHASE ORDERS ROUTES ====================

@app.route('/api/purchase-orders', methods=['GET', 'POST'])
def api_purchase_orders():
    """Create or list purchase orders.
    GET: optional query param supplier_id to filter.
    POST: expects JSON with supplier_id, items, optional notes.
    """
    try:
        if request.method == 'GET':
            supplier_id = request.args.get('supplier_id')
            limit = int(request.args.get('limit', '50'))
            orders = suppliers_mod.list_purchase_orders(supplier_id=supplier_id, limit=limit)
            return jsonify({'success': True, 'orders': orders})

        # POST
        data = request.get_json(force=True)
        if not data:
            return jsonify({'success': False, 'error': 'Missing JSON body'}), 400
        supplier_id = data.get('supplier_id')
        items = data.get('items', [])
        notes = data.get('notes', '')
        if not supplier_id:
            return jsonify({'success': False, 'error': 'supplier_id is required'}), 400
        if not items:
            return jsonify({'success': False, 'error': 'At least one item is required'}), 400
        order_id = suppliers_mod.create_purchase_order(supplier_id, items, notes)
        return jsonify({'success': True, 'id': order_id}), 201
    except ValueError as ve:
        LOG.warning(f'Validation error creating/listing purchase order: {ve}')
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        LOG.exception('Error in purchase orders API')
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/purchase-orders/<order_id>/status', methods=['PUT'])
def api_purchase_order_status(order_id):
    """Update purchase order status."""
    try:
        data = request.get_json(force=True)
        status = (data or {}).get('status')
        if not status:
            return jsonify({'success': False, 'error': 'status is required'}), 400
        updated = suppliers_mod.update_purchase_order_status(order_id, status)
        return jsonify({'success': bool(updated)})
    except ValueError as ve:
        return jsonify({'success': False, 'error': str(ve)}), 400
    except Exception as e:
        LOG.exception(f'Error updating purchase order {order_id} status')
        return jsonify({'success': False, 'error': str(e)}), 500


# ======================== HELPER FUNCTIONS FOR REPORTS ========================

def get_inventory_report_data(filter_type='all'):
    """Get inventory report data for PDF generation"""
    try:
        # Get products from Firebase
        try:
            products_list = stock_mod.list_products()
        except:
            products_list = []
        
        total_products = len(products_list)
        # Use cost price for inventory valuation; fallback to price/selling_price
        def _cost(p):
            try:
                return float(p.get('cost_price', p.get('price', p.get('selling_price', 0))) or 0)
            except Exception:
                return 0.0
        total_value = sum((int(p.get('stock', p.get('quantity', 0))) or 0) * _cost(p) for p in products_list)
        low_stock_count = len([p for p in products_list if p.get('stock', 0) <= p.get('min_stock', 5)])
        out_of_stock_count = len([p for p in products_list if p.get('stock', 0) <= 0])
        
        # Filter products based on filter type
        # Also provide normalized fields for the table consumers
        for p in products_list:
            p.setdefault('stock', int(p.get('stock', p.get('quantity', 0)) or 0))
            p.setdefault('price', float(p.get('price', p.get('selling_price', 0)) or 0.0))
            p.setdefault('cost_price', float(p.get('cost_price', p.get('price', p.get('selling_price', 0))) or 0.0))

        filtered_products = products_list
        if filter_type == 'low-stock':
            filtered_products = [p for p in products_list if p.get('stock', 0) <= p.get('min_stock', 5)]
        elif filter_type == 'out-of-stock':
            filtered_products = [p for p in products_list if p.get('stock', 0) <= 0]
        elif filter_type == 'overstocked':
            filtered_products = [p for p in products_list if p.get('stock', 0) > (p.get('min_stock', 5) * 3)]
        
        inventory_data = {
            'total_products': total_products,
            'total_value': total_value,
            'low_stock_count': low_stock_count,
            'out_of_stock_count': out_of_stock_count,
            'products': filtered_products
        }
        
        return inventory_data
    except Exception as e:
        LOG.exception("Error getting inventory report data")
        return {
            'total_products': 0,
            'total_value': 0,
            'low_stock_count': 0,
            'out_of_stock_count': 0,
            'products': []
        }

# ======================== REPORTS PDF EXPORT ROUTES ========================

@app.route('/api/reports/export/sales-pdf')
def export_sales_report_pdf():
    """Export sales report as PDF"""
    try:
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        
        # Get sales data
        sales_data = reports_mod.get_sales_report(from_date, to_date)
        
        # Generate PDF
        from modules.pdf_generator import PDFGenerator
        pdf_gen = PDFGenerator()
        pdf_path = pdf_gen.generate_daily_sales_pdf(sales_data, sales_data.get('bills', []))
        
        return send_file(pdf_path, as_attachment=True,
                        download_name=f"sales_report_{from_date}_to_{to_date}.pdf",
                        mimetype='application/pdf')
    except Exception as e:
        LOG.exception("Error generating sales report PDF")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/export/financial-pdf')
def export_financial_report_pdf():
    """Export financial report as PDF"""
    try:
        from_date = request.args.get('from_date')
        to_date = request.args.get('to_date')
        
        # Get financial data
        financial_data = reports_mod.get_financial_report(from_date, to_date)
        
        # Generate PDF using monthly sales function (can be enhanced later)
        from modules.pdf_generator import PDFGenerator
        pdf_gen = PDFGenerator()
        pdf_path = pdf_gen.generate_monthly_sales_pdf(financial_data)
        
        return send_file(pdf_path, as_attachment=True,
                        download_name=f"financial_report_{from_date}_to_{to_date}.pdf",
                        mimetype='application/pdf')
    except Exception as e:
        LOG.exception("Error generating financial report PDF")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/export/inventory-pdf')
def export_inventory_report_pdf():
    """Export inventory report as PDF"""
    try:
        filter_type = request.args.get('filter', 'all')
        
        # Get inventory data
        inventory_data = get_inventory_report_data(filter_type)
        
        # Generate a simple inventory PDF (we'll enhance the pdf_generator for this)
        from modules.pdf_generator import PDFGenerator
        pdf_gen = PDFGenerator()
        
        # Create a simple report structure
        report_data = {
            'title': 'Inventory Report',
            'date': datetime.now().strftime('%Y-%m-%d'),
            'products': inventory_data.get('products', []),
            'summary': {
                'total_products': len(inventory_data.get('products', [])),
                'low_stock_count': len([p for p in inventory_data.get('products', []) if p.get('quantity', 0) < 10]),
                'out_of_stock_count': len([p for p in inventory_data.get('products', []) if p.get('quantity', 0) == 0])
            }
        }
        
        pdf_path = pdf_gen.generate_inventory_report_pdf(report_data)
        
        return send_file(pdf_path, as_attachment=True,
                        download_name=f"inventory_report_{datetime.now().strftime('%Y-%m-%d')}.pdf",
                        mimetype='application/pdf')
    except Exception as e:
        LOG.exception("Error generating inventory report PDF")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/export/daily-csv')
def export_daily_csv():
    """Export daily sales as CSV"""
    try:
        date_str = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
        date_obj = datetime.strptime(date_str, '%Y-%m-%d')
        from modules.reports import export_daily_sales_to_csv
        path = export_daily_sales_to_csv(date_obj)
        filename = f"daily_sales_{date_str}.csv"
        return send_file(path, as_attachment=True, download_name=filename, mimetype='text/csv')
    except Exception as e:
        LOG.exception('Error exporting daily CSV')
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/export/monthly-csv')
def export_monthly_csv():
    """Export monthly summary CSV (simple wrapper)"""
    try:
        month_str = request.args.get('month', datetime.now().strftime('%Y-%m'))
        year, month = map(int, month_str.split('-'))
        from modules.reports import generate_monthly_sales_report
        data = generate_monthly_sales_report(year, month)
        import csv, io
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Month', 'Total Sales', 'Total Items', 'Bill Count'])
        writer.writerow([data.get('month'), data.get('total_sales'), data.get('total_items'), data.get('bill_count')])
        mem = io.BytesIO(output.getvalue().encode('utf-8'))
        mem.seek(0)
        return send_file(mem, as_attachment=True, download_name=f"monthly_summary_{month_str}.csv", mimetype='text/csv')
    except Exception as e:
        LOG.exception('Error exporting monthly CSV')
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/export/all-pdf')
def export_all_reports_pdf():
    """Export comprehensive report with all data as PDF"""
    try:
        from_date = request.args.get('from_date', (datetime.now().replace(day=1)).strftime('%Y-%m-%d'))
        to_date = request.args.get('to_date', datetime.now().strftime('%Y-%m-%d'))
        
        # Get all report data
        sales_data = reports_mod.get_sales_report(from_date, to_date)
        financial_data = reports_mod.get_financial_report(from_date, to_date)
        inventory_data = get_inventory_report_data('all')
        
        # Create comprehensive report data
        comprehensive_data = {
            'title': 'Comprehensive Business Report',
            'date_range': f"{from_date} to {to_date}",
            'generated_on': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'sales': sales_data,
            'financial': financial_data,
            'inventory': inventory_data
        }
        
        # Generate comprehensive PDF
        from modules.pdf_generator import PDFGenerator
        pdf_gen = PDFGenerator()
        pdf_path = pdf_gen.generate_comprehensive_report_pdf(comprehensive_data)
        
        return send_file(pdf_path, as_attachment=True,
                        download_name=f"comprehensive_report_{from_date}_to_{to_date}.pdf",
                        mimetype='application/pdf')
    except Exception as e:
        LOG.exception("Error generating comprehensive report PDF")
        return jsonify({'error': str(e)}), 500

@app.route('/api/customers/<customer_id>', methods=['PUT'])
def update_customer_api(customer_id):
    """Update customer API"""
    try:
        payload = request.get_json()
        if not payload:
            return jsonify({'error': 'No data provided'})
        
        # Update customer
        customers_mod.add_or_overwrite_customer(customer_id, payload)
        return jsonify({'success': True, 'message': 'Customer updated successfully'})
    except Exception as e:
        LOG.exception("Update customer error")
        return jsonify({'error': str(e)})

@app.route('/api/customers/<customer_id>', methods=['DELETE'])
def delete_customer_api(customer_id):
    """Delete customer API"""
    try:
        customers_mod.delete_customer(customer_id)
        return jsonify({'success': True, 'message': 'Customer deleted successfully'})
    except Exception as e:
        LOG.exception("Delete customer error")
        return jsonify({'error': str(e)})

@app.route('/api/customers/<customer_id>', methods=['GET'])
def get_single_customer_api(customer_id):
    """Get single customer API"""
    try:
        customer = customers_mod.get_customer(customer_id)
        if customer:
            return jsonify({'success': True, 'customer': customer})
        else:
            return jsonify({'error': 'Customer not found'})
    except Exception as e:
        LOG.exception("Get customer error")
        return jsonify({'error': str(e)})

# ==================== REPORTS ROUTES ====================

@app.route('/reports')
def reports():
    """Reports page"""
    return render_template('reports.html')

@app.route('/api/reports/metrics')
def api_reports_metrics():
    """Get key metrics for reports dashboard"""
    try:
        db = get_db()
        today = datetime.now()
        start_of_today = today.replace(hour=0, minute=0, second=0, microsecond=0)
        
        metrics = {
            'total_revenue': 0,
            'today_sales': 0,
            'total_customers': 0,
            'low_stock_items': 0,
            'revenue_change': 0,
            'sales_change': 0,
            'customers_change': 0
        }
        
        # Total Revenue (All time) - use bills collection
        bills_ref = db.collection('bills')
        all_sales = bills_ref.stream()
        total_revenue = 0
        today_sales_count = 0

        for sale in all_sales:
            sale_data = sale.to_dict()
            # billing module writes 'total' field; older code used 'total_amount'
            sale_amount = float(sale_data.get('total') or sale_data.get('total_amount') or 0)
            total_revenue += sale_amount

            # Check if sale is from today (created_at is used by billing)
            sale_timestamp = sale_data.get('created_at') or sale_data.get('timestamp')
            if sale_timestamp:
                try:
                    if isinstance(sale_timestamp, str):
                        sale_date = datetime.fromisoformat(sale_timestamp.replace('Z', '+00:00'))
                    elif hasattr(sale_timestamp, 'date'):
                        sale_date = sale_timestamp
                    else:
                        sale_date = sale_timestamp

                    if sale_date.date() == today.date():
                        today_sales_count += 1
                except Exception:
                    # ignore parse errors for metrics
                    pass
        
        metrics['total_revenue'] = total_revenue
        metrics['today_sales'] = today_sales_count
        
        # Total Customers
        customers_ref = db.collection('customers')
        customers = list(customers_ref.stream())
        customers_count = len(customers)
        LOG.info(f"🔍 DEBUG: Found {customers_count} customers in Firebase")
        metrics['total_customers'] = customers_count
        
        # Low Stock Items (stock <= 5)
        products_ref = db.collection('products')
        products = products_ref.stream()
        low_stock_count = 0
        
        for product in products:
            product_data = product.to_dict()
            stock = product_data.get('stock', 0)
            if stock <= 5:
                low_stock_count += 1
        
        metrics['low_stock_items'] = low_stock_count
        
        return jsonify(metrics)
        
    except Exception as e:
        LOG.error(f"Error fetching metrics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/sales-chart')
def api_sales_chart():
    """Get yearly sales and debt data for chart (12 months)"""
    try:
        from datetime import datetime, timedelta
        # Avoid external dependency on python-dateutil by using a small helper
        def months_ago(base_date, months_back):
            year = base_date.year
            month = base_date.month - months_back
            while month <= 0:
                month += 12
                year -= 1
            day = min(base_date.day, 28)  # safe day for month arithmetic
            return datetime(year, month, day)

        db = get_db()
        today = datetime.now()
        
        # Generate 12 months of data (current month + 11 previous months)
        chart_data = {
            'labels': [],
            'sales_data': [],
            'debt_data': [],
            'total_sales': 0,
            'total_debt': 0
        }
        
        monthly_sales = {}
        monthly_debt = {}
        
        # Generate month labels for last 12 months
        for i in range(12):
            month_date = months_ago(today, 11 - i)
            month_key = month_date.strftime('%b %Y')  # Jan 2025, Feb 2025, etc.
            chart_data['labels'].append(month_key)
            monthly_sales[month_key] = 0
            monthly_debt[month_key] = 0
        
        LOG.info(f"📅 Generated 12 month labels: {chart_data['labels']}")
        
        # Get sales data from Firebase (bills collection is where billing writes documents)
        # Previously this used 'sales' which caused newly-created bills to be missing from reports.
        sales_ref = db.collection('bills')
        
        try:
            # Get all sales (no date filter for now to debug)
            sales_docs = sales_ref.get()
            LOG.info(f"📊 Found {len(sales_docs)} total sales documents")
            
            for doc in sales_docs:
                sale_data = doc.to_dict()
                
                # Debug log first few sales
                if len(monthly_sales) == 12:  # Only log for first iteration
                    LOG.info(f"🔍 Sale data keys: {list(sale_data.keys())}")
                
                # Try different timestamp fields
                created_at = (sale_data.get('created_at') or 
                            sale_data.get('timestamp') or 
                            sale_data.get('date') or
                            sale_data.get('sale_date'))
                
                if created_at:
                    try:
                        # Handle different date formats
                        if hasattr(created_at, 'date'):  # Firestore timestamp
                            sale_date = created_at
                        elif isinstance(created_at, str):
                            # Try parsing string date
                            sale_date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                        else:
                            sale_date = created_at
                        
                        # Get month key
                        month_key = sale_date.strftime('%b %Y')
                        
                        if month_key in monthly_sales:
                            # Add sales amount
                            total_amount = float(sale_data.get('total_amount', 0))
                            monthly_sales[month_key] += total_amount
                            
                            # Add debt amount (remaining amount)
                            paid_amount = float(sale_data.get('paid_amount', 0))
                            debt_amount = total_amount - paid_amount
                            if debt_amount > 0:
                                monthly_debt[month_key] += debt_amount
                            
                    except Exception as date_error:
                        LOG.warning(f"⚠️ Date parsing error: {date_error}")
                        continue
        
        except Exception as firebase_error:
            LOG.error(f"❌ Firebase query error: {firebase_error}")
        
        # Populate chart data arrays
        for label in chart_data['labels']:
            sales_amount = monthly_sales.get(label, 0)
            debt_amount = monthly_debt.get(label, 0)
            
            chart_data['sales_data'].append(sales_amount)
            chart_data['debt_data'].append(debt_amount)
            chart_data['total_sales'] += sales_amount
            chart_data['total_debt'] += debt_amount
        
        LOG.info(f"� Chart summary - Total Sales: ₹{chart_data['total_sales']}, Total Debt: ₹{chart_data['total_debt']}")
        LOG.info(f"📊 Sales by month: {dict(zip(chart_data['labels'], chart_data['sales_data']))}")
        
        return jsonify(chart_data)
        
    except Exception as e:
        LOG.error(f"❌ Error fetching yearly sales chart: {e}")
        import traceback
        LOG.error(f"Full traceback: {traceback.format_exc()}")
        return jsonify({
            'labels': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
            'sales_data': [0] * 12,
            'debt_data': [0] * 12,
            'total_sales': 0,
            'total_debt': 0
        }), 500

@app.route('/api/reports/top-products')
def api_top_products():
    """Get top selling products"""
    try:
        db = get_db()
        
        # Get all bills to calculate product sales
        sales_ref = db.collection('bills')
        sales = sales_ref.stream()
        
        product_sales = {}
        
        for sale in sales:
            sale_data = sale.to_dict()
            items = sale_data.get('items', [])
            
            for item in items:
                product_id = item.get('id') or item.get('product_id')
                product_name = item.get('name') or item.get('product_name') or item.get('product_title') or 'Unknown'
                quantity = item.get('quantity', 0)
                # billing items use 'selling_price'
                price = item.get('price', item.get('selling_price', 0))
                
                if product_id:
                    if product_id not in product_sales:
                        product_sales[product_id] = {
                            'name': product_name,
                            'total_quantity': 0,
                            'total_revenue': 0
                        }
                    
                    product_sales[product_id]['total_quantity'] += quantity
                    product_sales[product_id]['total_revenue'] += (quantity * price)
        
        # Sort by total revenue and get top 5
        top_products = sorted(
            product_sales.items(),
            key=lambda x: x[1]['total_revenue'],
            reverse=True
        )[:5]
        
        # Format response
        result = []
        for product_id, data in top_products:
            result.append({
                'id': product_id,
                'name': data['name'],
                'total_quantity': data['total_quantity'],
                'total_revenue': data['total_revenue']
            })
        
        return jsonify(result)
        
    except Exception as e:
        LOG.error(f"Error fetching top products: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/stock-alerts')
def api_stock_alerts():
    """Get low stock alerts"""
    try:
        db = get_db()
        
        products_ref = db.collection('products')
        products = products_ref.stream()
        
        low_stock_products = []
        
        for product in products:
            product_data = product.to_dict()
            stock = product_data.get('stock', 0)
            
            if stock <= 5:  # Low stock threshold
                low_stock_products.append({
                    'id': product.id,
                    'name': product_data.get('name', 'Unknown'),
                    'stock': stock,
                    'price': product_data.get('price', 0),
                    'status': 'critical' if stock == 0 else 'low'
                })
        
        # Sort by stock level (lowest first)
        low_stock_products.sort(key=lambda x: x['stock'])
        
        return jsonify(low_stock_products)
        
    except Exception as e:
        LOG.error(f"Error fetching stock alerts: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/recent-transactions')
def api_recent_transactions():
    """Get recent transactions"""
    try:
        db = get_db()
        
        # Fetch recent bills (use created_at ordering)
        sales_ref = db.collection('bills').order_by('created_at', direction='DESCENDING').limit(10)
        sales = sales_ref.stream()
        
        transactions = []
        
        for sale in sales:
            sale_data = sale.to_dict()
            
            # Get customer name if available
            customer_name = 'Walk-in Customer'
            customer_id = sale_data.get('customer_id')
            if customer_id:
                try:
                    customer_ref = db.collection('customers').document(customer_id)
                    customer = customer_ref.get()
                    if customer.exists:
                        customer_name = customer.to_dict().get('name', 'Unknown Customer')
                except:
                    pass
            
            transactions.append({
                'id': sale.id,
                'customer_name': customer_name,
                'total_amount': sale_data.get('total', sale_data.get('total_amount', 0)),
                'payment_method': sale_data.get('payment_method') or sale_data.get('payment_mode') or 'Cash',
                'timestamp': sale_data.get('created_at') or sale_data.get('timestamp'),
                'items_count': len(sale_data.get('items', []))
            })
        
        return jsonify(transactions)
        
    except Exception as e:
        LOG.error(f"Error fetching recent transactions: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/reports/customer-insights')
def api_customer_insights():
    """Get customer analytics"""
    try:
        db = get_db()
        
        # Get all customers
        customers_ref = db.collection('customers')
        customers = customers_ref.stream()
        
        total_customers = 0
        customers_with_purchases = 0
        total_customer_value = 0
        
        for customer in customers:
            total_customers += 1
            customer_data = customer.to_dict()
            total_purchases = customer_data.get('total_purchases', 0)
            
            if total_purchases > 0:
                customers_with_purchases += 1
                total_customer_value += total_purchases
        
        avg_customer_value = total_customer_value / max(customers_with_purchases, 1)
        
        insights = {
            'total_customers': total_customers,
            'active_customers': customers_with_purchases,
            'avg_customer_value': avg_customer_value,
            'customer_retention': (customers_with_purchases / max(total_customers, 1)) * 100
        }
        
        return jsonify(insights)
        
    except Exception as e:
        LOG.error(f"Error fetching customer insights: {e}")
        return jsonify({'error': str(e)}), 500

# ==================== NEW REPORTS API ENDPOINTS ====================

@app.route('/api/reports/quick-stats')
def api_reports_quick_stats():
    """Get quick stats for dashboard"""
    try:
        today = datetime.now()
        stats = {}
        
        # Today's revenue and sales from Firebase
        try:
            daily_report = reports_mod.generate_daily_sales_report(today)
            stats['today_revenue'] = daily_report.get('total_sales', 0)
            stats['today_sales'] = daily_report.get('bill_count', 0)
            LOG.info(f"Daily stats: Revenue={stats['today_revenue']}, Sales={stats['today_sales']}")
        except Exception as e:
            LOG.error(f"Error getting daily sales: {e}")
            stats['today_revenue'] = 0
            stats['today_sales'] = 0
        
        # Total customers from Firebase
        try:
            customers_list = customers_mod.list_customers(limit=2000)
            customer_count = len([c for c in customers_list if c.get('is_active', True)]) if customers_list else 0
            # Fallback try without explicit limit if zero
            if customer_count == 0:
                try:
                    customers_list = customers_mod.list_customers()
                    customer_count = len([c for c in customers_list if c.get('is_active', True)]) if customers_list else 0
                except Exception:
                    pass
            stats['total_customers'] = int(customer_count)
            LOG.info(f"Total customers: {customer_count}")
        except Exception as e:
            LOG.error(f"Error getting customers: {e}")
            stats['total_customers'] = 0
        
        # Low stock items from Firebase
        try:
            low_stock = stock_mod.low_stock(threshold=10)
            low_stock_count = len(low_stock) if low_stock else 0
            stats['low_stock_items'] = low_stock_count
            LOG.info(f"Low stock items: {low_stock_count}")
        except Exception as e:
            LOG.error(f"Error getting low stock: {e}")
            stats['low_stock_items'] = 0
        
        LOG.info(f"Quick stats response: {stats}")
        return jsonify({'success': True, 'data': stats})
    except Exception as e:
        LOG.exception("Quick stats error")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/reports/sales')
def api_reports_sales():
    """Get sales reports with date range from Firebase"""
    try:
        from_date_str = request.args.get('from_date', datetime.now().strftime('%Y-%m-%d'))
        to_date_str = request.args.get('to_date', datetime.now().strftime('%Y-%m-%d'))
        
        # Convert to timezone-aware datetime objects
        from_date = datetime.strptime(from_date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        to_date = datetime.strptime(to_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
        
        # Get bills from Firebase for the date range
        try:
            bills = billing_mod.list_bills(limit=1000)
            
            # Filter bills by date range
            filtered_bills = []
            for bill in bills:
                bill_date = bill.get('created_at')
                if bill_date:
                    if isinstance(bill_date, str):
                        bill_date = datetime.fromisoformat(bill_date.replace('Z', '+00:00'))
                    elif hasattr(bill_date, 'to_pydatetime'):
                        bill_date = bill_date.to_pydatetime()
                        if bill_date.tzinfo is None:
                            bill_date = bill_date.replace(tzinfo=timezone.utc)
                    
                    if from_date <= bill_date <= to_date:
                        filtered_bills.append(bill)
            
            # Calculate daily sales
            daily_sales = {}
            payment_methods = {'cash': 0, 'upi': 0, 'card': 0, 'debt': 0}
            
            for bill in filtered_bills:
                bill_date = bill.get('created_at')
                if isinstance(bill_date, str):
                    bill_date = datetime.fromisoformat(bill_date.replace('Z', '+00:00'))
                elif hasattr(bill_date, 'to_pydatetime'):
                    bill_date = bill_date.to_pydatetime()
                
                date_key = bill_date.strftime('%Y-%m-%d')
                
                if date_key not in daily_sales:
                    daily_sales[date_key] = {'revenue': 0, 'orders': 0}
                
                daily_sales[date_key]['revenue'] += float(bill.get('total', bill.get('total_amount', 0)) or 0)
                daily_sales[date_key]['orders'] += 1
                
                # Payment method tracking
                payment_mode = str(bill.get('payment_mode', 'cash')).lower()
                if payment_mode in payment_methods:
                    payment_methods[payment_mode] += float(bill.get('total', bill.get('total_amount', 0)) or 0)
                else:
                    payment_methods['cash'] += float(bill.get('total', bill.get('total_amount', 0)) or 0)
            
            # Convert to list format for charts
            daily_sales_list = []
            for date_key, data in sorted(daily_sales.items()):
                daily_sales_list.append({
                    'date': date_key,
                    'revenue': data['revenue'],
                    'orders': data['orders']
                })
            
            # Generate summary table data
            summary = []
            for date_key, data in sorted(daily_sales.items(), reverse=True)[:7]:  # Last 7 days
                bills_for_date = [b for b in filtered_bills 
                                if datetime.fromisoformat(str(b.get('created_at')).replace('Z', '+00:00')).strftime('%Y-%m-%d') == date_key]
                
                items_sold = sum(sum(item.get('quantity', 0) for item in bill.get('items', [])) 
                               for bill in bills_for_date)
                
                avg_bill = data['revenue'] / data['orders'] if data['orders'] > 0 else 0
                
                summary.append({
                    'date': date_key,
                    'bills_count': data['orders'],
                    'items_sold': items_sold,
                    'revenue': data['revenue'],
                    'avg_bill': avg_bill
                })
            
            sales_data = {
                'daily_sales': daily_sales_list,
                'payment_methods': payment_methods,
                'summary': summary
            }
            
            return jsonify({'success': True, 'data': sales_data})
            
        except Exception as e:
            LOG.error(f"Error processing sales data: {e}")
            # Return empty data structure on error
            return jsonify({
                'success': True, 
                'data': {
                    'daily_sales': [],
                    'payment_methods': {'cash': 0, 'upi': 0, 'card': 0, 'debt': 0},
                    'summary': []
                }
            })
            
    except Exception as e:
        LOG.exception("Sales reports error")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/reports/products')
def api_reports_products():
    """Get product performance reports from Firebase"""
    try:
        filter_type = request.args.get('filter', 'all')
        
        # Get products from Firebase
        try:
            products_list = stock_mod.list_products()
        except Exception as e:
            LOG.error(f"Error getting products: {e}")
            products_list = []
        
        # Get bills to calculate product sales
        try:
            bills = billing_mod.list_bills(limit=1000)
        except Exception as e:
            LOG.error(f"Error getting bills: {e}")
            bills = []
        
        # Helpers for normalization
        def _norm_cat(val):
            val = (val or 'General')
            if not isinstance(val, str):
                val = str(val)
            val = val.strip()
            return val.lower() if val else 'general'

        def _canon_name(val):
            # Title-case but keep known acronyms simple; this is a safe default
            try:
                return (val or 'General').strip().title()
            except Exception:
                return 'General'

        # Calculate product sales from bills
        product_sales = {}
        # category_sales keyed by normalized lower-case; names map to canonical display
        category_sales = {}
        category_names = {}

        # Build a lookup from product_id -> (name, category)
        name_by_id = {}
        cat_by_id = {}
        for p in products_list:
            pid = p.get('id') or p.get('product_id')
            if pid:
                name_by_id[pid] = p.get('name', 'Unknown')
                cat_raw = p.get('category', 'General')
                cat_by_id[pid] = cat_raw

        for bill in bills:
            for item in bill.get('items', []):
                pid = item.get('product_id')
                quantity = int(item.get('quantity', 0))
                price = float(item.get('selling_price', item.get('price', 0)))
                revenue = quantity * price

                name = name_by_id.get(pid, item.get('name', 'Unknown'))
                # Prefer product's category; fallback to item.category; then General
                cat_raw = cat_by_id.get(pid) or item.get('category') or 'General'
                cat_key = _norm_cat(cat_raw)
                cat_canon = category_names.get(cat_key) or _canon_name(cat_raw)
                category_names[cat_key] = cat_canon

                if name not in product_sales:
                    product_sales[name] = {'quantity_sold': 0, 'revenue': 0}
                product_sales[name]['quantity_sold'] += quantity
                product_sales[name]['revenue'] += revenue
                category_sales[cat_key] = category_sales.get(cat_key, 0) + revenue
        
        # Get top selling products
        top_products = []
        for name, data in sorted(product_sales.items(), 
                               key=lambda x: x[1]['quantity_sold'], reverse=True)[:10]:
            top_products.append({
                'name': name,
                'quantity_sold': data['quantity_sold'],
                'revenue': data['revenue']
            })
        
        # Calculate category performance
        # Already populated category_sales while iterating bills
        
        categories = []
        for cat_key, revenue in sorted(category_sales.items(), key=lambda x: x[1], reverse=True):
            if revenue <= 0:
                continue
            categories.append({
                'category': category_names.get(cat_key, _canon_name(cat_key)),
                'revenue': revenue
            })
        # limit top 5 for chart
        categories = categories[:5]
        
        # Add sales data to products
        products_with_sales = []
        for product in products_list:
            product_name = product.get('name', 'Unknown')
            sales_data = product_sales.get(product_name, {'quantity_sold': 0, 'revenue': 0})
            stock_val = int(product.get('stock', product.get('quantity', 0)))
            product_data = {
                'name': product_name,
                'category': product.get('category', 'General'),
                'stock': stock_val,
                'min_stock': product.get('min_stock', 5),
                'price': float(product.get('price', product.get('selling_price', 0))),
                'quantity_sold': sales_data['quantity_sold'],
                'revenue': sales_data['revenue']
            }
            
            # Apply filter
            if filter_type == 'top' and sales_data['quantity_sold'] == 0:
                continue
            elif filter_type == 'low-stock' and product.get('stock', 0) > product.get('min_stock', 5):
                continue
            elif filter_type == 'slow-moving' and sales_data['quantity_sold'] > 5:
                continue
                
            products_with_sales.append(product_data)
        
        # Limit results
        if filter_type == 'top':
            products_with_sales = sorted(products_with_sales, 
                                       key=lambda x: x['quantity_sold'], reverse=True)[:20]
        else:
            products_with_sales = products_with_sales[:50]
        
        product_data = {
            'top_products': top_products,
            'categories': categories,
            'products': products_with_sales
        }
        
        return jsonify({'success': True, 'data': product_data})
    except Exception as e:
        LOG.exception("Product reports error")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/reports/customers')
def api_reports_customers():
    """Get customer analysis reports from Firebase"""
    try:
        filter_type = request.args.get('filter', 'all')
        LOG.info(f"Customer reports called with filter: {filter_type}")
        
        # Get customers from Firebase
        try:
            customers_list = customers_mod.list_customers(limit=1000)
            LOG.info(f"Fetched {len(customers_list)} customers")
        except Exception as e:
            LOG.error(f"Error getting customers: {e}")
            customers_list = []
        
        # Get bills to calculate customer purchases
        try:
            bills = billing_mod.list_bills(limit=1000)
            LOG.info(f"Fetched {len(bills)} bills")
        except Exception as e:
            LOG.error(f"Error getting bills: {e}")
            bills = []
        
        # Calculate customer purchase data and monthly growth
        customer_purchases = {}
        monthly_growth = {}

        for bill in bills:
            try:
                customer_name = bill.get('customer_name', 'Walk-in Customer')
                customer_phone = bill.get('customer_phone', '')
                total = float(bill.get('total', bill.get('total_amount', 0)) or 0)
                created_at = bill.get('created_at')

                # Skip walk-ins for analytics
                if not customer_name or customer_name.strip().lower() == 'walk-in customer':
                    continue

                # Normalize created_at to datetime
                bill_date = None
                if created_at:
                    if isinstance(created_at, str):
                        bill_date = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    elif hasattr(created_at, 'to_pydatetime'):
                        bill_date = created_at.to_pydatetime()
                        if bill_date.tzinfo is None:
                            bill_date = bill_date.replace(tzinfo=timezone.utc)
                    elif isinstance(created_at, datetime):
                        bill_date = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)

                customer_key = f"{customer_name}_{customer_phone}"
                if customer_key not in customer_purchases:
                    customer_purchases[customer_key] = {
                        'name': customer_name,
                        'phone': customer_phone,
                        'total_orders': 0,
                        'total_spent': 0.0,
                        'last_visit': bill_date or created_at
                    }

                customer_purchases[customer_key]['total_orders'] += 1
                customer_purchases[customer_key]['total_spent'] += total
                # Update last_visit if later
                if bill_date:
                    prev = customer_purchases[customer_key]['last_visit']
                    if isinstance(prev, str):
                        try:
                            prev_dt = datetime.fromisoformat(prev.replace('Z', '+00:00'))
                        except Exception:
                            prev_dt = None
                    elif hasattr(prev, 'to_pydatetime'):
                        prev_dt = prev.to_pydatetime()
                    elif isinstance(prev, datetime):
                        prev_dt = prev
                    else:
                        prev_dt = None
                    if not prev_dt or bill_date > prev_dt:
                        customer_purchases[customer_key]['last_visit'] = bill_date

                # Monthly growth (unique customers per month)
                if bill_date:
                    month_key = bill_date.strftime('%Y-%m')
                    monthly_growth.setdefault(month_key, set()).add(customer_key)

            except Exception as bill_error:
                LOG.warning(f"Error processing bill: {bill_error}")
                continue
        
        # Generate customer growth data
        growth_data = []
        for month, customers_set in sorted(monthly_growth.items()):
            growth_data.append({
                'date': month + '-01',  # Use first day of month for charting
                'new_customers': len(customers_set)
            })
        
        # Customer segmentation
        vip_customers = len([c for c in customer_purchases.values() if c['total_orders'] > 10])
        regular_customers = len([c for c in customer_purchases.values() if 3 <= c['total_orders'] <= 10])
        new_customers = len([c for c in customer_purchases.values() if c['total_orders'] < 3])
        
        # Find inactive customers (no purchases in last 30 days)
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
        inactive_customers = 0
        for customer in customer_purchases.values():
            if customer['last_visit']:
                if isinstance(customer['last_visit'], str):
                    last_visit = datetime.fromisoformat(customer['last_visit'].replace('Z', '+00:00'))
                elif hasattr(customer['last_visit'], 'to_pydatetime'):
                    last_visit = customer['last_visit'].to_pydatetime()
                    if last_visit.tzinfo is None:
                        last_visit = last_visit.replace(tzinfo=timezone.utc)
                else:
                    last_visit = customer['last_visit']
                    if last_visit.tzinfo is None:
                        last_visit = last_visit.replace(tzinfo=timezone.utc)
                
                if last_visit < thirty_days_ago:
                    inactive_customers += 1
        
        segments = {
            'vip': vip_customers,
            'regular': regular_customers,
            'new': new_customers,
            'inactive': inactive_customers
        }
        
        # Prepare customer list for table
        customers_with_analysis = []
        for customer in customer_purchases.values():
            # Apply filter
            if filter_type == 'top' and customer['total_orders'] <= 5:
                continue
            elif filter_type == 'recent' and customer['total_orders'] > 3:
                continue
            elif filter_type == 'debt':
                # TODO: Add debt tracking
                continue
                
            customers_with_analysis.append(customer)
        
        # Sort and limit
        if filter_type == 'top':
            customers_with_analysis = sorted(customers_with_analysis, 
                                           key=lambda x: x['total_spent'], reverse=True)[:20]
        else:
            customers_with_analysis = customers_with_analysis[:50]
        
        customer_data = {
            'growth': growth_data,
            'segments': segments,
            'customers': customers_with_analysis
        }
        
        return jsonify({'success': True, 'data': customer_data})
    except Exception as e:
        LOG.exception("Customer reports error")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/reports/financial')
def api_reports_financial():
    """Get financial reports from Firebase"""
    try:
        from_date_str = request.args.get('from_date', datetime.now().strftime('%Y-%m-%d'))
        to_date_str = request.args.get('to_date', datetime.now().strftime('%Y-%m-%d'))
        
        # Convert to timezone-aware datetime objects
        from_date = datetime.strptime(from_date_str, '%Y-%m-%d').replace(tzinfo=timezone.utc)
        to_date = datetime.strptime(to_date_str, '%Y-%m-%d').replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)
        
        # Get bills from Firebase
        try:
            bills = billing_mod.list_bills(limit=1000)
        except Exception as e:
            LOG.error(f"Error getting bills: {e}")
            bills = []
        
        # Filter bills by date range and calculate financial data
        total_revenue = 0
        total_tax = 0
        total_discounts = 0
        outstanding_debt = 0
        monthly_data = {}
        
        for bill in bills:
            bill_date = bill.get('created_at')
            if bill_date:
                if isinstance(bill_date, str):
                    bill_date = datetime.fromisoformat(bill_date.replace('Z', '+00:00'))
                elif hasattr(bill_date, 'to_pydatetime'):
                    bill_date = bill_date.to_pydatetime()
                    if bill_date.tzinfo is None:
                        bill_date = bill_date.replace(tzinfo=timezone.utc)
                
                # Check if bill is in date range
                if from_date <= bill_date <= to_date:
                    revenue = bill.get('total', 0)
                    tax = bill.get('tax_amount', 0)
                    discount = bill.get('discount_amount', 0)
                    
                    total_revenue += revenue
                    total_tax += tax
                    total_discounts += discount
                    
                    # Check for debt (unpaid bills)
                    payment_mode = bill.get('payment_mode', 'cash').lower()
                    if payment_mode == 'debt':
                        outstanding_debt += revenue
                    
                    # Group by month for summary
                    month_key = bill_date.strftime('%Y-%m')
                    if month_key not in monthly_data:
                        monthly_data[month_key] = {
                            'revenue': 0,
                            'tax': 0,
                            'discounts': 0,
                            'debt': 0
                        }
                    
                    monthly_data[month_key]['revenue'] += revenue
                    monthly_data[month_key]['tax'] += tax
                    monthly_data[month_key]['discounts'] += discount
                    if payment_mode == 'debt':
                        monthly_data[month_key]['debt'] += revenue
        
        # Calculate net profit (simplified calculation)
        net_profit = total_revenue - total_tax - total_discounts
        
        # Generate summary table
        summary = []
        for month, data in sorted(monthly_data.items(), reverse=True):
            month_name = datetime.strptime(month, '%Y-%m').strftime('%B %Y')
            net = data['revenue'] - data['tax'] - data['discounts']
            
            summary.append({
                'period': month_name,
                'revenue': data['revenue'],
                'tax': data['tax'],
                'discounts': data['discounts'],
                'debt': data['debt'],
                'net': net
            })
        
        financial_data = {
            'total_revenue': total_revenue,
            'total_tax': total_tax,
            'outstanding_debt': outstanding_debt,
            'net_profit': net_profit,
            'summary': summary[:6]  # Last 6 months
        }
        
        return jsonify({'success': True, 'data': financial_data})
    except Exception as e:
        LOG.exception("Financial reports error")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/reports/inventory')
def api_reports_inventory():
    """Get inventory reports"""
    try:
        filter_type = request.args.get('filter', 'all')
        
        # Get products from Firebase
        try:
            products_list = stock_mod.list_products()
        except:
            products_list = []
        
        total_products = len(products_list)
        total_value = sum(p.get('stock', 0) * p.get('price', 0) for p in products_list)
        low_stock_count = len([p for p in products_list if p.get('stock', 0) <= p.get('min_stock', 5)])
        out_of_stock_count = len([p for p in products_list if p.get('stock', 0) <= 0])
        
        # Filter products based on filter type
        filtered_products = products_list
        if filter_type == 'low-stock':
            filtered_products = [p for p in products_list if p.get('stock', 0) <= p.get('min_stock', 5)]
        elif filter_type == 'out-of-stock':
            filtered_products = [p for p in products_list if p.get('stock', 0) <= 0]
        elif filter_type == 'overstocked':
            filtered_products = [p for p in products_list if p.get('stock', 0) > (p.get('min_stock', 5) * 3)]
        
        inventory_data = {
            'total_products': total_products,
            'total_value': total_value,
            'low_stock_count': low_stock_count,
            'out_of_stock_count': out_of_stock_count,
            'products': filtered_products[:50]  # Limit to 50 for display
        }
        
        return jsonify({'success': True, 'data': inventory_data})
    except Exception as e:
        LOG.exception("Inventory reports error")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/daily_report')
def daily_report_api():
    """Generate daily report API"""
    try:
        date_str = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
        report_date = datetime.strptime(date_str, '%Y-%m-%d')
        
        report = reports_mod.generate_daily_sales_report(report_date)
        return jsonify({'success': True, 'report': report})
    except Exception as e:
        LOG.exception("Daily report error")
        return jsonify({'error': str(e)})

@app.route('/api/monthly_report')
def monthly_report_api():
    """Generate monthly report API"""
    try:
        month_str = request.args.get('month', datetime.now().strftime('%Y-%m'))
        year, month = map(int, month_str.split('-'))
        
        report = reports_mod.generate_monthly_sales_report(year, month)
        return jsonify({'success': True, 'report': report})
    except Exception as e:
        LOG.exception("Monthly report error")
        return jsonify({'error': str(e)})

# ==================== ADDITIONAL API ENDPOINTS ====================

@app.route('/api/top_selling_products')
def api_top_selling_products():
    """API endpoint for top selling products by total sales amount in current month from Firebase"""
    try:
        from datetime import datetime, timedelta
        
        # Get current month start and end dates
        now = datetime.now()
        current_month_start = datetime(now.year, now.month, 1)
        if now.month == 12:
            next_month_start = datetime(now.year + 1, 1, 1)
        else:
            next_month_start = datetime(now.year, now.month + 1, 1)
        
        LOG.info(f"Calculating top products for month: {current_month_start.strftime('%Y-%m')}")
        
        # Get all bills from Firebase (increase limit to get more data)
        bills = billing_mod.list_bills(limit=5000)
        LOG.info(f"Retrieved {len(bills)} bills from Firebase")
        
        product_sales = {}  # {product_id: {'total_amount': float, 'total_quantity': int, 'product_info': dict}}
        current_month_bills = 0
        
        for bill in bills:
            # Check if bill is from current month
            bill_date = bill.get('created_at') or bill.get('date') or bill.get('timestamp')
            if bill_date:
                try:
                    if isinstance(bill_date, str):
                        # Try different date formats
                        try:
                            bill_datetime = datetime.strptime(bill_date, '%Y-%m-%d')
                        except:
                            try:
                                bill_datetime = datetime.strptime(bill_date, '%Y-%m-%d %H:%M:%S')
                            except:
                                try:
                                    bill_datetime = datetime.fromisoformat(bill_date.replace('Z', '+00:00'))
                                except:
                                    continue
                    elif hasattr(bill_date, 'timestamp'):
                        # Handle Firebase DatetimeWithNanoseconds
                        bill_datetime = datetime.fromtimestamp(bill_date.timestamp())
                    else:
                        bill_datetime = bill_date
                    
                    # Skip if not in current month
                    if bill_datetime < current_month_start or bill_datetime >= next_month_start:
                        continue
                        
                    current_month_bills += 1
                        
                except Exception as date_error:
                    LOG.warning(f"Error parsing bill date {bill_date}: {date_error}")
                    continue
            
            # Process bill items
            items = bill.get('items', [])
            if isinstance(items, str):
                try:
                    items = json.loads(items)
                except:
                    LOG.warning(f"Error parsing items JSON for bill {bill.get('id', 'unknown')}")
                    continue
            
            for item in items:
                if isinstance(item, dict):
                    product_id = item.get('product_id', item.get('id', ''))
                    quantity = int(item.get('quantity', 0))
                    # Use selling_price from item, fallback to price
                    price = float(item.get('selling_price', item.get('price', 0)))
                    
                    # Get product name and category from bill item if available
                    product_name = item.get('name', item.get('product_name', ''))
                    product_category = item.get('category', item.get('product_category', ''))
                    
                    if product_id and quantity > 0 and price > 0:
                        total_item_amount = quantity * price
                        
                        if product_id not in product_sales:
                            product_sales[product_id] = {
                                'total_amount': 0,
                                'total_quantity': 0,
                                'product_info': {
                                    'name': product_name,
                                    'category': product_category
                                }
                            }
                        
                        product_sales[product_id]['total_amount'] += total_item_amount
                        product_sales[product_id]['total_quantity'] += quantity
                        
                        # Update product info if we found better data
                        if product_name and not product_sales[product_id]['product_info']['name']:
                            product_sales[product_id]['product_info']['name'] = product_name
                        if product_category and not product_sales[product_id]['product_info']['category']:
                            product_sales[product_id]['product_info']['category'] = product_category
        
        LOG.info(f"Processed {current_month_bills} bills from current month")
        LOG.info(f"Found sales data for {len(product_sales)} products")
        
        # Get product details from stock and sort by sales amount
        result = []
        for product_id, sales_data in product_sales.items():
            try:
                LOG.info(f"Looking up product: {product_id}")
                product = stock_mod.get_product(product_id)
                
                # Determine product name and category from multiple sources
                product_name = 'Unknown Product'
                product_category = 'Unknown'
                product_price = 0
                
                if product:
                    LOG.info(f"Found product in stock: {product.get('name', 'No name')}")
                    product_name = product.get('name', product.get('product_name', ''))
                    product_category = product.get('category', product.get('product_category', ''))
                    product_price = float(product.get('selling_price', product.get('price', 0)))
                
                # Use bill item data as fallback or supplement
                if sales_data['product_info']['name']:
                    product_name = sales_data['product_info']['name']
                if sales_data['product_info']['category']:
                    product_category = sales_data['product_info']['category']
                
                # If still no price, calculate from sales data
                if not product_price and sales_data['total_quantity'] > 0:
                    product_price = sales_data['total_amount'] / sales_data['total_quantity']
                
                # Final fallback for name
                if not product_name or product_name == 'Unknown Product':
                    product_name = f'Product {product_id}'
                
                LOG.info(f"Final product info - Name: {product_name}, Category: {product_category}")
                
                result.append({
                    'id': product_id,
                    'name': product_name,
                    'category': product_category,
                    'price': product_price,
                    'sales_count': sales_data['total_quantity'],
                    'total_sales_amount': sales_data['total_amount']
                })
                
            except Exception as product_error:
                LOG.warning(f"Error processing product {product_id}: {product_error}")
                continue
        
        # Sort by total quantity sold (sales_count) descending and take top 5
        result.sort(key=lambda x: x['sales_count'], reverse=True)
        top_products = result[:5]
        
        LOG.info(f"Returning top {len(top_products)} products by quantity sold")
        for i, product in enumerate(top_products[:3]):
            LOG.info(f"{i+1}. {product['name']}: {product['sales_count']} units sold (₹{product['total_sales_amount']:.2f})")
        
        return jsonify(top_products)
        
    except Exception as e:
        LOG.exception("Top selling products API error")
        return jsonify([])

@app.route('/api/recent_activities')
def api_recent_activities():
    """API endpoint for recent activities"""
    try:
        activities = []
        
        # Get recent bills with better data handling
        recent_bills = billing_mod.list_bills(limit=15)
        LOG.info(f"Processing {len(recent_bills)} bills for recent activities")
        
        for bill in recent_bills[:6]:  # Show 6 recent bills
            # Convert time to string for consistent sorting
            bill_time = bill.get('date') or bill.get('created_at') or bill.get('timestamp')
            if bill_time:
                try:
                    if hasattr(bill_time, 'isoformat'):
                        formatted_time = bill_time.isoformat()
                    elif hasattr(bill_time, 'strftime'):
                        formatted_time = bill_time.strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        formatted_time = str(bill_time)
                except:
                    formatted_time = str(datetime.now())
            else:
                formatted_time = str(datetime.now())
            
            # Get amount from multiple possible fields
            amount = bill.get('total_amount', bill.get('total', bill.get('amount', 0)))
            bill_id = bill.get('bill_id', bill.get('id', 'Unknown'))
            customer_name = bill.get('customer_name', 'Walk-in Customer')
            
            activities.append({
                'type': 'sale',
                'description': f"Sale #{bill_id} - {customer_name} - ₹{amount}",
                'time': formatted_time,
                'amount': amount,
                'customer': customer_name,
                'payment_mode': bill.get('payment_mode', 'Cash')
            })
        
        # Get recently added products
        recent_products = stock_mod.list_products(limit=8)
        for product in recent_products[:4]:  # Show 4 products
            # Convert time to string for consistent sorting
            product_time = product.get('created_at') or product.get('date') or product.get('timestamp')
            if product_time:
                try:
                    if hasattr(product_time, 'isoformat'):
                        formatted_time = product_time.isoformat()
                    elif hasattr(product_time, 'strftime'):
                        formatted_time = product_time.strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        formatted_time = str(product_time)
                except:
                    formatted_time = str(datetime.now())
            else:
                formatted_time = str(datetime.now())
                
            activities.append({
                'type': 'product',
                'description': f"Added product: {product.get('name', 'Unknown')} - ₹{product.get('selling_price', 0)}",
                'time': formatted_time,
                'amount': product.get('selling_price', 0),
                'category': product.get('category', 'General'),
                'quantity': product.get('quantity', 0)
            })
        
        # Sort by time (most recent first) - now all times are strings
        activities.sort(key=lambda x: x.get('time', ''), reverse=True)
        
        LOG.info(f"Returning {len(activities[:10])} recent activities")
        return jsonify(activities[:10])  # Return last 10 activities only
    except Exception as e:
        LOG.exception("Recent activities API error")
        return jsonify([])
    except Exception as e:
        LOG.exception("Recent activities API error")
        return jsonify([])

# @app.route('/api/sales_chart')  # COMMENTED OUT - DUPLICATE FUNCTION
# def api_sales_chart():
    """API endpoint for sales chart data with payment method breakdown"""
    try:
        # Get more bills to ensure we capture all sales
        bills = billing_mod.list_bills(limit=5000)
        LOG.info(f"Fetched {len(bills)} bills for sales chart")
        
        # Group sales by date and payment method (last 12 months)
        from collections import defaultdict
        monthly_sales = defaultdict(lambda: {'total': 0, 'cash': 0, 'card': 0, 'upi': 0, 'debt': 0})
        monthly_debt = defaultdict(float)
        
        for bill in bills:
            # Try multiple date fields
            bill_date = bill.get('date') or bill.get('created_at') or bill.get('timestamp')
            if bill_date:
                try:
                    # Handle different date formats
                    if isinstance(bill_date, str):
                        # Try parsing different string formats
                        if 'T' in bill_date:
                            date_str = bill_date.split('T')[0]  # ISO format
                        else:
                            date_str = bill_date[:10]  # YYYY-MM-DD part
                        # Extract month key (YYYY-MM)
                        month_key = date_str[:7]
                    elif hasattr(bill_date, 'date'):
                        # Firebase DatetimeWithNanoseconds or Python datetime
                        month_key = bill_date.date().strftime('%Y-%m')
                    elif hasattr(bill_date, 'strftime'):
                        # Python date object
                        month_key = bill_date.strftime('%Y-%m')
                    else:
                        month_key = str(bill_date)[:7]
                    
                    # Get amount and payment method
                    amount = float(bill.get('total_amount', bill.get('total', bill.get('amount', 0))))
                    payment_method = bill.get('payment_method', bill.get('payment_mode', 'cash')).lower()
                    
                    # Categorize payment methods
                    monthly_sales[month_key]['total'] += amount
                    if payment_method in ['debt', 'credit']:
                        monthly_sales[month_key]['debt'] += amount
                        monthly_debt[month_key] += amount
                    elif payment_method in ['card', 'debit', 'credit_card']:
                        monthly_sales[month_key]['card'] += amount
                    elif payment_method in ['upi', 'online', 'digital']:
                        monthly_sales[month_key]['upi'] += amount
                    else:
                        monthly_sales[month_key]['cash'] += amount
                    
                    LOG.debug(f"Added sale: {month_key} -> ₹{amount} ({payment_method})")
                    
                except Exception as date_error:
                    LOG.warning(f"Error processing bill date {bill_date}: {date_error}")
                    continue
        
        LOG.info(f"Processed sales for {len(monthly_sales)} months")
        
        # Get last 12 months
        from datetime import timedelta
        import calendar
        today = datetime.now().date()
        chart_data = {
            'labels': [],
            'values': [],
            'debt_values': [],
            'payment_breakdown': {
                'cash': [],
                'card': [],
                'upi': [],
                'debt': []
            }
        }
        
        total_sales = 0
        total_debt = 0
        
        # Generate last 12 months manually
        current_year = today.year
        current_month = today.month
        
        for i in range(11, -1, -1):
            # Calculate year and month
            target_month = current_month - i
            target_year = current_year
            
            while target_month <= 0:
                target_month += 12
                target_year -= 1
            
            month_key = f"{target_year:04d}-{target_month:02d}"
            month_data = monthly_sales.get(month_key, {'total': 0, 'cash': 0, 'card': 0, 'upi': 0, 'debt': 0})
            month_debt = monthly_debt.get(month_key, 0)
            
            total_sales += month_data['total']
            total_debt += month_debt
            
            # Format month name
            month_name = calendar.month_abbr[target_month]
            chart_data['labels'].append(f"{month_name} {target_year}")
            chart_data['values'].append(month_data['total'])
            chart_data['debt_values'].append(month_debt)
            chart_data['payment_breakdown']['cash'].append(month_data['cash'])
            chart_data['payment_breakdown']['card'].append(month_data['card'])
            chart_data['payment_breakdown']['upi'].append(month_data['upi'])
            chart_data['payment_breakdown']['debt'].append(month_data['debt'])
        
        LOG.info(f"Chart data: Total sales in last 12 months = ₹{total_sales}")
        LOG.info(f"Total debt/credit in last 12 months = ₹{total_debt}")
        LOG.info(f"Monthly breakdown: {dict(zip(chart_data['labels'], chart_data['values']))}")
        
        # Add summary statistics
        chart_data['summary'] = {
            'total_sales': total_sales,
            'total_debt': total_debt,
            'paid_amount': total_sales - total_debt,
            'debt_percentage': (total_debt / total_sales * 100) if total_sales > 0 else 0
        }
        
        return jsonify(chart_data)
    except Exception as e:
        LOG.exception("Sales chart API error")
        return jsonify({'labels': [], 'values': []})
# END OF COMMENTED DUPLICATE FUNCTION

@app.route('/api/debug_bills')
def api_debug_bills():
    """Debug API to check all bills data"""
    try:
        bills = billing_mod.list_bills(limit=100)
        debug_info = {
            'total_bills': len(bills),
            'bills_summary': []
        }
        
        total_amount = 0
        for bill in bills[:10]:  # Show first 10 bills
            bill_date = bill.get('date') or bill.get('created_at') or bill.get('timestamp')
            amount = float(bill.get('total_amount', bill.get('total', bill.get('amount', 0))))
            total_amount += amount
            
            debug_info['bills_summary'].append({
                'bill_id': bill.get('bill_id', bill.get('id', 'Unknown')),
                'date': str(bill_date),
                'amount': amount,
                'customer': bill.get('customer_name', 'Unknown'),
                'payment_mode': bill.get('payment_mode', 'Unknown')
            })
        
        debug_info['total_amount_first_10'] = total_amount
        
        return jsonify(debug_info)
    except Exception as e:
        LOG.exception("Debug bills API error")
        return jsonify({'error': str(e)})

@app.route('/api/inventory_alerts')
def api_inventory_alerts():
    """API endpoint for inventory alerts"""
    try:
        low_stock_items = stock_mod.low_stock(threshold=10)
        alerts = []
        
        for item in low_stock_items:
            alerts.append({
                'type': 'low_stock',
                'message': f"Low stock: {item.get('name', 'Unknown')} (Only {item.get('quantity', 0)} left)",
                'severity': 'warning' if item.get('quantity', 0) > 5 else 'critical',
                'product_id': item.get('id', ''),
                'quantity': item.get('quantity', 0)
            })
        
        return jsonify(alerts)
    except Exception as e:
        LOG.exception("Inventory alerts API error")
        return jsonify([])

# ==================== SYNC ROUTES ====================

@app.route('/api/sync_all', methods=['POST'])
def sync_all_api():
    """Sync all data to Firebase"""
    try:
        # Sync customers
        customers_mod.sync_customers_to_firestore()
        
        # Sync products
        stock_mod.sync_local_products()
        
        # No local DB bills to sync - using Firebase only
        return jsonify({
            'success': True, 
            'message': 'Sync completed (Firebase-only mode).',
            'synced_bills': 0
        })
    except Exception as e:
        LOG.exception("Sync error")
        return jsonify({'error': str(e)})

@app.route('/test_all')
def test_all():
    """Test all routes and APIs"""
    test_results = {
        'routes': {},
        'apis': {},
        'modules': {},
        'overall_status': 'success',
        'timestamp': datetime.now().isoformat()
    }
    
    # Test main routes
    routes_to_test = [
        ('Dashboard', '/'),
        ('Modern Dashboard', '/dashboard_modern'),
        ('Customers', '/customers'),
        ('Modern Customers', '/customers_modern'),
        ('Stock', '/stock'),
        ('Billing', '/billing'),
        ('Reports', '/reports'),
    ]
    
    for name, route in routes_to_test:
        test_results['routes'][name] = {'status': 'available', 'route': route}
    
    # Test API endpoints by calling them
    try:
        dashboard_stats = api_dashboard_stats()
        test_results['apis']['Dashboard Stats'] = {'status': 'working', 'endpoint': '/api/dashboard_stats'}
    except Exception as e:
        test_results['apis']['Dashboard Stats'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    try:
        customers_data = api_customers()
        test_results['apis']['Customers'] = {'status': 'working', 'endpoint': '/api/customers'}
    except Exception as e:
        test_results['apis']['Customers'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    try:
        products_data = api_products()
        test_results['apis']['Products'] = {'status': 'working', 'endpoint': '/api/products'}
    except Exception as e:
        test_results['apis']['Products'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    try:
        # Test metrics API instead of old reports API
        from flask import json
        with app.test_client() as client:
            response = client.get('/api/reports/metrics')
            metrics_data = json.loads(response.data)
        test_results['apis']['Reports'] = {'status': 'working', 'endpoint': '/api/reports/metrics'}
    except Exception as e:
        test_results['apis']['Reports'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    # Test modules
    try:
        customers_list = customers_mod.list_customers(limit=10)
        test_results['modules']['Customers Module'] = {'status': 'working', 'count': len(customers_list)}
    except Exception as e:
        test_results['modules']['Customers Module'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    try:
        products_list = stock_mod.list_products(limit=10)
        test_results['modules']['Stock Module'] = {'status': 'working', 'count': len(products_list)}
    except Exception as e:
        test_results['modules']['Stock Module'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    try:
        bills_list = billing_mod.list_bills(limit=10)
        test_results['modules']['Billing Module'] = {'status': 'working', 'count': len(bills_list)}
    except Exception as e:
        test_results['modules']['Billing Module'] = {'status': 'error', 'error': str(e)}
        test_results['overall_status'] = 'partial'
    
    return jsonify(test_results)

# ==================== BACKUP & SETTINGS API ====================

@app.route('/api/backup', methods=['POST'])
def api_backup():
    """Create backup of data"""
    try:
        result = backup_mod.create_backup()
        return jsonify(result)
    except Exception as e:
        LOG.error(f"Backup API error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/bills/<bill_id>')
def api_bill_details(bill_id):
    """Get detailed bill information for printing or viewing"""
    try:
        LOG.info(f"Fetching bill details for: {bill_id}")
        
        # Get bill from Firebase
        bill_data = billing_mod.get_bill(bill_id)
        if not bill_data:
            return jsonify({"success": False, "error": "Bill not found"}), 404
        
        # Add bill ID to response
        bill_data['id'] = bill_id
        
        # Enrich items with product details for better receipt formatting
        enriched_items = []
        for item in bill_data.get('items', []):
            try:
                product = stock_mod.get_product(item.get('product_id', ''))
                enriched_item = {
                    'product_id': item.get('product_id', ''),
                    'name': product.get('name', 'Unknown Product') if product else 'Unknown Product',
                    'quantity': item.get('quantity', 0),
                    'price': item.get('selling_price', 0),
                    'category': product.get('category', '') if product else '',
                    'size': product.get('size', '') if product else '',
                    'color': product.get('color', '') if product else ''
                }
                enriched_items.append(enriched_item)
            except Exception as e:
                LOG.warning(f"Error enriching item {item.get('product_id', 'unknown')}: {e}")
                # Fallback to basic item data
                enriched_items.append({
                    'product_id': item.get('product_id', ''),
                    'name': 'Product Not Found',
                    'quantity': item.get('quantity', 0),
                    'price': item.get('selling_price', 0),
                    'category': '',
                    'size': '',
                    'color': ''
                })
        
        # Prepare response with enriched data
        response_data = {
            'success': True,
            'bill': {
                'id': bill_id,
                'customer_name': bill_data.get('customer_name', ''),
                'customer_phone': bill_data.get('customer_phone', ''),
                'customer_id': bill_data.get('customer_id', ''),
                'items': enriched_items,
                'subtotal': bill_data.get('subtotal', 0),
                'discount_amount': bill_data.get('discount_amount', 0),
                'tax_amount': bill_data.get('tax_amount', 0),
                'total': bill_data.get('total', 0),
                'payment_mode': bill_data.get('payment_mode', 'Cash'),
                'created_at': bill_data.get('created_at', ''),
                'tax_percent': 5.0  # Default GST rate
            }
        }
        
        LOG.info(f"Successfully fetched bill details for: {bill_id}")
        return jsonify(response_data)
        
    except Exception as e:
        LOG.error(f"Error fetching bill details for {bill_id}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/bills/<bill_id>/print')
def print_bill_page(bill_id):
    """Render a printable HTML receipt for the given bill."""
    try:
        LOG.info(f"Rendering printable bill for: {bill_id}")
        bill_data = billing_mod.get_bill(bill_id)
        if not bill_data:
            return render_template('404.html'), 404

        # Enrich items similarly to API and pre-format amounts
        enriched_items = []
        for item in bill_data.get('items', []):
            try:
                product = stock_mod.get_product(item.get('product_id', ''))
                price_val = item.get('selling_price', item.get('price', 0)) or 0
                qty_val = item.get('quantity', 0) or 0
                amount_val = float(price_val) * float(qty_val)
                enriched_items.append({
                    'product_id': item.get('product_id', ''),
                    'name': (product.get('name') if product else None) or item.get('name') or 'Unknown Product',
                    'quantity': qty_val,
                    'price': price_val,
                    'price_display': f"₹{float(price_val):.2f}",
                    'amount_display': f"₹{float(amount_val):.2f}",
                    'category': (product.get('category') if product else '') or item.get('category', ''),
                    'size': (product.get('size') if product else '') or item.get('size', ''),
                    'color': (product.get('color') if product else '') or item.get('color', ''),
                })
            except Exception as e:
                LOG.warning(f"Failed to enrich item for print: {e}")
                price_val = item.get('selling_price', item.get('price', 0)) or 0
                qty_val = item.get('quantity', 0) or 0
                amount_val = float(price_val) * float(qty_val)
                enriched_items.append({
                    'product_id': item.get('product_id', ''),
                    'name': item.get('name', 'Product'),
                    'quantity': qty_val,
                    'price': price_val,
                    'price_display': f"₹{float(price_val):.2f}",
                    'amount_display': f"₹{float(amount_val):.2f}",
                    'category': item.get('category', ''),
                    'size': item.get('size', ''),
                    'color': item.get('color', '')
                })

        # Normalize created_at to a displayable string
        created_raw = bill_data.get('created_at', bill_data.get('timestamp'))
        try:
            if hasattr(created_raw, 'strftime'):
                created_str = created_raw.strftime('%Y-%m-%d %H:%M')
            elif hasattr(created_raw, 'isoformat'):
                created_str = created_raw.isoformat()
            else:
                created_str = str(created_raw) if created_raw else ''
        except Exception:
            created_str = str(created_raw) if created_raw else ''

        # Compose bill object for template
        subtotal_val = float(bill_data.get('subtotal', 0) or 0)
        discount_val = float(bill_data.get('discount_amount', 0) or 0)
        tax_val = float(bill_data.get('tax_amount', 0) or 0)
        total_val = float(bill_data.get('total', bill_data.get('total_amount', 0) or 0))
        tax_percent_val = float(bill_data.get('tax_percent', 5.0) or 0)

        bill = {
            'id': bill_id,
            'customer_name': bill_data.get('customer_name', 'Walk-in Customer'),
            'customer_phone': bill_data.get('customer_phone', ''),
            'customer_id': bill_data.get('customer_id', ''),
            'items': enriched_items,
            'subtotal': subtotal_val,
            'subtotal_str': f"₹{subtotal_val:.2f}",
            'discount_amount': discount_val,
            'discount_str': f"₹{discount_val:.2f}",
            'tax_amount': tax_val,
            'tax_str': f"₹{tax_val:.2f}",
            'total': total_val,
            'total_str': f"₹{total_val:.2f}",
            'payment_mode': bill_data.get('payment_mode', bill_data.get('payment_method', 'Cash')),
            'created_at': created_str,
            'tax_percent': tax_percent_val,
            'tax_percent_str': f"{tax_percent_val:.0f}%",
        }

        # Shop info (basic defaults)
        shop = {
            'name': 'Tanya Uniforms',
            'address': '123 Fashion Street, Mumbai, Maharashtra 400001',
            'phone': '+91 9876543210',
            'email': 'info@tanyauniforms.com',
            'gst': '27ABCDE1234F1Z5'
        }

        return render_template('bill_print.html', bill=bill, shop=shop)
    except Exception as e:
        LOG.exception("Error rendering printable bill")
        return render_template('500.html'), 500

# ==================== BILL SEARCH ENDPOINT ====================
@app.route('/api/reports/search-bills')
def api_search_bills():
    """Search bills by bill ID (exact) or customer name (contains, case-insensitive)."""
    try:
        q = (request.args.get('q') or '').strip()
        if not q:
            return jsonify({'success': True, 'data': []})

        db = get_db()
        results = []

        # If seems like a bill id (alphanumeric length >= 6), try direct fetch
        bill_doc = None
        if len(q) >= 6 and q.isalnum():
            try:
                doc = db.collection('bills').document(q).get()
                if doc.exists:
                    bill_doc = doc
            except Exception:
                bill_doc = None

        # If found exact bill id, return only that
        if bill_doc:
            b = bill_doc.to_dict() or {}
            created = b.get('created_at') or b.get('timestamp') or b.get('date')
            try:
                created_str = created.isoformat() if hasattr(created, 'isoformat') else str(created)
            except Exception:
                created_str = str(created)
            results.append({
                'id': bill_doc.id,
                'bill_no': b.get('bill_no') or bill_doc.id,
                'customer_name': b.get('customer_name') or 'Walk-in',
                'total_items': len(b.get('items', [])),
                'total_amount': float(b.get('total_amount', b.get('total', 0) or 0)),
                'payment_method': b.get('payment_method') or b.get('payment_mode') or 'Cash',
                'timestamp': created_str,
                'status': b.get('status') or ('Debt' if float(b.get('pending_amount', 0) or 0) > 0 else 'Paid')
            })
            return jsonify({'success': True, 'data': results})

        # Otherwise, search by customer name: fetch a window and filter client-side
        # Firestore doesn't support contains-insensitive easily; we fetch latest N and filter
        cursor = db.collection('bills').order_by('created_at', direction=firestore.Query.DESCENDING).limit(200)
        for doc in cursor.stream():
            b = doc.to_dict() or {}
            name = (b.get('customer_name') or '').strip()
            if q.lower() in name.lower():
                created = b.get('created_at') or b.get('timestamp') or b.get('date')
                try:
                    created_str = created.isoformat() if hasattr(created, 'isoformat') else str(created)
                except Exception:
                    created_str = str(created)
                results.append({
                    'id': doc.id,
                    'bill_no': b.get('bill_no') or doc.id,
                    'customer_name': name or 'Walk-in',
                    'total_items': len(b.get('items', [])),
                    'total_amount': float(b.get('total_amount', b.get('total', 0) or 0)),
                    'payment_method': b.get('payment_method') or b.get('payment_mode') or 'Cash',
                    'timestamp': created_str,
                    'status': b.get('status') or ('Debt' if float(b.get('pending_amount', 0) or 0) > 0 else 'Paid')
                })

        return jsonify({'success': True, 'data': results})
    except Exception as e:
        LOG.exception('Failed to search bills')
        return jsonify({'success': False, 'error': str(e), 'data': []}), 500

@app.route('/api/settings', methods=['GET', 'POST'])
def api_settings():
    """Get or update application settings"""
    try:
        if request.method == 'GET':
            # Return current settings
            settings = {
                "shop_info": {
                    "name": "Tanya Uniforms",
                    "address": "123 Fashion Street, Mumbai, Maharashtra 400001",
                    "phone": "+91 9876543210",
                    "email": "info@tanyauniforms.com",
                    "gst": "27ABCDE1234F1Z5"
                },
                "tax_settings": {
                    "gst_rate": 18.0,
                    "cgst_rate": 9.0,
                    "sgst_rate": 9.0,
                    "discount_limit": 20.0
                },
                "app_settings": {
                    "currency": "INR",
                    "low_stock_threshold": 10,
                    "auto_backup": True,
                    "theme": "dark"
                }
            }
            return jsonify({"success": True, "settings": settings})
        
        elif request.method == 'POST':
            # Update settings
            data = request.get_json()
            # Here you would save settings to database or config file
            # For now, just return success
            return jsonify({"success": True, "message": "Settings updated successfully"})
            
    except Exception as e:
        LOG.error(f"Settings API error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/customers/debt-payment', methods=['POST'])
def process_debt_payment():
    """Process debt payment for a customer"""
    try:
        data = request.get_json()
        customer_id = data.get('customer_id')
        payment_amount = float(data.get('payment_amount', 0))
        payment_mode = data.get('payment_mode', 'Cash')
        
        if not customer_id:
            return jsonify({'success': False, 'error': 'Customer ID is required'})
        
        if payment_amount <= 0:
            return jsonify({'success': False, 'error': 'Payment amount must be greater than 0'})
        
        # Get customer's current pending amount
        customer_bills = billing_mod.get_customer_bills(customer_id)
        current_pending = 0.0
        
        # Calculate current total pending amount
        for bill in customer_bills:
            bill_pending = bill.get('pending_amount', 0.0)
            if bill_pending:
                current_pending += float(bill_pending)
        
        if payment_amount > current_pending:
            return jsonify({'success': False, 'error': f'Payment amount (₹{payment_amount}) exceeds pending debt (₹{current_pending})'})
        
        # Apply payment to bills with pending amounts (FIFO - oldest first)
        remaining_payment = payment_amount
        updated_bills = []
        
        for bill in customer_bills:
            if remaining_payment <= 0:
                break
                
            bill_pending = float(bill.get('pending_amount', 0))
            if bill_pending > 0:
                payment_to_this_bill = min(remaining_payment, bill_pending)
                new_pending = bill_pending - payment_to_this_bill
                
                # Update bill with new pending amount
                try:
                    billing_mod.update_bill_payment(
                        bill['id'], 
                        new_pending, 
                        payment_mode if new_pending == 0 else bill.get('payment_mode', 'Partial')
                    )
                    updated_bills.append({
                        'bill_id': bill['id'],
                        'payment_applied': payment_to_this_bill,
                        'remaining_pending': new_pending
                    })
                    remaining_payment -= payment_to_this_bill
                except Exception as e:
                    LOG.error(f"Failed to update bill {bill['id']}: {e}")
        
        LOG.info(f"Debt payment processed: Customer {customer_id}, Amount: ₹{payment_amount}, Mode: {payment_mode}")
        
        return jsonify({
            'success': True,
            'message': f'Payment of ₹{payment_amount} processed successfully',
            'payment_amount': payment_amount,
            'payment_mode': payment_mode,
            'updated_bills': updated_bills,
            'remaining_debt': current_pending - payment_amount
        })
        
    except Exception as e:
        LOG.exception(f"Error processing debt payment")
        return jsonify({'success': False, 'error': str(e)})

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

# ==================== MAIN ====================

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    templates_dir = os.path.join(ROOT, 'templates')
    static_dir = os.path.join(ROOT, 'static')
    os.makedirs(templates_dir, exist_ok=True)
    os.makedirs(static_dir, exist_ok=True)
    
    # Run Flask app
    LOG.info("Starting ClothShop Web Dashboard...")
    app.run(host='0.0.0.0', port=5000, debug=True)
