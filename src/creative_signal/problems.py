"""Say where a file goes wrong and what to change. Never repeat what the file says.

A value can hold private text, and so can a name the user chose. Fields from the
contract are named. Anything else is given by its place, such as "entry 2".
"""

from .contracts import DATE, DIGEST, INSTANT, SLUG, TEXT

KINDS = {
    "string": "text",
    "integer": "a whole number",
    "number": "a number",
    "boolean": "true|false",
    "array": "a list",
    "object": "a group of named fields",
    "null": "null",
}
NAME = "should start with a letter and use only a to z, 0 to 9, _ or -."
PATTERNS = {
    TEXT["pattern"]: "is empty.",
    SLUG["pattern"]: NAME,
    DIGEST["pattern"]: "should be the 64 characters of a SHA-256.",
    INSTANT["pattern"]: "should be a UTC time like 2026-12-31T09:00:00Z.",
    "^#[a-fA-F0-9]{6}$": "should look like #763F2D.",
    "^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$": "should be a language code like en or pt-BR.",
    r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$": "should be a domain like shop.example.",
}
FORMATS = {
    DATE["format"]: "should be a date like 2026-12-31.",
    INSTANT["format"]: PATTERNS[INSTANT["pattern"]],
}
CHOICES = 60


# Why nobody can tell which words or which picture of an ad people saw.
MIXED = {
    "mixed": "Meta swaps the words or pictures of this ad, so nobody can tell which mix"
    " people saw.",
    "placed": "This ad has other words in other placements, such as stories. Meta adds"
    " the results together, so nobody can tell which words people saw.",
    "apart": "The feed and other placements, such as stories, show different pictures."
    " Meta adds the results together, so nobody can tell which one people saw.",
}


CATALOG = (
    "Meta fills in {what} from your product catalog, so nobody can tell which words people"
    " saw. The kit goes by the picture and by what else the ad says."
)
_FILLED = dict(headline="the headline", text="the post text", cards="the card headlines")


# The link of a form or a chat. Meta writes its own address there.
ONLY_META = (
    "Your files give only an address of Meta as the link, such as for a form or a chat. So"
    " nobody can tell which page people get to, and the ad is in no group of landing pages."
)


def catalog(found):
    """What to know about an ad with fields of a product catalog, or nothing."""
    return CATALOG.format(what=listed([_FILLED[key] for key in found])) if found else ""


def listed(items, last="and"):
    items = [str(item) for item in items]
    return f" {last} ".join(filter(None, [", ".join(items[:-1]), items[-1]]))


def _fields(schema):
    """Every field name the contract itself defines."""
    if isinstance(schema, list):
        return set().union(*map(_fields, schema))
    if not isinstance(schema, dict):
        return set()
    named = schema.get("properties", {})
    return set(named if isinstance(named, dict) else ()).union(
        *map(_fields, schema.values())
    )


def _inside(error):
    """Step into "this, or null". A value that is there was meant as this."""
    null = False
    while error.validator == "anyOf":
        error = next(
            e
            for e in error.context
            if error.validator_value[e.relative_schema_path[0]] != {"type": "null"}
        )
        # A field further inside has its own rule.
        null = not error.relative_path
    return error, null


def _place(error, data, schema):
    known, words = _fields(schema), []
    for step in error.absolute_path:
        if isinstance(step, int):
            place = str(step + 1)
            if words and not words[-1][-1].isdigit():
                words[-1] += " " + place
            else:
                words.append("entry " + place)
        elif step in known:
            words.append(step)
        else:
            words.append(f"entry {list(data).index(step) + 1}")
        data = data[step]
    return ", ".join(words)


def _problem(error, null, unlisted=()):
    rule, value = error.validator_value, error.instance
    match error.validator:
        case "additionalProperties":
            allowed = error.schema.get("properties", {})
            n = len(value.keys() - allowed.keys())
            what = "1 field that doesn't" if n == 1 else f"{n} fields that don't"
            # Say what this command asked for, not every field of the contract.
            allowed = {key: allowed[key] for key in allowed if key not in unlisted}
            can = f"can have {listed(allowed)}" if allowed else "can't have any"
            return f"has {what} belong. It {can}."
        case "enum":
            if len(rule) > CHOICES:
                return f"isn't one of the {len(rule)} choices in the schema."
            return f"isn't one of the choices: {listed(rule, 'or')}."
        case "const":
            if error.path[-1] in ("brand_version", "taxonomy", "taxonomy_version"):
                return "doesn't match this workspace."
            if error.path[-1] == "workspace_id":
                return (
                    "doesn't match this workspace. Name the right folder with"
                    " --workspace."
                )
            return f"should be {rule}."
        case "type":
            kinds = [rule] if isinstance(rule, str) else rule
            names = "|".join(KINDS[kind] for kind in kinds).split("|")
            return f"should be {listed(names + ['null'] * null, 'or')}."
        case "pattern":
            return PATTERNS.get(rule, "doesn't have the right format.")
        case "format":
            return FORMATS.get(rule, "doesn't have the right format.")
        case "minLength" | "minItems" | "minProperties":
            return f"needs at least {rule}." if len(value) else "is empty."
        case "maxLength" | "maxItems":
            unit = "characters" if error.validator == "maxLength" else "entries"
            return f"is too long. The limit is {rule} {unit}."
        case "minimum":
            return f"should be {rule} or more."
        case "maximum":
            return f"should be {rule} or less."
        case "uniqueItems":
            return "has the same entry twice."
    return "doesn't have the right format."


def describe(error, data, schema, unlisted=()):
    """One sentence for the first problem a validator found.

    `unlisted` are fields that this command didn't ask for. They stay valid, but naming
    them would send someone to work that nobody needs.
    """
    error, null = _inside(error)
    place = _place(error, data, schema)
    if error.validator == "required":
        gone = [key for key in error.validator_value if key not in error.instance]
        text = f"{listed(gone)} {'is' if len(gone) == 1 else 'are'} missing."
        return f"{place}: {text}" if place else text
    if "propertyNames" in error.absolute_schema_path:
        return f"A name in {place or 'this group'} {_problem(error, null)}"
    if place.startswith("entry"):
        place = place.capitalize()
    return f"{place or 'This'} {_problem(error, null, unlisted)}"
