"""Compile the application's own prism vector as a multi-resolution Windows icon."""
import argparse
from pathlib import Path
import struct

from playwright.sync_api import sync_playwright

def compile_icon(path):
    svg=(Path(__file__).resolve().parents[1]/"src/static/il-prism.svg").read_text(encoding="utf-8")
    sizes=[16,24,32,48,64,128,256]
    blobs=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        for n in sizes:
            page=browser.new_page(viewport={"width":n,"height":n})
            page.set_content("<style>*{margin:0}svg{display:block;width:100%}</style>"+svg)
            blobs.append(page.screenshot(omit_background=True))
            page.close()
        browser.close()
    offset=6+16*len(sizes)
    head=struct.pack("<HHH",0,1,len(sizes))
    for size,b in zip(sizes,blobs):
        head+=struct.pack("<4B2H2I",size%256,size%256,0,0,1,32,len(b),offset)
        offset+=len(b)
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open("xb") as f:
        f.write(head+b"".join(blobs))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    compile_icon(p.parse_args().out)
