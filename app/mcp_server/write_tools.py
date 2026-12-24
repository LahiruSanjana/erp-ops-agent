from psycopg.types.json import Json
from app.db.session import get_connection

ALLOW_WRITE_ROLES = {"ENGINEER", "ADMIN", "MANAGER"}
APPROVAL_THRESHOLD_USD = 500.00  # Example threshold for approval

def log_audit_event(conn, therad_id: str, actor_id: str, actor_role: str, action_type: str, args_json: dict, before_state: dict|None=None, after_state: dict|None=None):
    """
    Logs an audit event to the audit log.

    :param event_type: The type of event being logged (e.g., 'CREATE', 'UPDATE', 'DELETE').
    :param user_id: The ID of the user performing the action.
    :param details: A dictionary containing additional details about the event.
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO audit_logs (thread_id, actor_id, actor_role, action_type, args_json, before_state, after_state) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (therad_id, actor_id, actor_role, action_type, Json(args_json), Json(before_state), Json(after_state))
        )

def create_purchase_requisition(wo_id: str, sku: str, quantity: int, idempotency_key: str, requested_by: str, actor_role: str, thread_id: str) -> dict:
    """
    Creates a purchase requisition for a specific work order and SKU.

    Args:
        wo_id (str): The work order ID.
        sku (str): The SKU of the item to be requisitioned.
        quantity (int): The quantity of the item to be requisitioned.
        idempotency_key (str): A unique key to ensure idempotency of the request.
        requested_by (str): The ID of the user making the request.
        actor_role (str): The role of the user making the request.
        thread_id (str): A unique identifier for the thread or request context.

    Returns:
        dict: A dictionary containing the details of the created purchase requisition.

    Raises:
        ValueError: If any required parameter is missing or invalid.
        PermissionError: If the actor_role is not allowed to create a purchase requisition.
    """
    if not all([wo_id.strip(), sku.strip(), quantity, idempotency_key, requested_by, actor_role, thread_id]):
        raise ValueError("All parameters must be provided and valid.")
    
    if not isinstance(quantity, int):
        raise ValueError("Quantity must be an integer.")

    if not (1 <= quantity <= 500):
        raise ValueError("Quantity must be between 1 and 500.")
    
    args_snapshot = {
        "wo_id": wo_id,
        "sku": sku,
        "quantity": quantity,
        "idempotency_key": idempotency_key,
    }

    with get_connection() as conn:
        if actor_role not in ALLOW_WRITE_ROLES:
            log_audit_event(conn,  thread_id, requested_by, actor_role, "DENIED_RBAC", args_snapshot)
            conn.commit()

            return {
                "status": "DENIED_RBAC",
                "error": f"Role '{actor_role}' is not allowed to create purchase requisitions."
            }

        with conn.cursor() as cur:
            # Check for existing requisition with the same idempotency key
            cur.execute(
                "SELECT pr_id, wo_id, sku, quantity, total_cost_usd, status FROM purchase_requisitions WHERE idempotency_key = %s",
                (idempotency_key,)
            )
            existing = cur.fetchone()
            if existing:
                log_audit_event(conn, thread_id, requested_by, actor_role, "WRITE_REJECTED", args_snapshot)
                conn.commit()
                return {
                    "pr_id": str(existing["pr_id"]),
                    "total_cost_usd": float(existing["total_cost_usd"]),
                    "duplicate": True,
                }

            cur.execute(
                "SELECT wo_id FROM work_orders WHERE wo_id = %s",
                (wo_id,)
            )
            work_order = cur.fetchone()
            if not work_order:
                log_audit_event(conn, thread_id, requested_by, actor_role, "WRITE_REJECTED", args_snapshot)
                conn.commit()
                return {"status": "ERROR", "error": f"Work order '{wo_id}' not found."}

            cur.execute(
                "SELECT sku, unit_cost_usd FROM inventory_items WHERE sku = %s",
                (sku,)
            )

            inventory_item = cur.fetchone()
            if not inventory_item:
                log_audit_event(conn, thread_id, requested_by, actor_role, "WRITE_REJECTED", args_snapshot)
                conn.commit()
                return {"status": "ERROR", "error": f"SKU '{sku}' not found in inventory."}

            unit_cost = float(inventory_item["unit_cost_usd"])
            total_cost_usd = round(unit_cost * quantity, 2)
            requires_approval = total_cost_usd >= APPROVAL_THRESHOLD_USD

            # Insert new purchase requisition
            cur.execute(
                "INSERT INTO purchase_requisitions (wo_id, sku, quantity, total_cost_usd, status, idempotency_key, requested_by) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *",
                (wo_id, sku, quantity, total_cost_usd, "PENDING", idempotency_key, requested_by),
            )
            new_requisition = cur.fetchone()

            result = {
                "pr_id": str(new_requisition["pr_id"]),
                "wo_id": new_requisition["wo_id"],
                "sku": new_requisition["sku"],
                "quantity": new_requisition["quantity"],
                "total_cost_usd": total_cost_usd,
                "status": new_requisition["status"] or "PENDING",
                "requires_approval": requires_approval,
                "duplicate": False,
            }
            log_audit_event(conn, thread_id, requested_by, actor_role, "WRITE_PROPOSED", args_snapshot, before_state=None, after_state= result)
            conn.commit()
            return result 