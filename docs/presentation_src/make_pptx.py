"""Rebuild the presentation files from print.html.

1. PDF : msedge --headless=new --no-pdf-header-footer --print-to-pdf=docs/Presentation_Smart_Parking.pdf docs/presentation_src/print.html
2. PPTX: python docs/presentation_src/make_pptx.py   (one picture per slide; needs pymupdf and python-pptx)
"""
import io
import pymupdf
from pptx import Presentation
from pptx.util import Emu

pdf = pymupdf.open("docs/Presentation_Smart_Parking.pdf")
deck = Presentation()
deck.slide_width, deck.slide_height = Emu(12192000), Emu(6858000)
for page in pdf:
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    png = page.get_pixmap(dpi=144).tobytes("png")
    slide.shapes.add_picture(io.BytesIO(png), 0, 0, deck.slide_width, deck.slide_height)
deck.save("docs/Presentation_Smart_Parking.pptx")
