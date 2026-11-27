import unittest
import io
from contextlib import redirect_stdout
from unittest.mock import patch

import scrapy_v2
from runtime_output import safe_print


class ScrapyCaptureTest(unittest.TestCase):
    def test_run_sniff_disables_promiscuous_mode_on_macos(self):
        with scrapy_v2._bind_lock:
            scrapy_v2._bound_src_ip = None
        scrapy_v2._sniff_stop_event.clear()

        with patch.object(scrapy_v2, "sniff", side_effect=[None, KeyboardInterrupt]) as fake_sniff, patch.object(scrapy_v2.time, 'sleep'):
            with self.assertRaises(KeyboardInterrupt):
                scrapy_v2.run_sniff()

        self.assertEqual(fake_sniff.call_count, 2)
        self.assertFalse(fake_sniff.call_args.kwargs["promisc"])

    def test_game_text_can_be_logged_to_legacy_gbk_stream(self):
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding='gbk')
        with redirect_stdout(stream):
            safe_print('玩家˚角色😀')
        stream.flush()
        self.assertIn(b'\\u02da', raw.getvalue())
        stream.detach()

    def test_callback_failure_is_contained_and_next_packet_is_processed(self):
        with patch.object(scrapy_v2, 'process_packet', side_effect=[ValueError('bad payload'), None]) as process:
            scrapy_v2.capture_callback(object())
            scrapy_v2.capture_callback(object())
        self.assertEqual(process.call_count, 2)

    def test_socket_exception_restarts_capture_instead_of_ending_thread(self):
        with patch.object(scrapy_v2, 'sniff', side_effect=[OSError('socket closed'), KeyboardInterrupt]) as sniff, patch.object(scrapy_v2.time, 'sleep'):
            with self.assertRaises(KeyboardInterrupt):
                scrapy_v2.run_sniff()
        self.assertEqual(sniff.call_count, 2)
        self.assertEqual(scrapy_v2.get_capture_health()['state'], 'stopped')


if __name__ == "__main__":
    unittest.main()
