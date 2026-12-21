"""Optional: regenerate the bundled fictional PDFs with reportlab."""
from pathlib import Path
from textwrap import wrap
from reportlab.pdfgen.canvas import Canvas

HERE=Path(__file__).resolve().parent
examples={
 "Aster Field Handbook.pdf":[("Getting started",["Aster Research Station is fictional. Visitors check in at the south entrance."]),
 ("Instrument upkeep",["Inspect the weather mast every 14 days.","Record mast inspection results in the station maintenance register.","Replace worn cable ties before returning the mast to service."]),
 ("Reporting",["Each inspection report includes the site code, the instrument serial number, the inspection date, and any corrective action.","Archive approved reports at the end of each month."])],
 "Night Operations Guide.pdf":[("Shift handover",["The incoming operator checks the battery status and acknowledges open incidents.","Use the handover log to record unresolved incidents before leaving."]),
 ("Radio checks",["Test the reserve radio once per week.","Keep a working radio at the reception desk after dusk."])]
}
for name, pages in examples.items():
    c=Canvas(str(HERE/name),invariant=True)
    c.setTitle(name[:-4])
    for title, paragraphs in pages:
        c.setFont("Helvetica-Bold",18); c.drawString(54,765,title)
        y=726
        for p in paragraphs:
            c.setFont("Helvetica",11)
            for line in wrap(p,78):
                c.drawString(54,y,line);y-=16
            y-=12
        c.showPage()
    c.save()
