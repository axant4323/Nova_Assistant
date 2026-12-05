from app.services.laptop_executor import LaptopExecutor


def test_allowlisted_app_dry_run():
    executor = LaptopExecutor(dry_run=True)
    ok, msg = executor.execute("laptop.open_application", {"app": "intellij"})
    assert ok is True
    assert "intellij" in msg


def test_unlisted_app_rejected():
    executor = LaptopExecutor(dry_run=True)
    ok, msg = executor.execute("laptop.open_application", {"app": "rm -rf /"})
    assert ok is False
    assert "not in the allowlist" in msg


def test_lock_and_shutdown_dry_run():
    executor = LaptopExecutor(dry_run=True)
    ok_lock, msg_lock = executor.execute("laptop.lock", {})
    assert ok_lock is True
    assert "lock" in msg_lock.lower()

    ok_sd, msg_sd = executor.execute("laptop.shutdown", {})
    assert ok_sd is True
    assert "shut down" in msg_sd.lower()

