"""Create the PageTrace case-study PDF from verified browser screenshots."""
from pathlib import Path
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"PageTrace-Project-Case-Study.pdf"
W,H=595,842
c=Canvas(str(OUT),pagesize=(W,H))
c.setTitle("PageTrace | PDF Evidence Desk")
c.setAuthor("Revian Thomas Samy")
c.setSubject("Independent portfolio recreation of a CY Tech PDF question-answering study")
INK="#1c3030"; MUTED="#425656"; GREEN="#246040"; BG="#f4f7ed"; LINE="#c9d6c9"

def color(s): c.setFillColor(HexColor(s))
def text(x,y,s,sz=10,bold=False,fill=INK):
    color(fill);c.setFont("Helvetica-Bold" if bold else "Helvetica",sz);c.drawString(x,y,s)
def wrap(x,y,s,width=505,sz=11,leading=16,fill=MUTED):
    font="Helvetica"; words=s.split(); line=""
    for word in words:
        test=(line+" "+word).strip()
        if line and c.stringWidth(test,font,sz)>width:
            text(x,y,line,sz,fill=fill);y-=leading;line=word
        else: line=test
    if line: text(x,y,line,sz,fill=fill);y-=leading
    return y
def backdrop(k,label):
    color(BG);c.rect(0,0,W,H,fill=1,stroke=0)
    text(42,801,"PAGETRACE / PROJECT CASE STUDY",10,True,GREEN)
    text(42,29,"REVIAN THOMAS SAMY  /  PDF EVIDENCE DESK",8,True,GREEN)
    text(487,29,f"{k:02d} / 02",8,True,GREEN)
    c.setStrokeColor(HexColor(LINE));c.line(42,785,553,785);c.line(42,44,553,44)
    text(42,763,label,9,True,GREEN)
def photo(name,top, caption):
    im=ImageReader(str(ROOT/"docs"/name));w,h=im.getSize()
    aw=511; ah=h*aw/w
    c.drawImage(im,42,top-ah,width=aw,height=ah,mask="auto")
    return wrap(42,top-ah-15,caption,sz=9,leading=13)-8

backdrop(1,"01 / THE PROJECT")
text(42,704,"PageTrace",58,True)
text(44,669,"Find the answer. See the page.",24,False,GREEN)
wrap(44,632,"PageTrace is a new portfolio recreation of my PDF-question-answering study at CY Tech. This edition was built separately with fictional documents and does not include internship code, documents, or presentation material.")
y=photo("pagetrace-evidence.png",568,"01   In the fictional Aster handbook, the answer quotes the 14-day weather mast inspection interval and points directly to PDF page 2.")
text(42,y-6,"WHY IT EXISTS",10,True,GREEN)
wrap(42,y-26,"PDF search can show scattered matches without explaining which page supports an answer. PageTrace puts the extracted passage next to the original page number, so a reader can check it before relying on it.")
c.showPage()
backdrop(2,"02 / WORKFLOW AND VERIFICATION")
text(42,721,"From PDF to evidence",37,True)
y=photo("pagetrace-source.png",698,"02   Selecting the citation opens all text extracted from that specific page, so the reader can check the answer in context.")
for tag,desc in [
("UPLOAD","Use a fictional sample or upload a trusted text PDF. PageTrace validates the format and preserves original page numbers, including blanks."),
("RETRIEVE","The local search ranks sentences by literal question-term coverage and shows up to three distinct source pages. It does not use a language model."),
("RUN & TEST","Install requirements, run python server.py, and open 127.0.0.1:8047. Ten Python tests passed; a Chromium run covered upload, citation, no-match, and phone layout."),
("LIMITS","Uploads stay in memory until restart. Image-only and password-protected PDFs are unsupported. Exact-term search can miss synonyms; this is not a hosted app.")
]:
    text(42,y,tag,9,True,GREEN); y=wrap(134,y,desc,width=419,sz=9.5,leading=13)-8
c.showPage();c.save()
print(OUT)
