import os
import json
from PySide6.QtGui import QPixmap
from pathlib import Path

EVENT_TIMELINE_FILE = None
TIMELINE_FILE = None
CHAPTER_DATA_FILE = None
GLOSSARY_FILE = None
CHARACTER_FILE = None

NOTES_FOLDER = None
MAPS_FOLDER = None
CHARACTER_EVOLUTION_FOLDER = None
HEADSHOT_FOLDER = None

def init(proj):
    global EVENT_TIMELINE_FILE,TIMELINE_FILE,CHAPTER_DATA_FILE,GLOSSARY_FILE,CHARACTER_FILE,NOTES_FOLDER,MAPS_FOLDER,CHARACTER_EVOLUTION_FOLDER,HEADSHOT_FOLDER
    EVENT_TIMELINE_FILE = f"data/{proj}/event_timeline.json"
    TIMELINE_FILE = f"data/{proj}/timeline.json"
    CHAPTER_DATA_FILE = f"data/{proj}/chapter_data.json"
    GLOSSARY_FILE = f"data/{proj}/glossary.json"
    CHARACTER_FILE = f"data/{proj}/character_data.json"

    NOTES_FOLDER = f"data/{proj}/notes"
    MAPS_FOLDER = f"data/{proj}/maps"
    CHARACTER_EVOLUTION_FOLDER = f"data/{proj}/character_evolution"
    HEADSHOT_FOLDER = f"data/{proj}/images"

    for path in [EVENT_TIMELINE_FILE, CHARACTER_FILE]:
        p = Path(path)
        if not p.exists():
            with open(p, "w", encoding="utf-8") as f:
                json.dump({}, f, indent=2)

    for path in [TIMELINE_FILE, CHAPTER_DATA_FILE, GLOSSARY_FILE]:
        p = Path(path)
        if not p.exists():
            with open(p, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)

    for path in [MAPS_FOLDER, CHARACTER_EVOLUTION_FOLDER, HEADSHOT_FOLDER]:
        p = Path(path)
        if not p.exists():
            p.mkdir(parents=True, exist_ok=True)
        

# Events

def load_events():
    try:
        with open(EVENT_TIMELINE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []
    
def load_event_names():
    return [e["name"] for e in load_events()]
    
def load_event(name):
    return load_events().get(name)

def save_event_timeline(events):
    print("save_event_timeline", events)
    with open(EVENT_TIMELINE_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=2)

# Characters

def load_character_names():
    try:
        with open(CHARACTER_FILE, "r", encoding="utf-8") as f:
            return [c["name"] for c in json.load(f)]
    except:
        return []
    
def load_character(name):
    try:
        with open(CHARACTER_FILE, "r", encoding="utf-8") as f:
            for c in json.load(f):
                if name in [c["name"], c["full_name"]]:
                    return c
    except:
        return None
    
def load_character_changes(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        with open(os.path.join(CHARACTER_EVOLUTION_FOLDER, file_name), "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return None
    
def load_headshot(file_name):
    try:
        return QPixmap(os.path.join(HEADSHOT_FOLDER, file_name))
    except:
        return None

# Chapters

def load_chapters():
    try:
        with open(CHAPTER_DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_chapter(chapter_name, chapter_data):
    data = load_chapters()
    data[chapter_name] = chapter_data
    with open(CHAPTER_DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

# Maps

def load_map(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        with open(os.path.join(MAPS_FOLDER, file_name), "r") as f:
            return json.load(f)
    except:
        return None

def load_maps():
    return [load_map(m) for m in load_map_names()]

def map_exists(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    return os.path.exists(os.path.join(MAPS_FOLDER, file_name))

def save_map(file_name, data):
    file_name = file_name.replace(".json", "") + ".json"
    with open(os.path.join(MAPS_FOLDER, file_name), "w") as f:
        json.dump(data, f, indent=4)

def load_map_names():
    return [m.replace(".json", "") for m in os.listdir(MAPS_FOLDER)]

def load_location_names():
    locations = set()
    maps = load_maps()
    for m in maps:
        for l in m["polygons"]:
            locations.add(l["name"])
    return sorted(list(locations))

def find_locations_for_name(location):
    locations = []
    maps = load_maps()
    for m in maps:
        for l in m["polygons"]:
            if l["name"] == location:
                locations.append([m["name"], l["name"]])
    return locations

# Notes

def load_note(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        with open(os.path.join(NOTES_FOLDER, file_name), "r") as f:
            return json.load(f)
    except:
        return None

def load_notes(type=None):
    notes = []
    for n in os.listdir(NOTES_FOLDER):
        path = os.path.join(NOTES_FOLDER, n)
        with open(path, "r") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError:
                continue

        if not type or data.get("type") == type:
            notes.append((n, data))

    return notes

def save_note(file_name, data):
    file_name = file_name.replace(".json", "") + ".json"
    path = os.path.join(NOTES_FOLDER, file_name)
    with open(path, "w") as f:
        json.dump(data, f, indent=4)

def note_exists(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    return os.path.exists(os.path.join(NOTES_FOLDER, file_name))

def delete_note(file_name):
    file_name = file_name.replace(".json", "") + ".json"
    try:
        os.remove(os.path.join(NOTES_FOLDER, file_name))
    except:
        pass
    
# Glossary

def load_glossary():   
    try:
        with open(GLOSSARY_FILE, 'r') as f:
            return json.load(f)
    except:
        return {}
    
def load_glossary_entry(name):
    return load_glossary().get(name)
    
def save_glossary(data): 
    os.makedirs(os.path.dirname(GLOSSARY_FILE), exist_ok=True)
    with open(GLOSSARY_FILE, 'w') as f:
        json.dump(data, f, indent=4)

def load_glossary_tags():   
    data = load_glossary()
    tags = set()
    
    for d in data.values():
        for t in d.get("tags", []):
            tags.add(t)

    return list(tags)

# Timeline

'''
{
    "chapter": {
        "direct": {
            "sentence": "date"
        },
        "inherited": [
            {"base", "sentence", "date"}
        ] 
    }
}
'''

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
        with open(TIMELINE_FILE, "r") as f:
            timeline = json.load(f)
        if chapter:
            return timeline.get(chapter, {})
        return timeline
    except:
        return {}
    
def update_inherited(chapter_sentences, chapter_data):
    inherited = []
    index_map = {}
    
    for s,d in chapter_data.get("direct", {}).items():
        index_map[chapter_sentences.index(s)] = { "date": d }

    indices = list(index_map.keys())
    for i, start in enumerate(indices):
        end = indices[i + 1] if i + 1 < len(indices) else len(chapter_sentences)
        index_map[start]["range"] = range(start + 1, end)

    for i in index_map.keys():
        d = index_map[i]["date"]
        base = chapter_sentences[i] # TODO
        for n_i in index_map[i]["range"]:
            inherited.append({ '''"base": base,''' "sentence": chapter_sentences[n_i], "date": d })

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

    with open(TIMELINE_FILE, "w") as f:
        json.dump(timeline, f, indent=4)

# Item Linking

def find_item_for_linked_phrase(phrase, jump=False):
    from ui.map_editor_window import MapEditor
    from ui.event_window import TimelineWindow
    from ui.glossary_window import GlossaryWindow

    phrase = phrase.replace("[", "").replace("]", "")
    character = load_character(phrase)
    if character:
        if not jump:
            return "character", character
        else:
            pass # TODO

    locations = find_locations_for_name(phrase)
    if locations:
        location = locations[0]
        if not jump:
            return "location", location
        else:
            map_data = load_map(location[0])
            editor = MapEditor(map_data=map_data, editing_existing=True)
            editor.show()
            i = editor.location_selector.findText(location[1])
            editor.location_selector.setCurrentIndex(i)
            editor.on_location_selected(i)

    event = load_event(phrase)
    if event:
        if not jump:
            return "event", event
        else:
            editor = TimelineWindow()
            editor.show()
            editor.show_event_details(event)            

    glossary = load_glossary_entry(phrase)
    if glossary:
        if not jump:
            return "glossary", glossary
        else:
            editor = GlossaryWindow()
            editor.show()
            editor.display_entry(phrase)

    return None

