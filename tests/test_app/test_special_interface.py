"""专项任务页：侧栏入口、按状态分组、运行入口、已领完、庸众集的显隐和按设置定位。"""
from datetime import datetime
from unittest.mock import Mock

import pytest
from PySide6.QtWidgets import QApplication

from module.config import cfg
from module.localization import tr
from tests.test_app.test_language_switch import window, switch_language


@pytest.fixture
def editable(window, monkeypatch):
    for method in ("set_value", "set_values"):
        monkeypatch.setattr(cfg, method, getattr(type(cfg), method).__get__(cfg))
    return window


@pytest.fixture
def clock(monkeypatch):
    """把服务器时间定在欢闹厨房结束前一天，活动结没结束不随跑测试的日期变化。"""
    from module import special_catalog
    moment = {"at": datetime(2026, 12, 22, 12, 0, tzinfo=special_catalog.SERVER_TIME)}
    monkeypatch.setattr(special_catalog, "now", lambda: moment["at"])
    return moment


def test_sidebar_entry_sits_under_tasks_and_builds_on_demand(window, clock):
    navigation = window.navigationInterface
    layout = navigation.panel.topLayout
    assert layout.indexOf(navigation.widget("specialInterface")) == layout.indexOf(navigation.widget("taskInterface")) + 1
    assert "specialInterface" not in window._pages
    window.stackedWidget.setAnimationEnabled(False)
    assert window.navigate("page:special")
    page = window.specialInterface
    assert window.stackedWidget.currentWidget() is page
    # 限时活动排在最前面，打开时选中它，其余页面点开时再建。
    assert page.currentTask() == "kitchen"
    assert list(page.pages.built()) == ["kitchen"]
    assert page.listPanel.activeHeader.countLabel.text() == "1 项"


def test_run_button_starts_kitchen(window, monkeypatch):
    page = window.specialInterface
    launched = []
    monkeypatch.setattr(page.model, "can_run", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(window.homeInterface.model, "launch_shortcut", lambda action: launched.append(action) or True)
    header = page.pages["kitchen"].header
    header.refresh()
    assert header.runButton.isEnabled() and header.menuActions == {}
    header._run(None)
    assert launched == ["kitchen"]


def test_unsupported_backend_explains_why_it_cannot_run(window, monkeypatch):
    monkeypatch.setitem(cfg.config, "control_backend", "adb")
    page = window.specialInterface
    page.refresh()
    detail = page.pages["kitchen"]
    assert page.model.state("kitchen").kind == "unsupported"
    assert not detail.header.runButton.isEnabled()


def test_kitchen_shows_its_deadline_and_has_no_settings(window, clock, monkeypatch):
    monkeypatch.setitem(cfg.config, "control_backend", "local")
    monkeypatch.setitem(cfg.config, "ui_profile", "pc_1080")
    page = window.specialInterface
    page.refresh()
    detail = page.pages["kitchen"]
    assert detail.views == {} and detail.note is None
    assert detail.header.typePill.text() == "限时 · 12-23 03:59 截止"
    assert detail.header.runButton.isEnabled() and detail.header.menuActions == {}
    assert [check.state for check in page.model.checks("kitchen")] == ["ok", "note", "note"]
    assert detail.strip.kind() == "info" and detail.strip.actionButton.isHidden()
    row = page.listPanel.rows["kitchen"]
    assert not row.tag.isHidden() and row.statusLabel.fullText() == "还剩 1 天 · 还没运行过"


def test_header_follows_the_page_width_and_never_overflows(window, clock):
    window.stackedWidget.setAnimationEnabled(False)
    window.resize(1100, 760)
    assert window.navigate("special:kitchen")
    QApplication.processEvents()
    page = window.specialInterface.pages["kitchen"]
    header = page.header
    # 按视口宽度排版：放不下就把按钮挪到说明下面，页面不比视口宽，右边不会被裁掉。
    room = page.viewport().width() - 12
    assert header._narrow == (room < header._wideWidth())
    assert page.view.width() <= page.viewport().width()
    # 变回宽版要多留一点，免得在界线附近来回切换。
    wide = header._wideWidth()
    for width, narrow in ((wide - 1, True), (wide, True), (wide + header.WIDE_MARGIN, False), (wide, False),
                          (wide - 1, True)):
        header.fitWidth(width)
        assert header._narrow == narrow, width


def test_long_titles_give_way_in_narrow_pages(window, clock):
    """英文标题长：页头先把胶囊挪到标题下面一行；列表里的名称、页面副标题放不下时省略，全文在提示里。"""
    window.stackedWidget.setAnimationEnabled(False)
    assert window.navigate("special:kitchen")
    page = window.specialInterface
    assert page.listPanel.rows["kitchen"].nameLabel.property("m7aElide")
    assert page.subtitleLabel.property("m7aElide")
    header = page.pages["kitchen"].header
    row = header.titleLabel.sizeHint().width() + 10 + header.pills.sizeHint().width()
    header.fitWidth(row + 108 - 1)
    assert header._narrow and header._pillsBelow and header.textColumn.indexOf(header.pills) == 1
    header.fitWidth(row + 108)
    assert header._narrow and not header._pillsBelow and header.titleRow.indexOf(header.pills) == 1
    header.fitWidth(10000)
    assert not header._narrow and not header._pillsBelow


def test_marking_done_moves_the_task_and_can_be_undone(editable, clock):
    from app.special_interface import SpecialInterface
    page = editable.specialInterface
    header = page.pages["kitchen"].header
    header.markButton.click()
    assert cfg.get_value("kitchen_done_at") > 0
    page.refresh()
    panel = page.listPanel
    assert panel._active == () and panel._finished == ("kitchen",)
    assert panel.rows["kitchen"].statusLabel.fullText().startswith("已领完 · ")
    assert header.markButton.text() == "恢复到进行中" and panel.activeHeader.isHidden()
    fresh = SpecialInterface(editable)
    assert fresh.stack.currentWidget() is fresh.empty and fresh.currentTask() is None
    fresh.deleteLater()
    header.markButton.click()
    page.refresh()
    assert not cfg.get_value("kitchen_done_at")
    assert panel._active == ("kitchen",) and header.markButton.text() == "标为已领完"


def test_last_run_reads_the_latest_kitchen_record(window, monkeypatch):
    records = {
        "20261130-100000-aaaa": {"task": "daily", "status": "success",
                                 "started_at": "2026-11-30T10:00:00+08:00"},
        "20261201-213000-abcd": {"task": "kitchen", "status": "success",
                                 "started_at": "2026-12-01T21:30:00+08:00"},
    }
    monkeypatch.setattr(window.runHistory, "records", lambda: records.items())
    model = window.specialInterface.model
    last = model.last_run("kitchen")
    assert last.run_id == "20261201-213000-abcd" and last.status == "success"
    assert model.state("kitchen").kind == "success"


def test_language_switch_rebuilds_the_page_in_place(window, clock, qtbot):
    window.stackedWidget.setAnimationEnabled(False)
    window.openPage("specialInterface")
    assert window.specialInterface.showTask("kitchen")
    switch_language(qtbot, window, "en_US")
    page = window.specialInterface
    assert page.currentTask() == "kitchen"
    assert page.titleLabel.text() == tr("专项任务")
    assert window.navigationInterface.widget("specialInterface").text() == tr("专项任务")
    switch_language(qtbot, window, "zh_CN")
    assert window.specialInterface.titleLabel.text() == "专项任务"
