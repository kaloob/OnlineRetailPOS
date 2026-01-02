from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db.models import Sum, F
from inventory.models import product
from decimal import Decimal


class Supplier(models.Model):
    """Model to manage suppliers/vendors for procurement."""
    
    name = models.CharField(max_length=200, unique=True, null=False, blank=False)
    contact_person = models.CharField(max_length=100, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    country = models.CharField(max_length=100, default='USA', blank=True)
    tax_id = models.CharField(max_length=50, blank=True, null=True, verbose_name='Tax ID/EIN')
    notes = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Supplier'
        verbose_name_plural = 'Suppliers'
        ordering = ['name']

    def __str__(self):
        return self.name

    def get_total_purchases(self):
        """Get total purchase amount from this supplier."""
        total = self.purchase_orders.filter(
            status__in=['received', 'partial']
        ).aggregate(total=Sum('total_amount'))['total']
        return total or Decimal('0.00')


class PurchaseOrder(models.Model):
    """Model to track purchase orders from suppliers."""
    
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('ordered', 'Ordered'),
        ('partial', 'Partially Received'),
        ('received', 'Received'),
        ('cancelled', 'Cancelled'),
    ]
    
    order_number = models.CharField(max_length=50, unique=True, editable=False)
    supplier = models.ForeignKey(
        Supplier, 
        on_delete=models.PROTECT, 
        related_name='purchase_orders'
    )
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='draft'
    )
    order_date = models.DateField()
    expected_delivery_date = models.DateField(blank=True, null=True)
    received_date = models.DateField(blank=True, null=True)
    sub_total = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00'),
        editable=False
    )
    tax_amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00')
    )
    shipping_cost = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00')
    )
    total_amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=Decimal('0.00'),
        editable=False
    )
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.PROTECT, 
        related_name='created_purchase_orders'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Purchase Order'
        verbose_name_plural = 'Purchase Orders'
        ordering = ['-order_date', '-created_at']

    def __str__(self):
        return f"PO-{self.order_number} - {self.supplier.name}"

    def save(self, *args, **kwargs):
        if not self.order_number:
            # Generate order number based on date and sequence
            from datetime import datetime
            date_str = datetime.now().strftime('%Y%m%d')
            last_order = PurchaseOrder.objects.filter(
                order_number__startswith=f'PO{date_str}'
            ).order_by('-order_number').first()
            
            if last_order:
                last_seq = int(last_order.order_number[-4:])
                new_seq = last_seq + 1
            else:
                new_seq = 1
            
            self.order_number = f'PO{date_str}{new_seq:04d}'
        
        super().save(*args, **kwargs)

    def calculate_totals(self):
        """Calculate and update order totals."""
        items_total = self.items.aggregate(
            total=Sum(F('quantity') * F('unit_cost'))
        )['total'] or Decimal('0.00')
        
        self.sub_total = items_total
        self.total_amount = self.sub_total + self.tax_amount + self.shipping_cost
        self.save(update_fields=['sub_total', 'total_amount'])

    def receive_order(self):
        """Mark order as received and update inventory."""
        if self.status == 'received':
            return
        
        for item in self.items.all():
            if item.product:
                item.product.qty += item.quantity_received
                item.product.save(update_fields=['qty'])
        
        self.status = 'received'
        self.save(update_fields=['status'])


class PurchaseOrderItem(models.Model):
    """Model for individual items in a purchase order."""
    
    purchase_order = models.ForeignKey(
        PurchaseOrder, 
        on_delete=models.CASCADE, 
        related_name='items'
    )
    product = models.ForeignKey(
        product, 
        on_delete=models.PROTECT, 
        related_name='purchase_order_items',
        blank=True,
        null=True
    )
    description = models.CharField(max_length=255)
    quantity = models.IntegerField(validators=[MinValueValidator(1)])
    quantity_received = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        editable=False,
        default=Decimal('0.00')
    )

    class Meta:
        verbose_name = 'Purchase Order Item'
        verbose_name_plural = 'Purchase Order Items'

    def __str__(self):
        return f"{self.description} x {self.quantity}"

    def save(self, *args, **kwargs):
        self.line_total = Decimal(str(self.quantity)) * self.unit_cost
        super().save(*args, **kwargs)
        # Update parent order totals
        self.purchase_order.calculate_totals()


class ExpenseCategory(models.Model):
    """Model for categorizing expenses."""
    
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Expense Category'
        verbose_name_plural = 'Expense Categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Expense(models.Model):
    """Model to track business expenses."""
    
    PAYMENT_METHOD_CHOICES = [
        ('cash', 'Cash'),
        ('check', 'Check'),
        ('credit_card', 'Credit Card'),
        ('debit_card', 'Debit Card'),
        ('bank_transfer', 'Bank Transfer'),
        ('other', 'Other'),
    ]
    
    expense_date = models.DateField()
    category = models.ForeignKey(
        ExpenseCategory, 
        on_delete=models.PROTECT, 
        related_name='expenses'
    )
    description = models.CharField(max_length=255)
    amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    payment_method = models.CharField(
        max_length=20, 
        choices=PAYMENT_METHOD_CHOICES, 
        default='cash'
    )
    supplier = models.ForeignKey(
        Supplier, 
        on_delete=models.SET_NULL, 
        blank=True, 
        null=True, 
        related_name='expenses'
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder, 
        on_delete=models.SET_NULL, 
        blank=True, 
        null=True, 
        related_name='expenses'
    )
    receipt_number = models.CharField(max_length=100, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.PROTECT, 
        related_name='created_expenses'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Expense'
        verbose_name_plural = 'Expenses'
        ordering = ['-expense_date', '-created_at']

    def __str__(self):
        return f"{self.expense_date} - {self.category.name}: ${self.amount}"
