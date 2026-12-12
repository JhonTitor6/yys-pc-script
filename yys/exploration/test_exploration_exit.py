"""用实测弹窗截图回归探索退出和后续挑战。"""

from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from tests.common.environment.mock_environment import MockEnvironment
from yys.exploration.exploration_script import ExplorationScript

IMAGES = Path(__file__).parent / "images"


@pytest.mark.parametrize("target", ["exploration_tiaozhan.bmp", "exploration_boss_tiaozhan.bmp"])
def test_exit_dialog_blocks_challenge_until_next_frame(target: str) -> None:
    # 产品契约：用户截图中退出提示覆盖挑战，只能先取消，下一帧重新找怪。
    env = MockEnvironment()
    env.image_provider.set_current_image_from_file(str(IMAGES / "test/exit_dialog.png"))
    script = ExplorationScript(env=env)
    script.idle_count = 2
    challenge = Image.open(IMAGES / target)
    next_frame = Image.new("RGB", (800, 230))
    next_frame.paste(challenge, (300, 100))
    with patch.object(env, "capture_screen", return_value=next_frame):
        script._trigger_event_from_screenshot_cache()
        env.action_log.assert_click_count(1)
        env.action_log.assert_click_at(112, 159)
        assert script.idle_count == 0
        script.image_finder.update_screenshot_cache()
        script._trigger_event_from_screenshot_cache()
    env.action_log.assert_click_count(2)
    env.action_log.assert_click_at(300 + challenge.width // 2, 100 + challenge.height // 2, tolerance=20)


def test_start_on_stuck_exit_dialog_cancels_only_once() -> None:
    # 产品契约：从弹窗启动也要接管，取消无效时不得循环点击。
    env = MockEnvironment()
    env.image_provider.set_current_image_from_file(str(IMAGES / "test/exit_dialog.png"))
    script = ExplorationScript(env=env)
    script.set_recognition_observer(lambda _: script.stop())
    with patch.object(script.win_controller, "wait_for_image_disappear", return_value=False):
        with pytest.raises(RuntimeError, match="退出探索"):
            script.run()
    env.action_log.assert_click_count(1)
    env.action_log.assert_click_at(112, 159)


def test_exit_prompt_without_cancel_never_clicks_background() -> None:
    # 产品契约：不能根据提示文字猜测按钮位置，更不能点确认退出。
    env = MockEnvironment()
    env.image_provider.set_current_image_from_file(str(IMAGES / "test/exit_dialog.png"))
    script = ExplorationScript(env=env)
    script.image_finder.screenshot_cache[130:190, 30:190] = 0
    with pytest.raises(RuntimeError, match="取消"):
        script._trigger_event_from_screenshot_cache()
    env.action_log.assert_click_count(0)


def test_normal_start_keeps_chapter_entry() -> None:
    # 产品契约：正常启动仍需通过第 28 章入口，跳转失败不能直接开始挑战。
    env = MockEnvironment()
    with patch.object(env, "capture_screen", return_value=Image.new("RGB", (1138, 641))):
        script = ExplorationScript(env=env)
        with patch.object(script.scene_manager, "goto_scene", return_value=False) as navigate:
            script.run()
    navigate.assert_called_once_with("exploration_chapter_28")
    env.action_log.assert_click_count(0)
