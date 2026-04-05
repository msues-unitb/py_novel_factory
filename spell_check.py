import requests

import config
from resource_handler import save_note, load_notes

API_URL = "https://api.languagetool.org/v2/check"


def check_spelling(sentences, remaining_spellcheck_chars, chapter):
    language="de-DE" if config.LOCALE == "DE" else "en-US"

    chunk = []
    chunk_len = 0

    for sentence in sentences:
        sentence_len = len(sentence) + 1

        if chunk_len + sentence_len > remaining_spellcheck_chars and chunk:
            remaining_spellcheck_chars = _process_spellcheck_chunk(chunk, language, remaining_spellcheck_chars, chapter)
            chunk = []
            chunk_len = 0

        chunk.append(sentence)
        chunk_len += sentence_len

    if chunk:
        remaining_spellcheck_chars = _process_spellcheck_chunk(chunk, language, remaining_spellcheck_chars, chapter)

    return remaining_spellcheck_chars


def _process_spellcheck_chunk(sentences, language, remaining_spellcheck_chars, chapter):
    text = "\n".join(sentences)

    response = requests.post(
        API_URL,
        data={
            "text": text,
            "language": language
        },
        timeout=10
    )

    try:    
        response.raise_for_status()
    except Exception:
        return 0
    
    data = response.json()

    remaining_spellcheck_chars = max(
        0, remaining_spellcheck_chars - len(text)
    )

    matches = data.get("matches", [])

    # build sentence offset map
    offsets = []
    pos = 0
    for s in sentences:
        offsets.append((pos, pos + len(s), s))
        pos += len(s) + 1

    for match in matches:
        offset = match["offset"]
        length = match["length"]
        message = match.get("message", "")
        replacements = [r["value"] for r in match.get("replacements", [])]

        # find the sentence containing the issue
        for start, end, sentence in offsets:
            if start <= offset < end:
                local_pos = offset - start
                error_text = sentence[local_pos:local_pos + length]

                category = (
                    match.get("rule", {})
                    .get("category", {})
                    .get("name", "issue")
                    .lower()
                )

                name = f"[spell check] {category}"

                description = (
                    f"Issue: {message}\n"
                    f"Text: '{error_text}'\n"
                    f"Sentence position: {local_pos}\n"
                )

                if replacements:
                    description += f"Suggestions: {', '.join(replacements[:5])}"

                add_note_from_spell_check(name, sentence, description, chapter)

                break

    return remaining_spellcheck_chars

def add_note_from_spell_check(name, sentence, description, chapter):
    note_type = "todo"

    note_data = {
        "type": note_type,
        "name": name,
        "chapter": chapter,
        "sentence": sentence,
        "archived": False,
        "done": False,
        "description": description
    }

    notes = load_notes("todo")
    for n in notes:
        if all([n[1][a] == note_data[a] for a in ["sentence", "chapter", "description"]]):
            return

    save_note(name, note_data)
