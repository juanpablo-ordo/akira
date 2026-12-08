import io
import threading
import unittest
from akira.assistant import slot, read_sse, InferenceError, runtime_state, configure_runtime


class InferenceCancellation(unittest.TestCase):
    def tearDown(self):
        self.assertEqual(runtime_state()["active"],0)
        self.assertEqual(runtime_state()["waiting"],0)
        configure_runtime()

    def test_cancelled_request_never_takes_slot(self):
        with self.assertRaises(InferenceError) as error:
            with slot(cancel=lambda:True):
                self.fail("Cancelled request admitted")
        self.assertEqual(error.exception.code,"STREAM_CANCELLED")

    def test_model_switch_removes_waiter(self):
        epoch=runtime_state()["epoch"]
        configure_runtime()
        with self.assertRaises(InferenceError) as error:
            with slot(expected_epoch=epoch):
                self.fail("Old model admitted")
        self.assertEqual(error.exception.code,"MODEL_CHANGED")

    def test_cancelled_queued_request_does_not_wait_for_running_model(self):
        entered=threading.Event();cancel=threading.Event();finished=threading.Event();errors=[]
        def waiter():
            entered.set()
            try:
                with slot(cancel=cancel.is_set):self.fail("Cancelled waiter admitted")
            except InferenceError as e:errors.append(e.code)
            finally:finished.set()
        with slot():
            thread=threading.Thread(target=waiter)
            thread.start();self.assertTrue(entered.wait(1));cancel.set()
            self.assertTrue(finished.wait(2),"Cancellation blocked behind active inference")
        thread.join(2)
        self.assertEqual(errors,["STREAM_CANCELLED"])

    def test_length_finish_is_not_success_even_with_done(self):
        raw=b'data: {"choices":[{"delta":{"content":"Partial"}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"length"}]}\n\ndata: [DONE]\n'
        with self.assertRaises(InferenceError) as error:read_sse(io.BytesIO(raw),lambda _:None)
        self.assertEqual(error.exception.code,"TRUNCATED_STREAM")

    def test_cancel_during_read_does_not_emit_stale_audio_text(self):
        cancelled=threading.Event();emitted=[]
        class Response:
            def readline(self,limit):
                cancelled.set()
                return b'data: {"choices":[{"delta":{"content":"Stale"}}]}\n'
        with self.assertRaises(InferenceError):read_sse(Response(),emitted.append,cancelled.is_set)
        self.assertEqual(emitted,[])

    def test_malformed_stream_shapes_are_classified(self):
        for payload in (b'[]',b'{"choices":[null]}',b'{"choices":[{"delta":[]}]}'):
            with self.assertRaises(InferenceError) as error:
                read_sse(io.BytesIO(b'data: '+payload+b'\n'),lambda _:None)
            self.assertEqual(error.exception.code,"INVALID_RESPONSE")
