from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.db.models import Sum
from import_export.admin import ImportExportModelAdmin
from import_export import resources
from rangefilter.filters import DateRangeFilter
from .models import Supplier, PurchaseOrder, PurchaseOrderItem, ExpenseCategory, Expense


# Resources for import/export
class SupplierResource(resources.ModelResource):
    class Meta:
        model = Supplier
        fields = (
            'id', 'name', 'contact_person', 'email', 'phone', 
            'address', 'city', 'state', 'postal_code', 'country',
            'tax_id', 'notes', 'is_active'
        )
        export_order = fields


class PurchaseOrderResource(resources.ModelResource):
    class Meta:
        model = PurchaseOrder
        fields = (
            'id', 'order_number', 'supplier__name', 'status', 
            'order_date', 'expected_delivery_date', 'received_date',
            'sub_total', 'tax_amount', 'shipping_cost', 'total_amount',
            'notes', 'created_by__username', 'created_at'
        )
        export_order = fields


class ExpenseResource(resources.ModelResource):
    class Meta:
        model = Expense
        fields = (
            'id', 'expense_date', 'category__name', 'description',
            'amount', 'payment_method', 'supplier__name', 
            'receipt_number', 'notes', 'created_by__username', 'created_at'
        )
        export_order = fields


# Inline for Purchase Order Items
class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ('product', 'description', 'quantity', 'quantity_received', 'unit_cost', 'line_total')
    readonly_fields = ('line_total',)
    autocomplete_fields = ['product']


@admin.register(Supplier)
class SupplierAdmin(ImportExportModelAdmin):
    resource_class = SupplierResource
    list_display = (
        'name', 'contact_person', 'email', 'phone', 
        'city', 'is_active', 'total_purchases', 'purchase_order_count'
    )
    list_filter = ('is_active', 'city', 'state', 'country')
    search_fields = ('name', 'contact_person', 'email', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'contact_person', 'is_active')
        }),
        ('Contact Details', {
            'fields': ('email', 'phone')
        }),
        ('Address', {
            'fields': ('address', 'city', 'state', 'postal_code', 'country')
        }),
        ('Additional Information', {
            'fields': ('tax_id', 'notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def total_purchases(self, obj):
        total = obj.get_total_purchases()
        return format_html('<span style="color: green;">${}</span>', total)
    total_purchases.short_description = 'Total Purchases'

    def purchase_order_count(self, obj):
        count = obj.purchase_orders.count()
        url = (
            reverse("admin:erp_purchaseorder_changelist")
            + f"?supplier__id__exact={obj.id}"
        )
        return format_html('<a href="{}">{} Orders</a>', url, count)
    purchase_order_count.short_description = 'Purchase Orders'


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(ImportExportModelAdmin):
    resource_class = PurchaseOrderResource
    list_display = (
        'order_number', 'supplier', 'status', 'order_date', 
        'expected_delivery_date', 'formatted_total', 'items_count'
    )
    list_filter = (
        'status', 
        'supplier',
        ('order_date', DateRangeFilter),
        ('expected_delivery_date', DateRangeFilter),
    )
    search_fields = ('order_number', 'supplier__name', 'notes')
    readonly_fields = ('order_number', 'sub_total', 'total_amount', 'created_at', 'updated_at')
    date_hierarchy = 'order_date'
    inlines = [PurchaseOrderItemInline]
    autocomplete_fields = ['supplier']
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'supplier', 'status')
        }),
        ('Dates', {
            'fields': ('order_date', 'expected_delivery_date', 'received_date')
        }),
        ('Financials', {
            'fields': ('sub_total', 'tax_amount', 'shipping_cost', 'total_amount')
        }),
        ('Additional Information', {
            'fields': ('notes',)
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def formatted_total(self, obj):
        return format_html('<span style="font-weight: bold;">${}</span>', obj.total_amount)
    formatted_total.short_description = 'Total Amount'

    def items_count(self, obj):
        return obj.items.count()
    items_count.short_description = 'Items'

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    actions = ['mark_as_received', 'mark_as_ordered', 'mark_as_cancelled']

    @admin.action(description='Mark selected orders as Received')
    def mark_as_received(self, request, queryset):
        for order in queryset:
            order.receive_order()
        self.message_user(request, f'{queryset.count()} orders marked as received.')

    @admin.action(description='Mark selected orders as Ordered')
    def mark_as_ordered(self, request, queryset):
        queryset.update(status='ordered')
        self.message_user(request, f'{queryset.count()} orders marked as ordered.')

    @admin.action(description='Mark selected orders as Cancelled')
    def mark_as_cancelled(self, request, queryset):
        queryset.update(status='cancelled')
        self.message_user(request, f'{queryset.count()} orders marked as cancelled.')


@admin.register(PurchaseOrderItem)
class PurchaseOrderItemAdmin(admin.ModelAdmin):
    list_display = ('purchase_order', 'description', 'product', 'quantity', 'quantity_received', 'unit_cost', 'line_total')
    list_filter = ('purchase_order__status', 'purchase_order__supplier')
    search_fields = ('description', 'product__name', 'purchase_order__order_number')
    autocomplete_fields = ['product', 'purchase_order']


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(ImportExportModelAdmin):
    list_display = ('name', 'description', 'is_active', 'expense_count', 'total_expenses')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')

    def expense_count(self, obj):
        count = obj.expenses.count()
        url = (
            reverse("admin:erp_expense_changelist")
            + f"?category__id__exact={obj.id}"
        )
        return format_html('<a href="{}">{} Expenses</a>', url, count)
    expense_count.short_description = 'Expenses'

    def total_expenses(self, obj):
        total = obj.expenses.aggregate(total=Sum('amount'))['total'] or 0
        return format_html('<span style="color: red;">${}</span>', total)
    total_expenses.short_description = 'Total Amount'


@admin.register(Expense)
class ExpenseAdmin(ImportExportModelAdmin):
    resource_class = ExpenseResource
    list_display = (
        'expense_date', 'category', 'description', 
        'formatted_amount', 'payment_method', 'supplier', 'created_by'
    )
    list_filter = (
        'category',
        'payment_method',
        'supplier',
        ('expense_date', DateRangeFilter),
    )
    search_fields = ('description', 'notes', 'receipt_number', 'supplier__name')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'expense_date'
    autocomplete_fields = ['supplier', 'category', 'purchase_order']
    
    fieldsets = (
        ('Expense Details', {
            'fields': ('expense_date', 'category', 'description', 'amount')
        }),
        ('Payment Information', {
            'fields': ('payment_method', 'receipt_number')
        }),
        ('Related Records', {
            'fields': ('supplier', 'purchase_order')
        }),
        ('Additional Information', {
            'fields': ('notes',)
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def formatted_amount(self, obj):
        return format_html('<span style="color: red; font-weight: bold;">${}</span>', obj.amount)
    formatted_amount.short_description = 'Amount'

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
