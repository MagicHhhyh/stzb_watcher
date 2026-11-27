import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

if sys.platform == 'win32':
    import auto_scroll_stzb as scroll
else:
    scroll = None


@unittest.skipUnless(scroll, 'Windows 后台窗口输入脚本')
class AutoScrollTest(unittest.TestCase):
    def test_minimized_window_still_receives_background_drag(self):
        args = SimpleNamespace(hwnd=1, root_window=False, dry_run=False)
        for owner, name, value in (
            (scroll, 'LOOP_MODE', False), (scroll, 'SCROLL_COUNT', 1),
        ):
            self.enterContext(patch.object(owner, name, value))
        with patch.object(scroll.win32gui, 'GetWindowText', return_value='大神桌面版'), patch.object(
            scroll.win32gui, 'IsWindow', return_value=True
        ), patch.object(scroll.win32gui, 'IsIconic', return_value=True), patch.object(
            scroll.win32gui, 'IsWindowEnabled', return_value=True
        ), patch.object(scroll.win32gui, 'GetClassName', return_value='Qt5152QWindowIcon'), patch.object(
            scroll, 'find_input_window', return_value=2
        ), patch.object(scroll, 'get_window_info', return_value=(895, 504, (-31995, -31960, -30204, -30952), 1791, 1008)), patch.object(
            scroll, 'simulate_drag_scroll'
        ) as drag, patch.object(scroll.time, 'sleep'), patch('builtins.print'):
            scroll.auto_scroll(args)
        drag.assert_called_once_with(2, 895, 504, scroll.DRAG_DISTANCE, scroll.DRAG_DURATION)

    def test_observed_game_window_keeps_entire_drag_inside_client_area(self):
        for width, height in ((1488, 840), (1433, 806), (800, 450), (20, 20)):
            with self.subTest(size=(width, height)):
                start, end = scroll.drag_points(width, height, 1000)
                self.assertGreater(start[1], end[1])
                for x, y in (start, end):
                    self.assertTrue(0 <= x < width)
                    self.assertTrue(0 <= y < height)

    def test_input_goes_to_render_child_instead_of_outer_container(self):
        def children(root, callback, context):
            for hwnd in (2, 3):
                callback(hwnd, context)

        with patch.object(scroll.win32gui, 'EnumChildWindows', side_effect=children), patch.object(
            scroll.win32gui, 'IsWindowVisible', return_value=True
        ), patch.object(scroll.win32gui, 'IsWindowEnabled', return_value=True
        ), patch.object(scroll.win32gui, 'GetClientRect', return_value=(0, 0, 1433, 806)), patch.object(
            scroll.win32gui, 'GetClassName', side_effect=lambda h: 'subWin' if h == 3 else 'Qt5152QWindowIcon'
        ), patch.object(scroll.win32gui, 'GetWindowText', side_effect=lambda h: 'sub' if h == 3 else 'GLEmulator'):
            self.assertEqual(scroll.find_input_window(1), 3)

    def test_disabled_render_surface_is_skipped_for_enabled_emulator_window(self):
        # 当前真实层级：大神 root -> GLEmulator -> subWin（WS_DISABLED）。
        def children(root, callback, context):
            for hwnd in (2, 3):
                callback(hwnd, context)

        with patch.object(scroll.win32gui, 'EnumChildWindows', side_effect=children), patch.object(
            scroll.win32gui, 'IsWindowVisible', return_value=True
        ), patch.object(scroll.win32gui, 'IsWindowEnabled', side_effect=lambda h: h != 3), patch.object(
            scroll.win32gui, 'GetClientRect', return_value=(0, 0, 1791, 1008)
        ), patch.object(scroll.win32gui, 'GetClassName', side_effect=lambda h: 'subWin' if h == 3 else 'Qt5152QWindowIcon'), patch.object(
            scroll.win32gui, 'GetWindowText', side_effect=lambda h: 'sub' if h == 3 else 'GLEmulator'
        ):
            self.assertEqual(scroll.find_input_window(1), 2)

    def test_disabled_root_does_not_receive_drag_messages(self):
        with patch.object(scroll.win32gui, 'IsWindowEnabled', return_value=False), patch.object(
            scroll.win32gui, 'PostMessage'
        ) as post:
            with self.assertRaises(ValueError):
                scroll.find_input_window(1)
        post.assert_not_called()

    def test_resize_recalculates_drag_and_interrupt_releases_button(self):
        with patch.object(scroll.win32gui, 'GetClientRect', return_value=(0, 0, 800, 450)), patch.object(
            scroll.win32gui, 'PostMessage'
        ) as post, patch.object(scroll.time, 'sleep', side_effect=[None, None, KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                scroll.simulate_drag_scroll(3, 744, 420, 1000, 0.1)
        self.assertEqual(post.call_args.args[1], scroll.win32con.WM_LBUTTONUP)
        for call in post.call_args_list:
            self.assertEqual(call.args[0], 3)
            position = call.args[3]
            self.assertTrue(0 <= scroll.win32api.LOWORD(position) < 800)
            self.assertTrue(0 <= scroll.win32api.HIWORD(position) < 450)

    def test_invalid_drag_parameters_do_not_send_input(self):
        with patch.object(scroll.win32gui, 'PostMessage') as post:
            with self.assertRaises(ValueError):
                scroll.simulate_drag_scroll(3, 0, 0, 1000, 0)
        post.assert_not_called()


if __name__ == '__main__':
    unittest.main()
