from autobom_windows.updater import DOWNLOAD_DIR_URL, fetch_manifest, key_is_valid, read_install_key, verify_manifest


def test_install_key_validation(tmp_path):
    assert key_is_valid("AUTOBOM-WIN-OFFLINE-2026")
    assert not key_is_valid("short")
    assert not key_is_valid("AUTOBOM-WIN-has space here")
    (tmp_path / "install.key").write_text("AUTOBOM-WIN-LOCAL-TEST-1", encoding="utf-8")
    assert read_install_key(tmp_path) == "AUTOBOM-WIN-LOCAL-TEST-1"


def test_manifest_verification_offline(tmp_path):
    import hashlib

    (tmp_path / "a.bin").write_bytes(b"hello")
    good = hashlib.sha256(b"hello").hexdigest()
    assert verify_manifest({"files": [{"name": "a.bin", "sha256": good}]}, tmp_path) == []
    assert verify_manifest({"files": [{"name": "a.bin", "sha256": "0" * 64}]}, tmp_path) == ["a.bin（校验和不一致）"]
    assert verify_manifest({"files": [{"name": "missing.bin", "sha256": good}]}, tmp_path) == ["missing.bin"]


def test_fetch_manifest_offline_returns_none():
    # 不可达地址：离线不抛错，返回 None
    assert fetch_manifest("http://127.0.0.1:9/", timeout=1) is None
    assert DOWNLOAD_DIR_URL.startswith("https://")
