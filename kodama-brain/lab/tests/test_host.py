"""実IPCと人工Nestを使い、本人保存・完了照合・読書境界を検証する。"""

import json
import os

import pytest
from kodama_lab.client import BrainClient
from kodama_lab.gateway import FileGateway
from kodama_lab.session import HostSession


def born(path, **kwargs):
    return HostSession(path, new=True, domain="research", **kwargs)


def test_birth_restore_preserves_self_and_no_newborn_contamination(tmp_path):
    host = born(tmp_path / "life")
    assert host.view["cognition"]["vocabulary"] == 0
    assert host.view["cognition"]["experience_memories"] == 0
    for _ in range(20):
        host.read_text("こだま まるい 葉っぱ。")
    host.begin()
    host.complete(rendered=True, moved=True)
    before = host.view["cognition"]
    identity = host.store.instance
    host.close()
    restored = HostSession(tmp_path / "life", new=False, domain="research")
    try:
        assert restored.store.instance == identity
        assert restored.view["cognition"]["vocabulary"] == before["vocabulary"] > 0
        assert restored.view["cognition"]["experience_memories"] == before["experience_memories"]
        with pytest.raises(ValueError):
            restored.complete(rendered=True)
    finally:
        restored.close()
    newborn = born(tmp_path / "other")
    try:
        assert newborn.view["cognition"]["vocabulary"] == 0
        assert newborn.view["completed"] == 0
    finally:
        newborn.close()


def test_pending_not_reexecuted_after_restart_and_observation_not_feedback(tmp_path):
    host = born(tmp_path / "life")
    intent = host.begin()
    assert intent
    before = host.client.request("save")
    host.note("understanding_seemed")
    after = host.client.request("save")
    assert before == after
    host.close()
    restored = HostSession(tmp_path / "life", new=False, domain="research")
    try:
        assert restored.view["completed"] == 1
        records = [
            json.loads(x)
            for x in (restored.store.folder / "events.log.jsonl").read_text().splitlines()
        ]
        recovered = next(x for x in records if x["event"] == "recovered_pending")
        assert not recovered["verified"]
    finally:
        restored.close()


def test_input_not_in_statistical_log_and_snapshot_is_private(tmp_path):
    host = born(tmp_path / "life")
    text = "SYNTHETIC_PRIVATE_TEXT_ONLY_927"
    try:
        host.read_text(text)
        host.interact(text=text)
        log = host.store.folder / "events.log.jsonl"
        assert text not in log.read_text()
        assert log.stat().st_mode & 0o077 == 0
        assert (host.store.folder / "latest.private.json").stat().st_mode & 0o077 == 0
    finally:
        host.close()


def test_death_ledger_prevents_old_checkpoint_resurrection(tmp_path):
    host = born(tmp_path / "life", short_life=True)
    live = (host.store.folder / "latest.private.json").read_bytes()
    for _ in range(100):
        intent = host.begin()
        if intent:
            host.complete(rendered=True, moved=True)
        if not host.view["state"]["alive"]:
            break
    assert not host.view["state"]["alive"]
    assert host.store.instance in host.store.registry["deceased"]
    latest = host.store.folder / "latest.private.json"
    host.close()
    latest.write_bytes(live)
    with pytest.raises(ValueError, match="復活"):
        HostSession(tmp_path / "life", new=False, domain="research")


def test_file_gateway_size_frequency_secret_links_and_special_file(tmp_path):
    gateway = FileGateway(tmp_path / "Nest")
    folder = tmp_path / "books"
    folder.mkdir()
    text = folder / "book.txt"
    text.write_text("synthetic non-secret text")
    gateway.allow_folder(folder)
    assert gateway.read_text(text, selected=False, tick=0)
    with pytest.raises(ValueError):
        gateway.read_text(text, selected=False, tick=1)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside")
    with pytest.raises(ValueError):
        gateway.read_text(outside, selected=False, tick=60)
    link = folder / "linked.txt"
    link.symlink_to(outside)
    with pytest.raises((ValueError, OSError)):
        gateway.read_text(link, selected=True, tick=60)
    text.write_text("API_KEY=synthetic")
    with pytest.raises(ValueError):
        gateway.read_text(text, selected=True, tick=60)
    text.write_bytes(b"x" * 32769)
    with pytest.raises(ValueError):
        gateway.read_text(text, selected=True, tick=60)
    fifo = folder / "pipe.txt"
    os.mkfifo(fifo)
    with pytest.raises(ValueError):
        gateway.read_text(fifo, selected=True, tick=60)
    alias = tmp_path / "alias"
    alias.symlink_to(folder, target_is_directory=True)
    with pytest.raises((ValueError, OSError)):
        gateway.read_text(alias / "book.txt", selected=True, tick=60)


def test_artifacts_cannot_overwrite_or_follow_links(tmp_path):
    gateway = FileGateway(tmp_path / "Nest")
    gateway.artifact("test.poop", {"kind": "metabolic_waste"})
    with pytest.raises(OSError):
        gateway.artifact("test.poop", {})
    with pytest.raises(ValueError):
        gateway.artifact("../outside", {})


def test_own_waste_moves_reversibly_without_touching_user_file(tmp_path):
    gateway = FileGateway(tmp_path / "Nest")
    user_file = gateway.nest / "user.poop"
    user_file.write_text("synthetic user file")
    assert not gateway.tidy_one()
    gateway.artifact("owned.poop", {"kind": "metabolic_waste"})
    assert gateway.tidy_one()
    assert user_file.read_text() == "synthetic user file"
    assert not (gateway.nest / "owned.poop").exists()
    assert gateway.undo_move()
    assert (gateway.nest / "owned.poop").exists()
    assert not gateway.moves


def test_checksum_and_research_domain_cannot_be_bypassed(tmp_path):
    host = born(tmp_path / "life")
    latest = host.store.folder / "latest.private.json"
    host.close()
    with pytest.raises(ValueError, match="研究/育成"):
        HostSession(tmp_path / "life", new=False, domain="live")
    data = json.loads(latest.read_text())
    data["snapshot"]["runtime"]["state"]["energy"] = 0.123
    latest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="保存破損"):
        HostSession(tmp_path / "life", new=False, domain="research")


def test_second_host_cannot_reset_existing_life(tmp_path):
    host = born(tmp_path / "life")
    try:
        with pytest.raises(OSError):
            born(tmp_path / "life")
    finally:
        host.close()
    with pytest.raises(ValueError, match="上書き"):
        born(tmp_path / "life")


def test_ipc_timeout_stops_process_without_producing_success():
    client = BrainClient(timeout=0)
    try:
        with pytest.raises(TimeoutError):
            client.request("get_state")
        assert client.process.poll() is not None
    finally:
        client.close()
