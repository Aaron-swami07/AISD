"""Offline safety checks; no database, credentials, server or email transport."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from ops import seed_demo_lobbies as seed


class DemoSeedSafetyTests(unittest.TestCase):
    def test_ambiguous_write_is_not_automatically_retried(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'receipt.json'
            receipt = {'pending':None}
            action = Mock(side_effect=TimeoutError)
            with self.assertRaises(TimeoutError):
                seed.mutate(path, receipt, 'create_demo_lobby', action)
            retained = json.loads(path.read_text())
            self.assertEqual(retained['pending'], 'create_demo_lobby')
            with self.assertRaises(RuntimeError):
                seed.mutate(path, retained, 'create_demo_lobby', action)
            action.assert_called_once()

    def test_success_stays_pending_until_result_is_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'receipt.json'
            receipt = {'pending':None}
            result = seed.mutate(path, receipt, 'create_demo_lobby', lambda:{'id':'owned-demo'})
            self.assertEqual(json.loads(path.read_text())['pending'], 'create_demo_lobby')
            receipt['game'] = result
            seed.save(path, receipt)
            self.assertEqual(json.loads(path.read_text()), {'pending':None,'game':result})

    def test_public_metadata_contains_only_game_ids_and_is_repeat_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'src').mkdir()
            path = root / 'src/demo-lobbies.json'
            path.write_text('{"ids":["earlier-demo"]}')
            private_receipt = {'accounts':[{'password':'PRIVATE','email':'PRIVATE'}], 'games':[{'id':'new-demo','host_index':0}]}
            with patch.object(seed, 'ROOT', root / 'backend'):
                seed.publish(private_receipt)
                seed.publish(private_receipt)
            self.assertEqual(json.loads(path.read_text()), {'ids':['earlier-demo','new-demo']})
            self.assertNotIn('PRIVATE', path.read_text())

    def test_redirects_cannot_forward_bearer_tokens(self):
        import io
        import urllib.error
        with patch.object(seed.urllib.request, 'build_opener') as build:
            build.return_value.open.side_effect = urllib.error.HTTPError('http://127.0.0.1/', 302, 'Redirect', {}, io.BytesIO())
            with self.assertRaises(seed.ApiFailure) as raised:
                seed.api('auth/me', token='PRIVATE')
            self.assertEqual(raised.exception.status, 302)
            self.assertIsNone(build.call_args.args[1].redirect_request(None,None,None,None,None,None))


if __name__ == '__main__':
    unittest.main()
