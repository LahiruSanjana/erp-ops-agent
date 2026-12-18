import faker 
import random
import datetime
import psycopg
import os,dotenv

dotenv.load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is not set.")

fake = faker.Faker()
faker.Faker.seed(42)
random.seed(42)

SITE_CODES = ["COL-PLANT-01", "PAN-PLANT-02", "KEL-WH-01"]
TECH_IDS = [f"tech-{i:02d}" for i in range(1, 11)]
STATUSES = ["OPEN", "IN_PROGRESS", "WAITING_PARTS", "CLOSED"]
weights = [0.25, 0.25, 0.35, 0.15]
PRIORITIES = ["P1_CRITICAL", "P2_HIGH", "P3_ROUTINE"]
PART_CATEGORIES = ["Pump Seal", "Hydraulic Valve", "Bearing", "Sensor Module", "Conveyor Belt", "Relay Switch", "Gearbox Oil", "Filter Cartridge"]

def generate_inventory_items(count=200) -> list[tuple[str, str, int, int, float]]:
    items  = []
    for i in range(1,count+1):
        sku = f"SKU-{i:04d}"
        part_name = f"{random.choice(PART_CATEGORIES)} {fake.bothify('M-###')}"
        reorder_point = random.randint(10,50)
        if i <= 140:
            qnt_on_hand = reorder_point + random.randint(5, 100)
            unit_cost_usd = round(random.uniform(10.0, 450.0),2)
        elif 140 < i <=180:
            qnt_on_hand = random.choice([0,random.randint(1, reorder_point-1)])
            unit_cost_usd = round(random.uniform(15.0, 400.0),2)
        else:
            qnt_on_hand = random.randint(0, 5)
            unit_cost_usd = round(random.uniform(500.0, 5000.0),2)

        items.append((sku, part_name, reorder_point, qnt_on_hand, unit_cost_usd))
    return items

def generate_work_orders(count=500) -> list[tuple[str, str, str, str, str, str,str]]:
    work_orders = []
    for i in range(1, count + 1):
        work_order_id = f"WO-{i:05d}"
        site_code = random.choice(SITE_CODES)
        asset_id =  f"AST-{random.randint(100, 999)}"
        status = random.choices(STATUSES, weights=[0.25, 0.25, 0.35, 0.15], k=1)[0]
        priority = random.choices(PRIORITIES, weights=[0.15, 0.35, 0.50], k=1)[0]
        if priority == "P1_CRITICAL":
            sla_deadline = (datetime.datetime.now() + datetime.timedelta(hours=random.randint(2, 6))).strftime("%Y-%m-%d %H:%M:%S")
        elif priority == "P2_HIGH":
            sla_deadline = (datetime.datetime.now() + datetime.timedelta(hours=random.randint(12, 48))).strftime("%Y-%m-%d %H:%M:%S")
        else:
            sla_deadline = (datetime.datetime.now() + datetime.timedelta(days=random.randint(3, 14))).strftime("%Y-%m-%d %H:%M:%S")
        assigned_tech_id = random.choice(TECH_IDS)
        work_orders.append((work_order_id, site_code, asset_id, status, priority, sla_deadline, assigned_tech_id))
    return work_orders

with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:
        # Generate and insert inventory items
        inventory_items = generate_inventory_items()
        cur.executemany(
            "INSERT INTO inventory_items (sku, part_name, reorder_point, qnt_on_hand, unit_cost_usd) VALUES (%s, %s, %s, %s, %s) ON CONFLICT(sku) DO NOTHING",
            inventory_items
        )
        print(f"Inserted {len(inventory_items)} inventory items.")

        # Generate and insert work orders
        work_orders = generate_work_orders()
        cur.executemany(
            "INSERT INTO work_orders (wo_id, site_code, asset_id, status, priority, sla_deadline, assigned_tech_id) VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT(wo_id) DO NOTHING",
            work_orders
        )
        print(f"Inserted {len(work_orders)} work orders.")

    conn.commit()


if __name__ == "__main__":
    print("Seeding ERP data completed successfully.")
    