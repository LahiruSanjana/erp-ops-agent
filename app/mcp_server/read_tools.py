from app.db.session import get_connection

def get_work_order(wo_id: str) -> dict|None:
    """
    Retrieve a work order by its ID.

    Args:
        wo_id (str): The work order ID.

    Returns:
        dict|None: A dictionary containing the work order details, or None if not found.
    """
    wo_id = wo_id.strip() if wo_id else None
    if not wo_id:
        raise ValueError("Work order ID must be provided.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT wo_id, site_code, asset_id, status, priority, sla_deadline, assigned_tech_id FROM work_orders WHERE wo_id = %s", (wo_id,))
            work_order = cur.fetchone()

        if work_order is None:
            return None

        work_order["sla_deadline"] = work_order["sla_deadline"].isoformat() if work_order["sla_deadline"] else None
        return work_order

def list_urgent_work_orders(site_code: str, limit: int=10) -> list[dict]:
    """
    List urgent work orders for a specific site code.

    Args:
        site_code (str): The site code to filter work orders.
        limit (int): The maximum number of work orders to return.

    Returns:
        list[dict]: A list of dictionaries containing urgent work order details.
    """
    site_code = site_code.strip() if site_code else None
    if not site_code:
        raise ValueError("Site code must be provided.")

    limit = min(max(limit, 1), 50)  # Ensure limit is between 1 and 50

    with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT wo_id, site_code, asset_id, status, priority, sla_deadline, assigned_tech_id "
                    "FROM work_orders WHERE site_code = %s AND priority IN ('P1_CRITICAL', 'P2_HIGH') AND status != 'CLOSED' "
                    "ORDER BY sla_deadline ASC LIMIT %s",
                    (site_code, limit)
                )
                urgent_work_orders = cur.fetchall()
                
            for wo in urgent_work_orders:
                            wo["sla_deadline"] = wo["sla_deadline"].isoformat() if wo["sla_deadline"] else None
            return urgent_work_orders

def check_inventory(sku: str) -> dict|None:
    """
    Check the inventory for a specific SKU.

    Args:
        sku (str): The SKU to check in the inventory.

    Returns:
        dict|None: A dictionary containing the inventory item details, or None if not found.
    """
    sku = sku.strip() if sku else None
    if not sku:
        raise ValueError("SKU must be provided.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT sku, part_name, qnt_on_hand, reorder_point, unit_cost_usd FROM inventory_items WHERE sku = %s", (sku,))
            inventory_item = cur.fetchone()
            if inventory_item:
                inventory_item["unit_cost_usd"] = float(inventory_item["unit_cost_usd"])  # Ensure unit_cost_usd is a float
                need_reorder = bool(inventory_item["qnt_on_hand"] <= inventory_item["reorder_point"])
                inventory_item["need_reorder"] = need_reorder
        return inventory_item

def search_parts(query: str, limit: int=10) -> list[dict]:
    """
    Search for parts in the inventory based on a query string. 

    Args:
        query (str): The search query string.
        limit (int): The maximum number of results to return.

    Returns:
        list[dict]: A list of dictionaries containing matching inventory items.
    """
    query = query.strip() if query else None
    if not query:
        raise ValueError("Search query must be provided.")

    limit = min(max(limit, 1), 50)  # Ensure limit is between 1 and 50

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT sku, part_name, qnt_on_hand, reorder_point, unit_cost_usd "
                "FROM inventory_items WHERE part_name ILIKE %s OR sku ILIKE %s "
                "ORDER BY part_name ASC LIMIT %s",
                (f"%{query}%", f"%{query}%", limit)
            )
            matching_parts = cur.fetchall()
            for part in matching_parts:
                need_reorder = bool(part["qnt_on_hand"] <= part["reorder_point"])
                part["unit_cost_usd"] = float(part["unit_cost_usd"])  # Ensure unit_cost_usd is a float
                part["need_reorder"] = need_reorder
            return matching_parts
