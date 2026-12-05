"""不可知域的后台转视角不能改用抢光标的前台输入。精简版没有这条相对位移。"""
import pytest

from tests.test_module.test_background_input import backend
from tests.test_tasks.test_unknowable import runtime


def test_background_rotate_does_not_steal_the_cursor(runtime, backend, monkeypatch):
    module, _, _, _, auto = runtime
    auto.input_handler = backend.input
    before = list(backend.api.events)
    with pytest.raises(NotImplementedError, match="相对鼠标位移"):
        module.UnknowableDomain()._rotate(-80)
    assert backend.api.events == before
    assert backend.api.foreground() == 20
