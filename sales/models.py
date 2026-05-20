from django.db import models

class Product(models.Model):
    name = models.CharField(max_length=200)
    barcode = models.CharField(max_length=100, unique=True)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00) # What owner paid
    selling_price = models.DecimalField(max_digits=10, decimal_places=2) # What customer pays
    stock_quantity = models.IntegerField(default=0)

    @property
    def profit_per_unit(self):
        return self.selling_price - self.cost_price

class Sale(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    payment_method = models.CharField(max_length=20, choices=[('CASH', 'Cash'), ('MPESA', 'M-Pesa')])
    mpesa_reference = models.CharField(max_length=50, blank=True, null=True)

class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price_at_sale = models.DecimalField(max_digits=10, decimal_places=2)

