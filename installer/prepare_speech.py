"""Package the default offline speech models and their upstream notices."""
import argparse
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download
from qa_spoken_rev20 import get_voice, VOICE_REVISION

def prepare(root, cache):
    voice = Path(get_voice(cache)['model'])
    folder = root / 'voices'
    folder.mkdir(exist_ok=True)
    for source in (voice,voice.with_suffix('.onnx.json')):
        shutil.copy2(source,folder/source.name)
    card=hf_hub_download('rhasspy/piper-voices','es/es_ES/davefx/medium/MODEL_CARD',revision=VOICE_REVISION)
    shutil.copy2(card,folder/'DaveFX-MODEL_CARD.txt')
    target=root/'speech_models'/'tiny'
    target.mkdir(parents=True,exist_ok=True)
    for filename in ('config.json','tokenizer.json','model.bin','vocabulary.txt','README.md'):
        source=hf_hub_download('Systran/faster-whisper-tiny',filename,revision='d90ca5fe260221311c53c58e660288d3deb8d356')
        shutil.copy2(source,target/filename)
    from faster_whisper import WhisperModel
    WhisperModel(str(target),device='cpu',compute_type='int8',local_files_only=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--cache',type=Path,required=True)
    args=parser.parse_args()
    prepare(args.root,args.cache)
