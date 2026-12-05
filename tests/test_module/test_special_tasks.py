"""专项任务：目录、设置登记、链接、显隐、账号规则、搜索和快捷启动。不需要图形界面。"""
from datetime import datetime, timezone
from types import SimpleNamespace

from module.content_pages import PAGE_BY_ID
from module.navigation import TOP_PAGES, parse_link, resolve_link
from module.settings_registry import SETTINGS, Scope, find_setting
from module.special_catalog import BY_ACTION, BY_ID, SERVER_TIME, SPECIAL_TASKS
from utils.tasks import AVAILABLE_TASKS, CLI_ONLY_TASKS, PAUSABLE_TASKS

SPECIAL_KEYS = {"kitchen_done_at"}


def special_settings():
    return [item for item in SETTINGS if PAGE_BY_ID[item.page].kind == "special"]


def test_catalog_entries_run_from_the_gui():
    assert SPECIAL_TASKS and TOP_PAGES["special"][1] == "specialInterface"
    for task in SPECIAL_TASKS:
        assert PAGE_BY_ID[task.id].kind == "special"
        assert len(task.actions) == len(task.labels)
        for action, label in task.menu:
            assert action in AVAILABLE_TASKS and action not in CLI_ONLY_TASKS
            assert action in PAUSABLE_TASKS and BY_ACTION[action] is task and label
        item = find_setting(task.done_key)
        assert item.page == task.id and item.role == "state"
        assert item.key_scope(task.done_key) == Scope.STATE


def test_kitchen_is_a_limited_event_until_the_announced_time():
    from module.tool_catalog import TOOL_BY_ID
    kitchen = BY_ID["kitchen"]
    # 限时活动排在最前面，只放在专项任务页，不再进工具箱。
    assert SPECIAL_TASKS[0] is kitchen and "kitchen" not in TOOL_BY_ID
    assert kitchen.menu == (("kitchen", "立即运行"),) and not kitchen.doc
    # 目录只核对电脑版界面；精简版能不能运行还要看是不是本地客户端。
    assert kitchen.requires == ("pc",)
    assert kitchen.ends == datetime(2026, 12, 23, 3, 59, tzinfo=SERVER_TIME) and kitchen.deadline == "12-23 03:59"
    assert not kitchen.ended(datetime(2026, 12, 23, 3, 59, tzinfo=SERVER_TIME))
    assert kitchen.ended(datetime(2026, 12, 23, 4, 0, tzinfo=SERVER_TIME))
    # 按服务器时间判断：UTC 12-22 20:00 已经是北京时间 12-23 04:00。
    assert kitchen.ended(datetime(2026, 12, 22, 20, 0, tzinfo=timezone.utc))
    assert kitchen.days_left(datetime(2026, 12, 22, 23, 0, tzinfo=SERVER_TIME)) == 1
    assert kitchen.days_left(datetime(2026, 12, 23, 1, 0, tzinfo=SERVER_TIME)) == 0


def test_special_settings_open_the_special_page():
    items = special_settings()
    assert {key for item in items for key in item.keys} == SPECIAL_KEYS
    for item in items:
        assert item.link == f"special:{item.page}#{item.id}"
        assert item.destination.startswith("专项任务 › ")
        for link in (item.link, "setting:" + item.id):
            target = resolve_link(link)
            assert (target.interface, target.page, target.item) == ("specialInterface", item.page, item)
    assert resolve_link("special:kitchen").interface == "specialInterface"
    assert resolve_link("page:special").interface == "specialInterface"
    # 任务页和专项任务页的链接前缀不能互相冒用。
    assert parse_link("special:power") is None and parse_link("task:kitchen") is None
    assert parse_link("special:kitchen#instance_names") is None


def test_debug_switch_stays_out_of_the_page_but_is_classified():
    from module.accounts.layers import SCOPES
    assert find_setting("unknowable_debug") is None
    assert SCOPES["unknowable_debug"] == Scope.GLOBAL


def test_takeover_only_accepts_the_logged_in_account():
    from module.accounts.runtime import ROTATABLE, TAKEOVER
    assert "kitchen" in TAKEOVER
    assert "unknowable" not in TAKEOVER and "unknowabletemp" not in TAKEOVER
    assert "kitchen" not in ROTATABLE


def test_search_finds_the_page_and_its_settings():
    from module.config import cfg
    from module.search import SearchIndex
    index = SearchIndex(cfg)
    kitchen = {result.link: result for result in index.query("欢闹厨房", limit=40)}
    assert kitchen["special:kitchen"].kind == "special" and kitchen["special:kitchen"].location == "专项任务"
    assert "tool:kitchen" not in kitchen
    assert not any(result.link.startswith("special:unknowable") for result in index.query("不可知域", limit=40))


def test_done_state_reads_as_a_date_in_search():
    from module.search import current_value
    item = find_setting("kitchen_done_at")
    config = SimpleNamespace(get_value=lambda key, default=None: 0)
    assert current_value(item, config) == "还没领完"
    config = SimpleNamespace(get_value=lambda key, default=None: 1764590400)
    assert len(current_value(item, config)) == len("12-01")


def test_desktop_paths_use_the_special_root():
    from module.docs.paths import desktop_paths
    paths = {path for path in desktop_paths() if "欢闹厨房" in path}
    assert paths and all(path[0] == "专项任务" for path in paths)


def test_shortcuts_offer_kitchen_with_its_icon():
    from module.overview.shortcuts import ACTIONS, ICONS, icon_for
    assert ACTIONS["kitchen"] == "欢闹厨房"
    assert "unknowable" not in ACTIONS and "unknowabletemp" not in ACTIONS
    assert icon_for("kitchen") == "UiIcon.FOOD"
    assert "UiIcon.FOOD" in ICONS
