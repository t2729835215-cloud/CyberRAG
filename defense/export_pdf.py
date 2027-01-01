"""Optional PDF export with Windows PowerPoint + pywin32. Only close our own presentation."""
from pathlib import Path
from win32com.client import Dispatch

root=Path(__file__).resolve().parent
source=root/'CyberRAG-V12.pptx'
app=Dispatch('PowerPoint.Application')
if any(Path(p.FullName)==source for p in app.Presentations):
    raise RuntimeError('Close the deck before exporting.')
deck=app.Presentations.Open(str(source),True,False,False)
try:
    assert deck.Slides.Count==10
    for slide in deck.Slides:
        for shape in slide.Shapes:
            if shape.HasTextFrame and shape.TextFrame.HasText:
                tr=shape.TextFrame.TextRange
                if tr.BoundWidth>shape.Width+3 or tr.BoundHeight>shape.Height+3:
                    print('Review',slide.SlideIndex,tr.Text[:36],round(tr.BoundWidth),round(shape.Width))
    deck.SaveAs(str(source.with_suffix('.pdf')),32)
    print('PowerPoint PDF export OK',deck.Slides.Count)
finally:
    deck.Close()
