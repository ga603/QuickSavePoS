import csv
import base64
import requests
from datetime import date, datetime, timedelta
from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.db.models import Sum, F, Count
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_exempt
import json
from .models import Product, Sale, SaleItem
import io
from django.contrib import messages
from django.shortcuts import redirect
from .models import Product
from .utils import trigger_stk_push
import openpyxl
from django.http import HttpResponse
from .models import Sale

# --- POS SCREEN VIEWS ---

def pos_screen(request):
    """Renders the main checkout terminal"""
    return render(request, 'sales/pos.html')

def get_product_by_barcode(request, barcode):
    """API to fetch product details when scanned"""
    try:
        product = Product.objects.get(barcode=barcode)
        data = {
            'id': product.id,
            'name': product.name,
            'price': float(product.selling_price),
            'stock': product.stock_quantity
        }
        return JsonResponse(data)
    except Product.DoesNotExist:
        return JsonResponse({'error': 'Product not found'}, status=404)

@csrf_exempt
def complete_sale(request):
    """API to save the transaction to the database"""
    if request.method == 'POST':
        data = json.loads(request.body)
        cart = data.get('cart', [])
        payment_method = data.get('payment_method', 'CASH')
        total_amount = data.get('total_amount', 0)

        # Create the Master Sale Record
        sale = Sale.objects.create(
            total_amount=total_amount,
            payment_method=payment_method
        )

        # Create Individual Sale Items & Update Stock
        for item in cart:
            product = Product.objects.get(id=item['id'])
            SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=item['qty'],
                price_at_sale=item['price']
            )
            # Reduce Stock in Inventory
            product.stock_quantity -= item['qty']
            product.save()

        return JsonResponse({'success': True, 'sale_id': sale.id})
    return JsonResponse({'error': 'Invalid request'}, status=400)

# --- M-PESA INTEGRATION ---

@csrf_exempt
def initiate_mpesa_payment(request):
    """Triggers the STK Push to the customer's phone"""
    # Replace these with your actual Daraja Credentials
    consumer_key = 'YOUR_KEY'
    consumer_secret = 'YOUR_SECRET'
    business_short_code = '174379'
    passkey = 'bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919'
    
    # 1. Get Access Token
    api_url = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
    r = requests.get(api_url, auth=(consumer_key, consumer_secret), verify=False)
    access_token = r.json().get('access_token')

    # 2. Setup STK Push
    if request.method == 'POST':
        data = json.loads(request.body)
        phone = data.get('phone')
        amount = 1 # Keeping it at 1 Shilling for safety
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password = base64.b64encode((business_short_code + passkey + timestamp).encode()).decode('utf-8')
        
        stk_url = "https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
        headers = {"Authorization": f"Bearer {access_token}"}
        
        payload = {
            "BusinessShortCode": business_short_code,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": amount,
            "PartyA": phone,
            "PartyB": business_short_code,
            "PhoneNumber": phone,
            "CallBackURL": "https://yourdomain.com/callback",
            "AccountReference": "QuickSaveMart",
            "TransactionDesc": "POS Payment"
        }
        
        res = requests.post(stk_url, json=payload, headers=headers, verify=False)
        return JsonResponse(res.json())

# --- MANAGER DASHBOARD & REPORTS ---

@staff_member_required
def manager_dashboard(request):
    # 1. DATE LOGIC (Define this first!)
    date_str = request.GET.get('date')
    if date_str:
        selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    else:
        selected_date = date.today()

    # 2. FETCH DATA
    sales = Sale.objects.filter(timestamp__date=selected_date)
    items_sold = SaleItem.objects.filter(sale__in=sales)

    # 3. FINANCIAL CALCULATIONS
    total_revenue = sales.aggregate(Sum('total_amount'))['total_amount__sum'] or 0
    
    total_profit = 0
    for item in items_sold:
        margin = item.price_at_sale - item.product.cost_price
        total_profit += (margin * item.quantity)
        
    vat_amount = float(total_revenue) * (16 / 116)
    
    profit_margin = 0
    if total_revenue > 0:
        profit_margin = (float(total_profit) / float(total_revenue)) * 100

    total_stock_value = Product.objects.aggregate(
        total=Sum(F('cost_price') * F('stock_quantity'))
    )['total'] or 0

    # 4. ACTIONABLE INSIGHTS
    best_sellers = items_sold.values('product__name').annotate(
        total_qty=Sum('quantity')
    ).order_by('-total_qty')[:5]

    thirty_days_ago = date.today() - timedelta(days=30)
    sold_recently = SaleItem.objects.filter(
        sale__timestamp__date__gte=thirty_days_ago
    ).values_list('product_id', flat=True).distinct()
    slow_movers = Product.objects.exclude(id__in=sold_recently)[:5]

    context = {
        'revenue': total_revenue,
        'profit': total_profit,
        'vat': round(vat_amount, 2),
        'margin': round(profit_margin, 1),
        'total_stock_value': total_stock_value,
        'sales_count': sales.count(),
        'best_sellers': best_sellers,
        'slow_movers': slow_movers,
        'all_products': Product.objects.all().order_by('stock_quantity'),
        'selected_date': selected_date.strftime('%Y-%m-%d'),
        'display_date': selected_date.strftime('%d %b, %Y'),
    }
    return render(request, 'sales/dashboard.html', context)

def export_sales_excel(request):
    import openpyxl
    from django.http import HttpResponse
    from .models import Sale
    from datetime import datetime
    from openpyxl.styles import Font, Alignment, PatternFill

    report_date = request.GET.get('date', datetime.now().date())
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Detailed Sales Report"

    # Styling
    header_fill = PatternFill(start_color="10B981", end_color="10B981", fill_type="solid")
    white_font = Font(color="FFFFFF", bold=True)

    headers = ['Time', 'Transaction ID', 'Products Sold', 'Total Amount (KES)', 'Method']
    ws.append(headers)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = white_font
        cell.alignment = Alignment(horizontal="center")

    sales = Sale.objects.filter(timestamp__date=report_date)

    for sale in sales:
        # --- THE FIX IS HERE ---
        # Look through all 'items' related to this sale and get the product names
        # .all() works because of related_name='items' in your SaleItem model
        item_list = [f"{item.product.name} (x{item.quantity})" for item in sale.items.all()]
        products_string = ", ".join(item_list) if item_list else "No items recorded"
        # -----------------------

        ws.append([
            sale.timestamp.strftime('%I:%M %p'),
            f"QS-{sale.id:04d}",
            products_string, # Now shows: "Milk (x2), Bread (x1)"
            sale.total_amount,
            sale.payment_method
        ])

    # Formatting columns
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 50 # Extra wide for product lists
    ws.column_dimensions['D'].width = 20

    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename=QuickSave_Report_{report_date}.xlsx'
    wb.save(response)
    return response

@staff_member_required
def bulk_upload_products(request):
    if request.method == "POST" and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        
        # 1. Check if it's actually a CSV
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Please upload a valid CSV file.')
            return redirect('manager_dashboard')

        try:
            data_set = csv_file.read().decode('UTF-8')
            io_string = io.StringIO(data_set)
            
            # Use csv.reader to handle quotes correctly
            reader = csv.reader(io_string, delimiter=',', quotechar='"')
            
            # Skip the header row
            next(reader, None) 

            count = 0
            for row in reader:
                # 2. THE SAFETY CHECK: Ensure the row has exactly 5 columns
                # This prevents the "not enough values to unpack" crash
                if not row or len(row) < 5:
                    continue  # Skip empty lines or incomplete rows

                name, barcode, cost, selling, qty = row
                
                # 3. Clean the data (remove extra spaces)
                name = name.strip()
                barcode = barcode.strip()

                # 4. Update or Create (Portable/Offline logic)
                Product.objects.update_or_create(
                    barcode=barcode,
                    defaults={
                        'name': name,
                        'cost_price': cost if cost else 0.0,
                        'selling_price': selling if selling else 0.0,
                        'stock_quantity': qty if qty else 0,
                    }
                )
                count += 1

            messages.success(request, f'Successfully processed {count} products.')
        
        except Exception as e:
            messages.error(request, f'Error processing file: {e}')
            
        return redirect('manager_dashboard')
        
    return redirect('manager_dashboard')

def process_mpesa_payment(request):
    # Get total from the POS front-end
    amount = request.POST.get('amount')
    phone = request.POST.get('phone')
    
    # Call the bridge
    response = trigger_stk_push(amount, phone)
    
    # Return success to the POS screen
    return JsonResponse(response)