from fastmcp import FastMCP
from app.mcp_server.read_tools import get_work_order, list_urgent_work_orders, check_inventory, search_parts
from app.mcp_server.write_tools import create_purchase_requisition

mcp = FastMCP("erp-ops-server")
mcp.tool()(get_work_order)
mcp.tool()(list_urgent_work_orders)
mcp.tool()(check_inventory)
mcp.tool()(search_parts)
mcp.tool()(create_purchase_requisition)

if __name__ == "__main__":
    mcp.run()