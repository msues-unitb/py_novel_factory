def loc(string):
    _locale = locale()
    if _locale == "EN":
        return string
    path = find_literal(literals.get("EN"), string, [])
    if not path:
        return string
    result = literals.get(_locale)
    if not result:
        return string
    for p in path:
        if not isinstance(result, dict):
            return string
        result = result.get(p)
    return result if isinstance(result, str) else string


def find_literal(branch, string, path):
    if not isinstance(branch, dict):
        return None
    for k, v in branch.items():
        new_path = path + [k]
        if isinstance(v, dict):
            result = find_literal(v, string, new_path)
            if result:
                return result
        elif v == string:
            return new_path
    return None


def lit(title, top_level=None):
    _locale = locale()
    locale_data = literals.get(_locale) or literals.get("EN", {})
    if top_level:
        section = locale_data.get(top_level, {})
        return section.get(title, title)
    return locale_data.get(title, title)


def locale():
    from core.config import LOCALE
    return LOCALE


literals = {
    "EN": {
        "cancel": "Cancel",
        "close": "Close",
        "save": "Save",
        "delete": "Delete",
        "new": "New",
        "options": "Options",
        "projects": "Projects",
        "search": "Search…",
        "yes": "Yes",
        "no": "No",
        "ok": "OK",

        # Landing window
        "landing": {
            "title": "Novel Factory",
            "chapter_editor": "Chapter Editor",
            "chapter_editor_tip": "Write & annotate chapters, manage setups and notes",
            "characters": "Characters",
            "characters_tip": "Track character arcs and evolution timelines",
            "subplots": "Subplots",
            "subplots_tip": "Track subplot threads across acts and chapters",
            "notes": "Notes",
            "notes_tip": "Manage notes, todos, and setup/payoff arcs",
            "timeline": "Timeline",
            "timeline_tip": "Visualize and edit the historical timeline",
            "glossary": "Glossary",
            "glossary_tip": "Manage terms, aliases, tags, and references",
            "map_editor": "Map Editor",
            "map_editor_tip": "Draw and edit world maps with travel routes",
        },

        # Chapter editor
        "chapter": {
            "create_new_note": "Create new Note",
            "create_new_todo": "Create new Todo",
            "create_new_setup": "Create new Setup",
            "enter_name": "Enter name:",
            "chapter_editor": "Chapter Editor",
            "structure": "STRUCTURE",
            "date_for_sentence": "Date for sentence:",
            "set_date": "Set Date",
            "notes_label": "NOTES",
            "resolve_refs": "Resolve [References]",
            "assign_quote": "Assign Quote",
            "spell_checked": "Spell Checked",
            "no_sentence": "Select a sentence first.",
            "no_quote": "No quoted text (\"...\") detected in the selected sentence.",
        },

        # Timeline / events
        "timeline": {
            "title": "Timeline",
            "new_event": "+ New Event",
            "delete_event": "Delete Event",
            "filters": "FILTERS",
            "location": "Location",
            "character": "Character",
            "date_range": "Date Range",
            "apply_filters": "Apply Filters",
            "event_detail": "EVENT DETAIL",
            "save_changes": "Save Changes",
            "show_on_map": "Show on Map",
            "add_character": "Add Character",
            "remove": "Remove",
        },

        # Glossary
        "glossary": {
            "title": "Glossary",
            "new_entry": "+ New Entry",
            "show_types": "SHOW TYPES",
            "filter_by_tag": "FILTER BY TAG",
            "entry": "ENTRY",
            "description": "DESCRIPTION",
            "tags": "TAGS",
            "add_tag": "Add Tag",
            "aliases": "ALIASES",
            "add_alias": "Add Alias",
            "delete_alias": "Delete Alias",
            "mentions_in_text": "MENTIONS IN TEXT",
            "find_mentions": "Find Mentions",
            "no_mentions": "No mentions found.",
            "searching": "Searching…",
            "save_entry": "Save",
            "delete_entry": "Delete Entry",
        },

        # Character window
        "character": {
            "title": "Characters",
            "new_character": "+ New Character",
            "delete_character": "Delete Character",
            "evolution": "EVOLUTION TIMELINE",
            "add_entry": "Add Entry",
            "delete_entry": "Delete Entry",
            "save_changes": "Save Changes",
        },

        # Subplot window
        "subplot": {
            "title": "Subplots",
            "new_subplot": "+ New Subplot",
            "delete_subplot": "Delete Subplot",
            "save": "Save Subplot",
            "status": "Status",
            "tags": "Tags (comma-separated)",
            "description": "Description",
            "acts_involved": "Acts Involved",
            "chapters_involved": "Chapters Involved",
            "beats": "BEATS",
            "add_beat": "+ Add Beat",
        },

        # Notes window
        "notes": {
            "title": "Notes",
        },

        # Projects dialog
        "project_mgr": {
            "title": "Projects",
            "switch_to": "Switch to project:",
            "switch_btn": "Switch to Selected",
            "create_new": "Create new project:",
            "key_label": "Key:",
            "name_label": "Name:",
            "odt_label": "ODT file:",
            "browse": "Browse…",
            "create_btn": "Create Project",
            "key_placeholder": "Unique key (e.g. mynovel)",
            "name_placeholder": "Display name",
            "odt_placeholder": "Path to .odt file (optional)",
        },
    },

    "DE": {
        "cancel": "Abbrechen",
        "close": "Schließen",
        "save": "Speichern",
        "delete": "Löschen",
        "new": "Neu",
        "options": "Einstellungen",
        "projects": "Projekte",
        "search": "Suchen…",
        "yes": "Ja",
        "no": "Nein",
        "ok": "OK",

        # Landing window
        "landing": {
            "title": "Roman-Werkstatt",
            "chapter_editor": "Kapitel-Editor",
            "chapter_editor_tip": "Kapitel schreiben und kommentieren, Setups und Notizen verwalten",
            "characters": "Charaktere",
            "characters_tip": "Charakterbögen und Entwicklungsverläufe verfolgen",
            "subplots": "Nebenhandlungen",
            "subplots_tip": "Nebenhandlungen über Akte und Kapitel verfolgen",
            "notes": "Notizen",
            "notes_tip": "Notizen, Aufgaben und Setup/Auflösung-Bögen verwalten",
            "timeline": "Chronik",
            "timeline_tip": "Die historische Zeitleiste visualisieren und bearbeiten",
            "glossary": "Glossar",
            "glossary_tip": "Begriffe, Aliasse, Tags und Verweise verwalten",
            "map_editor": "Karten-Editor",
            "map_editor_tip": "Weltkarten mit Reiserouten zeichnen und bearbeiten",
        },

        # Chapter editor
        "chapter": {
            "create_new_note": "Neue Notiz",
            "create_new_todo": "Neues ToDo",
            "create_new_setup": "Neues Setup",
            "enter_name": "Namen eingeben:",
            "chapter_editor": "Kapitel-Editor",
            "structure": "STRUKTUR",
            "date_for_sentence": "Datum für Satz:",
            "set_date": "Datum setzen",
            "notes_label": "NOTIZEN",
            "resolve_refs": "[Verweise] auflösen",
            "assign_quote": "Zitat zuordnen",
            "spell_checked": "Korrekturgelesen",
            "no_sentence": "Bitte zuerst einen Satz auswählen.",
            "no_quote": "Kein Zitattext (\"...\") im ausgewählten Satz gefunden.",
        },

        # Timeline / events
        "timeline": {
            "title": "Chronik",
            "new_event": "+ Neues Ereignis",
            "delete_event": "Ereignis löschen",
            "filters": "FILTER",
            "location": "Ort",
            "character": "Charakter",
            "date_range": "Zeitraum",
            "apply_filters": "Filter anwenden",
            "event_detail": "EREIGNIS-DETAIL",
            "save_changes": "Änderungen speichern",
            "show_on_map": "Auf Karte zeigen",
            "add_character": "Charakter hinzufügen",
            "remove": "Entfernen",
        },

        # Glossary
        "glossary": {
            "title": "Glossar",
            "new_entry": "+ Neuer Eintrag",
            "show_types": "TYPEN ANZEIGEN",
            "filter_by_tag": "NACH TAG FILTERN",
            "entry": "EINTRAG",
            "description": "BESCHREIBUNG",
            "tags": "TAGS",
            "add_tag": "Tag hinzufügen",
            "aliases": "ALIASSE",
            "add_alias": "Alias hinzufügen",
            "delete_alias": "Alias löschen",
            "mentions_in_text": "ERWÄHNUNGEN IM TEXT",
            "find_mentions": "Erwähnungen suchen",
            "no_mentions": "Keine Erwähnungen gefunden.",
            "searching": "Suche läuft…",
            "save_entry": "Speichern",
            "delete_entry": "Eintrag löschen",
        },

        # Character window
        "character": {
            "title": "Charaktere",
            "new_character": "+ Neuer Charakter",
            "delete_character": "Charakter löschen",
            "evolution": "ENTWICKLUNGSVERLAUF",
            "add_entry": "Eintrag hinzufügen",
            "delete_entry": "Eintrag löschen",
            "save_changes": "Änderungen speichern",
        },

        # Subplot window
        "subplot": {
            "title": "Nebenhandlungen",
            "new_subplot": "+ Neue Nebenhandlung",
            "delete_subplot": "Nebenhandlung löschen",
            "save": "Nebenhandlung speichern",
            "status": "Status",
            "tags": "Tags (kommagetrennt)",
            "description": "Beschreibung",
            "acts_involved": "Beteiligte Akte",
            "chapters_involved": "Beteiligte Kapitel",
            "beats": "BEATS",
            "add_beat": "+ Beat hinzufügen",
        },

        # Notes window
        "notes": {
            "title": "Notizen",
        },

        # Projects dialog
        "project_mgr": {
            "title": "Projekte",
            "switch_to": "Zu Projekt wechseln:",
            "switch_btn": "Zu ausgewähltem wechseln",
            "create_new": "Neues Projekt erstellen:",
            "key_label": "Schlüssel:",
            "name_label": "Name:",
            "odt_label": "ODT-Datei:",
            "browse": "Durchsuchen…",
            "create_btn": "Projekt erstellen",
            "key_placeholder": "Eindeutiger Schlüssel (z. B. meinroman)",
            "name_placeholder": "Anzeigename",
            "odt_placeholder": "Pfad zur .odt-Datei (optional)",
        },
    },
}
