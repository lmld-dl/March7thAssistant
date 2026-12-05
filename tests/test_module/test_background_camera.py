"""后台输入不抢系统光标，也不为转视角把游戏拉到前台。"""
import pytest

from tests.test_module.test_background_input import backend


def test_relative_move_does_not_take_the_cursor(backend):
    before = list(backend.api.events)
    with pytest.raises(NotImplementedError, match="相对鼠标位移"):
        backend.input.mouse_move_relative(-80, 3)
    assert backend.api.events == before
    assert backend.api.foreground() == 20
