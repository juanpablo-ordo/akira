"""Reproduce the editable AKIRA vector mark as a Windows multi-size icon."""
from pathlib import Path
from PIL import Image,ImageDraw


def main():
    image=Image.new('RGBA',(1024,1024));draw=ImageDraw.Draw(image)
    shapes=[('#22ddf4',[(7,87),(46,13),(56,31),(24,87),(20,82),(15,87)]),('#39bce8',[(55,31),(94,87),(76,87),(47,45)]),('#8cecff',[(33,74),(45,54),(55,54),(45,72),(62,87),(47,87),(40,78),(33,87),(23,87)])]
    for color,points in shapes:draw.polygon([(round(x*10.24),round(y*10.24)) for x,y in points],fill=color)
    root=Path(__file__).resolve().parents[1]/'akira'/'assets'
    image.resize((256,256),Image.Resampling.LANCZOS).save(root/'akira.ico',format='ICO',sizes=[(n,n) for n in (16,24,32,48,64,128,256)])


if __name__=='__main__':main()
