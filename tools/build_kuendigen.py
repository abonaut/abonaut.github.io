#!/usr/bin/env python3
"""Erzeugt die Kündigungsseiten der Website aus dem Anbieterkatalog.

Aufruf:
    python3 tools/build_kuendigen.py            schreibt die Seiten neu
    python3 tools/build_kuendigen.py --check    prüft nur, ob sie zum Katalog passen (Fehlercode 1, wenn nicht)

Pro Anbieter mit belegten Kündigungsangaben entsteht eine Seite auf Deutsch (`kuendigen/<id>.html`) und auf
Englisch (`en/cancel/<id>.html`), dazu je eine Übersicht, `sitemap.xml` und `robots.txt`.

Regeln:
* Auf den Seiten steht nur, was im Katalog mit Quelle und Prüfdatum belegt ist (wie in der App). Nichts dazudichten.
* Die Ausgabe hängt nur vom Katalog ab, nicht vom heutigen Datum. Deshalb keine Termine (`events`), keine Preise und
  keine Wechselkurse: Der wöchentliche Kurs-Commit darf die Seiten nicht verändern.
* Nach jeder Änderung an `cancellation` im Katalog neu erzeugen und die Seiten mit committen.
* Keine Logos der Anbieter auf den Seiten.
"""
import html
import json
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BASE = "https://abonaut.github.io/"
APP_STORE = "https://apps.apple.com/ch/app/id6836241132"
DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
METHODS = ("online", "app", "phone", "chat", "email", "letter", "counter")
CATEGORY_ORDER = ("mobileInternet", "streaming", "music", "insurance", "mobility", "fitness", "news", "cloud",
                  "software", "gaming", "other")

LANG = {
    "de": {
        "dir": "kuendigen", "html": "de-CH", "home": "../", "other": "en", "otherName": "English",
        "months": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                   "November", "Dezember"],
        "date": "{d}. {m} {y}",
        "units": {"day": ("Tag", "Tage"), "week": ("Woche", "Wochen"), "month": ("Monat", "Monate"),
                  "year": ("Jahr", "Jahre")},
        "or": " oder ",
        "method": {"online": "Online", "app": "App", "phone": "Telefon", "chat": "Chat", "email": "E-Mail",
                   "letter": "Brief", "counter": "Schalter"},
        "methodIn": {"online": "online", "app": "in der App", "phone": "per Telefon", "chat": "im Chat",
                     "email": "per E-Mail", "letter": "per Brief", "counter": "am Schalter"},
        "anytime": "Jederzeit",
        "anytimeTo": {"periodEnd": "Jederzeit, auf Ende der bezahlten Periode", "monthEnd": "Jederzeit, auf Ende Monat",
                      "yearEnd": "Jederzeit, auf Ende Jahr", "termEnd": "Jederzeit, auf Ende der Vertragsdauer",
                      "anyDay": "Jederzeit"},
        "noticeTo": {"periodEnd": "{n} vor Ende der bezahlten Periode", "monthEnd": "{n} auf Ende Monat",
                     "yearEnd": "{n} auf Ende Jahr", "termEnd": "{n} vor Ablauf der Vertragsdauer",
                     "anyDay": "{n}, auf jeden beliebigen Tag", None: "{n}"},
        "category": {"mobileInternet": "Handy und Internet", "streaming": "Streaming", "music": "Musik",
                     "insurance": "Versicherungen und Krankenkassen", "mobility": "ÖV und Mobilität",
                     "fitness": "Fitness", "news": "Zeitungen", "cloud": "Cloud-Speicher", "software": "Software",
                     "gaming": "Gaming", "other": "Weitere"},
        "group": {"krankenkasse-grund": {
            "h1": "Krankenkasse kündigen (Grundversicherung)",
            "title": "Krankenkasse kündigen: Frist der Grundversicherung",
            "link": "Krankenkasse kündigen (Grundversicherung)",
            "members": "Kündigung bei deiner Kasse"}},
        "h1": "{name} kündigen",
        "h1Group": "{name} kündigen",
        "title": "{name} kündigen: {what}",
        "titleWhat": {"full": "Frist, Weg und Adresse", "short": "Frist und Weg", "no": "Geht das?"},
        "site": "Abonaut",
        "leadMethods": "{name} kündigst du {methods}.",
        "leadNotice": "Frist: {notice}.",
        "leadAnytime": "Das geht {notice}.",
        "leadNotPossible": "{name} lässt sich nicht kündigen.",
        "leadPlain": "Die belegten Angaben zur Kündigung von {name} auf einen Blick.",
        "factsMethod": "Weg", "factsNotice": "Frist", "factsTerm": "Mindestdauer",
        "factsAddress": "Adresse für den Brief", "factsEmail": "E-Mail", "factsPhone": "Telefon",
        "receipt": "Es zählt der Eingang beim Anbieter, nicht der Poststempel.",
        "button": "Zur Kündigung bei {name}",
        "buttonGroup": "Zur Quelle",
        "stepsTitle": "So gehst du vor",
        "stepNumber": "Halte deine Kunden- oder Vertragsnummer bereit. Sie steht auf der Rechnung oder im Kundenkonto.",
        "step": {
            "online": "Öffne die Kündigungsseite von {name} und folge den Schritten dort.",
            "app": "Öffne die App von {name} und kündige dort.",
            "phone": "Ruf {name} an und kündige am Telefon.",
            "chat": "Kündige im Chat von {name}.",
            "email": "Schreib {name} eine E-Mail mit Name, Adresse, Kundennummer und dem gewünschten Kündigungstermin.",
            "letter": "Schick {name} einen unterschriebenen Brief mit Name, Adresse, Kundennummer und dem gewünschten "
                      "Kündigungstermin. Mit Einschreiben hast du einen Beleg.",
            "counter": "Kündige am Schalter von {name}.",
        },
        "stepAlso": "Es geht auch {methods}.",
        "stepUnknown": "Welchen Weg {name} annimmt, steht in deinem Vertrag oder auf der Website von {name}.",
        "stepNotice": "Achte auf die Frist: {notice}.",
        "stepAnytime": "Kündigen kannst du {notice}.",
        "stepConfirm": "Bewahre die Bestätigung der Kündigung auf. Kommt keine, frag nach.",
        "notesTitle": "Gut zu wissen",
        "ctaTitle": "Frist nicht verpassen",
        "ctaLetter": "Abonaut erinnert dich vor Ablauf der Kündigungsfrist, zeigt dir alle Abos mit ihren Kosten und "
                     "setzt den Kündigungsbrief für dich auf (Vorschau gratis, PDF mit Abonaut Plus). Für das iPhone, "
                     "ohne Konto.",
        "ctaPlain": "Abonaut erinnert dich vor Ablauf der Kündigungsfrist und zeigt dir alle Abos mit ihren Kosten. "
                    "Für das iPhone, ohne Konto.",
        "ctaFixedTitle": "Alle Fixkosten im Blick",
        "ctaFixed": "Abonaut zeigt dir alle Abos und Fixkosten mit ihren Kosten und erinnert dich vor jeder Zahlung. "
                    "Für das iPhone, ohne Konto.",
        "ctaButton": "Abonaut im App Store",
        "relatedTitle": "Weitere Anbieter",
        "all": "Alle Anbieter",
        "source": "Quelle: {host}, geprüft am {date}",
        "disclaimer": "Angaben ohne Gewähr. Es gilt, was in deinem Vertrag steht. Abonaut ist unabhängig und gehört "
                      "nicht zu {name}.",
        "disclaimerGroup": "Angaben ohne Gewähr. Es gilt, was in deinem Vertrag steht.",
        "crumb": "Kündigen",
        "indexTitle": "Abo und Vertrag kündigen in der Schweiz: Fristen und Wege",
        "indexH1": "Abo und Vertrag kündigen",
        "indexLead": "Fristen, Wege und Adressen für Schweizer Anbieter. Jede Angabe stammt von der Seite des "
                     "Anbieters oder einer Stelle des Bundes, mit Quelle und Prüfdatum.",
        "indexDescription": "Kündigungsfristen, Wege und Adressen für Schweizer Anbieter: Handy-Abo, Streaming, "
                            "Krankenkasse, Fitness und mehr. Mit Quelle und Prüfdatum.",
        "indexLink": "{name} kündigen",
        "help": "Hilfe und Kontakt", "privacy": "Datenschutz",
    },
    "en": {
        "dir": "en/cancel", "html": "en", "home": "../", "other": "de", "otherName": "Deutsch",
        "months": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                   "November", "December"],
        "date": "{d} {m} {y}",
        "units": {"day": ("day", "days"), "week": ("week", "weeks"), "month": ("month", "months"),
                  "year": ("year", "years")},
        "or": " or ",
        "method": {"online": "Online", "app": "App", "phone": "Phone", "chat": "Chat", "email": "Email",
                   "letter": "Letter", "counter": "Counter"},
        "methodIn": {"online": "online", "app": "in the app", "phone": "by phone", "chat": "via chat",
                     "email": "by email", "letter": "by letter", "counter": "at the counter"},
        "anytime": "Any time",
        "anytimeTo": {"periodEnd": "Any time, effective at the end of the paid period",
                      "monthEnd": "Any time, effective at the end of the month",
                      "yearEnd": "Any time, effective at the end of the year",
                      "termEnd": "Any time, effective at the end of the contract term", "anyDay": "Any time"},
        "noticeTo": {"periodEnd": "{n} before the end of the paid period", "monthEnd": "{n} to the end of a month",
                     "yearEnd": "{n} before the end of the calendar year",
                     "termEnd": "{n} before the end of the contract term", "anyDay": "{n}, to any day", None: "{n}"},
        "category": {"mobileInternet": "Mobile and internet", "streaming": "Streaming", "music": "Music",
                     "insurance": "Insurance and health insurance", "mobility": "Public transport and mobility",
                     "fitness": "Fitness", "news": "Newspapers", "cloud": "Cloud storage", "software": "Software",
                     "gaming": "Gaming", "other": "Other"},
        "group": {"krankenkasse-grund": {
            "h1": "How to cancel Swiss basic health insurance",
            "title": "How to cancel Swiss basic health insurance: notice period",
            "link": "Cancel basic health insurance",
            "members": "Cancelling with your insurer"}},
        "h1": "How to cancel {name}",
        "h1Group": "How to cancel {name}",
        "title": "How to cancel {name} in Switzerland",
        "titleWhat": {"full": "", "short": "", "no": ""},
        "site": "Abonaut",
        "leadMethods": "You can cancel {name} {methods}.",
        "leadNotice": "Notice period: {notice}.",
        "leadAnytime": "This is possible {notice}.",
        "leadNotPossible": "{name} cannot be cancelled.",
        "leadPlain": "The verified details for cancelling {name} at a glance.",
        "factsMethod": "Ways to cancel", "factsNotice": "Notice period", "factsTerm": "Minimum term",
        "factsAddress": "Address for the letter", "factsEmail": "Email", "factsPhone": "Phone",
        "receipt": "The date the provider receives your notice counts, not the postmark.",
        "button": "Cancel at {name}",
        "buttonGroup": "Open the source",
        "stepsTitle": "Step by step",
        "stepNumber": "Have your customer or contract number ready. You find it on an invoice or in your account.",
        "step": {
            "online": "Open the cancellation page of {name} and follow the steps there.",
            "app": "Open the {name} app and cancel there.",
            "phone": "Call {name} and cancel by phone.",
            "chat": "Cancel in the {name} chat.",
            "email": "Send {name} an email with your name, address, customer number and the date you want to cancel "
                     "for.",
            "letter": "Send {name} a signed letter with your name, address, customer number and the date you want to "
                      "cancel for. Registered post gives you proof.",
            "counter": "Cancel at a {name} counter.",
        },
        "stepAlso": "You can also cancel {methods}.",
        "stepUnknown": "Which way {name} accepts is stated in your contract or on the {name} website.",
        "stepNotice": "Mind the notice period: {notice}.",
        "stepAnytime": "You can cancel {notice}.",
        "stepConfirm": "Keep the confirmation of your cancellation. If none arrives, ask for it.",
        "notesTitle": "Good to know",
        "ctaTitle": "Never miss a notice period",
        "ctaLetter": "Abonaut reminds you before the notice period ends, shows all your subscriptions with their "
                     "costs and drafts the cancellation letter for you (preview free, PDF with Abonaut Plus). For "
                     "iPhone, no account needed.",
        "ctaPlain": "Abonaut reminds you before the notice period ends and shows all your subscriptions with their "
                    "costs. For iPhone, no account needed.",
        "ctaFixedTitle": "All your fixed costs in one place",
        "ctaFixed": "Abonaut shows all your subscriptions and fixed costs and reminds you before every payment. For "
                    "iPhone, no account needed.",
        "ctaButton": "Abonaut on the App Store",
        "relatedTitle": "More providers",
        "all": "All providers",
        "source": "Source: {host}, checked on {date}",
        "disclaimer": "No guarantee. Your contract prevails. Abonaut is independent and not affiliated with {name}.",
        "disclaimerGroup": "No guarantee. Your contract prevails.",
        "crumb": "Cancel",
        "indexTitle": "Cancel subscriptions in Switzerland: notice periods and how-to",
        "indexH1": "Cancel subscriptions and contracts",
        "indexLead": "Notice periods, ways to cancel and addresses for Swiss providers. Every detail comes from the "
                     "provider’s own page or a federal office, with source and date checked.",
        "indexDescription": "Notice periods, ways to cancel and addresses for Swiss providers: mobile plans, "
                            "streaming, health insurance, gyms and more. With source and date checked.",
        "indexLink": "Cancel {name}",
        "help": "Help and Contact", "privacy": "Privacy",
    },
}


def esc(text):
    return html.escape(str(text), quote=True)


def lower_first(text):
    """«Jederzeit, auf …» wird im Satz klein, «3 Monate …» bleibt."""
    return text[:1].lower() + text[1:] if text[:1].isalpha() else text


def format_date(value, lang):
    match = DATE.match(value or "")
    if not match:
        return None
    year, month, day = (int(part) for part in match.groups())
    return LANG[lang]["date"].format(d=day, m=LANG[lang]["months"][month - 1], y=year)


def usable(block):
    """Wie in der App: Ohne https-Quelle und Prüfdatum gilt ein Block nicht."""
    if not isinstance(block, dict):
        return None
    source = block.get("source") or ""
    if not source.startswith("https://") or not DATE.match(block.get("checkedOn") or ""):
        return None
    return block


def amount(value, lang):
    """«3 Monate» aus `count` und `unit`, `None` bei Unbekanntem."""
    if not isinstance(value, dict):
        return None
    count, unit = value.get("count"), value.get("unit")
    names = LANG[lang]["units"].get(unit)
    if not isinstance(count, int) or count < 0 or names is None:
        return None
    return "%d %s" % (count, names[0] if count == 1 else names[1])


def notice_text(notice, lang):
    strings = LANG[lang]
    if amount(notice, lang) is None:
        return None
    target = notice.get("to")
    if notice["count"] == 0:
        return strings["anytimeTo"].get(target, strings["anytime"])
    pattern = strings["noticeTo"].get(target)
    return pattern.format(n=amount(notice, lang)) if pattern else None


def host_name(url):
    host = urlparse(url).netloc
    return host[4:] if host.startswith("www.") else host


def join_or(parts, lang):
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + LANG[lang]["or"] + parts[-1]


class Info:
    """Kündigungsangaben eines Anbieters: seine eigenen zuerst, dann die Regel seiner Gruppe (wie in der App)."""

    def __init__(self, own, general):
        self.blocks = [block for block in (own, general) if block]

    def first(self, key):
        for block in self.blocks:
            if block.get(key) is not None:
                return block[key]
        return None

    @property
    def cancellable(self):
        return all(block.get("possible") is not False for block in self.blocks)

    @property
    def methods(self):
        found = self.first("methods") or []
        return [method for method in found if method in METHODS]

    def notes(self, lang):
        result = []
        for block in self.blocks:
            note = block.get("note")
            if lang != "de":
                note = (block.get("noteI18n") or {}).get(lang) or note
            if note and note not in result:
                result.append(note)
        return result

    @property
    def sources(self):
        return [(block["source"], block["checkedOn"]) for block in self.blocks]

    @property
    def checked(self):
        return max(block["checkedOn"] for block in self.blocks)


def localized(item, key, lang):
    if lang != "de":
        translated = (item.get(key + "I18n") or {}).get(lang)
        if translated:
            return translated
    return item.get(key) or ""


def page(lang, slug, title, description, body, checked=None):
    strings = LANG[lang]
    other = LANG[strings["other"]]
    depth = strings["dir"].count("/") + 1
    root = "../" * depth
    own_url = BASE + strings["dir"] + "/" + slug
    other_url = BASE + other["dir"] + "/" + slug
    other_path = root + other["dir"] + "/" + slug
    alternates = {lang: own_url, strings["other"]: other_url}
    head = [
        "<!doctype html>",
        '<html lang="%s">' % strings["html"],
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        "  <title>%s</title>" % esc(title),
        '  <meta name="description" content="%s">' % esc(description),
        '  <link rel="canonical" href="%s">' % esc(own_url),
        '  <link rel="alternate" hreflang="de-CH" href="%s">' % esc(alternates["de"]),
        '  <link rel="alternate" hreflang="en" href="%s">' % esc(alternates["en"]),
        '  <meta property="og:type" content="article">',
        '  <meta property="og:title" content="%s">' % esc(title),
        '  <meta property="og:description" content="%s">' % esc(description),
        '  <meta property="og:url" content="%s">' % esc(own_url),
        '  <link rel="stylesheet" href="%sassets/site.css">' % root,
        "</head>",
        "<body>",
        "<main>",
        '  <header><a href="%s">Abonaut</a></header>' % strings["home"],
    ]
    foot = [
        "  <footer>",
        '    <nav><a href="../support.html">%s</a><a href="../datenschutz.html">%s</a></nav>'
        % (esc(strings["help"]), esc(strings["privacy"])),
        '    <nav class="languages"><a href="%s">%s</a></nav>' % (esc(other_path), esc(strings["otherName"])),
        "  </footer>",
        "</main>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(head + body + foot)


def facts_card(info, name, lang, button_key="button"):
    strings = LANG[lang]
    rows = []
    if info.methods:
        rows.append((strings["factsMethod"], esc(", ".join(strings["method"][m] for m in info.methods))))
    notice = info.first("notice")
    text = notice_text(notice, lang) if info.cancellable else None
    if text:
        value = esc(text)
        if notice.get("receiptCounts") is True:
            value += '<br><span class="muted small">%s</span>' % esc(strings["receipt"])
        rows.append((strings["factsNotice"], value))
    term = amount(info.first("minimumTerm"), lang)
    if term:
        rows.append((strings["factsTerm"], esc(term)))
    address = info.first("address")
    if isinstance(address, list) and address:
        rows.append((strings["factsAddress"], "<br>".join(esc(line) for line in address)))
    email = info.first("email")
    if email:
        rows.append((strings["factsEmail"], '<a href="mailto:%s">%s</a>' % (esc(email), esc(email))))
    phone = info.first("phone")
    if phone:
        rows.append((strings["factsPhone"], '<a href="tel:%s">%s</a>' % (esc(phone.replace(" ", "")), esc(phone))))
    lines = ['  <div class="card">']
    if rows:
        lines.append('    <dl class="facts">')
        for label, value in rows:
            lines.append("      <dt>%s</dt><dd>%s</dd>" % (esc(label), value))
        lines.append("    </dl>")
    url = info.first("url")
    if url and url.startswith("https://"):
        lines.append('    <p><a class="button" href="%s" rel="noopener">%s</a></p>'
                     % (esc(url), esc(strings[button_key].format(name=name))))
    lines.append("  </div>")
    return lines if len(lines) > 2 else []


def lead_text(info, name, lang):
    strings = LANG[lang]
    if not info.cancellable:
        return strings["leadNotPossible"].format(name=name)
    parts = []
    if info.methods:
        parts.append(strings["leadMethods"].format(
            name=name, methods=join_or([strings["methodIn"][m] for m in info.methods], lang)))
    notice = notice_text(info.first("notice"), lang)
    if notice:
        key = "leadAnytime" if info.first("notice")["count"] == 0 and parts else "leadNotice"
        parts.append(strings[key].format(notice=lower_first(notice)))
    return " ".join(parts) if parts else strings["leadPlain"].format(name=name)


def steps(info, name, lang):
    strings = LANG[lang]
    # Wer online, in der App oder im Chat kündigt, ist angemeldet und braucht keine Nummer.
    items = [] if info.methods[:1] and info.methods[0] in ("online", "app", "chat") else [strings["stepNumber"]]
    if info.methods:
        step = strings["step"][info.methods[0]].format(name=name)
        if len(info.methods) > 1:
            step += " " + strings["stepAlso"].format(
                methods=join_or([strings["methodIn"][m] for m in info.methods[1:]], lang))
        items.append(step)
    else:
        items.append(strings["stepUnknown"].format(name=name))
    notice = info.first("notice")
    text = notice_text(notice, lang)
    if text:
        key = "stepAnytime" if notice["count"] == 0 else "stepNotice"
        step = strings[key].format(notice=lower_first(text))
        if notice.get("receiptCounts") is True:
            step += " " + strings["receipt"]
        items.append(step)
    items.append(strings["stepConfirm"])
    lines = ["  <h2>%s</h2>" % esc(strings["stepsTitle"]), "  <ol>"]
    lines += ["    <li>%s</li>" % esc(item) for item in items]
    lines.append("  </ol>")
    return lines


def closing(info, name, lang, links, group=False):
    """Hinweise, Hinweis auf die App, weitere Anbieter, Quelle und Gewähr."""
    strings = LANG[lang]
    lines = []
    notes = info.notes(lang)
    if notes:
        lines.append("  <h2>%s</h2>" % esc(strings["notesTitle"]))
        lines += ["  <p>%s</p>" % esc(note) for note in notes]
    writes_letter = not info.methods or "letter" in info.methods
    text = "ctaFixed" if not info.cancellable else "ctaLetter" if writes_letter else "ctaPlain"
    lines += [
        '  <div class="card">',
        "    <h2>%s</h2>" % esc(strings["ctaTitle" if info.cancellable else "ctaFixedTitle"]),
        "    <p>%s</p>" % esc(strings[text]),
        '    <p><a class="button" href="%s" rel="noopener">%s</a></p>' % (APP_STORE, esc(strings["ctaButton"])),
        "  </div>",
    ]
    if links:
        title = strings["group"].get(group, {}).get("members") if group else None
        lines.append("  <h2>%s</h2>" % esc(title or strings["relatedTitle"]))
        lines.append('  <ul class="links">')
        lines += ['    <li><a href="%s.html">%s</a></li>' % (esc(slug), esc(label)) for slug, label in links]
        lines.append('    <li><a href="./">%s</a></li>' % esc(strings["all"]))
        lines.append("  </ul>")
    for url, checked in info.sources:
        lines.append('  <p class="muted small"><a href="%s" rel="noopener">%s</a></p>' % (
            esc(url), esc(strings["source"].format(host=host_name(url), date=format_date(checked, lang)))))
    disclaimer = strings["disclaimerGroup"] if group else strings["disclaimer"].format(name=name)
    lines.append('  <p class="muted small">%s</p>' % esc(disclaimer))
    return lines


def crumbs(name, lang):
    return ['  <p class="crumbs"><a href="./">%s</a> › %s</p>' % (esc(LANG[lang]["crumb"]), esc(name))]


def description_of(text, lang, checked):
    """Höchstens rund 155 Zeichen, damit Suchmaschinen den Satz nicht abschneiden."""
    stamp = LANG[lang]["source"].split(",")[-1].strip().format(date=format_date(checked, lang))
    stamp = stamp[:1].upper() + stamp[1:] + "."
    full = text + " " + stamp
    return full if len(full) <= 158 else text[:157].rstrip() + "…" if len(text) > 158 else text


def provider_page(provider, info, lang, related):
    strings = LANG[lang]
    name = localized(provider, "name", lang)
    if not info.cancellable:
        what = strings["titleWhat"]["no"]
    elif info.first("address"):
        what = strings["titleWhat"]["full"]
    else:
        what = strings["titleWhat"]["short"]
    title = strings["title"].format(name=name, what=what).rstrip(": ") + " | " + strings["site"]
    lead = lead_text(info, name, lang)
    body = crumbs(name, lang)
    body.append("  <h1>%s</h1>" % esc(strings["h1"].format(name=name)))
    summary = localized(provider, "summary", lang)
    if summary:
        body.append('  <p class="muted">%s</p>' % esc(summary))
    body.append('  <p class="lead">%s</p>' % esc(lead))
    body += facts_card(info, name, lang)
    if info.cancellable:
        body += steps(info, name, lang)
    body += closing(info, name, lang, related)
    return page(lang, provider["id"] + ".html", title, description_of(lead, lang, info.checked), body)


def group_page(group, info, lang, members):
    strings = LANG[lang]
    texts = strings["group"].get(group["id"], {})
    name = localized(group, "name", lang)
    heading = texts.get("h1") or strings["h1Group"].format(name=name)
    title = (texts.get("title") or heading) + " | " + strings["site"]
    lead = lead_text(info, name, lang)
    notice = info.first("notice") or {}
    if notice.get("receiptCounts") is True:
        lead += " " + strings["receipt"]
    body = crumbs(name, lang)
    body.append("  <h1>%s</h1>" % esc(heading))
    body.append('  <p class="lead">%s</p>' % esc(lead))
    body += facts_card(info, name, lang, button_key="buttonGroup")
    body += closing(info, name, lang, members, group=group["id"])
    return page(lang, group["id"] + ".html", title, description_of(lead, lang, info.checked), body)


def index_page(lang, group_links, sections):
    strings = LANG[lang]
    body = ["  <h1>%s</h1>" % esc(strings["indexH1"]), '  <p class="lead">%s</p>' % esc(strings["indexLead"])]
    if group_links:
        body.append('  <ul class="links single">')
        body += ['    <li><a href="%s.html">%s</a></li>' % (esc(slug), esc(label)) for slug, label in group_links]
        body.append("  </ul>")
    for category, links in sections:
        body.append("  <h2>%s</h2>" % esc(strings["category"].get(category, category)))
        body.append('  <ul class="links">')
        body += ['    <li><a href="%s.html">%s</a></li>' % (esc(slug), esc(label)) for slug, label in links]
        body.append("  </ul>")
    body += [
        '  <div class="card">',
        "    <h2>%s</h2>" % esc(strings["ctaTitle"]),
        "    <p>%s</p>" % esc(strings["ctaLetter"]),
        '    <p><a class="button" href="%s" rel="noopener">%s</a></p>' % (APP_STORE, esc(strings["ctaButton"])),
        "  </div>",
        '  <p class="muted small">%s</p>' % esc(strings["disclaimerGroup"]),
    ]
    text = page(lang, "", strings["indexTitle"] + " | " + strings["site"], strings["indexDescription"], body)
    return text.replace('<meta property="og:type" content="article">', '<meta property="og:type" content="website">')


def build(catalog):
    """Alle Dateien als `{Pfad: Inhalt}`."""
    groups = {group["id"]: group for group in catalog.get("groups", [])}
    infos = {}
    for provider in catalog.get("providers", []):
        own = usable(provider.get("cancellation"))
        general = usable(groups.get(provider.get("group"), {}).get("cancellation"))
        if own or general:
            infos[provider["id"]] = Info(own, general)
    providers = [p for p in catalog.get("providers", []) if p["id"] in infos]
    group_infos = {gid: Info(usable(g.get("cancellation")), None) for gid, g in groups.items()
                   if usable(g.get("cancellation"))}
    clash = set(infos) & set(group_infos)
    if clash:
        raise SystemExit("Gruppe und Anbieter mit derselben Kennung: %s" % ", ".join(sorted(clash)))

    files, sitemap = {}, []
    for lang, strings in LANG.items():
        def label(provider):
            return localized(provider, "name", lang)

        def sort_key(provider):
            return label(provider).casefold()

        for provider in providers:
            same_group = [p for p in providers if p is not provider and provider.get("group")
                          and p.get("group") == provider.get("group")]
            same_category = [p for p in providers if p is not provider and p not in same_group
                             and p.get("category") == provider.get("category")]
            related = (sorted(same_group, key=sort_key) + sorted(same_category, key=sort_key))[:8]
            links = [(p["id"], label(p)) for p in related]
            if provider.get("group") in group_infos:
                group = groups[provider["group"]]
                links.insert(0, (group["id"], strings["group"].get(group["id"], {}).get("link")
                                 or localized(group, "name", lang)))
            path = "%s/%s.html" % (strings["dir"], provider["id"])
            files[path] = provider_page(provider, infos[provider["id"]], lang, links)
            sitemap.append((path, infos[provider["id"]].checked))
        group_links = []
        for gid, info in group_infos.items():
            group = groups[gid]
            members = [(p["id"], label(p)) for p in sorted(providers, key=sort_key) if p.get("group") == gid]
            path = "%s/%s.html" % (strings["dir"], gid)
            files[path] = group_page(group, info, lang, members)
            sitemap.append((path, info.checked))
            group_links.append((gid, strings["group"].get(gid, {}).get("link") or localized(group, "name", lang)))
        sections = []
        for category in CATEGORY_ORDER:
            members = sorted((p for p in providers if p.get("category") == category), key=sort_key)
            if members:
                sections.append((category, [(p["id"], strings["indexLink"].format(name=label(p))) for p in members]))
        rest = sorted((p for p in providers if p.get("category") not in CATEGORY_ORDER), key=sort_key)
        if rest:
            sections.append(("other", [(p["id"], strings["indexLink"].format(name=label(p))) for p in rest]))
        files["%s/index.html" % strings["dir"]] = index_page(lang, group_links, sections)
        sitemap.append((strings["dir"] + "/", max(info.checked for info in infos.values())))

    static = ["", "support.html", "datenschutz.html", "en/", "en/support.html", "en/datenschutz.html"]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    lines += ["  <url><loc>%s</loc></url>" % esc(BASE + path) for path in static]
    lines += ["  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (esc(BASE + path), checked)
              for path, checked in sorted(sitemap)]
    lines += ["</urlset>", ""]
    files["sitemap.xml"] = "\n".join(lines)
    files["robots.txt"] = "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % BASE
    return files


def existing_pages():
    """Seiten, die schon in den zwei Ordnern liegen (um verwaiste zu finden)."""
    found = set()
    for strings in LANG.values():
        folder = os.path.join(ROOT, strings["dir"])
        if os.path.isdir(folder):
            found |= {"%s/%s" % (strings["dir"], name) for name in os.listdir(folder) if name.endswith(".html")}
    return found


def main(arguments):
    check = "--check" in arguments
    with open(os.path.join(ROOT, "catalog", "v1.json"), encoding="utf-8") as handle:
        catalog = json.load(handle)
    files = build(catalog)
    stale = sorted(existing_pages() - set(files))
    changed = []
    for path, content in sorted(files.items()):
        target = os.path.join(ROOT, path)
        current = None
        if os.path.exists(target):
            with open(target, encoding="utf-8") as handle:
                current = handle.read()
        if current != content:
            changed.append(path)
            if not check:
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "w", encoding="utf-8") as handle:
                    handle.write(content)
    if not check:
        for path in stale:
            os.remove(os.path.join(ROOT, path))
    pages = sum(1 for path in files if path.endswith(".html"))
    if check:
        for path in changed:
            print("veraltet: %s" % path)
        for path in stale:
            print("verwaist: %s" % path)
        if changed or stale:
            print("Die Kündigungsseiten passen nicht zum Katalog. python3 tools/build_kuendigen.py ausführen.")
            return 1
        print("OK: %d Seiten passen zum Katalog." % pages)
        return 0
    print("%d Seiten, %d geschrieben, %d entfernt." % (pages, len(changed), len(stale)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
