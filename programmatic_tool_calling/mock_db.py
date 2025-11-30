# ============================================================
# 模拟数据库
# ============================================================

ORDERS_DB = {
    "customer_001": [
        {"id": "order_101", "total": 150.50, "status": "delivered", "items": [{"sku": "SKU001", "quantity": 2, "price": 75.25}]},
        {"id": "order_102", "total": 89.99, "status": "shipped", "items": [{"sku": "SKU002", "quantity": 1, "price": 89.99}]},
        {"id": "order_103", "total": 220.00, "status": "pending", "items": [{"sku": "SKU003", "quantity": 4, "price": 55.00}]},
    ],
    "customer_002": [
        {"id": "order_201", "total": 45.00, "status": "delivered", "items": [{"sku": "SKU004", "quantity": 3, "price": 15.00}]},
        {"id": "order_202", "total": 199.99, "status": "pending", "items": [{"sku": "SKU005", "quantity": 1, "price": 199.99}]},
    ],
    "customer_003": [
        {"id": "order_301", "total": 500.00, "status": "shipped", "items": [{"sku": "SKU006", "quantity": 10, "price": 50.00}]},
    ],
}

PRODUCTS_DB = {
    "SKU001": {"name": "无线鼠标", "price": 75.25, "stock": 100},
    "SKU002": {"name": "机械键盘", "price": 89.99, "stock": 50},
    "SKU003": {"name": "USB-C 线缆", "price": 55.00, "stock": 200},
    "SKU004": {"name": "手机支架", "price": 15.00, "stock": 150},
    "SKU005": {"name": "降噪耳机", "price": 199.99, "stock": 30},
    "SKU006": {"name": "显示器支架", "price": 50.00, "stock": 80},
}