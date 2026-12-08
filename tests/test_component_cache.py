import io
import os
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.fetch_components import get


class ComponentCache(unittest.TestCase):
    def test_download_verified_cached_and_reused_without_network(self):
        payload=b'verified pinned model';sha=hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'package/model.gguf';cache=Path(root)/'cache'
            with patch.dict(os.environ,{"AKIRA_COMPONENT_CACHE":str(cache)}):
                with patch('urllib.request.urlopen',return_value=io.BytesIO(payload)) as download:
                    self.assertEqual(get('https://example.test/model',target,sha,1000),'downloaded')
                    self.assertEqual(get('https://example.test/model',target,sha,1000),'verified-local')
                    self.assertEqual(download.call_count,1)
                target.unlink()
                with patch('urllib.request.urlopen',side_effect=AssertionError('Unexpected network')):
                    self.assertEqual(get('https://example.test/model',target,sha,1000),'verified-cache')
                self.assertEqual(target.read_bytes(),payload)

    def test_bad_download_never_replaces_existing_bytes(self):
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'model.gguf';target.write_bytes(b'old')
            for payload,limit in ((b'bad',100),(b'far too long',2)):
                with patch.dict(os.environ,{"AKIRA_COMPONENT_CACHE":""}),patch('urllib.request.urlopen',return_value=io.BytesIO(payload)):
                    with self.assertRaises(RuntimeError):get('https://example.test/model',target,'0'*64,limit)
                self.assertEqual(target.read_bytes(),b'old')
                self.assertEqual(list(Path(root).iterdir()),[target])
