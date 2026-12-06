import unittest
from akira.channel import package_files
class Multi(unittest.TestCase):
    def test_package(self):
        main={"name":"AKIRA.exe","size":4,"sha256":"a"*64,"url":"https://example.org/a"}
        data={**main,"files":[main,{"name":"AKIRA-1.bin","size":8,"sha256":"b"*64,"url":"https://example.org/b"}]}
        self.assertEqual(package_files(data)[1],main)
        data["files"][1]["name"]="../AKIRA-1.bin"
        with self.assertRaises(ValueError):package_files(data)
