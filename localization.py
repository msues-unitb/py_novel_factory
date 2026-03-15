
def loc(string):
    _locale = locale()
    if _locale == "EN":
        return string
    path = find_literal(literals.get("EN"), string, [])
    result = literals.get(_locale)
    for p in path:
        result = result.get(p)
    return result

def find_literal(branch, string, path):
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
    if top_level:
        return literals.get(locale()).get(top_level).get(title)
    else:
        return literals.get(locale()).get(title)

def locale():
    from config import LOCALE
    return LOCALE


literals = {
    "DE": {
        "cancel": "Abbrechen",
        "chapter": {
            "create_new_note": "Neue Notiz",
            "create_new_todo": "Neues ToDo",
            "create_new_setup": "Neues Setup",
            "enter_name": "Namen eingeben:",
            "chapter_editor": "Kapitel Editor"
        }
    },
    "EN": {
        "cancel": "Cancel",
        "chapter": {
            "create_new_note": "Create new Note",
            "create_new_todo": "Create new Todo",
            "create_new_setup": "Create new Setup",
            "enter_name": "Enter name:",
            "chapter_editor": "Chapter Editor"
        }
    }
}