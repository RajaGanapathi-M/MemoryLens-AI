from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage, PageBreak, Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy.orm import Session

from app.models import Album, Media


def generate_pdf(db: Session, album: Album, output_path: str) -> str:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [Paragraph(album.title, styles["Title"]), Spacer(1, 18)]
    if album.description:
        story.append(Paragraph(album.description, styles["BodyText"]))
        story.append(Spacer(1, 18))
    media = db.query(Media).filter(Media.album_id == album.id).all()
    for item in media:
        story.append(Paragraph(item.filename, styles["Heading2"]))
        timestamp = item.original_timestamp or item.estimated_timestamp
        story.append(Paragraph(f"Date: {timestamp or 'Unknown'} | Confidence: {item.confidence}/100", styles["BodyText"]))
        if item.caption:
            story.append(Paragraph(item.caption, styles["Italic"]))
        if item.local_path and Path(item.local_path).exists():
            try:
                story.append(RLImage(item.local_path, width=350, height=230, preserveAspectRatio=True))
            except Exception:
                pass
        story.append(PageBreak())
    doc.build(story)
    return output_path
