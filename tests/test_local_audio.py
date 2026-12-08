from array import array
from pathlib import Path
from unittest.mock import patch
import tempfile,threading,unittest
from akira.local_audio import SpeechWindow
from akira import whisper_local
from akira.voice import Voice


class SpeechWindowTests(unittest.TestCase):
    def test_silence_expires_without_recognition(self):
        window=SpeechWindow()
        for _ in range(141):window.feed(bytes(3200))
        self.assertTrue(window.done);self.assertFalse(window.voiced)
    def test_click_is_not_a_spoken_turn(self):
        window=SpeechWindow();window.feed(array('h',[10000]*160).tobytes());window.feed(bytes(32000))
        self.assertFalse(window.voiced);self.assertFalse(window.done)
    def test_speech_stops_after_trailing_silence(self):
        window=SpeechWindow();window.feed(array('h',[1000]*3200).tobytes())
        self.assertTrue(window.voiced);self.assertFalse(window.done)
        window.feed(bytes(32000));self.assertTrue(window.done);self.assertEqual(window.level,0.)
    def test_empty_input_does_not_extend_window(self):
        window=SpeechWindow();window.feed(b'');self.assertEqual(window.elapsed,0.)


class WhisperAdapterTests(unittest.TestCase):
    def test_invalid_language_is_rejected(self):
        with self.assertRaises(ValueError):whisper_local.transcribe(Path('no.wav'),'xx',threading.Event())
    def test_cancelled_request_never_spawns(self):
        cancel=threading.Event();cancel.set()
        with tempfile.TemporaryDirectory() as folder:
            paths=tuple(Path(folder)/n for n in ('whisper-cli.exe','model.bin'))
            for p in paths:p.touch()
            with patch.object(whisper_local.subprocess,'Popen') as spawn:
                self.assertEqual(whisper_local.transcribe(Path(folder)/'audio.wav','es-ES',cancel,paths),'');spawn.assert_not_called()
    def test_failed_decoder_is_reaped_and_temporary_output_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            paths=tuple(Path(folder)/n for n in ('whisper-cli.exe','model.bin'))
            for p in paths:p.touch()
            with patch.object(whisper_local.subprocess,'Popen') as spawn:
                spawn.return_value.poll.return_value=2;spawn.return_value.returncode=2
                with self.assertRaises(RuntimeError):whisper_local.transcribe(Path(folder)/'audio.wav','es-ES',threading.Event(),paths)
            self.assertFalse((Path(folder)/'recognized.log').exists())
    def test_native_stop_is_cooperative_even_without_process(self):
        voice=Voice();voice.stop();self.assertTrue(voice.cancel.is_set())
    def test_cancelled_call_cannot_restart_audio_after_stop(self):
        cancel=threading.Event();cancel.set();voice=Voice()
        with patch.object(voice,'_run') as run:
            self.assertEqual(voice.run('listen',{'language':'es-ES'},cancel=cancel),'');run.assert_not_called()
    def test_stop_before_queued_manual_audio_does_not_open_microphone(self):
        voice=Voice();token=voice.request_token();voice.stop()
        with patch.object(voice,'_run') as run,patch.object(whisper_local,'available') as available:
            self.assertEqual(voice.run('listen',{'language':'es-ES'},cancel=token),'');run.assert_not_called();available.assert_not_called()


if __name__=='__main__':unittest.main()
