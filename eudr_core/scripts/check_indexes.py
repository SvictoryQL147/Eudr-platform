"""Check that database update 0003 added both indexes.

Run from the eudr_core folder:  python -m scripts.check_indexes
"""
from sqlalchemy import text

from app.database import engine

WANTED = {
    "ix_farms_polygon_gist": "spatial index for the duplicate-plot check",
    "uq_shipment_batches_batch_id": "rule that a batch can only ship once",
}

with engine.connect() as conn:
    found = {
        row[0]
        for row in conn.execute(
            text("SELECT indexname FROM pg_indexes WHERE indexname = ANY(:names)"),
            {"names": list(WANTED)},
        )
    }

for name, what in WANTED.items():
    print(("OK      " if name in found else "MISSING ") + f"{name}  ({what})")

if "uq_shipment_batches_batch_id" not in found:
    with engine.connect() as conn:
        dupes = conn.execute(text(
            "SELECT batch_id, COUNT(*) FROM shipment_batches GROUP BY batch_id HAVING COUNT(*) > 1"
        )).fetchall()
    if dupes:
        print("\nThese batches are in more than one shipment. Remove each from all but one shipment,")
        print("then run  python -m scripts.migrate  again:")
        for batch_id, n in dupes:
            print(f"  batch {batch_id}: in {n} shipments")
