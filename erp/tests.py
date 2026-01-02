from django.test import TestCase
from django.contrib.auth.models import User
from decimal import Decimal
from datetime import date
from .models import Supplier, PurchaseOrder, PurchaseOrderItem, ExpenseCategory, Expense


class SupplierModelTest(TestCase):
    """Test cases for Supplier model."""
    
    def setUp(self):
        self.supplier = Supplier.objects.create(
            name='Test Supplier',
            contact_person='John Doe',
            email='john@example.com',
            phone='123-456-7890',
            city='New York',
            is_active=True
        )

    def test_supplier_creation(self):
        """Test supplier is created correctly."""
        self.assertEqual(self.supplier.name, 'Test Supplier')
        self.assertEqual(self.supplier.contact_person, 'John Doe')
        self.assertTrue(self.supplier.is_active)

    def test_supplier_str(self):
        """Test supplier string representation."""
        self.assertEqual(str(self.supplier), 'Test Supplier')

    def test_get_total_purchases_no_orders(self):
        """Test total purchases with no orders returns zero."""
        self.assertEqual(self.supplier.get_total_purchases(), Decimal('0.00'))


class PurchaseOrderModelTest(TestCase):
    """Test cases for PurchaseOrder model."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.supplier = Supplier.objects.create(
            name='Test Supplier',
            is_active=True
        )
        self.purchase_order = PurchaseOrder.objects.create(
            supplier=self.supplier,
            order_date=date.today(),
            created_by=self.user
        )

    def test_purchase_order_creation(self):
        """Test purchase order is created correctly."""
        self.assertEqual(self.purchase_order.supplier, self.supplier)
        self.assertEqual(self.purchase_order.status, 'draft')
        self.assertIsNotNone(self.purchase_order.order_number)

    def test_order_number_generation(self):
        """Test order number is auto-generated."""
        self.assertTrue(self.purchase_order.order_number.startswith('PO'))
        self.assertEqual(len(self.purchase_order.order_number), 14)  # PO + 8 date digits + 4 sequence

    def test_purchase_order_str(self):
        """Test purchase order string representation."""
        expected = f"PO-{self.purchase_order.order_number} - Test Supplier"
        self.assertEqual(str(self.purchase_order), expected)


class ExpenseCategoryModelTest(TestCase):
    """Test cases for ExpenseCategory model."""
    
    def setUp(self):
        self.category = ExpenseCategory.objects.create(
            name='Office Supplies',
            description='General office supplies and stationery',
            is_active=True
        )

    def test_expense_category_creation(self):
        """Test expense category is created correctly."""
        self.assertEqual(self.category.name, 'Office Supplies')
        self.assertTrue(self.category.is_active)

    def test_expense_category_str(self):
        """Test expense category string representation."""
        self.assertEqual(str(self.category), 'Office Supplies')


class ExpenseModelTest(TestCase):
    """Test cases for Expense model."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.category = ExpenseCategory.objects.create(
            name='Utilities',
            is_active=True
        )
        self.expense = Expense.objects.create(
            expense_date=date.today(),
            category=self.category,
            description='Monthly electricity bill',
            amount=Decimal('150.00'),
            payment_method='check',
            created_by=self.user
        )

    def test_expense_creation(self):
        """Test expense is created correctly."""
        self.assertEqual(self.expense.category, self.category)
        self.assertEqual(self.expense.amount, Decimal('150.00'))
        self.assertEqual(self.expense.payment_method, 'check')

    def test_expense_str(self):
        """Test expense string representation."""
        expected = f"{date.today()} - Utilities: $150.00"
        self.assertEqual(str(self.expense), expected)


class PurchaseOrderItemModelTest(TestCase):
    """Test cases for PurchaseOrderItem model."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.supplier = Supplier.objects.create(
            name='Test Supplier',
            is_active=True
        )
        self.purchase_order = PurchaseOrder.objects.create(
            supplier=self.supplier,
            order_date=date.today(),
            created_by=self.user
        )

    def test_purchase_order_item_line_total_calculation(self):
        """Test line total is calculated correctly."""
        item = PurchaseOrderItem.objects.create(
            purchase_order=self.purchase_order,
            description='Test Product',
            quantity=10,
            unit_cost=Decimal('5.00')
        )
        self.assertEqual(item.line_total, Decimal('50.00'))

    def test_purchase_order_item_str(self):
        """Test purchase order item string representation."""
        item = PurchaseOrderItem.objects.create(
            purchase_order=self.purchase_order,
            description='Test Product',
            quantity=5,
            unit_cost=Decimal('10.00')
        )
        self.assertEqual(str(item), 'Test Product x 5')
