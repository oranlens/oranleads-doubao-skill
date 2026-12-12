import importlib.util
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('setup', 'scripts/setup.py')
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)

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
        with patch.object(setup.urllib.request, 'urlopen', return_value=Response()):
            with self.assertRaisesRegex(RuntimeError, '尚未达到'):
                setup.latest_version()

if __name__ == '__main__': unittest.main()
