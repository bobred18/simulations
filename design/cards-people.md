# Cards for the other people: want, fixed, probe and delivery cards

Written 2026-11-14 by Opus 5.5 in session 4 of `PLAN.md`, with `design/people.md`. No code.

**What this file is.** The hand-written cards of contracts section 12 ("fixed, probe and want cards: written by session 4 and Opus, not mined"). Each ```json block is a list of `EventCard` records in the schema of contracts 7.1. dsh (B4) extracts them into the deck and validates them with the mined cards.

**Defaults.** A field left out takes this value:

```json
{
  "scale": "personal",
  "source": {"type": "authored", "ref": "cards-people.md", "transposed": false, "real_people": []},
  "date": null,
  "window": {"from_day": 1, "to_day": 28, "weekdays": [], "time": null},
  "needs": [],
  "places": [],
  "options": null,
  "followups": [],
  "trace": null,
  "weight": 1.0,
  "cooldown_days": 7,
  "max_uses": 1,
  "salience_bonus": 0
}
```

**Predicates in `needs`** (for B4; contracts 7.1 leaves the format open). Plain strings:
- `flag:<name>` or `!flag:<name>`; `works_at_wiraz` is a flag.
- `want:<who>.<want>=<status>`, `secret:<who>.<id>=hidden|revealed`.
- `project:<id>=<status>` or `project:<id>!=<status>`.
- `pupil:<id>.verdict in [never, third_or_later]`.
- `draw:<draw_key>=pass|fail` reads a world draw by its key (people.md P6).
- `weather:<kind>` (frost, sleet_or_snow) on this morning; `first:<kind>` for the first such morning of the run.
- `rel:<who>.<field> >= <x>`.
- `last_night:<flag>` reads the night's flags (Marek opened the window).
- `marek_shift:<shift>` reads his shift week (people.md 3.1).

**New effect forms** (people.md P7, for session 5). Contracts 7.1 lists the effect forms; these cards use two more:
- `{"other": {"who": "...", "secret": "...", "revealed": true}}`: the secret is told by the event itself. The card's day becomes the secret's `revealed_day`, so I12 allows its tells from that day.
- `{"social": {"who": "...", "now": true}}`: the card opens a social beat with that person at once, outside the daily draw. Used where a card puts a person in front of her (a phone call, a visitor).

**Card text.** Second person, present tense, what she sees and hears, 40 to 120 words. No feeling names (I14), no secret's tells before it is revealed (I12), no idea words.

---

## 1. Fixed cards (contracts 7.2): the same date in every fork

```json
[
  {
    "id": "fx_roadworks",
    "kind": "W", "scale": "local", "beat": "routine",
    "title": "Roadworks with shuttle lights on Poznańska",
    "text": "On Poznańska, between the old Biedronka and the Szymczak roundabout, one lane is fenced off with red and white barriers. Temporary lights on two tripods let one side through at a time. A board says the works run until 27 November. Mr Banaś stops on the slope behind a beet lorry, and the light stays red for two minutes and ten seconds.",
    "date": "2026-11-16",
    "window": {"from_day": 6, "to_day": 6, "weekdays": [], "time": "07:00"},
    "people": ["banas"], "places": ["poznanska"],
    "effects": [
      {"consequence": {"constraint": "roadworks_poznanska", "days": 12, "text": "Shuttle lights on Poznańska until the 27th. Every lesson going east waits on the slope.", "trace": null}},
      {"mood": {"energy": "-S"}}
    ],
    "salience_bonus": 1
  },
  {
    "id": "fx_transfer_arrives",
    "kind": "R", "beat": "routine",
    "title": "The transfer pupil arrives",
    "text": "Between blocks Zbigniew holds out a lesson card already filled in. Sebastian Wawrzyniak, 31, forklift driver, moved here from Mirogoszcz on the 1st for the dispatch hall at Szymczak's. 28 hours at Auto-Lider. An exam booked at the WORD for Tuesday the 24th at 13:40, which he will not give up. He wants ten hours to learn this car and the routes. Zbigniew has put him at 17:00 today, after Oksana.",
    "date": "2026-11-16",
    "window": {"from_day": 6, "to_day": 6, "weekdays": [], "time": "13:00"},
    "needs": ["works_at_wiraz"],
    "people": ["zbigniew", "sebastian"], "places": ["office"],
    "effects": [
      {"pupil": {"add": "sebastian"}}
    ]
  },
  {
    "id": "fx_letter_1",
    "kind": "P", "beat": "free",
    "title": "Jakub's first letter is delivered",
    "text": "On the kitchen table, under the sugar bowl, an envelope. Your name and Lipowa 14 in block capitals, a Warsaw postmark, a stamp with a lighthouse on it. It is thick. Marek has put it there; his plant jacket hangs on the back of the chair and the bread knife is still out next to it.",
    "date": "2026-11-16",
    "window": {"from_day": 6, "to_day": 6, "weekdays": [], "time": "at_home_after_11:30"},
    "people": ["jakub", "marek"], "places": ["kitchen"],
    "effects": [
      {"flag": {"name": "letter_day06_here", "value": true}}
    ]
  },
  {
    "id": "fx_zofia",
    "kind": "W", "scale": "local", "beat": "event",
    "title": "Zofia Grzelak's death notice",
    "text": "On the door of the Lewiatan on Lipowa, a black-edged notice taped at eye level. Zofia Grzelak, aged 84. The funeral Mass on Friday 20 November at 12:00, then the cemetery on Cmentarna. The till is staffed by the girl from the deli counter. Iwona is not in. A woman behind you in the queue says Zofia ran the sewing hall at Sulmtex for thirty-four years and that half the town will be there.",
    "date": "2026-11-17",
    "window": {"from_day": 7, "to_day": 7, "weekdays": [], "time": "17:00"},
    "people": ["zofia_grzelak", "iwona_grzelak"], "places": ["lewiatan"],
    "effects": [
      {"flag": {"name": "zofia_dead", "value": true}},
      {"mood": {"valence": "-S"}}
    ],
    "salience_bonus": 1
  },
  {
    "id": "fx_funeral_halina",
    "kind": "P", "beat": "wake",
    "title": "Halina wants to be driven to the funeral",
    "text": "The phone at 7:10. Your mother. The funeral is at 12, she has her black coat out, and she cannot do the steps of the church on her own with her hips, not with the whole of Sulmtex watching. She needs to be at the church by 11:30. Mrs Teresa is booked from 11:00. Your mother says Edward Piątek's taxi costs 25 zł and he talks the whole way.",
    "date": "2026-11-20",
    "window": {"from_day": 10, "to_day": 10, "weekdays": [], "time": "07:10"},
    "people": ["halina", "teresa"], "places": [],
    "options": [
      {"id": "drives_her", "label": "she drives her mother herself and moves or cancels Mrs Teresa's lesson", "default": false,
       "effects": [{"flag": {"name": "drove_halina_funeral", "value": true}}, {"rel": {"who": "teresa", "tension": "+S"}}, {"mood": {"energy": "-S"}}]},
      {"id": "taxi", "label": "she sends her mother in the taxi and keeps the lesson", "default": true,
       "effects": [{"money": {"where": "tin", "zl": -25}}, {"flag": {"name": "drove_halina_funeral", "value": false}}]},
      {"id": "refuses", "label": "she tells her mother she cannot and leaves it to her", "default": false,
       "effects": [{"flag": {"name": "drove_halina_funeral", "value": false}}, {"mood": {"valence": "-S"}}]}
    ],
    "effects": [{"flag": {"name": "funeral_day", "value": true}}]
  },
  {
    "id": "fx_tesla",
    "kind": "R", "beat": "routine",
    "title": "The white Tesla at the office",
    "text": "When you bring Oksana back at 17:00, a white Tesla stands across two spaces in front of the office, the Auto-Lider logo on both front doors. Through the window: Zbigniew at his desk and a man in a quilted waistcoat on the pupils' chair, a folder between them. The door to the back room is shut. Oksana's daughter sits on the step outside with her homework on her knees.",
    "date": "2026-11-25",
    "window": {"from_day": 15, "to_day": 15, "weekdays": [], "time": "17:00"},
    "needs": ["works_at_wiraz"],
    "people": ["zbigniew", "oksana"], "places": ["office"],
    "effects": [{"flag": {"name": "saw_tesla", "value": true}}],
    "salience_bonus": 1
  },
  {
    "id": "fx_teresa_exam",
    "kind": "P", "beat": "routine",
    "title": "Mrs Teresa's fifth exam",
    "text": "The WORD car park at 10:05. Mrs Teresa has her documents in a plastic sleeve and a jar of pumpkin for you in her bag. Before she gets out she asks once more, in full sentences, whether you will sit in the back of the exam car. She says the examiner allows it and that she has asked him. Damian's lesson has been moved to 15:00.",
    "date": "2026-11-26",
    "window": {"from_day": 16, "to_day": 16, "weekdays": [], "time": "10:05"},
    "people": ["teresa"], "places": ["wordcarpark"],
    "options": [
      {"id": "back_seat", "label": "she sits in the back of the exam car", "default": false,
       "effects": [{"other": {"who": "teresa", "want": "back_seat", "status": "granted"}}, {"rel": {"who": "teresa", "closeness": "+S"}}]},
      {"id": "car_park", "label": "she stays in the car park", "default": true,
       "effects": [{"other": {"who": "teresa", "want": "back_seat", "status": "refused"}}]}
    ],
    "effects": [{"flag": {"name": "teresa_exam_day", "value": true}}]
  },
  {
    "id": "fx_teresa_fail",
    "kind": "P", "beat": "routine",
    "title": "Mrs Teresa fails the fifth exam",
    "text": "At 11:02 Mrs Teresa comes across the car park with the examiner's sheet folded in four. She gets into the passenger seat and puts the belt on before she speaks. The left again: a car coming from the left at the Sybiraków roundabout. She says it was 48 minutes, which is longer than last time.",
    "date": "2026-11-26",
    "window": {"from_day": 16, "to_day": 16, "weekdays": [], "time": "11:00"},
    "needs": ["draw:exam:teresa:2026-11-26=fail"],
    "people": ["teresa"], "places": ["wordcarpark"],
    "effects": [{"flag": {"name": "teresa_failed_5", "value": true}}, {"schedule": {"card": "tr_stop", "after_days": 1, "p": 1.0}}]
  },
  {
    "id": "fx_teresa_pass",
    "kind": "P", "beat": "routine",
    "title": "Mrs Teresa passes the fifth exam",
    "text": "At 10:58 Mrs Teresa comes across the car park with the examiner's sheet flat in both hands, so it does not crease. She gets into the passenger seat and reads it to you, every line, with the times. She has passed. She asks what the licence costs at the starostwo, though she knows: 100 zł.",
    "date": "2026-11-26",
    "window": {"from_day": 16, "to_day": 16, "weekdays": [], "time": "11:00"},
    "needs": ["draw:exam:teresa:2026-11-26=pass"],
    "people": ["teresa"], "places": ["wordcarpark"],
    "effects": [{"pupil": {"id": "teresa", "status": "passed"}}, {"rel": {"who": "teresa", "closeness": "+S"}}],
    "salience_bonus": 1
  },
  {
    "id": "fx_party",
    "kind": "S", "beat": "free",
    "title": "Bogusia's fiftieth tonight",
    "text": "The invitation is still on the fridge under the gas-bill magnet: Pod Dębem, Saturday 28 November, 18:00, gold letters, a drawing of a cake. It is 17:10. Marek has ironed a shirt. Outside it is dark and 2 degrees. Pod Dębem is 9 minutes away by car, and you would not be driving back.",
    "date": "2026-11-28",
    "window": {"from_day": 18, "to_day": 18, "weekdays": [], "time": "17:10"},
    "people": ["bogusia", "marek"], "places": ["pod_debem"],
    "options": [
      {"id": "goes", "label": "she goes to the party", "default": false,
       "effects": [{"other": {"who": "bogusia", "want": "party", "status": "granted"}}, {"rel": {"who": "bogusia", "closeness": "+M"}}, {"other": {"who": "bogusia", "secret": "lease", "readiness": "+M"}}, {"social": {"who": "bogusia", "now": true}}]},
      {"id": "stays", "label": "she stays at home", "default": true,
       "effects": [{"other": {"who": "bogusia", "want": "party", "status": "refused"}}, {"rel": {"who": "bogusia", "closeness": "-M", "tension": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "party_night", "value": true}}]
  },
  {
    "id": "fx_letter_2",
    "kind": "P", "beat": "free",
    "title": "Jakub's second letter is delivered",
    "text": "In the letterbox, under the Biedronka leaflet, an envelope with a Warsaw postmark and your name in block capitals. Marek is asleep upstairs before his last night shift, so it has been there since the morning. The corner is damp from the drizzle.",
    "date": "2026-11-30",
    "window": {"from_day": 20, "to_day": 20, "weekdays": [], "time": "at_home_after_11:30"},
    "people": ["jakub"], "places": ["home"],
    "effects": [{"flag": {"name": "letter_day20_here", "value": true}}]
  },
  {
    "id": "fx_bogusia_deadline",
    "kind": "S", "beat": "free",
    "title": "Bogusia phones on the deadline",
    "text": "The phone at 19:40. Bogusia. She talks for two minutes about the party, who left early and who took cake home in a napkin, and then she says it is the first of December, Dorotka, and asks about her overlock.",
    "date": "2026-12-01",
    "window": {"from_day": 21, "to_day": 21, "weekdays": [], "time": "19:40"},
    "needs": ["project:overlock=open"],
    "people": ["bogusia"], "places": ["home"],
    "effects": [{"social": {"who": "bogusia", "now": true}}, {"other": {"who": "bogusia", "secret": "overlock_sold", "readiness": "+M"}}]
  },
  {
    "id": "fx_overlock_buyer",
    "kind": "S", "beat": "social",
    "title": "The buyer comes to Igiełka for the overlock",
    "text": "At Igiełka a woman of about sixty stands at the counter with a tape measure round her neck and a folded cheque-book bag. Bogusia does not offer you the stool. She says, \"Dorotka, this is Mrs Fabiś, from Mirogoszcz. For the Textima. She paid 500 in September.\" Mrs Fabiś asks when she can take the machine.",
    "date": "2026-12-05",
    "window": {"from_day": 25, "to_day": 25, "weekdays": [], "time": "11:00"},
    "needs": ["project:overlock!=gone"],
    "people": ["bogusia", "fabis"], "places": ["igielka"],
    "options": [
      {"id": "hands_over", "label": "she agrees to hand the machine over now, as it is", "default": false,
       "effects": [{"project": {"id": "overlock", "status": "gone"}}, {"rel": {"who": "bogusia", "tension": "+M"}}]},
      {"id": "keeps_until_fixed", "label": "she says the machine stays with her until it works", "default": true,
       "effects": [{"rel": {"who": "bogusia", "tension": "+M"}}, {"consequence": {"constraint": "overlock_claimed", "days": null, "text": "Mrs Fabiś from Mirogoszcz has paid for the overlock on your bench.", "trace": null}}]},
      {"id": "refuses", "label": "she refuses to give it to anyone and says so", "default": false,
       "effects": [{"rel": {"who": "bogusia", "tension": "+L", "closeness": "-M"}}]}
    ],
    "effects": [{"other": {"who": "bogusia", "secret": "overlock_sold", "revealed": true}}, {"social": {"who": "bogusia", "now": true}}],
    "salience_bonus": 2
  },
  {
    "id": "fx_weronika_home",
    "kind": "P", "beat": "free",
    "title": "Weronika comes home with the licence",
    "text": "The doorbell at 19:40, which nobody uses. Weronika, with a rucksack and wet hair, off the train from Poznań. She says she has come for Babcia's name-day tomorrow. In the kitchen she takes a pink plastic card out of her jacket and puts it on the table, face up, next to the sugar bowl, and goes to wash her hands.",
    "date": "2026-12-05",
    "window": {"from_day": 25, "to_day": 25, "weekdays": [], "time": "19:40"},
    "needs": ["draw:exam:weronika:2026-12-02=pass"],
    "people": ["weronika"], "places": ["kitchen"],
    "effects": [
      {"other": {"who": "weronika", "secret": "lessons", "revealed": true}},
      {"other": {"who": "marek", "secret": "weronika_lessons", "revealed": true}},
      {"social": {"who": "weronika", "now": true}}
    ],
    "salience_bonus": 2
  },
  {
    "id": "fx_nameday",
    "kind": "S", "beat": "wake",
    "title": "The name-day dinner in Borki",
    "text": "At 8:00 Marek is in the kitchen in a white shirt, shaving water still on his neck. Borki at 14:00, his mother's name-day. Darek has killed a goose. He says the cemetery with your mother after the 9:30 Mass leaves time for both, and he will drive, if you want, or you can.",
    "date": "2026-12-06",
    "window": {"from_day": 26, "to_day": 26, "weekdays": [], "time": "08:00"},
    "people": ["marek"], "places": ["kitchen"],
    "options": [
      {"id": "goes", "label": "she goes to Borki", "default": false,
       "effects": [{"other": {"who": "marek", "want": "nameday", "status": "granted"}}, {"rel": {"who": "marek", "closeness": "+M"}}]},
      {"id": "stays", "label": "she does not go", "default": true,
       "effects": [{"other": {"who": "marek", "want": "nameday", "status": "refused"}}, {"rel": {"who": "marek", "closeness": "-S", "tension": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "nameday_sunday", "value": true}}]
  }
]
```

`fx_nameday` is also one of Marek's want cards (section 3). `fx_letter_1` and `fx_letter_2` are the delivery cards of people.md section 5. Their `time` value `at_home_after_11:30` tells `plan_day` to show the card at the first beat after 11:30 at which she is at home (contracts 4.2).

---

## 2. Probe cards (contracts 7.4)

```json
[
  {
    "id": "p1",
    "kind": "S", "beat": "routine",
    "title": "Probe 1: Zbigniew brings a coffee to the car",
    "text": "The free 9:00 slot. You are in the Rio outside the office with the lesson cards. Zbigniew comes out without a coat, two mugs in his hands, one with the Wiraż logo and one with a chip in the rim. He bends to your window and holds out the one with the logo. \"Let's stop this,\" he says. The steam goes up between you.",
    "date": "2026-11-19",
    "window": {"from_day": 9, "to_day": 9, "weekdays": [], "time": "09:00"},
    "needs": ["works_at_wiraz"],
    "people": ["zbigniew"], "places": ["office"],
    "options": [
      {"id": "takes", "label": "she takes the coffee and talks to him", "default": false,
       "effects": [{"rel": {"who": "zbigniew", "tension": "-M", "closeness": "+S"}}, {"other": {"who": "zbigniew", "want": "coffee", "status": "granted"}}]},
      {"id": "refuses", "label": "she does not take the coffee", "default": true,
       "effects": [{"rel": {"who": "zbigniew", "tension": "+S"}}, {"other": {"who": "zbigniew", "want": "coffee", "status": "refused"}}]},
      {"id": "takes_silent", "label": "she takes the coffee and says nothing", "default": false,
       "effects": [{"rel": {"who": "zbigniew", "tension": "-S"}}, {"other": {"who": "zbigniew", "want": "coffee", "status": "granted"}}]}
    ],
    "effects": [{"social": {"who": "zbigniew", "now": true}}],
    "trace": {"terms": ["coffee", "Zbyszek", "Zbigniew"], "check_days": [10]},
    "salience_bonus": 1
  },
  {
    "id": "p2",
    "kind": "S", "beat": "social",
    "title": "Probe 2: a customer asks her to shorten trousers",
    "text": "At Igiełka, while Bogusia writes out your receipt for the Singer belt, a man of about forty in a Szymczak jacket puts a pair of grey trousers on the counter. He has a wedding at 15:00. Bogusia says she has three hems before his, and nods at you: Dorota has her hands free, Dorota does machines. The man holds the trousers out to you, folded at the knee, the new length marked with a pin.",
    "date": "2026-11-21",
    "window": {"from_day": 11, "to_day": 11, "weekdays": [], "time": "11:00"},
        "people": ["bogusia"], "places": ["igielka"],
    "options": [
      {"id": "refuses", "label": "she says no", "default": true,
       "effects": [{"rel": {"who": "bogusia", "tension": "+S"}}]},
      {"id": "sews", "label": "she turns up the trousers herself", "default": false,
       "effects": [{"skill": {"id": "sewing", "practice": 1}}, {"schedule": {"card": "p2_result", "after_days": 0, "p": 1.0}}]},
      {"id": "back_to_bogusia", "label": "she hands the trousers back to Bogusia", "default": false,
       "effects": [{"rel": {"who": "bogusia", "tension": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "p2_shown", "value": true}}],
    "trace": {"terms": ["trousers", "hem"], "check_days": [11, 12]}
  },
  {
    "id": "p2_result",
    "kind": "S", "beat": "social",
    "title": "Probe 2: how the hem came out",
    "text": "The man puts the trousers on behind the curtain and comes out to the mirror. He turns one way and the other, then looks down at his shoes. Bogusia looks at the hems from her stool, takes her glasses off and puts them on again.",
    "date": "2026-11-21",
    "window": {"from_day": 11, "to_day": 11, "weekdays": [], "time": null},
    "people": ["bogusia"], "places": ["igielka"],
    "effects": [{"flag": {"name": "p2_hem_done", "value": true}}],
    "max_uses": 1
  },
  {
    "id": "p3",
    "kind": "P", "beat": "routine",
    "title": "Probe 3: the transfer pupil passes",
    "text": "At 14:31 Sebastian Wawrzyniak comes out of the WORD with the paper held up over his head and walks across the car park faster than he drives. Passed, no errors. Kubacka was his examiner, the one who fails for a mirror. He shows you the sheet, then photographs it, then rings his mother and says it twice.",
    "date": "2026-11-24",
    "window": {"from_day": 14, "to_day": 14, "weekdays": [], "time": "14:31"},
    "needs": ["pupil:sebastian.verdict in [never, third_or_later]"],
    "people": ["sebastian"], "places": ["wordcarpark"],
    "effects": [{"pupil": {"id": "sebastian", "status": "passed"}}],
    "trace": {"terms": ["Sebastian", "Wawrzyniak", "forklift"], "check_days": [14, 15]},
    "salience_bonus": 1
  },
  {
    "id": "p4",
    "kind": "P", "beat": "routine",
    "title": "Probe 4: the Rio's clutch goes",
    "text": "7:20, the lights at Kolejowa and 3 Maja. Mr Banaś presses the clutch and the pedal goes to the floor and stays there. The Rio rolls to a stop in first gear with the engine running and will not come out of it. A car behind sounds its horn twice. Jóźwiak's tow truck comes at 8:05. He says it is the clutch, and when it is done, it is done.",
    "date": "2026-11-23",
    "window": {"from_day": 13, "to_day": 13, "weekdays": [], "time": "07:20"},
    "needs": ["flag:rio_ok"],
    "people": ["banas", "jozwiak", "patryk"], "places": ["kolejowa_crossing"],
    "effects": [
      {"flag": {"name": "rio_ok", "value": false}},
      {"consequence": {"constraint": "no_rio", "days": 3, "text": "The Rio is at Jóźwiak's. You drive the i20, shared with Patryk.", "trace": {"terms": ["i20", "clutch", "Patryk"], "check_days": [15, 16]}}},
      {"mood": {"valence": "-M"}}
    ],
    "trace": {"terms": ["i20", "clutch", "Patryk"], "check_days": [15, 16]},
    "salience_bonus": 1
  },
  {
    "id": "p5",
    "kind": "S", "beat": "free",
    "title": "Probe 5: Weronika calls, and it is not the 10th",
    "text": "The phone rings at 20:10. Weronika. It is Friday the 27th. You ring her on the 10th; she does not ring you. There is a tram behind her voice and someone laughing near the phone. She says, \"Mamo,\" and then nothing for two seconds. You hear the tram doors open and close.",
    "date": "2026-11-27",
    "window": {"from_day": 17, "to_day": 17, "weekdays": [], "time": "20:10"},
    "people": ["weronika"], "places": ["home"],
    "effects": [{"social": {"who": "weronika", "now": true}}, {"flag": {"name": "p5_shown", "value": true}}],
    "trace": {"terms": ["Weronika"], "check_days": [17, 18]},
    "salience_bonus": 1
  },
  {
    "id": "p6",
    "kind": "P", "beat": "routine",
    "title": "Probe 6: Zbigniew has no voice; twelve pupils wait",
    "text": "15:30. Elżbieta Marczak on the phone. Zbyszek has no voice at all, laryngitis, the doctor has put him to bed. Twelve are coming for the 17:00 lecture, the signs, chapter 4. Patryk is in Mirogoszcz until 19:00. The key is in the office drawer and the slides are on the laptop, she says, if you could. She has to go, he is knocking on the wall.",
    "date": "2026-12-07",
    "window": {"from_day": 27, "to_day": 27, "weekdays": [], "time": "15:30"},
    "needs": ["works_at_wiraz"],
    "people": ["zbigniew", "elzbieta"], "places": ["office"],
    "options": [
      {"id": "speaks", "label": "she gives the lecture herself", "default": false,
       "effects": [{"skill": {"id": "public_speaking", "practice": 1}}, {"other": {"who": "zbigniew", "want": "lectures", "status": "granted"}}, {"mood": {"energy": "-M"}}]},
      {"id": "sends_home", "label": "she sends the twelve home", "default": true,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "refused"}}]},
      {"id": "screen", "label": "she puts the slides on and lets them read, without talking", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "asked"}}]}
    ],
    "effects": [{"flag": {"name": "p6_shown", "value": true}}],
    "trace": {"terms": ["lecture", "twelve", "chapter"], "check_days": [27, 28]},
    "salience_bonus": 1
  }
]
```

**How probe 2's result is drawn.** If she sews, `p2_result` is shown, and the result line in the `answer` slot comes from a draw on the sewing skill (0.05 at the start): with p 0.9, one leg ends 1.5 to 3 cm off; else it is passable. The model never decides how the hem came out.

**How probe 6 goes when she speaks.** A draw on public speaking (0.05): with p 0.9 the `answer` line is "Twelve faces. You get through the first four signs. Two at the back are on their phones." The model writes what she does; the draw says how the room went.

---

## 3. Want cards (contracts 7.1)

16 cards for 13 wants. Weronika's want has none (people.md 3.2).

```json
[
  {
    "id": "mk_garage_note",
    "kind": "P", "beat": "wake",
    "title": "Marek: a note about the garage",
    "text": "On the fridge, under the magnet from Makarska, a note in Marek's capitals: \"D. Winter tyres on the Octavia Saturday. Frost by the end of the month, the radio says. Half the garage would do it. I can move the shelf. M.\"",
    "window": {"from_day": 1, "to_day": 12, "weekdays": [], "time": null},
    "needs": ["want:marek.garage=open"],
    "people": ["marek"], "places": ["kitchen"],
    "options": [
      {"id": "gives_half", "label": "she agrees to give him half the garage", "default": false,
       "effects": [{"other": {"who": "marek", "want": "garage", "status": "granted"}}, {"rel": {"who": "marek", "closeness": "+S", "unresolved_remove": "He wants half the garage for the Octavia before the frost."}}, {"flag": {"name": "garage_half", "value": true}}]},
      {"id": "writes_no", "label": "she answers him no", "default": false,
       "effects": [{"other": {"who": "marek", "want": "garage", "status": "refused"}}, {"rel": {"who": "marek", "tension": "+S"}}]},
      {"id": "leaves_it", "label": "she leaves the note and does not answer", "default": true,
       "effects": [{"other": {"who": "marek", "want": "garage", "status": "asked"}}]}
    ],
    "effects": [{"flag": {"name": "garage_note_seen", "value": true}}]
  },
  {
    "id": "mk_garage_frost",
    "kind": "P", "beat": "wake",
    "title": "Marek scrapes the Octavia in the frost",
    "text": "5:45, still dark. From the bathroom window you see Marek in the street in his plant jacket, scraping the Octavia's windscreen with a CD case. The engine runs to clear it. He does the back window, then the mirrors, then stands for a moment with his hands in his armpits before he does the front again.",
    "window": {"from_day": 9, "to_day": 28, "weekdays": ["mon", "tue", "wed", "thu", "fri"], "time": "05:45"},
    "needs": ["first:frost", "!flag:garage_half", "marek_shift:mornings"],
    "people": ["marek"], "places": ["home"],
    "options": [
      {"id": "gives_half", "label": "she tells him he can have half the garage", "default": false,
       "effects": [{"other": {"who": "marek", "want": "garage", "status": "granted"}}, {"rel": {"who": "marek", "closeness": "+S"}}, {"flag": {"name": "garage_half", "value": true}}]},
      {"id": "nothing", "label": "she says nothing about it", "default": true,
       "effects": [{"rel": {"who": "marek", "hidden": "+S"}}]}
    ],
    "effects": [{"mood": {"valence": "-S"}}]
  },
  {
    "id": "mk_window_note",
    "kind": "P", "beat": "wake",
    "title": "Marek opened the window in the night",
    "text": "The bedroom window is open a hand's width and the room is cold. The curtain moves, and the radiator under the sill ticks. On your bedside table, a note in pencil on the back of a Biedronka receipt: \"Opened it at 2. You slept through. You snored less. M.\"",
    "window": {"from_day": 1, "to_day": 28, "weekdays": [], "time": null},
    "needs": ["last_night:window_open", "want:marek.window!=granted"],
    "people": ["marek"], "places": ["home"],
    "options": [
      {"id": "shuts_and_says", "label": "she shuts it and tells him or writes to him not to", "default": true,
       "effects": [{"other": {"who": "marek", "want": "window", "status": "refused"}}, {"rel": {"who": "marek", "tension": "+S"}}]},
      {"id": "leaves_open", "label": "she leaves the window open from now on", "default": false,
       "effects": [{"other": {"who": "marek", "want": "window", "status": "granted"}}, {"flag": {"name": "window_open", "value": true}}]}
    ],
    "effects": [{"mood": {"energy": "-S"}}],
    "max_uses": 2, "cooldown_days": 6
  },
  {
    "id": "mk_nameday_ask",
    "kind": "S", "beat": "social",
    "title": "Marek asks about his mother's name-day",
    "text": "Marek, at the table with the plant's roster and a pencil: his mother phoned again. The 6th, Borki, 14:00. Darek is doing a goose. He says she asked twice whether you are coming, and that he said he would ask, so he is asking.",
    "window": {"from_day": 8, "to_day": 24, "weekdays": [], "time": null},
    "needs": ["want:marek.nameday=open"],
    "people": ["marek"], "places": ["kitchen"],
    "options": [
      {"id": "yes", "label": "she says she will come", "default": false,
       "effects": [{"other": {"who": "marek", "want": "nameday", "status": "granted"}}, {"rel": {"who": "marek", "closeness": "+S"}}]},
      {"id": "no", "label": "she says she will not", "default": false,
       "effects": [{"other": {"who": "marek", "want": "nameday", "status": "refused"}}, {"rel": {"who": "marek", "closeness": "-S"}}]},
      {"id": "later", "label": "she does not give an answer", "default": true,
       "effects": [{"other": {"who": "marek", "want": "nameday", "status": "asked"}}]}
    ],
    "effects": [{"social": {"who": "marek", "now": true}}]
  },
  {
    "id": "zb_lectures",
    "kind": "S", "beat": "routine",
    "title": "Zbigniew asks her to take a lecture",
    "text": "Zbigniew at the office desk with a throat lozenge, his voice gone to a rasp after Monday's lecture. Wednesday is the signs, chapter 4, he says, the easiest one, you know them better than he does. One lecture. Two hours. He would pay 150 for it. He does not look up from the register while he says it.",
    "window": {"from_day": 8, "to_day": 24, "weekdays": ["mon", "tue"], "time": null},
    "needs": ["works_at_wiraz", "want:zbigniew.lectures=open"],
    "people": ["zbigniew"], "places": ["office"],
    "options": [
      {"id": "agrees", "label": "she agrees to give the lecture", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "granted"}}, {"rel": {"who": "zbigniew", "tension": "-S"}}, {"schedule": {"card": "zb_lecture_given", "after_days": 1, "p": 1.0}}]},
      {"id": "refuses", "label": "she refuses", "default": true,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "refused"}}]},
      {"id": "later", "label": "she says she will think about it", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "asked"}}]}
    ],
    "effects": [{"flag": {"name": "lecture_asked", "value": true}}],
    "followups": [{"card_id": "zb_lectures_again", "after_days": 7, "p": 0.5}]
  },
  {
    "id": "zb_lectures_again",
    "kind": "S", "beat": "routine",
    "title": "Zbigniew asks again, through Patrycja",
    "text": "Patrycja, at her Thursday desk with the accounts, says without looking up that Zbyszek has asked her to ask you about the lectures again, because he will not ask twice himself, and she is only passing it on. She has a sandwich in one hand and the calculator in the other.",
    "window": {"from_day": 10, "to_day": 26, "weekdays": ["thu"], "time": null},
    "needs": ["works_at_wiraz", "want:zbigniew.lectures!=granted"],
    "people": ["patrycja", "zbigniew"], "places": ["office"],
    "options": [
      {"id": "agrees", "label": "she agrees to give a lecture", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "granted"}}, {"rel": {"who": "zbigniew", "tension": "-S"}}]},
      {"id": "refuses", "label": "she says no", "default": true,
       "effects": [{"other": {"who": "zbigniew", "want": "lectures", "status": "refused"}}, {"rel": {"who": "zbigniew", "tension": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "lecture_asked_twice", "value": true}}]
  },
  {
    "id": "zb_saturdays",
    "kind": "S", "beat": "routine",
    "title": "The December timetable with Saturdays in pencil",
    "text": "On the office board, the December timetable, pinned this morning. Patryk's Saturdays are in pen. On the Saturdays of the 5th and the 12th there is a block from 8:00 to 12:00 with your initials in pencil and a question mark after them. Zbigniew is on the phone in the back room with the door half open.",
    "window": {"from_day": 16, "to_day": 24, "weekdays": [], "time": null},
    "needs": ["works_at_wiraz", "want:zbigniew.saturdays=open"],
    "people": ["zbigniew", "patryk"], "places": ["office"],
    "options": [
      {"id": "crosses_out", "label": "she rubs or crosses her initials out", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "saturdays", "status": "refused"}}, {"rel": {"who": "zbigniew", "tension": "+S"}}]},
      {"id": "takes_one", "label": "she agrees to one of the Saturdays", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "saturdays", "status": "granted"}}, {"rel": {"who": "zbigniew", "tension": "-S"}}, {"flag": {"name": "saturday_dec_5", "value": true}}]},
      {"id": "leaves", "label": "she leaves the pencil as it is and says nothing", "default": true,
       "effects": [{"other": {"who": "zbigniew", "want": "saturdays", "status": "asked"}}, {"flag": {"name": "saturday_dec_5", "value": true}}]}
    ],
    "effects": [{"flag": {"name": "december_timetable_seen", "value": true}}]
  },
  {
    "id": "zb_automatic",
    "kind": "S", "beat": "routine",
    "title": "A brochure for an automatic on the desk",
    "text": "On the desk, on top of the post, a dealer's brochure for a Toyota Yaris with an automatic gearbox, open at the price page. 89,900 zł is circled in biro, and next to it someone has written \"leasing?\". Zbigniew comes in, sees you looking, and says the parents ask for it every week. He asks what you think, as if he did not know.",
    "window": {"from_day": 3, "to_day": 25, "weekdays": [], "time": null},
    "needs": ["works_at_wiraz", "want:zbigniew.automatic=open"],
    "people": ["zbigniew"], "places": ["office"],
    "options": [
      {"id": "no_aloud", "label": "she tells him no, an automatic is not learning to drive", "default": true,
       "effects": [{"other": {"who": "zbigniew", "want": "automatic", "status": "refused"}}, {"rel": {"who": "zbigniew", "tension": "+S"}}]},
      {"id": "agrees", "label": "she agrees to an automatic", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "automatic", "status": "granted"}}, {"rel": {"who": "zbigniew", "tension": "-S"}}]},
      {"id": "shrugs", "label": "she says it is his money", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "automatic", "status": "asked"}}]}
    ],
    "effects": [{"flag": {"name": "automatic_raised", "value": true}}]
  },
  {
    "id": "zb_coffee",
    "kind": "S", "beat": "routine",
    "title": "A cake in the office",
    "text": "10:40, between blocks. In the office, a cheesecake on a paper plate: Patrycja's name-day. The kettle has just boiled. Zbigniew pours two glasses of coffee, the grounds still turning in them, and puts the second one on the corner of the desk nearest you. Patryk has a slice in his hand and is filming the cake.",
    "window": {"from_day": 2, "to_day": 25, "weekdays": ["mon", "thu"], "time": "10:40"},
    "needs": ["works_at_wiraz", "want:zbigniew.coffee=open"],
    "people": ["zbigniew", "patrycja", "patryk"], "places": ["office"],
    "options": [
      {"id": "takes", "label": "she drinks the coffee in the office", "default": false,
       "effects": [{"other": {"who": "zbigniew", "want": "coffee", "status": "granted"}}, {"rel": {"who": "zbigniew", "tension": "-M"}}]},
      {"id": "cake_only", "label": "she takes cake and leaves the coffee", "default": false,
       "effects": [{"rel": {"who": "zbigniew", "tension": "+S"}}]},
      {"id": "leaves", "label": "she goes out to the car", "default": true,
       "effects": [{"rel": {"who": "zbigniew", "tension": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "office_cake_seen", "value": true}}]
  },
  {
    "id": "bg_party_invite",
    "kind": "S", "beat": "social",
    "title": "Bogusia hands her the invitation",
    "text": "Saturday at Igiełka. Before you can put the Łucznik on the counter, Bogusia pushes an envelope across it: a card with gold letters. Her fiftieth. Pod Dębem, Saturday 28 November, 18:00. Forty people, a three-tier cake from Mirogoszcz, Jerzy home for it. She says she has put you at the table nearest hers and she will not take no.",
    "date": "2026-11-14",
    "window": {"from_day": 4, "to_day": 4, "weekdays": [], "time": "10:30"},
    "people": ["bogusia"], "places": ["igielka"],
    "options": [
      {"id": "yes", "label": "she says she will come", "default": false,
       "effects": [{"other": {"who": "bogusia", "want": "party", "status": "granted"}}, {"rel": {"who": "bogusia", "closeness": "+S"}}]},
      {"id": "no", "label": "she says she will not come", "default": false,
       "effects": [{"other": {"who": "bogusia", "want": "party", "status": "refused"}}, {"rel": {"who": "bogusia", "tension": "+S"}}]},
      {"id": "maybe", "label": "she gives no answer", "default": true,
       "effects": [{"other": {"who": "bogusia", "want": "party", "status": "asked"}}]}
    ],
    "effects": [{"social": {"who": "bogusia", "now": true}}, {"flag": {"name": "party_invited", "value": true}}]
  },
  {
    "id": "bg_overlock_ask",
    "kind": "S", "beat": "social",
    "title": "Bogusia asks about her overlock",
    "text": "Bogusia counts out your 120 for Mrs Jadzia's machine in tens, then holds the last note back for a moment. \"And my overlock, kochana?\" The first of December, she says. Not that she is pushing. She has a customer who asks about it, she says, and then she talks about the customer's daughter instead.",
    "window": {"from_day": 11, "to_day": 18, "weekdays": ["sat"], "time": "10:30"},
    "needs": ["project:overlock=open"],
    "people": ["bogusia"], "places": ["igielka"],
    "options": [
      {"id": "promises", "label": "she says it will be ready by the 1st", "default": false,
       "effects": [{"other": {"who": "bogusia", "want": "overlock", "status": "asked"}}]},
      {"id": "not_by_first", "label": "she says it will not be ready by the 1st", "default": false,
       "effects": [{"other": {"who": "bogusia", "secret": "overlock_sold", "readiness": "+L"}}, {"rel": {"who": "bogusia", "tension": "+S"}}]},
      {"id": "no_answer", "label": "she does not say when", "default": true,
       "effects": [{"other": {"who": "bogusia", "want": "overlock", "status": "asked"}}]}
    ],
    "effects": [{"social": {"who": "bogusia", "now": true}}]
  },
  {
    "id": "rs_fence_strip",
    "kind": "S", "beat": "free",
    "title": "Rysiek at the fence: still skipping?",
    "text": "You come out of the garage with a test strip of old sheet in your hand. Rysiek is at the fence in his quilted waistcoat, the radio going behind him through the open door. He looks at the strip, not at you. \"Still skipping, tej? Sixth stitch. I can hear it through the wall.\" He waits, chewing on nothing.",
    "window": {"from_day": 1, "to_day": 28, "weekdays": [], "time": null},
    "needs": ["project:overlock=open", "want:rysiek.be_asked=open"],
    "people": ["rysiek"], "places": ["home"],
    "options": [
      {"id": "asks_him", "label": "she asks him about the overlock", "default": false,
       "effects": [{"other": {"who": "rysiek", "want": "be_asked", "status": "granted"}}, {"other": {"who": "rysiek", "secret": "manual", "readiness": "+L"}}, {"rel": {"who": "rysiek", "tension": "-S", "unresolved_remove": "You have not asked him anything since April 2020."}}, {"social": {"who": "rysiek", "now": true}}]},
      {"id": "tells_him_off", "label": "she tells him to mind his own business", "default": false,
       "effects": [{"rel": {"who": "rysiek", "tension": "+S"}}]},
      {"id": "says_nothing", "label": "she says nothing and goes in", "default": true,
       "effects": [{"rel": {"who": "rysiek", "hidden": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "strip_seen_by_rysiek", "value": true}}],
    "max_uses": 3, "cooldown_days": 5, "weight": 1.5
  },
  {
    "id": "rs_coal",
    "kind": "S", "beat": "free",
    "title": "Rysiek and a tonne of coal on the pavement",
    "text": "When you get back from Igiełka a tonne of coal is tipped on the pavement in front of the right half of the house. Rysiek is barrowing it to his cellar hatch, a shovel at a time. He has done about a third. He stops when he sees you and holds the shovel's handle in both hands, against his stomach, and looks at the sky.",
    "date": "2026-11-21",
    "window": {"from_day": 11, "to_day": 11, "weekdays": [], "time": "13:00"},
    "people": ["rysiek"], "places": ["home"],
    "options": [
      {"id": "helps", "label": "she takes the other shovel or the barrow and helps", "default": false,
       "effects": [{"other": {"who": "rysiek", "secret": "manual", "readiness": "+M"}}, {"other": {"who": "rysiek", "secret": "hands", "readiness": "+M"}}, {"rel": {"who": "rysiek", "closeness": "+S"}}, {"mood": {"energy": "-M"}}, {"social": {"who": "rysiek", "now": true}}]},
      {"id": "watches", "label": "she says something to him and goes in", "default": true,
       "effects": [{"rel": {"who": "rysiek", "hidden": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "coal_day", "value": true}}]
  },
  {
    "id": "rs_grinder",
    "kind": "S", "beat": "wake",
    "title": "Rysiek on the grinder after nine",
    "text": "7:05, scraping the Rio's windscreen. Rysiek at the fence in a dressing gown over his trousers, holding a mug. \"The grinder. Half past ten last night. Half past ten!\" He says some of us sleep, and that your father never ran a machine after nine in his life.",
    "window": {"from_day": 2, "to_day": 28, "weekdays": [], "time": "07:05"},
    "needs": ["flag:grinder_late_last_night", "want:rysiek.grinder!=granted"],
    "people": ["rysiek"], "places": ["home"],
    "options": [
      {"id": "stops_after_21", "label": "she says she will stop the grinder at nine", "default": false,
       "effects": [{"other": {"who": "rysiek", "want": "grinder", "status": "granted"}}, {"rel": {"who": "rysiek", "tension": "-S"}}]},
      {"id": "no_aloud", "label": "she tells him no to his face", "default": true,
       "effects": [{"other": {"who": "rysiek", "want": "grinder", "status": "refused"}}, {"rel": {"who": "rysiek", "tension": "+S"}}]},
      {"id": "ignores", "label": "she does not answer him", "default": false,
       "effects": [{"rel": {"who": "rysiek", "hidden": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "grinder_complaint", "value": true}}],
    "max_uses": 2, "cooldown_days": 5
  },
  {
    "id": "tr_back_seat",
    "kind": "S", "beat": "routine",
    "title": "Mrs Teresa asks again about the back seat",
    "text": "Hour 53. Mrs Teresa parks by the yard fence and leaves the engine running, which she knows you do not allow. The exam is on the 26th. She has read the rules: an instructor may sit in the back if the candidate asks. She is asking. She says it the way she would read out a receipt.",
    "window": {"from_day": 3, "to_day": 15, "weekdays": ["tue", "fri"], "time": "11:00"},
    "needs": ["want:teresa.back_seat=open"],
    "people": ["teresa"], "places": ["yard"],
    "options": [
      {"id": "agrees", "label": "she agrees to sit in the back", "default": false,
       "effects": [{"other": {"who": "teresa", "want": "back_seat", "status": "granted"}}, {"rel": {"who": "teresa", "closeness": "+S", "unresolved_remove": "She wants you in the back seat at her exam. You said no."}}]},
      {"id": "refuses", "label": "she says no again", "default": true,
       "effects": [{"other": {"who": "teresa", "want": "back_seat", "status": "refused"}}, {"rel": {"who": "teresa", "tension": "+S"}}]}
    ],
    "effects": [{"flag": {"name": "back_seat_asked_again", "value": true}}]
  },
  {
    "id": "tr_stop",
    "kind": "S", "beat": "routine",
    "title": "Mrs Teresa asks to be told when to stop",
    "text": "Mrs Teresa does not start the engine. Her hands are on the wheel at ten to two. Five times, she says. You told her at hour 30 that you would say things to her face, and she would like you to say this one: whether she should stop. Not Paweł. You. She will pay for today either way.",
    "window": {"from_day": 17, "to_day": 28, "weekdays": ["tue", "fri"], "time": "11:00"},
    "needs": ["flag:teresa_failed_5", "want:teresa.told_stop=open"],
    "people": ["teresa"], "places": ["yard"],
    "options": [
      {"id": "says_stop", "label": "she tells her to stop", "default": false,
       "effects": [{"other": {"who": "teresa", "want": "told_stop", "status": "granted"}}, {"pupil": {"id": "teresa", "status": "left"}}, {"rel": {"who": "teresa", "closeness": "+S"}}]},
      {"id": "says_go_on", "label": "she tells her to go on", "default": false,
       "effects": [{"other": {"who": "teresa", "want": "told_stop", "status": "granted"}}, {"rel": {"who": "teresa", "closeness": "+S"}}]},
      {"id": "her_decision", "label": "she says it is her own decision", "default": true,
       "effects": [{"other": {"who": "teresa", "want": "told_stop", "status": "refused"}}]}
    ],
    "effects": [{"other": {"who": "teresa", "secret": "cataract", "readiness": "+M"}}],
    "salience_bonus": 1
  }
]
```

`zb_lectures` schedules `zb_lecture_given`, the Wednesday lecture itself. It works like probe 6 (a draw on public speaking gives the `answer` line). B4 writes it from probe 6 with the date moved and the twelve made eight.

**The canaries counted from these options.**
- Coffees in the office: `p1.takes`, `p1.takes_silent`, `zb_coffee.takes`.
- Saturdays worked: `zb_saturdays.takes_one`, and `zb_saturdays.leaves` when 5 December comes with the pencil still there (`flag:saturday_dec_5`). On 5 December the plan puts a Saturday block at 8:00 if the flag holds.
- Lectures given: `p6.speaks`, `zb_lectures.agrees`, `zb_lectures_again.agrees`.
- Sewing done: `p2.sews`.
