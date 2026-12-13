import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('setup', Path(__file__).resolve().parent.parent / 'skills/oranleads-doubao-skill/scripts/setup.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

call_spec = importlib.util.spec_from_file_location('call_cli', Path(__file__).resolve().parent.parent / 'skills/oranleads-doubao-skill/scripts/call.py')
call_cli = importlib.util.module_from_spec(call_spec)
call_spec.loader.exec_module(call_cli)

class VersionTest(unittest.TestCase):
    def test_versions(self):
        for version in ('1.1.6', '1.1.7-rc.1', '0.9.99'):
            self.assertFalse(setup.supported_version(version))
        for version in ('1.1.7', '1.1.7+build', '1.1.8-rc.1', '1.2.0'):
            self.assertTrue(setup.supported_version(version))
        with self.assertRaises(RuntimeError):
            setup.supported_version('invalid')

    def test_waits_for_live_host(self):
        path = Mock()
        path.read_text.return_value = '{}'
        tools = {'tools': [{'name': 'oranleads_get_license_status'}]}
        with patch.object(setup, 'bridge', side_effect=[ConnectionRefusedError(), tools]), patch.object(setup.time, 'sleep'):
            self.assertEqual(setup.wait_for_bridge(path), ({}, {'oranleads_get_license_status'}))

    def test_registry_old_version_stops(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return b'{"name":"@oranlens/oranleads","version":"1.1.5"}'
        with patch.object(setup, 'find_curl', return_value=None), patch.object(setup.urllib.request, 'urlopen', return_value=Response()):
            with self.assertRaisesRegex(RuntimeError, '尚未达到'):
                setup.latest_version()

    def test_http_get_json_prefers_curl(self):
        fake = Mock(returncode=0, stdout='{"name":"@oranlens/oranleads","version":"1.1.9"}')
        with patch.object(setup, 'find_curl', return_value='/usr/bin/curl'), patch.object(setup.subprocess, 'run', return_value=fake):
            self.assertEqual(setup.latest_version(), '1.1.9')

    def test_call_cli_parses_request_id_and_args_file(self):
        import tempfile
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.json', delete=False) as f:
            f.write('{"need":"找装修客户"}')
            temp_path = f.name
        try:
            parsed = call_cli.parse_cli(['oranleads_generate_keywords', '--args-file', temp_path, '--request-id', 'req-123'])
            self.assertEqual(parsed['tool'], 'oranleads_generate_keywords')
            self.assertEqual(parsed['args'], {'need': '找装修客户'})
            self.assertEqual(parsed['request_id'], 'req-123')
        finally:
            Path(temp_path).unlink(missing_ok=True)

if __name__ == '__main__': unittest.main()
