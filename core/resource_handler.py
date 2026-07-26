import os
import json
from PySide6.QtGui import QPixmap
from pathlib import Path

EVENT_TIMELINE_FILE = None
TIMELINE_FILE = None
CHAPTER_DATA_FILE = None
GLOSSARY_FILE = None
CHARACTER_FILE = None
ACT_DATA_FILE = None
SUBPLOT_FILE = None
PROGRESS_FILE = None
QUOTES_FILE = None

NOTES_FOLDER = None
MAPS_FOLDER = None
CHARACTER_EVOLUTION_FOLDER = None
HEADSHOT_FOLDER = None

TIMELINE_UI_CONFIG_FILE = None

PROJECTS_FILE = "data/projects.json"
SETTINGS_FILE = "data/settings.json"


def _get_projects():
    try:
        with open(PROJECTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_projects(data):
    os.makedirs("data", exist_ok=True)
    with open(PROJECTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_projects():
    return _get_projects()


def save_project(key, name, odt_path):
    projects = _get_projects()
    projects[key] = {"name": name, "odt_path": odt_path}
    _save_projects(projects)


def delete_project(key):
    projects = _get_projects()
    projects.pop(key, None)
    _save_projects(projects)


def get_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(data):
    os.makedirs("data", exist_ok=True)
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def set_active_project(key):
    s = get_settings()
    s["active_project"] = key
    save_settings(s)


def get_odt_path(proj=None):
    from core.config import BASE_PROJ
    proj = proj or BASE_PROJ
    return _get_projects().get(proj, {}).get("odt_path", "")


def get_project_display_name(proj=None):
    from core.config import BASE_PROJ
    proj = proj or BASE_PROJ
    return _get_projects().get(proj, {}).get("name", proj)


def init(proj):
    global EVENT_TIMELINE_FILE, TIMELINE_FILE, TIMELINE_UI_CONFIG_FILE, CHAPTER_DATA_FILE, GLOSSARY_FILE
    global CHARACTER_FILE, ACT_DATA_FILE, SUBPLOT_FILE, PROGRESS_FILE, QUOTES_FILE
    global NOTES_FOLDER, MAPS_FOLDER, CHARACTER_EVOLUTION_FOLDER, HEADSHOT_FOLDER

    EVENT_TIMELINE_FILE = f"data/{proj}/event_timeline.json"
    TIMELINE_FILE = f"data/{proj}/timeline.json"
    TIMELINE_UI_CONFIG_FILE = f"data/{proj}/timeline_ui_config.json"
    CHAPTER_DATA_FILE = f"data/{proj}/chapter_data.json"
    GLOSSARY_FILE = f"data/{proj}/glossary.json"
    CHARACTER_FILE = f"data/{proj}/character_data.json"
    ACT_DATA_FILE = f"data/{proj}/act_data.json"
    SUBPLOT_FILE = f"data/{proj}/subplots.json"
    PROGRESS_FILE = f"data/{proj}/progress.json"
    QUOTES_FILE = f"data/{proj}/quotes.json"

    # Point the spell checker's cache at this project
    import core.spell_checker as _sc
    _sc.SPELL_CACHE_FILE = f"data/{proj}/spell_cache.json"

    NOTES_FOLDER = f"data/{proj}/notes"
    MAPS_FOLDER = f"data/{proj}/maps"
    CHARACTER_EVOLUTION_FOLDER = f"data/{proj}/character_evolution"
    HEADSHOT_FOLDER = f"data/{proj}/images"

    # Ensure JSON files exist with correct default structure
    for path, default in [
        (EVENT_TIMELINE_FILE, []),
        (CHAPTER_DATA_FILE, {}),
        (GLOSSARY_FILE, {}),
        (ACT_DATA_FILE, {}),
        (SUBPLOT_FILE, {}),
        (PROGRESS_FILE, {}),
        (QUOTES_FILE, {}),
        (_sc.SPELL_CACHE_FILE, {}),
    ]:
        p = Path(path)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(default, f, indent=2)

    for path, default in [
        (TIMELINE_FILE, {}),
        (CHARACTER_FILE, []),
    ]:
        p = Path(path)
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(default, f, indent=2)

    for path in [MAPS_FOLDER, CHARACTER_EVOLUTION_FOLDER, HEADSHOT_FOLDER]:
        Path(path).mkdir(parents=True, exist_ok=True)

    # Ensure notes folder exists
    Path(NOTES_FOLDER).mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

def load_events():
    try:
        with open(EVENT_TIMELINE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Support both list and dict format
            if isinstance(data, dict):
                return list(data.values())
            return data
    except Exception:
        return []


def load_event_names():
    return [e["name"] for e in load_events()]


def load_event(name):
    for e in load_events():
        if e.get("name") == name:
            return e
    return None


def save_event_timeline(events):
    with open(EVENT_TIMELINE_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=2)


def load_timeline_ui_config():
    try:
        with open(TIMELINE_UI_CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_timeline_ui_config(data):
    try:
        with open(TIMELINE_UI_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def add_event(event_data):
    events = load_events()
    events.append(event_data)
    save_event_timeline(events)


def delete_event(name):
    events = [e for e in load_events() if e.get("name") != name]
    save_event_timeline(events)


# ---------------------------------------------------------------------------
# Characters
# ---------------------------------------------------------------------------

def load_characters():
    try:
        with open(CHARACTER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Support legacy dict format (key → char_data)
        if isinstance(data, dict):
            return list(data.values())
        return data
    except Exception:
        return []


def load_character_names():
    try:
        return [c["name"] for c in load_characters()]
    except Exception:
        return []


def load_character(name):
    try:
        for c in load_characters():
            if name in [c.get("name"), c.get("full_name")]:
                return c
    except Exception:
        pass
    return None


def save_characters(char_list):
    with open(CHARACTER_FILE, "w", encoding="utf-8") as f:
        json.dump(char_list, f, indent=2)


def save_character(char_data):
    chars = load_characters()
    for i, c in enumerate(chars):
        if c.get("name") == char_data.get("name"):
            chars[i] = char_data
            save_characters(chars)
            return
    # New character
    chars.append(char_data)
    save_characters(chars)


def add_character(char_data):
    chars = load_characters()
    chars.append(char_data)
    save_characters(chars)


def delete_character(name):
    chars = [c for c in load_characters() if c.get("name") != name]
    save_characters(chars)


def load_character_changes(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        with open(os.path.join(CHARACTER_EVOLUTION_FOLDER, file_name), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_character_evolution(file_name, data):
    file_name = file_name.replace(".json", "") + ".json"
    path = os.path.join(CHARACTER_EVOLUTION_FOLDER, file_name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_headshot(file_name):
    try:
        return QPixmap(os.path.join(HEADSHOT_FOLDER, file_name))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Chapters
# ---------------------------------------------------------------------------

def load_chapters():
    try:
        with open(CHAPTER_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_chapter(chapter_name, chapter_data):
    data = load_chapters()
    data[chapter_name] = chapter_data
    with open(CHAPTER_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


# ---------------------------------------------------------------------------
# Act Data
# ---------------------------------------------------------------------------

def load_act_data():
    try:
        with open(ACT_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_act(act_name):
    return load_act_data().get(act_name, {})


def save_act(act_name, act_data):
    data = load_act_data()
    data[act_name] = act_data
    with open(ACT_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


# ---------------------------------------------------------------------------
# Subplots
# ---------------------------------------------------------------------------

def load_subplots():
    try:
        with open(SUBPLOT_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_subplot(name):
    return load_subplots().get(name)


def save_subplot(name, data):
    subplots = load_subplots()
    subplots[name] = data
    with open(SUBPLOT_FILE, "w", encoding="utf-8") as f:
        json.dump(subplots, f, indent=4)


def delete_subplot(name):
    subplots = load_subplots()
    subplots.pop(name, None)
    with open(SUBPLOT_FILE, "w", encoding="utf-8") as f:
        json.dump(subplots, f, indent=4)


# ---------------------------------------------------------------------------
# Progress
# ---------------------------------------------------------------------------

def load_progress():
    try:
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_chapter_progress(chapter_name):
    return load_progress().get(chapter_name, {
        "draft_pct": 0,
        "final_pct": 0,
        "spell_checked_sentences": []
    })


def save_chapter_progress(chapter_name, data):
    progress = load_progress()
    progress[chapter_name] = data
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, indent=4)


def toggle_sentence_spell_checked(chapter_name, sentence):
    progress = load_chapter_progress(chapter_name)
    checked = set(progress.get("spell_checked_sentences", []))
    if sentence in checked:
        checked.discard(sentence)
    else:
        checked.add(sentence)
    progress["spell_checked_sentences"] = list(checked)
    save_chapter_progress(chapter_name, progress)


# ---------------------------------------------------------------------------
# Quotes
# ---------------------------------------------------------------------------

def load_quotes():
    try:
        with open(QUOTES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_chapter_quotes(chapter_name):
    return load_quotes().get(chapter_name, {})


def save_quote(chapter_name, sentence, quote_text, character):
    quotes = load_quotes()
    chapter_quotes = quotes.get(chapter_name, {})
    chapter_quotes[sentence] = {
        "quote_text": quote_text,
        "character": character,
    }
    quotes[chapter_name] = chapter_quotes
    with open(QUOTES_FILE, "w", encoding="utf-8") as f:
        json.dump(quotes, f, indent=4)


def delete_quote(chapter_name, sentence):
    quotes = load_quotes()
    chapter_quotes = quotes.get(chapter_name, {})
    chapter_quotes.pop(sentence, None)
    quotes[chapter_name] = chapter_quotes
    with open(QUOTES_FILE, "w", encoding="utf-8") as f:
        json.dump(quotes, f, indent=4)


# ---------------------------------------------------------------------------
# Maps
# ---------------------------------------------------------------------------

def load_map(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        with open(os.path.join(MAPS_FOLDER, file_name), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def load_maps():
    return [load_map(m) for m in load_map_names()]


def map_exists(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    return os.path.exists(os.path.join(MAPS_FOLDER, file_name))


def save_map(file_name, data):
    file_name = file_name.replace(".json", "") + ".json"
    with open(os.path.join(MAPS_FOLDER, file_name), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def load_map_names():
    if not os.path.exists(MAPS_FOLDER):
        return []
    return [m.replace(".json", "") for m in os.listdir(MAPS_FOLDER) if m.endswith(".json")]


def load_location_names():
    locations = set()
    for m in load_maps():
        if m:
            for loc in m.get("polygons", []):
                locations.add(loc["name"])
    return sorted(list(locations))


def find_locations_for_name(location):
    locations = []
    for m in load_maps():
        if m:
            for loc in m.get("polygons", []):
                if loc["name"] == location:
                    locations.append([m["name"], loc["name"]])
    return locations


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

def load_note(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        with open(os.path.join(NOTES_FOLDER, file_name), "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def load_notes(type=None):
    notes = []
    if not os.path.exists(NOTES_FOLDER):
        return notes
    for n in os.listdir(NOTES_FOLDER):
        if not n.endswith(".json"):
            continue
        path = os.path.join(NOTES_FOLDER, n)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            continue
        if not type or data.get("type") == type:
            notes.append((n, data))
    return notes


def save_note(file_name, data):
    file_name = file_name.replace(".json", "") + ".json"
    path = os.path.join(NOTES_FOLDER, file_name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def note_exists(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    return os.path.exists(os.path.join(NOTES_FOLDER, file_name))


def delete_note(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        os.remove(os.path.join(NOTES_FOLDER, file_name))
    except Exception:
        pass


def count_todos_for_chapter(chapter_name):
    """Returns (done, total) todo counts for a chapter."""
    todos = load_notes(type="todo")
    chapter_todos = [(f, d) for f, d in todos if d.get("chapter") == chapter_name]
    total = len(chapter_todos)
    done = sum(1 for _, d in chapter_todos if d.get("done", False))
    return done, total


# ---------------------------------------------------------------------------
# Glossary
# ---------------------------------------------------------------------------

def load_glossary():
    try:
        with open(GLOSSARY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_glossary_entry(name):
    return load_glossary().get(name)


def save_glossary(data):
    os.makedirs(os.path.dirname(GLOSSARY_FILE), exist_ok=True)
    with open(GLOSSARY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def load_glossary_tags():
    data = load_glossary()
    tags = set()
    for d in data.values():
        for t in d.get("tags", []):
            tags.add(t)
    return list(tags)


def find_glossary_mentions(term_or_alias, odt_path):
    """
    Scans all chapters for occurrences of term or alias.
    Returns list of {chapter, sentence, excerpt} dicts.
    """
    from core.odt_parser import extract_chapters_from_odt
    mentions = []
    if not odt_path or not os.path.exists(odt_path):
        return mentions
    chapters = extract_chapters_from_odt(odt_path)
    search = term_or_alias.lower()
    for ch in chapters:
        text = ch.get("text", "")
        sentences = _split_sentences_simple(text)
        for sentence in sentences:
            if search in sentence.lower():
                mentions.append({
                    "chapter": ch["title"],
                    "sentence": sentence.strip(),
                })
    return mentions


def _split_sentences_simple(text):
    """Simple sentence splitter for mention scanning."""
    import re
    parts = re.split(r'(?<=[.!?…])\s+', text)
    return [p.strip() for p in parts if p.strip()]


# ---------------------------------------------------------------------------
# Timeline
# ---------------------------------------------------------------------------

def filter_inherited(inherited, base=None, sentence=None, remove=False):
    result = []
    for i in inherited:
        if base and i.get("base") != base:
            if remove:
                result.append(i)
            continue
        if sentence and i.get("sentence") != sentence:
            if remove:
                result.append(i)
            continue
        if not remove:
            result.append(i)
    return result


def load_timeline(chapter=None):
    try:
        with open(TIMELINE_FILE, "r", encoding="utf-8") as f:
            timeline = json.load(f)
        if chapter:
            data = timeline.get(chapter, {})
            # Old format stored list per chapter — return empty dict so callers are safe
            if isinstance(data, list):
                return {}
            return data
        return timeline
    except Exception:
        return {}


def update_inherited(chapter_sentences, chapter_data):
    inherited = []
    index_map = {}

    for s, d in chapter_data.get("direct", {}).items():
        if s in chapter_sentences:
            index_map[chapter_sentences.index(s)] = {"date": d}

    indices = list(index_map.keys())
    for i, start in enumerate(indices):
        end = indices[i + 1] if i + 1 < len(indices) else len(chapter_sentences)
        index_map[start]["range"] = range(start + 1, end)

    for i in index_map.keys():
        d = index_map[i]["date"]
        base = chapter_sentences[i]
        for n_i in index_map[i]["range"]:
            inherited.append({"base": base, "sentence": chapter_sentences[n_i], "date": d})

    return inherited


def update_timeline(chapter, sentence, date, chapter_sentences):
    timeline = load_timeline()
    chapter_data = timeline.get(chapter, {})
    if not date:
        if chapter_data.get("direct", {}).get(sentence):
            chapter_data["direct"].pop(sentence, None)
    else:
        chapter_data["direct"] = chapter_data.get("direct", {})
        chapter_data["direct"][sentence] = date

    chapter_data["inherited"] = update_inherited(chapter_sentences, chapter_data)
    timeline[chapter] = chapter_data

    with open(TIMELINE_FILE, "w", encoding="utf-8") as f:
        json.dump(timeline, f, indent=4)


# ---------------------------------------------------------------------------
# Item Linking (bracket references)
# ---------------------------------------------------------------------------

def find_item_for_linked_phrase(phrase, jump=False):
    phrase = phrase.replace("[", "").replace("]", "").strip()

    character = load_character(phrase)
    if character:
        if not jump:
            return "character", character
        return None

    locations = find_locations_for_name(phrase)
    if locations:
        location = locations[0]
        if not jump:
            return "location", location
        else:
            from ui.map_editor_window import MapEditor
            map_data = load_map(location[0])
            editor = MapEditor(map_data=map_data, editing_existing=True)
            editor.show()
            i = editor.location_selector.findText(location[1])
            editor.location_selector.setCurrentIndex(i)
            editor.on_location_selected(i)
            return None

    event = load_event(phrase)
    if event:
        if not jump:
            return "event", event
        else:
            from ui.event_window import TimelineWindow
            editor = TimelineWindow()
            editor.show()
            editor.show_event_details(event)
            return None

    glossary = load_glossary_entry(phrase)
    if glossary:
        if not jump:
            return "glossary", glossary
        else:
            from ui.glossary_window import GlossaryWindow
            editor = GlossaryWindow()
            editor.show()
            editor.display_entry(phrase)
            return None

    return None


def scan_text_for_entities(text):
    """
    Scan free text for known entity names (glossary terms, characters,
    locations, events) without requiring any bracket markup.
    Returns list of {phrase, type, data} dicts for every match found,
    deduplicating by (phrase, type).
    """
    if not text:
        return []
    text_lower = text.lower()
    seen = set()
    results = []

    for name in load_character_names():
        if name.lower() in text_lower:
            key = ("character", name)
            if key not in seen:
                seen.add(key)
                results.append({"phrase": name, "type": "character", "data": name})

    for name in load_location_names():
        if name.lower() in text_lower:
            key = ("location", name)
            if key not in seen:
                seen.add(key)
                results.append({"phrase": name, "type": "location", "data": name})

    for name in load_event_names():
        if name.lower() in text_lower:
            key = ("event", name)
            if key not in seen:
                seen.add(key)
                results.append({"phrase": name, "type": "event", "data": name})

    glossary = load_glossary()
    for term, entry in glossary.items():
        if term.lower() in text_lower:
            key = ("glossary", term)
            if key not in seen:
                seen.add(key)
                results.append({"phrase": term, "type": "glossary", "data": entry})
        for alias in entry.get("aliases", []):
            if alias.lower() in text_lower:
                key = ("glossary", term)
                if key not in seen:
                    seen.add(key)
                    results.append({"phrase": alias, "type": "glossary", "data": entry})

    return results


def resolve_bracket_references(text):
    """Kept for backward compat; delegates to scan_text_for_entities."""
    return scan_text_for_entities(text)


def _fuzzy_candidates(phrase):
    """Find approximate matches for a phrase across all entity types."""
    phrase_lower = phrase.lower()
    candidates = []

    for name in load_character_names():
        if phrase_lower in name.lower() or name.lower() in phrase_lower:
            candidates.append(("character", name))

    for name in load_location_names():
        if phrase_lower in name.lower() or name.lower() in phrase_lower:
            candidates.append(("location", name))

    for name in load_event_names():
        if phrase_lower in name.lower() or name.lower() in phrase_lower:
            candidates.append(("event", name))

    glossary = load_glossary()
    for term, entry in glossary.items():
        if phrase_lower in term.lower() or term.lower() in phrase_lower:
            candidates.append(("glossary", term))
        for alias in entry.get("aliases", []):
            if phrase_lower in alias.lower() or alias.lower() in phrase_lower:
                candidates.append(("glossary", term))
                break

    return candidates
