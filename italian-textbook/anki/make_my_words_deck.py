#!/usr/bin/env python3
"""Build an Anki deck (.apkg + .csv) from the learner's own word list.

Each note makes two cards: English -> Italian (production) and Italian -> English (recognition).
Pronunciation uses Anki's built-in text-to-speech ({{tts it_IT:...}}), so no audio files are needed.
Re-running keeps the same IDs, so re-importing updates cards instead of duplicating them.
"""
import csv
from pathlib import Path
import genanki

OUT = Path(__file__).parent

# English | Italian | Note | Example (IT) | Example (EN) | tags
WORDS = [
    # --- Home & hygiene
    ("bathroom; toilet (room)", "il bagno", "Dov'è il bagno? is the question you'll use most", "Scusi, dov'è il bagno?", "Excuse me, where's the bathroom?", "noun home"),
    ("shower", "la doccia", "fare la doccia = to have a shower", "Faccio la doccia la mattina.", "I have a shower in the morning.", "noun home"),
    ("toilet paper", "la carta igienica", "", "Manca la carta igienica.", "We're out of toilet paper.", "noun home"),
    ("hygiene", "l'igiene", "feminine: l'igiene personale", "L'igiene è importante.", "Hygiene is important.", "noun home"),
    ("shampoo", "lo shampoo", "lo, not il (word starts with s + consonant)", "Dov'è lo shampoo?", "Where's the shampoo?", "noun home"),
    ("hair (on your head)", "i capelli", "always plural · body/animal hair = il pelo", "Ho i capelli corti.", "I have short hair.", "noun body"),
    # --- Verbs
    ("I see", "vedo", "vedere · drop io: just say vedo", "Non vedo niente.", "I can't see anything.", "verb"),
    ("I go", "vado", "andare (irregular): vado, vai, va, andiamo, andate, vanno", "Vado a casa.", "I'm going home.", "verb"),
    ("I leave / I depart", "parto", "partire · past: sono partito/a", "Parto domani.", "I'm leaving tomorrow.", "verb"),
    ("I have to / I must", "devo", "dovere + infinitive (no 'to')", "Devo andare.", "I have to go.", "verb"),
    ("to feel like (doing/having)", "avere voglia di", "la voglia = desire · Ho voglia di… = I feel like…", "Ho voglia di un gelato.", "I feel like an ice cream.", "phrase avere"),
    ("to need", "avere bisogno di", "il bisogno = need · Ho bisogno di… = I need…", "Ho bisogno di aiuto.", "I need help.", "phrase avere"),
    # --- Time
    ("night", "la notte", "Buonanotte! = Good night!", "Di notte dormo.", "At night I sleep.", "noun time"),
    ("day", "il giorno", "la giornata = the day as a stretch of time (Buona giornata!)", "Che giorno è oggi?", "What day is it today?", "noun time"),
    ("week", "la settimana", "", "Ci vediamo la settimana prossima.", "See you next week.", "noun time"),
    ("month", "il mese", "", "Abito qui da un mese.", "I've been living here for a month.", "noun time"),
    ("year", "l'anno", "masculine · age: Ho … anni (avere!)", "Ho venticinque anni.", "I'm 25 years old.", "noun time"),
    ("tonight / this evening", "stasera", "sta(questa) + sera · ⚠ not 'stesera'", "Cosa fai stasera?", "What are you doing tonight?", "adverb time corrected"),
    ("time; weather", "il tempo", "Che tempo fa? = What's the weather like?", "Non ho tempo.", "I don't have time.", "noun time"),
    ("late (behind schedule)", "in ritardo", "È tardi = It's late (the hour)", "Scusa, sono in ritardo!", "Sorry, I'm late!", "phrase"),
    # --- Nature & food
    ("flower", "il fiore", "plural: i fiori", "Che bei fiori!", "What beautiful flowers!", "noun nature"),
    ("river", "il fiume", "", "Il fiume attraversa la città.", "The river crosses the city.", "noun nature"),
    ("sea; seaside", "il mare", "al mare = to/at the beach", "Andiamo al mare!", "Let's go to the beach!", "noun nature"),
    ("sun", "il sole", "C'è il sole = It's sunny", "Oggi c'è il sole.", "It's sunny today.", "noun nature"),
    ("country; village", "il paese", "both meanings, context decides", "Di che paese sei?", "What country are you from?", "noun"),
    ("city, town", "la città", "accent: à (grave) · plural doesn't change: le città", "Mi piace questa città.", "I like this city.", "noun corrected"),
    ("milk", "il latte", "", "Vorrei un bicchiere di latte.", "I'd like a glass of milk.", "noun food"),
    ("bread", "il pane", "", "Il pane è ancora caldo.", "The bread is still warm.", "noun food"),
    ("pepper (spice)", "il pepe", "bell pepper = il peperone", "Sale e pepe, per favore.", "Salt and pepper, please.", "noun food"),
    ("fish", "il pesce", "plural: i pesci", "Non mangio pesce.", "I don't eat fish.", "noun food"),
    ("salt", "il sale", "", "C'è troppo sale.", "There's too much salt.", "noun food"),
    # --- Numbers & small words
    ("number", "il numero", "⚠ venti = twenty, not 'number'", "Qual è il tuo numero?", "What's your number?", "noun corrected"),
    ("twenty", "venti", "21 ventuno · 28 ventotto · 23 ventitré", "Ho venti euro.", "I have twenty euros.", "number corrected"),
    ("a little (bit)", "un po'", "apostrophe! short for un poco", "Parlo un po' di italiano.", "I speak a little Italian.", "phrase corrected"),
    ("Where is…?", "Dov'è…?", "dove + è", "Dov'è la stazione?", "Where's the station?", "phrase question"),
    ("who", "chi", "", "Chi è?", "Who is it?", "question"),
    ("help", "l'aiuto", "masculine · Aiuto! = Help!", "Grazie per l'aiuto.", "Thanks for the help.", "noun"),
    ("ache (headache, sore throat…)", "il mal di…", "Ho mal di testa / di gola / di pancia", "Ho mal di testa.", "I have a headache.", "phrase avere health"),
    ("pain", "il dolore", "general pain · aches use mal di…", "Ho un dolore alla schiena.", "I have a pain in my back.", "noun health"),
    ("question", "la domanda", "fare una domanda = to ask a question", "Posso fare una domanda?", "Can I ask a question?", "noun"),
    # --- Good / well
    ("well (adverb: how you do something)", "bene", "Sto bene · Parli bene · NOT for describing things", "Sto bene, grazie.", "I'm well, thanks.", "adverb"),
    ("good (adjective: describes a thing)", "buono", "buona, buoni, buone · before a noun: buon (buon giorno)", "La pizza è buona.", "The pizza is good.", "adjective"),
    # --- Adjectives
    ("tired", "stanco / stanca", "plural: stanchi / stanche", "Sono stanco morto.", "I'm dead tired.", "adjective"),
    ("free (available, not busy)", "libero", "free of charge = gratis", "Sei libera stasera?", "Are you free tonight? (to a woman)", "adjective"),
    ("kind", "gentile", "same for m. and f.", "Grazie, sei molto gentile.", "Thanks, you're very kind.", "adjective"),
    ("small", "piccolo / piccola", "plural: piccoli / piccole", "La camera è piccola.", "The room is small.", "adjective"),
    ("big", "grande", "same for m. and f. · plural: grandi", "È una casa grande.", "It's a big house.", "adjective"),
    ("cold", "freddo", "I'm cold = Ho freddo · It's cold (weather) = Fa freddo", "Il caffè è freddo.", "The coffee is cold.", "adjective"),
    ("hot, warm", "caldo", "I'm hot = Ho caldo · It's hot (weather) = Fa caldo", "Il pane è caldo.", "The bread is warm.", "adjective"),
    # --- People
    ("son / daughter", "il figlio / la figlia", "⚠ foglio = sheet of paper!", "Ho una figlia di tre anni.", "I have a three-year-old daughter.", "noun people corrected"),
    ("child (little boy / little girl)", "il bambino / la bambina", "young children only", "Il bambino dorme.", "The child is sleeping.", "noun people corrected"),
    ("boy / girl (teen, young adult)", "il ragazzo / la ragazza", "also = boyfriend / girlfriend", "Chi è quella ragazza?", "Who's that girl?", "noun people corrected"),
    ("man", "l'uomo", "plural is irregular: gli uomini", "Quell'uomo è mio padre.", "That man is my father.", "noun people"),
    ("woman", "la donna", "", "Quella donna è mia madre.", "That woman is my mother.", "noun people"),
    # --- Avere expressions
    ("I'm hungry", "Ho fame.", "la fame = hunger · avere, NOT sono", "Ho una fame da lupi!", "I'm starving! (lit. hunger of wolves)", "phrase avere"),
    ("I'm cold / I'm hot (how I feel)", "Ho freddo. / Ho caldo.", "avere, NOT sono (sono freddo = I'm a cold person)", "Ho freddo, chiudi la finestra.", "I'm cold, close the window.", "phrase avere"),
    ("I'm right", "Ho ragione.", "avere · You're right = Hai ragione", "Te l'avevo detto: ho ragione io!", "I told you: I'm right!", "phrase avere"),
    ("I'm wrong", "Ho torto.", "avere", "Ok, hai ragione, ho torto.", "OK, you're right, I'm wrong.", "phrase avere"),
    # --- There is / weather
    ("there is", "c'è", "⚠ è has a grave accent (è), not é", "C'è un bar qui vicino?", "Is there a bar near here?", "phrase corrected"),
    ("there are", "ci sono", "", "Ci sono tanti turisti.", "There are lots of tourists.", "phrase"),
    ("it's hot / it's cold (weather)", "fa caldo / fa freddo", "weather uses fare", "Oggi fa un caldo pazzesco!", "It's crazy hot today!", "phrase weather"),
    ("the weather's nice / bad", "fa bel tempo / fa brutto tempo", "", "Se fa bel tempo, andiamo al mare.", "If the weather's nice, we'll go to the beach.", "phrase weather"),
    ("it's cloudy / it's sunny", "è nuvoloso / c'è il sole", "è soleggiato is correct but sounds formal (forecasts)", "È nuvoloso, ma non piove.", "It's cloudy, but it's not raining.", "phrase weather"),
    ("it's raining", "piove", "piovere · It rained = è piovuto / ha piovuto", "Piove, prendi l'ombrello.", "It's raining, take the umbrella.", "phrase weather"),
    ("it's snowing", "nevica", "nevicare · la neve = snow", "Nevica in montagna.", "It's snowing in the mountains.", "phrase weather"),
]

CSS = """
.card { font-family: -apple-system, 'Segoe UI', Roboto, sans-serif; font-size: 22px; text-align: center;
        color: #1d2430; background: #fff; padding: 20px 14px; }
.nightMode.card, .night_mode .card { color: #e8eaed; background: #1f2125; }
.prompt { font-size: 26px; font-weight: 600; }
.label { font-size: 12px; letter-spacing: 1.2px; text-transform: uppercase; color: #0b7a4b; margin-bottom: 8px; }
.it { font-size: 32px; font-weight: 700; color: #0b7a4b; }
.nightMode .it, .night_mode .it { color: #4fd18b; }
.note { font-size: 16px; color: #6b7280; margin-top: 10px; }
.ex { margin-top: 22px; padding-top: 14px; border-top: 1px solid #d9dde3; font-size: 19px; }
.ex .en { color: #6b7280; font-size: 16px; margin-top: 4px; }
hr#answer { border: none; border-top: 1px solid #d9dde3; margin: 18px 0; }
"""

MODEL = genanki.Model(
    1607392319, "Italiano Diretto – Word (EN↔IT)",
    fields=[{"name": "English"}, {"name": "Italian"}, {"name": "Note"},
            {"name": "ExampleIT"}, {"name": "ExampleEN"}],
    templates=[
        {
            "name": "English → Italian (say it)",
            "qfmt": '<div class="label">Say it in Italian</div><div class="prompt">{{English}}</div>',
            "afmt": ('{{FrontSide}}<hr id="answer"><div class="it">{{Italian}}</div>{{tts it_IT:Italian}}'
                     '{{#Note}}<div class="note">{{Note}}</div>{{/Note}}'
                     '{{#ExampleIT}}<div class="ex">{{ExampleIT}} {{tts it_IT:ExampleIT}}'
                     '<div class="en">{{ExampleEN}}</div></div>{{/ExampleIT}}'),
        },
        {
            "name": "Italian → English (understand it)",
            "qfmt": '<div class="label">What does it mean?</div><div class="it">{{Italian}}</div>{{tts it_IT:Italian}}',
            "afmt": ('{{FrontSide}}<hr id="answer"><div class="prompt">{{English}}</div>'
                     '{{#Note}}<div class="note">{{Note}}</div>{{/Note}}'
                     '{{#ExampleIT}}<div class="ex">{{ExampleIT}} {{tts it_IT:ExampleIT}}'
                     '<div class="en">{{ExampleEN}}</div></div>{{/ExampleIT}}'),
        },
    ],
    css=CSS,
)

DECK = genanki.Deck(2059400110, "Italiano Diretto::My Words 01")

for en, it, note, ex_it, ex_en, tags in WORDS:
    DECK.add_note(genanki.Note(model=MODEL, fields=[en, it, note, ex_it, ex_en],
                               tags=tags.split(), guid=genanki.guid_for("mywords01", it)))

genanki.Package(DECK).write_to_file(OUT / "Italian_My_Words_01.apkg")

with open(OUT / "Italian_My_Words_01.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    for en, it, note, ex_it, ex_en, tags in WORDS:
        back = it + (f" — {note}" if note else "") + (f"<br>{ex_it} ({ex_en})" if ex_it else "")
        w.writerow([en, back, tags])

print(f"{len(WORDS)} notes → {2 * len(WORDS)} cards")
