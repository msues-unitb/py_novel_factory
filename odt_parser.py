import os
from odf.opendocument import load
from odf.text import P


def store_current(chapters, current_act, current_chapter, current_text):
    if current_act and current_chapter and current_text:
        chapters.append({
            "act": current_act,
            "title": current_chapter,
            "text": '\n'.join(current_text).strip()
        })

def extract_text(node):
    text = ''
    for child in node.childNodes:
        if child.nodeType == child.TEXT_NODE:
            text += child.data
        else:
            text += extract_text(child)
    return text.strip()

def extract_chapters_from_odt(odt_path):
    """
    Parses the .odt file and returns a list of chapters with their act and full text:
    [
        {
            "act": "I Unter vier Himmeln ein Trauerlied",
            "title": "Kapitel 1 - Trefang aus dem Norden",
            "text": "..."
        },
        ...
    ]
    Also includes special sections like "Erinnerungen" and "Erzählungen".
    """
    if not os.path.exists(odt_path):
        raise FileNotFoundError(f"ODT file not found: {odt_path}")

    doc = load(odt_path)
    paragraphs = doc.getElementsByType(P)

    chapters = []
    current_act = None
    current_chapter = None
    current_text = []
    context = None

    for i, para in enumerate(paragraphs):
        text = extract_text(para)
        if not text:
            continue
        if text == 'Appendix':
            break

        # New Act
        if (context == 'Text' or context is None) and text[:2].isupper() and text[0] in "IVX":
            store_current(chapters, current_act, current_chapter, current_text)
            current_act = None
            current_chapter = None
            context = 'Act'
            current_text = []
            continue
            
        if context == 'Act':
            current_act = text
            context = None
            continue
            
        if text in ["Prolog", "Epilog"]:
            context = 'Prolog/Epilog'
            current_act = text
            current_chapter = None
            chapter_title = text
            current_text = []
            continue

        if context == 'Prolog/Epilog':
            context = 'Text'
            current_chapter = f"{chapter_title} - {text}"
            continue

        # New Chapter 
        if text.startswith("Kapitel") or text.startswith("Erzählungen") or text.startswith("Erinnerungen"):
            store_current(chapters, current_act, current_chapter, current_text)

            context = 'Chapter'
            chapter_title = text
            continue
        
        if context == 'Chapter':
            current_chapter = f"{chapter_title} - {text}"
            current_text = []
            context = 'Text'
            continue

        if current_chapter:
            current_text.append(text)
            context = 'Text'
            continue

    # Append last chapter
    store_current(chapters, current_act, current_chapter, current_text)

    return chapters


def extract_full_text(odt_path, chapter_title):
    chapters = extract_chapters_from_odt(odt_path)
    for ch in chapters:
        if ch["title"] == chapter_title:
            return ch["text"]
    return ""


def word_count(text):
    return len(text.split())
