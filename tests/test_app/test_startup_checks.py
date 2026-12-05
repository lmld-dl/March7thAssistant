import json
from threading import Event
from unittest.mock import Mock

import pytest
import requests
from PySide6.QtWidgets import QWidget

from app.tools import announcement


@pytest.mark.parametrize("pending", ["announcement", "image"])
def test_quit_during_network_check(qtbot, monkeypatch, pending):
    entered, release, returned = Event(), Event(), Event()
    requests_after_cancel = []
    owner = QWidget()
    qtbot.addWidget(owner)
    owner.setDetectedUpdateVersion = Mock()
    dialog = Mock()
    monkeypatch.setattr(announcement, "MessageBoxAnnouncement", dialog)

    def request(session, method, url, **kwargs):
        if url.endswith("test.png"):
            stage = "image"
        else:
            stage = "announcement"
        if stage != pending and getattr(owner, "_quitting", False):
            requests_after_cancel.append(stage)
        if stage == pending:
            assert kwargs["timeout"] > 0
            entered.set()
            release.wait(3)
            returned.set()
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps({
            "hasAnnouncement": True, "announcement": {
                "title": "test", "content": "test", "image": {"type": "normal", "url": "https://example.com/test.png"},
            },
        }).encode("utf-8")
        return response

    monkeypatch.setattr(requests.Session, "request", request)
    announcement.checkAnnouncement(owner)
    worker = owner.announcement_thread
    try:
        assert entered.wait(3)
        owner._quitting = True
        worker.cancelAndWait()
        assert not worker.isRunning()
        assert not returned.is_set(), "退出不应等待阻塞的 HTTP 调用"
        qtbot.wait(10)
        owner.setDetectedUpdateVersion.assert_not_called()
        dialog.assert_not_called()
    finally:
        release.set()
        worker.cancelAndWait()
    assert requests_after_cancel == []


@pytest.mark.parametrize("cancel", [False, True])
def test_queued_check_results_respect_quit(qtbot, monkeypatch, cancel):
    owner = QWidget()
    qtbot.addWidget(owner)
    owner.setDetectedUpdateVersion = Mock()
    dialog = Mock()
    monkeypatch.setattr(announcement, "MessageBoxAnnouncement", dialog)
    monkeypatch.setattr(announcement.requests, "get", Mock(return_value=Mock(json=lambda: {
        "hasAnnouncement": True, "announcement": {
            "title": "标题", "content": "内容", "image": {"type": "qrCode", "url": "https://example.com"},
        },
    })))
    announcement.checkAnnouncement(owner)
    worker = owner.announcement_thread
    assert worker.wait(3000)
    if cancel:
        worker.cancelAndWait()
        qtbot.wait(20)
        dialog.assert_not_called()
    else:
        qtbot.waitUntil(lambda: dialog.called)
        title, content, image, parent = dialog.call_args.args
        assert (title, content, parent) == ("标题", "内容", owner)
        assert not image.isNull()
    owner.setDetectedUpdateVersion.assert_not_called()
