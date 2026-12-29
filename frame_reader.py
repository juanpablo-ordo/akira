"""Optional Windows OCR for the actual sampled frames. No desktop capture."""
import asyncio
from PIL import Image

def read(frames):
    from winrt.runtime import init_apartment,uninit_apartment,ApartmentType
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.graphics.imaging import SoftwareBitmap,BitmapPixelFormat
    async def extract():
        engine=OcrEngine.try_create_from_user_profile_languages()
        if not engine:return []
        results=[]
        for stamp,path in frames:
            with Image.open(path) as source:
                image=source.convert('RGBA')
                pixels=image.tobytes('raw','BGRA')
                bitmap=SoftwareBitmap.create_copy_from_buffer(pixels,BitmapPixelFormat.BGRA8,image.width,image.height)
            try:
                result=await engine.recognize_async(bitmap)
                text=' '.join(result.text.split())[:430]
                if text:results.append((stamp,text))
            finally:bitmap.close()
        return results
    init_apartment(ApartmentType.MULTI_THREADED)
    try:return asyncio.run(asyncio.wait_for(extract(),timeout=7))
    finally:uninit_apartment()
