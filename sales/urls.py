from django.urls import path
from . import views

urlpatterns = [
    # The main POS screen
    path('', views.pos_screen, name='pos_home'),
    
    # API endpoints for the frontend (Consistently using 'api/' prefix)
    path('api/product/<str:barcode>/', views.get_product_by_barcode, name='get_product'),
    path('api/complete-sale/', views.complete_sale, name='complete_sale'),
    path('api/initiate-mpesa/', views.initiate_mpesa_payment, name='initiate_mpesa'),
    
    # Manager reports
    path('dashboard/', views.manager_dashboard, name='manager_dashboard'),
    path('dashboard/export-excel/', views.export_sales_excel, name='export_sales_excel'),
    path('dashboard/bulk-upload/', views.bulk_upload_products, name='bulk_upload'),
]