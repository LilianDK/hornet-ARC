"""Fictional sample references (Beispieldaten) for an empty database.

All clients and projects are invented ("(fiktiv)"). Missing ones are added once per DEMO_VERSION,
unless HORNET_DEMO=0 is set. "angelegt" is the creation date, so only some carry the "Neu" label.
"""
import random as _random
import re

DEMO_REFERENZEN = [
    {
        "name": "Digitale Antragsstrecke für Fördermittel",
        "kunde": "Landesamt Musterland (fiktiv)",
        "von": "2025-03", "bis": "2026-02", "laufend": False,
        "volumenPT": 420, "volumenEUR": 386000,
        "beschreibung": "Aufbau eines Online-Portals, über das Unternehmen Fördermittel beantragen und den Bearbeitungsstand verfolgen.",
        "situation": "Anträge kamen als PDF per E-Mail und wurden manuell erfasst.",
        "herausforderungen": "Viele Förderprogramme mit unterschiedlichen Regeln; strenge Vorgaben zu Barrierefreiheit und Datenschutz.",
        "loesung": "Modulare Antragsstrecke mit regelbasierten Formularen, Anbindung an die bestehende Fachanwendung und automatischer Vollständigkeitsprüfung.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-11-20",
        "abteilung": "DIG-ÖV",
        "kritis": "Staat und Verwaltung",
        "themen": ["Softwareentwicklung", "Informationssicherheit"],
        "klassifizierung": "Intern",
    },
    {
        "name": "Migration der Lagerverwaltung in ein neues ERP",
        "kunde": "Nordlicht Logistik AG (fiktiv)",
        "von": "2024-09", "bis": "2025-06", "laufend": False,
        "volumenEUR": 1250000,
        "beschreibung": "Ablösung einer 20 Jahre alten Lagerverwaltung und Migration aller Stammdaten in ein neues ERP-System.",
        "situation": "Das Altsystem war nicht mehr wartbar, Wissen lag bei wenigen Personen.",
        "herausforderungen": "Migration im laufenden Betrieb ohne Stillstand der Lager; schlechte Datenqualität im Altsystem.",
        "loesung": "Schrittweise Migration je Standort, Datenbereinigung vorab und Parallelbetrieb mit täglichem Abgleich.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-08-03",
        "abteilung": "SWE-3",
        "kritis": "Transport und Verkehr",
        "themen": ["Softwareentwicklung"],
        "klassifizierung": "Vertraulich",
    },
    {
        "name": "Sicherheitsanalyse für eine Leitstellen-Software",
        "kunde": "Stadtwerke Beispielstadt (fiktiv)",
        "von": "2025-10", "bis": "", "laufend": True,
        "volumenPT": 180,
        "beschreibung": "Bedrohungsanalyse und Penetrationstest der Software, mit der die Leitstelle Netzstörungen koordiniert.",
        "situation": "Neue gesetzliche Anforderungen an kritische Infrastrukturen.",
        "herausforderungen": "Tests nur in engen Wartungsfenstern möglich; viele Schnittstellen zu Drittsystemen.",
        "loesung": "Testumgebung als Abbild der Produktion, priorisierter Maßnahmenkatalog und Begleitung der Umsetzung.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-12-02",
        "abteilung": "ISEC",
        "kritis": "Energie",
        "themen": ["Informationssicherheit"],
        "klassifizierung": "Streng vertraulich",
    },
    {
        "name": "Datenplattform für Qualitätsdaten in der Fertigung",
        "kunde": "Muster Maschinenbau GmbH (fiktiv)",
        "von": "2024-01", "bis": "2024-12", "laufend": False,
        "volumenPT": 310,
        "beschreibung": "Zentrale Plattform, die Messdaten aus drei Werken zusammenführt und Qualitätsabweichungen früh sichtbar macht.",
        "situation": "Jedes Werk speicherte Messdaten in eigenen Tabellen und Formaten.",
        "herausforderungen": "Heterogene Maschinen und Protokolle; hohe Datenmengen.",
        "loesung": "Einheitliches Datenmodell, automatisierte Datenstrecken und Dashboards für die Qualitätssicherung.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-04-15",
        "abteilung": "DATA",
        "kritis": "Kein KRITIS",
        "themen": ["Softwareentwicklung", "Souveräne Cloud"],
        "klassifizierung": "Intern",
    },
    {
        "name": "Einführung eines Dokumentenmanagements",
        "kunde": "Kanzlei Fischer & Partner (fiktiv)",
        "von": "2025-05", "bis": "2025-11", "laufend": False,
        "volumenPT": 110, "volumenEUR": 95000,
        "beschreibung": "Einführung einer digitalen Akte mit revisionssicherer Ablage und Fristenverwaltung.",
        "situation": "Akten wurden überwiegend in Papierform geführt.",
        "herausforderungen": "Hohe Anforderungen an Vertraulichkeit; Akzeptanz bei den Mitarbeitenden.",
        "loesung": "Pilot mit einem Team, Schulungen und schrittweise Ausweitung auf alle Standorte.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-09-28",
        "abteilung": "SWE-1",
        "kritis": "Kein KRITIS",
        "themen": ["Informationssicherheit", "Softwareentwicklung"],
        "klassifizierung": "Vertraulich",
    },
    {
        "name": "Simulationsumgebung für Ausbildung und Training",
        "kunde": "Akademie Südwind (fiktiv)",
        "von": "2023-06", "bis": "2024-08", "laufend": False,
        "volumenPT": 640,
        "beschreibung": "Entwicklung einer Trainingsumgebung, in der Rettungsdienste Einsatzszenarien realitätsnah üben.",
        "situation": "Übungen waren aufwendig und nur selten möglich.",
        "herausforderungen": "Realistische Szenarien bei begrenzter Rechenleistung vor Ort.",
        "loesung": "Szenario-Editor, wiederverwendbare Bausteine und Auswertung jeder Übung.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-06-10",
        "abteilung": "SIM",
        "kritis": "Gesundheit",
        "themen": ["Softwareentwicklung"],
        "klassifizierung": "Öffentlich",
    },
    {
        "name": "Cloudfreie KI-Suche in internen Richtlinien",
        "kunde": "Versorgungskasse Musterhausen (fiktiv)",
        "von": "2026-01", "bis": "", "laufend": True,
        "volumenPT": 120,
        "beschreibung": "Prototyp einer Suche, die Antworten aus internen Richtlinien liefert und dabei vollständig on-premises läuft.",
        "situation": "Mitarbeitende fanden Regelungen in hunderten Dokumenten nur schwer.",
        "herausforderungen": "Keine Nutzung externer Cloud-Dienste erlaubt.",
        "loesung": "Lokal betriebenes Sprachmodell mit Quellenangaben und Rechteprüfung je Dokument.",
        "sonstiges": "Beispieldatensatz",
        "angelegt": "2026-12-15",
        "abteilung": "TAI",
        "kritis": "Finanz- und Versicherungswesen",
        "themen": ["Trustworthy AI", "Souveräne Cloud", "Informationssicherheit"],
        "klassifizierung": "Intern",
    },
]


DEMO_VERSION = 2

# ---------- further generated sample references (deterministic, all invented) ----------

_KUNDEN = {
    "Energie": ["Stadtwerke Lindenau", "Netzgesellschaft Weserbogen", "Windpark Nordkap Energie", "Solarkontor Süd"],
    "Wasser": ["Wasserverband Mittelheide", "Zweckverband Talsperre Eichgrund", "Abwasserbetriebe Kronstadt"],
    "Ernährung": ["Molkerei Alpenwiese", "Großbäckerei Kornfeld", "Frischelogistik Hansa"],
    "IT und TK": ["Netzwerk Mitte Telekom", "Rechenzentrum Elbaue", "Glasfaser Westerwald"],
    "Gesundheit": ["Klinikum Sonnenberg", "Universitätsklinik Musterstadt", "Rettungsdienst Kreis Birkenfeld", "Labor Medicum Nord"],
    "Finanz- und Versicherungswesen": ["Sparkasse Musterhausen", "Versicherungsgruppe Leuchtturm", "Genossenschaftsbank Auental"],
    "Transport und Verkehr": ["Verkehrsbetriebe Musterstadt", "Hafen Logistik Ostsee", "Regionalbahn Mittelgebirge", "Flughafen Heideland"],
    "Staat und Verwaltung": ["Landesamt Musterland", "Stadtverwaltung Lindenau", "Ministerium für Digitales Musterland", "Kreisverwaltung Birkenfeld"],
    "Medien und Kultur": ["Rundfunkanstalt Mitte", "Landesbibliothek Musterland", "Verlagshaus Morgenpost"],
    "Siedlungsabfallentsorgung": ["Entsorgungsbetriebe Kronstadt", "Abfallzweckverband Heide"],
    "Kein KRITIS": ["Muster Maschinenbau", "Möbelhaus Eiche & Co.", "Modehaus Rheinblick", "Spielwaren Kunterbunt", "Ingenieurbüro Brückner"],
}
_VORHABEN = {
    "Informationssicherheit": [
        ("ISMS-Aufbau nach ISO 27001", "Aufbau eines Informationssicherheits-Managementsystems bis zur Zertifizierungsreife.",
         "Sicherheitsmaßnahmen waren verstreut dokumentiert, Verantwortlichkeiten unklar.", "Kurzer Zeitplan bis zum Audit, viele Standorte.",
         "Schrittweise Einführung mit Risikoanalyse, Richtlinienpaket und Schulungen je Standort."),
        ("Penetrationstest der Kundenportale", "Technische Sicherheitsprüfung aller öffentlich erreichbaren Portale.",
         "Die Portale waren über Jahre gewachsen und nie gesamthaft geprüft worden.", "Tests im laufenden Betrieb ohne Ausfälle.",
         "Abgestimmte Testfenster, priorisierte Befundliste und Begleitung der Behebung."),
        ("Notfallmanagement nach BSI 200-4", "Aufbau eines Business-Continuity-Managements mit Übungen.",
         "Es gab keine geübten Wiederanlaufpläne.", "Abhängigkeiten zwischen Fachverfahren waren unbekannt.",
         "Geschäftsprozessanalyse, Notfallhandbuch und zwei Stabsrahmenübungen."),
        ("Security Operations Center", "Einrichtung eines internen SOC mit zentraler Protokollauswertung.",
         "Angriffe wurden erst spät bemerkt.", "Große Datenmengen aus heterogenen Quellen.",
         "SIEM-Einführung, Use-Case-Katalog und Rufbereitschaft im Schichtmodell."),
        ("NIS2-Umsetzungsprojekt", "Analyse und Umsetzung der Anforderungen aus NIS2.",
         "Die Betroffenheit und die Pflichten waren unklar.", "Rechtliche und technische Fragen greifen ineinander.",
         "Betroffenheitsanalyse, Gap-Analyse und Maßnahmen-Roadmap mit Meldeprozess."),
    ],
    "Softwareentwicklung": [
        ("Neuentwicklung des Kundenportals", "Ablösung des bisherigen Portals durch eine moderne Webanwendung.",
         "Das alte Portal war langsam und nicht barrierefrei.", "Anbindung mehrerer Altsysteme.",
         "Agile Entwicklung in zweiwöchigen Sprints mit API-Schicht vor den Altsystemen."),
        ("Mobile App für Außendienst", "App zur Erfassung von Aufträgen und Prüfergebnissen vor Ort.",
         "Prüfergebnisse wurden auf Papier erfasst und nachträglich abgetippt.", "Arbeit ohne Netzabdeckung.",
         "Offline-fähige App mit Synchronisation und digitaler Unterschrift."),
        ("Modernisierung einer Fachanwendung", "Überführung einer Großrechner-Anwendung in eine Java-Architektur.",
         "Wartung und Personal für das Altsystem waren kaum noch verfügbar.", "Fachlogik nur im Code dokumentiert.",
         "Schrittweise Ablösung nach dem Strangler-Muster mit automatisierten Vergleichstests."),
        ("Schnittstellenplattform", "Zentrale Integrationsplattform für den Datenaustausch mit Partnern.",
         "Jede Schnittstelle war eine Einzellösung.", "Viele Formate und Partner mit unterschiedlichem Reifegrad.",
         "API-Gateway, standardisierte Datenmodelle und Self-Service-Onboarding für Partner."),
        ("Online-Terminbuchung", "Webbasierte Terminvergabe mit Erinnerungen und Warteschlangensteuerung.",
         "Lange Telefonwarteschlangen und viele nicht wahrgenommene Termine.", "Anbindung an mehrere Kalendersysteme.",
         "Buchungsstrecke mit Erinnerungsnachrichten und Auswertung der Auslastung."),
    ],
    "Trustworthy AI": [
        ("KI-Assistent für Sachbearbeitung", "Assistenzsystem, das Vorgänge zusammenfasst und Bearbeitungsschritte vorschlägt.",
         "Hohe Fallzahlen und lange Einarbeitung neuer Mitarbeitender.", "Nachvollziehbarkeit und Datenschutz.",
         "Lokal betriebenes Sprachmodell mit Quellenangaben und menschlicher Freigabe."),
        ("Prüfung eines KI-Systems nach EU AI Act", "Einstufung und Konformitätsprüfung eines bestehenden KI-Systems.",
         "Unklar, ob das System als Hochrisiko-KI gilt.", "Wenig Dokumentation zu Trainingsdaten.",
         "Risikoklassifizierung, Dokumentationspaket und Monitoringkonzept."),
        ("Fairness-Analyse eines Scoring-Modells", "Untersuchung eines Bewertungsmodells auf Verzerrungen.",
         "Beschwerden über ungleiche Ergebnisse für einzelne Gruppen.", "Sensible Merkmale durften nicht direkt genutzt werden.",
         "Statistische Fairness-Metriken, Erklärbarkeitsanalyse und angepasste Schwellenwerte."),
        ("KI-Governance-Rahmenwerk", "Regeln, Rollen und Prozesse für den verantwortungsvollen KI-Einsatz.",
         "KI-Projekte entstanden ohne gemeinsame Leitplanken.", "Viele Fachbereiche mit unterschiedlichem Wissen.",
         "KI-Leitlinie, Use-Case-Register und Freigabegremium nach ISO 42001."),
        ("Dokumentenklassifikation mit KI", "Automatische Zuordnung eingehender Post zu Vorgängen.",
         "Posteingang wurde manuell sortiert.", "Hohe Genauigkeit gefordert, Fehler müssen erkennbar sein.",
         "Klassifikationsmodell mit Konfidenzwerten und Rückfrage bei Unsicherheit."),
    ],
    "Souveräne Cloud": [
        ("Migration in eine souveräne Cloud", "Umzug von Fachverfahren in eine in Deutschland betriebene Cloud.",
         "Eigenes Rechenzentrum am Ende der Laufzeit.", "Strenge Vorgaben zu Datenhaltung und Zugriff.",
         "Cloud-Landing-Zone, Migrationsfabrik und Betriebsübergabe."),
        ("Private-Cloud-Plattform auf Kubernetes", "Aufbau einer Container-Plattform im eigenen Rechenzentrum.",
         "Bereitstellung neuer Anwendungen dauerte Wochen.", "Betrieb ohne Abhängigkeit von US-Anbietern.",
         "Kubernetes-Plattform mit Self-Service, Monitoring und Mandantentrennung."),
        ("Open-Source-Arbeitsplatz", "Einführung einer souveränen Kollaborationsumgebung.",
         "Abhängigkeit von proprietären Bürosoftware-Lizenzen.", "Akzeptanz bei den Mitarbeitenden.",
         "Pilotgruppen, Schulungen und schrittweise Ausweitung auf alle Bereiche."),
        ("Datenplattform in souveräner Cloud", "Zentrale Datenplattform für Auswertungen und Berichte.",
         "Daten lagen in Silos, Berichte wurden manuell erstellt.", "Personenbezogene Daten und Löschfristen.",
         "Data-Lakehouse mit Rollenkonzept und automatischer Pseudonymisierung."),
    ],
}
_QUELLEN = ["ISEC", "SWE-1", "SWE-3", "DATA", "TAI", "DIG-ÖV", "SIM", "CLOUD", "BCM", "PMO"]
_KLASSEN = ["Öffentlich", "Intern", "Intern", "Intern", "Vertraulich", "Vertraulich", "Streng vertraulich"]


def _generate(n: int) -> list[dict]:
    rnd = _random.Random(4711)
    themen_alle = list(_VORHABEN)
    out, seen = [], set()
    while len(out) < n:
        sektor = rnd.choice(list(_KUNDEN))
        kunde = rnd.choice(_KUNDEN[sektor])
        haupt = rnd.choice(themen_alle)
        titel, beschr, sit, her, loe = rnd.choice(_VORHABEN[haupt])
        name = f"{titel} – {kunde}"
        if name in seen:
            continue
        seen.add(name)
        themen = [haupt] + ([rnd.choice([t for t in themen_alle if t != haupt])] if rnd.random() < .45 else [])
        jahr = rnd.randint(2017, 2026)
        monat = rnd.randint(1, 12) if jahr < 2026 else rnd.randint(1, 10)
        dauer = rnd.randint(3, 30)
        ende = jahr * 12 + monat - 1 + dauer
        laufend = ende > 2026 * 12 + 11
        nur_jahr = rnd.random() < .12
        von = str(jahr) if nur_jahr else f"{jahr}-{monat:02d}"
        bis = "" if laufend else (str(ende // 12) if nur_jahr else f"{ende // 12}-{ende % 12 + 1:02d}")
        pt = rnd.randrange(40, 2400, 10)
        art = rnd.random()
        vol = {"volumenPT": pt} if art < .45 else {"volumenEUR": pt * rnd.randrange(900, 1400, 50)} if art < .7 \
            else {"volumenPT": pt, "volumenEUR": pt * rnd.randrange(900, 1400, 50)}
        # creation date: most older, about one in eight within the last three months
        if rnd.random() < .13:
            angelegt = f"2026-{rnd.randint(10, 12):02d}-{rnd.randint(1, 18):02d}"
        else:
            j = rnd.randint(max(2024, jahr), 2026)
            angelegt = f"{j}-{rnd.randint(1, 8 if j == 2026 else 12):02d}-{rnd.randint(1, 28):02d}"
        out.append({
            "name": name, "kunde": f"{kunde} (fiktiv)", "von": von, "bis": bis, "laufend": laufend, **vol,
            "beschreibung": beschr, "situation": sit, "herausforderungen": her, "loesung": loe,
            "sonstiges": "Beispieldatensatz", "angelegt": angelegt,
            "abteilung": rnd.choice(_QUELLEN), "kritis": sektor, "themen": themen, "klassifizierung": rnd.choice(_KLASSEN),
        })
    return out


DEMO_REFERENZEN = DEMO_REFERENZEN + _generate(93)


def _slug(text: str) -> str:
    t = text.lower().translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]


# fictional SharePoint links (the domain sharepoint.example does not exist)
for _d in DEMO_REFERENZEN:
    _d.setdefault("sharepoint", f"https://sharepoint.example/sites/projektreferenzen/{_slug(_d['name'])}")


# every sample reference is marked "DUMMY" in its project name
DEMO_PREFIX = "DUMMY "
for _d in DEMO_REFERENZEN:
    if not _d["name"].startswith(DEMO_PREFIX):
        _d["name"] = DEMO_PREFIX + _d["name"]
