"""Download pinned upstream model/runtime artifacts during Windows build."""
from pathlib import Path
import hashlib, urllib.request, zipfile, shutil, tempfile, os
ROOT=Path("dist/AKIRA/components")
GGUF="qwen2.5-1.5b-instruct-q4_k_m.gguf"
REPO="https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/"
GEMMA="gemma-4-E2B-it-Q4_K_M.gguf"
GEMMA_SHA="740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8"
GEMMA_URLS=["https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/0314792d7f1f7e229411f620751375812bb9faf2/"+GEMMA,"https://huggingface.co/pingappslab/gemma-4-E2B-it-GGUF/resolve/main/"+GEMMA]
TAG="b10896"
BASE="https://github.com/ggml-org/llama.cpp/releases/download/"+TAG+"/"
ASSETS={
"cpu":("llama-b10896-bin-win-cpu-x64.zip","76ea475e53aba41dd280f84f759706bf2d8822700220edc1d0c6ae145ecf0daf"),
"vulkan":("llama-b10896-bin-win-vulkan-x64.zip","0ca7f1ae2edd1d4a822789f70148a167a02de393005a8f034a76c799592de92d"),
}
def get(url,path,sha,max_size):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    def verified(candidate):
        if not candidate.is_file() or candidate.stat().st_size>max_size:return False
        with candidate.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()==sha
    if verified(path):return "verified-local"
    cache_root=os.environ.get("AKIRA_COMPONENT_CACHE")
    cached=Path(cache_root)/sha if cache_root else None
    if cached is not None and verified(cached):
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:staged=Path(out.name)
        try:shutil.copyfile(cached,staged);os.replace(staged,path)
        finally:staged.unlink(missing_ok=True)
        return "verified-cache"
    h=hashlib.sha256();n=0
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as out:staged=Path(out.name)
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"AKIRA-build"}),timeout=120) as r,staged.open("wb") as f:
            while b:=r.read(1024*1024):
                n+=len(b)
                if n>max_size:raise RuntimeError("Artifact too large")
                h.update(b);f.write(b)
        if h.hexdigest()!=sha:raise RuntimeError("Digest mismatch: "+str(path))
        os.replace(staged,path)
    finally:staged.unlink(missing_ok=True)
    if cached is not None:
        cached.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=cached.parent,delete=False) as out:staged=Path(out.name)
        try:shutil.copyfile(path,staged);os.replace(staged,cached)
        finally:staged.unlink(missing_ok=True)
    return "downloaded"
def unpack(z,d):
    d.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(z) as f:
        for entry in f.infolist():
            target=(d/entry.filename).resolve()
            if not target.is_relative_to(d.resolve()):raise RuntimeError("Unsafe archive path")
            if entry.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with f.open(entry) as a,target.open("wb") as b:shutil.copyfileobj(a,b)
def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    get(REPO+GGUF,ROOT/GGUF,"6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",1500_000_000)
    for url in GEMMA_URLS:
        try:
            get(url,ROOT/GEMMA,GEMMA_SHA,3200_000_000)
            if (ROOT/GEMMA).stat().st_size!=3106738272:raise RuntimeError("Gemma size mismatch")
            break
        except Exception as e:
            (ROOT/GEMMA).unlink(missing_ok=True)
            print("Gemma source failed: "+type(e).__name__,flush=True)
    else:raise RuntimeError("No verified Gemma model available")
    for mode,(name,sha) in ASSETS.items():
        z=ROOT/name;get(BASE+name,z,sha,500_000_000);unpack(z,ROOT/mode);z.unlink()
        if not list((ROOT/mode).rglob("llama-server.exe")):raise RuntimeError("Missing server")
    # Include upstream licensing notices; missing licensing metadata blocks the build.
    for name,url in (("QWEN_LICENSE","https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/resolve/main/LICENSE"),("LLAMA_LICENSE","https://raw.githubusercontent.com/ggml-org/llama.cpp/b10896/LICENSE"),("GEMMA_APACHE_LICENSE","https://www.apache.org/licenses/LICENSE-2.0.txt")):
        with urllib.request.urlopen(url,timeout=30) as r:
            body=r.read(100001)
        if not body or len(body)>100000:raise RuntimeError("License unavailable: "+name)
        (ROOT/name).write_bytes(body)
    # Preserve original notices; source links for independently distributed components.
    (ROOT/"THIRD_PARTY.txt").write_text("Qwen2.5-1.5B-Instruct-GGUF: https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF\nllama.cpp b10896 MIT: https://github.com/ggml-org/llama.cpp/tree/b10896\nGemma 4 E2B IT: Google DeepMind, Apache-2.0; quantized by Unsloth; pinned GGUF SHA256 740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8. See https://huggingface.co/google/gemma-4-E2B-it and https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF.\\nSHA256 from Hugging Face file metadata and GitHub attestation 46612806.\n",encoding="utf-8")
if __name__=="__main__":main()

