"""Website retry uses the official updater in isolated automatic stores only."""
from unittest.mock import Mock

from bs4 import BeautifulSoup
import pytest

from alma_duplicate.cli.queue_update import run_update
from alma_duplicate.clients.queue_downloader import DownloadedQueue, QueueDownloadError
from alma_duplicate.storage.queue_active import QueueActiveRegistry
from alma_duplicate.ui import app as website
from tests.ui.test_managed_queue import FIXTURE, URL, NOW, acquired


@pytest.fixture
def auto_queue(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "data/cache/queue-snapshots"
    download = Mock(side_effect=QueueDownloadError("offline"))
    monkeypatch.setattr(website, "run_update", lambda path: run_update(path, downloader=download))
    app = website.create_app(dict(TESTING=True, AUTO_QUEUE=True, MANAGED_QUEUE_ROOT=None,
                                  REPORT_DIRECTORY=None, OFFLINE_QUEUE_CSV=None))
    try:
        yield app.test_client(), root, download
    finally:
        app.extensions["assessment_runs"].close()


def retry_control(client, path="/proposed"):
    page = BeautifulSoup(client.get(path).data, "html.parser")
    button = page.select_one("button[data-queue-retry]")
    assert button["type"] == "button" and not button.get("name")
    return button["data-queue-retry"], {"X-Queue-Token": button["data-token"]}


@pytest.mark.parametrize("path,detail", [
    ("/proposed", "Queue snapshot"),
    ("/proposed/mosaic", "Rectangular Mosaic"),
    ("/proposed/batch", "uploaded source list"),
])
def test_first_download_retry_and_stale_page(auto_queue, path, detail):
    client, root, download = auto_queue
    url, headers = retry_control(client, path)
    assert client.get(url).status_code == 405
    assert client.post(url).status_code == 403
    assert client.application.test_client().post(url, headers=headers).status_code == 403
    assert download.call_count == 1
    download.side_effect = None
    download.return_value = DownloadedQueue(FIXTURE.read_bytes(), URL, NOW)
    result = client.post(url, headers=headers)
    assert result.status_code == 200 and detail in result.text
    assert "Queue CSV verified" in result.text and "Retry download" not in result.text
    assert QueueActiveRegistry(root).current()["source_as_of"] == "2026-03-03"
    assert "Data as of 2026-03-03" in client.get(path).text
    assert client.post(url, headers=headers).status_code == 200
    assert download.call_count == 2


def test_failed_retry_keeps_snapshot_and_allows_later_success(auto_queue, monkeypatch):
    client, root, download = auto_queue
    first = acquired(root)
    registry = QueueActiveRegistry(root)
    active = registry.activate(first["source_id"], first["run_id"], reason="test")["active"]
    run_update(root, downloader=download)
    url, headers = retry_control(client)
    monkeypatch.setattr("alma_duplicate.ui.queue_retry.monotonic", lambda: 10)
    failed = client.post(url, headers=headers)
    assert "Download failed" in failed.text and "Retry download" in failed.text
    assert "Data as of 2026-03-03" in failed.text and registry.current() == active
    assert client.post(url, headers=headers).status_code == 429
    assert download.call_count == 3
    monkeypatch.setattr("alma_duplicate.ui.queue_retry.monotonic", lambda: 21)
    download.side_effect = None
    download.return_value = DownloadedQueue(FIXTURE.read_bytes(), URL, NOW)
    verified = client.post(url, headers=headers)
    assert "Download unchanged" in verified.text and "Queue CSV verified" in verified.text
    assert registry.current() == active


def test_operator_store_has_no_browser_retry(auto_queue):
    _, root, download = auto_queue
    app = website.create_app(dict(TESTING=True, AUTO_QUEUE=True, MANAGED_QUEUE_ROOT=str(root),
                                  OFFLINE_QUEUE_CSV=None, REPORT_DIRECTORY=None))
    try:
        client = app.test_client()
        assert "Retry download" not in client.get("/proposed").text
        assert client.post("/queue/retry").status_code == 404
        assert download.call_count == 1
    finally:
        app.extensions["assessment_runs"].close()


@pytest.mark.parametrize("date,approved", [(b"2026 March 10.", True), (b"2026 March 3. ", False)])
def test_retry_respects_activation_rules(auto_queue, date, approved):
    client, root, download = auto_queue
    first = acquired(root)
    registry = QueueActiveRegistry(root)
    active = registry.activate(first["source_id"], first["run_id"], reason="test")["active"]
    run_update(root, downloader=download)
    url, headers = retry_control(client)
    download.side_effect = None
    raw = FIXTURE.read_bytes().replace(b"2026 March 3.", date, 1)
    download.return_value = DownloadedQueue(raw, URL, NOW)
    result = client.post(url, headers=headers)
    assert result.status_code == 200
    if approved:
        assert "Queue CSV verified" in result.text and "Data as of 2026-03-10" in result.text
        assert registry.current()["source_as_of"] == "2026-03-10"
    else:
        assert "New download awaiting approval" in result.text
        assert "Queue CSV verified" not in result.text
        assert registry.current() == active
