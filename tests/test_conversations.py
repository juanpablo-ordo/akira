import unittest,tempfile
from akira.conversations import Conversations
class ConversationsTest(unittest.TestCase):
    def test_reset_invalidates_old_replies(self):
        with tempfile.TemporaryDirectory() as d:
            c=Conversations(d);old=c.id;c.append(old,"q","a");self.assertEqual(Conversations(d).turns,[("user","q"),("assistant","a")])
            c.reset();self.assertFalse(c.append(old,"old","late"));self.assertEqual(Conversations(d).turns,[])
if __name__=="__main__":unittest.main()
