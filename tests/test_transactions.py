"""Transaction safety: a failure at ANY step must roll back ALL writes."""
import pytest


from database.connection import transaction
from services import order_service as O

ITEMS = [{"product_id": 101, "quantity": 2}, {"product_id": 106, "quantity": 1}]


@pytest.mark.parametrize("failing_step", ["_insert_items", "_deduct_stock", "_insert_shipment", "_insert_payment"])
def test_forced_error_at_each_step_rolls_back_everything(monkeypatch, snapshot, failing_step):
    before = snapshot()

    def boom(*args, **kwargs):
        raise RuntimeError(f"forced failure in {failing_step}")
    monkeypatch.setattr(O, failing_step, boom)
    with pytest.raises(RuntimeError, match="forced failure"):
        O.place_order(1, ITEMS, 1, payment_method="UPI", payment_status="Completed")
    assert snapshot() == before            # orders, items, payment, shipment, stock: all unchanged


def test_failure_after_all_writes_still_rolls_back(snapshot):
    before = snapshot()
    with pytest.raises(RuntimeError):
        with transaction() as tx:
            oid = O._insert_order(tx, 1, __import__("datetime").date.today(), "Placed", 10)
            O._insert_items(tx, oid, [(101, 1, __import__("decimal").Decimal("4500.00"))])
            O._deduct_stock(tx, 1, {101: 1})
            raise RuntimeError("late failure")
    assert snapshot() == before


def test_successful_transaction_commits(count):
    before = count("CUSTOMER")
    with transaction() as tx:
        tx.execute("INSERT INTO CUSTOMER (Name, Email) VALUES ('Tx', 'tx@x.com')")
    assert count("CUSTOMER") == before + 1


def test_database_error_inside_transaction_rolls_back_and_is_translated(count):
    from database.errors import IntegrityViolation
    before = count("CUSTOMER")
    with pytest.raises(IntegrityViolation, match="already exists"):
        with transaction() as tx:
            tx.execute("INSERT INTO CUSTOMER (Name, Email) VALUES ('A', 'tx2@x.com')")
            tx.execute("INSERT INTO CUSTOMER (Name, Email) VALUES ('B', 'tx2@x.com')")   # duplicate
    assert count("CUSTOMER") == before


def test_concurrent_orders_cannot_oversell(stock):
    """Two threads race for the last units of one product: total sold never exceeds stock."""
    import threading
    from database.errors import InsufficientStockError
    assert stock(2, 104) == 8
    results = []

    def buy():
        try:
            O.place_order(1, [{"product_id": 104, "quantity": 5}], 2)
            results.append("ok")
        except InsufficientStockError:
            results.append("short")
    threads = [threading.Thread(target=buy) for _ in range(3)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert results.count("ok") == 1 and results.count("short") == 2
    assert stock(2, 104) == 3
