from mock_db import ORDERS_DB, PRODUCTS_DB
# ============================================================
# 工具函数实现
# 统一返回格式: {success: bool, msg: str, data: any}
# ============================================================

def get_customer_orders(customer_id: str) -> dict:
    """获取指定客户的所有订单"""
    if customer_id in ORDERS_DB:
        return {"success": True, "msg": "ok", "data": ORDERS_DB[customer_id]}
    return {"success": False, "msg": f"Customer {customer_id} not found", "data": None}


def get_product_info(sku: str) -> dict:
    """获取产品信息"""
    if sku in PRODUCTS_DB:
        return {"success": True, "msg": "ok", "data": PRODUCTS_DB[sku]}
    return {"success": False, "msg": f"Product {sku} not found", "data": None}


def calculate_discount(total: float, discount_percent: float) -> dict:
    """计算折扣后的价格"""
    if discount_percent < 0 or discount_percent > 100:
        return {"success": False, "msg": "Discount must be between 0 and 100", "data": None}
    discounted = total * (1 - discount_percent / 100)
    return {
        "success": True, 
        "msg": "ok", 
        "data": {"original": total, "discount_percent": discount_percent, "final_price": round(discounted, 2)}
    }


def list_all_customers() -> dict:
    """列出所有客户ID"""
    return {"success": True, "msg": "ok", "data": list(ORDERS_DB.keys())}

