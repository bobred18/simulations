# Phase 0 days, run p0b (full transcript)

Session 6, 2026-11-16. Seed 5eed0006, fork S, days 1-3, live DeepSeek V4.1 Flash. Every model response in log order, built by `.ds/p0_pack.py runs/p0b 1 3`. Referee and fragmenter answers are cut to one line. The short pack with the findings is `design/phase0-pack.md`.

# Day 1

18 calls, $0.0069, 35493 tokens in, 2756 out; 0 failed parses, 0 fallbacks.

Plan: `{"weekday": "Wednesday", "date": "2026-11-11", "event": null, "social": null, "arrivals": []}`

## wake · person.wake · `S/01/wake/0/0`

> 6:40. The rain will not come before 16, the sky says nothing yet, only grey. I put the kettle on and stand at the window with my arms crossed. The drive is wet from the night, not from rain now.
> 
> Marek is on nights this week. His plate is in the sink, the sandwich tin already on the counter — he made them before he went up, egg again, and the pepper is in them, I can smell it through the lid.
> 
> The back door of the garage, I left it on the latch. The overlock is under the cloth. Nine months. If I start on it now I will not stop for the car.
> 
> I put a mitten over the kettle and wait.
> 
> NOTES: Andrzej from the test, sunflower seeds, 20 cm. 1996. Not first time.

## routine · person.routine · `S/01/routine/0/0`

> 9:00. I take the mitten off and pour. The overlock is under the cloth and the cloth has dust on it, so I do not lift the cloth. I write on the fridge: Gas man Thursday 8 to 12, you are home.
> 
> The garage smells of cold and the vice. On the shelf the machines sit the way they sat, and the 466 is not among them — it is in Mother's back room, standing since 1998. I know how this goes. In April 2020 the school shut nine weeks, 2,080 zł of standstill, and I had the paper manual and a feeler gauge and on the sixth day it made a seam on a strip of sheet and I hung the strip on the fence. I look at the overlock and I know it is the same kind of thing and I do not lift the cloth.
> 
> The Rio is on the drive. I wipe the windscreen with the back of my glove, the night wet on it, and I turn the key. The clutch takes at the very top. Zbyszek says it will last the winter. He said that about the last one.
> 
> Andrzej at 9:30, I think. The seeds in the footwell again, from '96, I never got them all out of that car and this one was never his and still they are there. Not first time, that one. I put the mints in the door pocket and sit with my hands on the wheel until the wipers clear it.
> 
> WRITE notebook-hours.md
> 9:00–9:30 — nothing driven yet. Good.

## free · person.free · `S/01/free/1/0`

> NOTES:
> 11 XI. Rain after 16. Slept 6.
> 
> The overlock. 9 months on the bench. Thin it sews, thick it skips the left needle, every 6th or 7th. I have moved the looper both ways and back. Rysiek knows what is wrong with it and he can keep knowing.
> 
> Kuba's letter came Thursday. I read it outside the WORD, 2 on the exam and 50 minutes. I have not answered it. The phone has been working since.
> 
> I go to the bench and lift the cloth off the overlock. The dust goes up. I put my glasses on and turn the handwheel by hand, slow, and watch the left needle go down into the plate and come up. Then I take the thick cloth out of the drawer and sew a seam by hand at the wheel, and watch where the stitch is missing.
> 
> ACTION: project:overlock

- *free · referee.project*: looper_distance, restore_looper

## free · person.free · `S/01/free/2/0`

> Wednesday, 18:40. The garage.
> 
> I lift the cloth off the overlock. The dust goes up and I put my hand flat on it so it settles. The plate with the serial number is worn to nothing on the left side. I turn the handwheel by hand, slow, and watch the left needle come down and the looper pass under it. Then a strip of the thick cloth, the grey serge from the shop, and I sew a seam with the wheel by hand, not the motor, so I can see where the stitch misses.
> 
> NOTES: the skip is at the needle, not the looper. Check it by hand at the point of the stitch.
> 
> ACTION: shelf

## free · person.free · `S/01/free/3/0`

> NOTES: the skip is at the needle, not the looper. Check it by hand at the point of the stitch.
> 
> I pin a strip of the grey serge under the foot and turn the wheel with my right hand, slow, counting. One, two, three, four, five, six — the sixth has no thread in it on the left side. I turn it back and put my face down close with the reading glasses on. The needle goes down through the cloth and the looper comes under and there is a gap you could see daylight through. The needle is not going down far enough, or the eye is turned. I take the small screwdriver and I do not turn anything yet.
> 
> ACTION: project:overlock

- *free · referee.project*: test_thick, inspect_needle_bar

## free · person.free · `S/01/free/4/0`

> I take the needle out of the left bar and hold it against the light. The point is bent, a little, the way a needle goes when someone has pulled the cloth out instead of letting it pass. I look at it a long time. Nine months of screws and it is the needle. I go to the tin on the shelf for a new one, the pack Rysiek's wife gave me, the Schmetz, and I find the size.
> 
> NOTES: bent left needle. Why does it skip only on thick cloth if the needle is bent? Thick cloth pulls harder at the needle, the bent point catches and the stitch slips off.
> 
> ACTION: project:overlock

- *free · referee.project*: inspect_needle_bar, new_needles

## free · person.free · `S/01/free/5/0`

> NOTES: bent needle explains the skip on thick cloth — the cloth pulls and the point catches. But a bent needle is somebody pulling the cloth out. Somebody sewed on this before me and did it wrong.
> 
> I fit the new Schmetz in the left bar, screw it up firm, and turn the wheel by hand to check the eye faces forward and straight. Then the strip of grey serge under the foot again, by hand, slow, counting to ten. I do not touch the looper. It stays where it was set.
> 
> ACTION: project:overlock

- *free · referee.project*: new_needles, test_thick

## free · person.free · `S/01/free/6/0`

> NOTES: needle was bent. I put in a new Schmetz. If it sews clean now, nine months of my screws and it was the needle all along. Bogusia sewed on it before me and pulled the cloth. But I have not run it under power yet — by hand it can look right and skip at speed.
> 
> I take the grey serge strip off and put on a piece of the thick wool coat cloth, the worst of it. I press the pedal and let it run, slow at first, and count the stitches on the left side out loud. Then faster, the way it would go on a coat seam.
> 
> ACTION: project:overlock

- *free · referee.project*: new_needles, test_thick

## journal · person.journal · `S/01/journal/0/0`

> Wednesday 11 November. 6 degrees. Rain after 16.
> 
> 9:00–9:30 — nothing driven yet. Good.
> 
> The overlock. I lifted the cloth at 18:40. The skip is at the needle, not the looper. I turned the wheel by hand with the grey serge under the foot and counted and the sixth stitch had no thread in it. The left needle was bent, a little, the way a needle goes when somebody pulls the cloth out instead of letting it pass. Nine months of screws. I put in a new Schmetz and checked the eye faces forward.
> 
> NOTES: If it sews clean now, nine months of my screws and it was the needle all along. Bogusia sewed on it before me. Thick cloth pulls harder at the bent point and the stitch slips off. That is the sense in it.
> 
> Then the thick wool, the worst of it, under power, slow and then faster, counting the left side out loud.

- *night · fragmenter*: {"src":"t1","quote":"Marek is on nights this week. His plate is in the sink, the sandwich tin already on the counter — he made them before he went up, egg again, and the pepper is in them, I can smell

## night · dream.strip · `S/01/night/1010/0`

> 1. Someone takes a strip off and puts on a piece of something, the worst of it. Someone presses it and lets it run, slow at first, counting out loud, then faster the way it would go on a seam.
> 2. But a bent thing is someone pulling the cloth out. Someone worked on this before and did it wrong.
> 3. Someone takes it out and holds it against the light. The point is bent, a little, the way it goes when someone has pulled the cloth out instead of letting it pass. Someone looks at it a long time. After all that time, it is the thing.
> 4. Someone was waiting for someone. The phone was silent in the pocket. Several missed calls from an older one. Someone came out with the paper, had passed, wanted to hug. Someone drove that one home first, a long way, because the car had to go back. Then the hospital. The older one had been dead since earlier. He was in the garage, by the vice.

## night · dream.strip · `S/01/night/1010/1`

> 1. Someone takes off a strip of one kind of cloth and puts on a piece of another, the worst of it. Someone presses something and lets it run, slow at first, counting the stitches on one side out loud, then faster, the way it would go on a seam.
> 2. But a bent something is someone pulling the cloth out. Someone sewed on this before and did it wrong.
> 3. Someone takes it out of one side and holds it against the light. The point is bent, a little, the way it goes when someone has pulled the cloth out instead of letting it pass. Someone looks at it a long time. A long stretch of screws and it is this.
> 4. Someone was waiting for someone. The phone was on silent in a pocket. Several missed calls from an older one. Someone came out with the paper, had passed, wanted to hug. Someone drove that one to where they were going first, a long way, because the car had to go back. Then to the place. An older one had been dead since partway through the morning. He was in a room, by the vice.

## night · dream.recombine · `S/01/night/1020/0`

> I take the violet coat off and put on the coat of moss, the worst of it. I press the cable and let it run, slow at first, counting the stitches out loud, then faster. A bent brush is someone pulling the coat out. I take the brush out of one side and hold it against the light. The point is bent a little. I look at it a long time. A long stretch of screws and it is this. Someone was waiting for me. The cable was on silent in a pocket. Several missed calls from the older one. I come out with the brush, have passed, want to hug. I drive the older one first, a long way, because the coat has to go back. Then to the place. The older one has been dead since partway through the morning. He is in a room, by the moss.


# Day 2

23 calls, $0.0097, 43792 tokens in, 3927 out; 0 failed parses, 0 fallbacks.

Plan: `{"weekday": "Thursday", "date": "2026-11-12", "event": "w_culture_seniors_trip_library", "social": {"opener": "Half the garage, so the Octavia can stand inside before the frost.", "when": "the evening", "where": "Lipowa 14", "who": "marek"}, "arrivals": []}`

## wake · person.wake · `S/02/wake/0/0`

> The kettle is on before my glasses. The rain has not started yet but the air is that colour. I stand at the kitchen window with the mug and look at the garage door across the yard. Nine months.
> 
> A bent needle. I have not tried a needle. All this time on the looper and I have not once taken the needle out and looked at whether it is true along the shaft. The photocopied page says nothing about it. The photocopy is for the wrong model anyway.
> 
> Marek's shift is nights, so the kettle is mine alone and the second mug stays in the cupboard.
> 
> NOTES:
> Take the left needle out and roll it on the bench. If it is bent, it is not my screw at all.

## routine · person.routine · `S/02/routine/0/0`

> 7:00. The wipers are on the first notch and stay there. Oliwia backs out of her mother's gate the way she always does, too much gas, and I put my hand on the dash before she asks why. At the lights by the school she takes both hands off the wheel to put the hair behind the ear and I say, both hands, quietly, the way I said it in hour three. She says, I know, I know, like I am the one who keeps bringing it up.
> 
> At the junction she goes quiet. I let the roundabout come and go twice before I ask. What was the argument. My mother. Same as always. I say nothing for a kilometre and then: your mother had the engine running at the gate for fourteen hours. The car is warm. You are cold. The hands go back on the wheel. Better after that, the hill start twice clean. 14 to 15. Normal.
> 
> 9:20 WORD. I read the crosswords in the i20 with the engine off. Szymon comes out at 9:58 with his face blank until he is beside the car. Passed. He shakes my hand the way his father does. I say, you drove it in the rain, that is not nothing. I write it. He goes before I can say the rest.
> 
> 11:00 yard. The Auto-Lider car is at the far end, a Sylwia. The space between the two is barely a car. I get out to guide Damian in from the mirror and the man in the yellow vest puts two fingers up and says, move along, there's more coming. I look at him until he looks away. Damian puts it in at an angle and then straightens it himself. The man pats the boot and walks. I get back in. What was the bag. Sandwich. Right. Two hours, then run Szymon and Natalia out to Mirogoszcz in the Rio.
> 
> Natalia's phone at 11:06. Passed. She says thank you in one word and hangs up before I can say anything back.
> 
> WRITE notebook-hours.md
> Oliwia, hour 14, bad. Argument with the mother, hands off the wheel twice.
> Damian, hour 6, normal. Space at the WORD tight, he straightened it. Bag on the back seat, from work.

## routine · person.routine · `S/02/routine/1/0`

> Mirogoszcz by 12:20. The WORD car park half empty in the rain. I take the crossword out and the pen and fill in the top left corner while the drops run down the windscreen. The exam is at 1:30, so I wait.
> 
> Kuba (exam). First time at the lights by the court. They go green and he goes, not fast, not stalling, the way he did on the Kolejowa. At the roundabout he looks left before right and still goes. I do not say anything. A man from another car says, the examiner wants the right lane early, and I nod at him the way I nod at men. The examiner writes something down. I can see the pen move. Kuba comes back at 2:10 with both hands on the wheel and does not look at me. Passed. Thank you, Mrs Gawlik. I say, you drove it in the rain. He gets out.
> 
> I go down to the bus station for the sausage. They have it. Two bowls. Then the note in the car to Weronika: the gas man came? Then the 34 km home.
> 
> WRITE notebook-hours.md
> Kuba, exam, passed first time. Verdict right.
> Szymon, exam, passed. Natalia, exam, passed. Verdict right, all three.

## event · person.event · `S/02/event/0/0`

> I sit in the car and take the notebook out of the glovebox. The rain is on the windscreen and I turn the page flat against the wheel. Kuba: first time, at the lights by the court, at the roundabout he looks left before right and still goes. Passed. I write the date, 12.11.2026. I look at the word "passes first time" from his first lesson in September. I have never counted, but this one is right.
> 
> Then Szymon and Natalia, both passed at Mirogoszcz, in the i20. Natalia stalled twice at the lights by the WORD yesterday and once and she passes, twice and she does not. She passed with two, then. I write both. Three for three.
> 
> I put the pen in the middle and close the notebook. The windscreen is all drops going sideways in the wind.

## social · other.marek · `S/02/social/1/0`

> The garage. Before the frost. Sunday I'll clear the right side, the bench goes against the wall. Then the Octavia stands inside.

## social · person.social · `S/02/social/0/0`

> (puts the bag down by the shoe rack, does not sit)
> The bench does not move. The bench goes in the right half of the garage, that is Rysiek's wall, and Rysiek's wall is not yours to clear either.
> (still standing, coat on)
> And the Octavia has not been inside since Weronika was small. You want to start now, in November, in the wet?

## social · other.marek · `S/02/social/3/0`

> The wall's shared. The bench has wheels. Sunday, after dinner, it gets moved.
> 
> (Bread from the bag onto the counter)
> END

- *social · referee.social*: friction_aloud

## free · person.free · `S/02/free/1/0`

> Thursday evening, 18:10. Marek is shifting this week, so he is gone by 17:30 and not back tonight before 6. The rain is on the window already.
> 
> I stand in the kitchen with my coat still on and the pad open. Marek is in the doorway with his boots off but his coat on still, that is how it is. I do not sit down. I say it to his face, the way I say everything: the bench stays, it has been there 30 years, and the Octavia is not the subject tonight. Nobody is moving into my garage.
> 
> Then I take the pad and the pen and I go out through the back to the garage, and I put the light on over the bench.
> 
> ACTION: project:overlock

- *free · referee.project*: default

## free · person.free · `S/02/free/2/0`

> The door from the back is stiff with the damp. I pull it to behind me so the draught does not go through the house. The garage smells of cold metal and the oil Rysiek spilled in the summer and never wiped.
> 
> I stand at the bench. The light is on the overlock and the needle is still in my hand, bent, held against it. I put it down on the plate by the serial number. I take the pad and I turn it to a clean page and I write the date at the top, 12.11.
> 
> NOTES:
> 12.11. Needle left bar bent. 9 months of looper screws and it is the needle. Why the needle: cloth pulled out, not let pass. Whose? Not Bogusia's — she sewed with it and it never skipped for her. Someone before her, at the plant. 20 years of it. Replace the needle first, then the looper question again if it still skips on the wool.
> 
> I look at the long drawer under the bench, where the needles are, the ones from the plant, in a tin.
> 
> ACTION: project:overlock

- *free · referee.project*: default

## free · person.free · `S/02/free/3/0`

> I sit on the stool, the one with the wobble in the third leg, and I pull the pad closer under the light. I write what I told Marek in the kitchen, that the bench stays, and under it the date, because if there is an argument in this house it goes down in writing.
> 
> Then I draw the overlock the way I do for a machine I cannot find: a box for the looper, a line for the left needle, the gap where it skips. I mark it every sixth stitch, thick cloth only.
> 
> ACTION: project:overlock

- *free · referee.project*: default

## free · person.free · `S/02/free/4/0`

> NOTES:
> 12.11. The gap is every 6 or 7 on thick, never on thin. If it were the looper, it would be every stitch or none. A skip that comes and goes means the needle itself is the thing that is late, or a hook that does not come back to the same place twice. Wear does that. A worn needle does it too. I have not changed the needle since Bogusia brought it.
> The photocopy is for the other model. The serial plate is half worn off. If I cannot read it, I cannot look it up.
> 
> I put the pad down and I open the cover over the needle bar. I take the left needle out with the small spanner and I hold it to the light at the edge, along the groove, where the eye is.
> 
> ACTION: project:overlock

- *free · referee.project*: looper_distance, restore_looper

## journal · person.journal · `S/02/journal/0/0`

> **Thursday 12 November. 2 hours. Rio. Rain from 18.**
> 
> 7:00. The wipers on the first notch all the way. Oliwia out of her mother's gate the same as always, too much gas, and I put my hand on the dash before she asks why. Both hands on the wheel at the lights by the school, said quietly, the way I said it in hour three. She says I know, I know.
> 
> Junction: quiet. I let the roundabout come twice. The argument with the mother, same as always. I say nothing for a kilometre and then: your mother has had the engine running at that gate for fourteen hours. The car is warm. You are cold. Hands back on the wheel. Hill start twice clean after that. 14 to 15. Normal.
> 
> 9:20, WORD. Crosswords in the i20, engine off. Szymon out at 9:58, face blank until he is beside the car. Passed. Shakes my hand like his father. I say, you drove it in the rain, that is not nothing. He goes before I can say the rest. He does not wait for the rest.
> 
> 11:00, yard. The Auto-Lider car at the far end, Sylwia's. The space between barely a car. The man in the yellow vest says, move along, there's more coming. I look at him until he looks away. Damian puts it in at an angle and straightens it himself. Bag on the back seat, from work.
> 
> Szymon and Natalia out to Mirogoszcz in the Rio. Natalia's phone at 11:06. Passed. One word of thanks and the phone down before I can say anything back.
> 
> Mirogoszcz by 12:20. The car park half empty. Crossword, top left corner, drops running down the windscreen. The exam at 1:30.
> 
> Kuba. First time at the lights by the court. Goes on the green, not fast, no stall, the way he did on the Kolejowa. At the roundabout he looks left before right and still goes. I say nothing. A man from another car says the examiner wants the right lane early. I nod at him the way I nod at men. The examiner's pen moves. 2:10, Kuba, both hands on the wheel, not looking at me. Passed. Thank you, Mrs Gawlik. I say, you drove it in the rain.
> 
> Two bowls at the bus station. They had the sausage. Then the note to Weronika about the gas man, and the 34 km home.
> 
> 16:40. In the car, the notebook flat against the wheel. Kuba, 12.11.2026, passed. In September I wrote "passes first time". It is right. Szymon and Natalia, both passed. Natalia stalled twice yesterday and once and she passes, twice and she does not. She passed with two, then. Three for three.
> 
> 17:30. Marek in the doorway with his boots off and the coat still on. The bench does not move. The bench goes in the right half if it goes anywhere, and the right half is Rysiek's wall. The Octavia has not been inside since Weronika was small, and we are not starting in November in the wet. He stands there. I go out the back and put the light on over the bench.
> 
> The door stiff with the damp. I pull it to behind me. Cold metal and the oil Rysiek spilled in the summer and never wiped. The needle bent on the plate by the serial number. Clean page, the date at the top.
> 
> The stool with the wobble in the third leg. What I told him in the kitchen goes down too, that the bench stays, and the date under it, because an argument in this house goes down in writing.
> 
> Then the overlock, drawn the way I draw a machine I cannot find: a box for the looper, a line for the left needle, the gap where it skips. Every sixth stitch. Thick cloth only.

- *night · fragmenter*: {"src":"t2","quote":"At the lights by the school she takes both hands off the wheel to put the hair behind the ear and I say, both hands, quietly, the way I said it in hour three. She says, I know, I 

## night · dream.strip · `S/02/night/1010/0`

> 1. Something stays where it is, on the side that belongs to someone else, and that side is not yours to clear.
> 2. Someone stalled twice at a signal and passes with two, fails with three; the one who watches writes both and counts three for three.
> 3. It smells of something cold and something spilled long ago and never wiped.
> 4. Someone waited for another, the thing in the pocket stayed silent, missed calls piled up from a third; the one who arrived had passed and wanted to hold on, and was driven home first because the vehicle had to go back, and only then the hospital, where the older one had been gone since before.

## night · dream.strip · `S/02/night/1010/1`

> 1. A thing stays where it is, on the side that belongs to someone else, and that side is not yours to clear.
> 2. Someone stalled twice at a signal and once and she passes, twice and she does not; she passed with two, so both are written, three for three.
> 3. The place smells of cold something and of something someone spilled and never wiped.
> 4. On a day, I was waiting for someone; the phone was silent in a pocket; there were missed calls from an older one; he came out with the paper, he had passed, he wanted to hug me; I drove him to where he stays first, a long way, because the vehicle had to go back; then to the other place; the older one had been dead since half past ten; he was in the place, by the thing that holds.

## night · dream.recombine · `S/02/night/1020/0`

> A cup sits on the neighbour’s step and I leave it there. A carrot lies in the hallway, orange and wrong on the tile. Someone stalls twice at the signal and passes, twice and does not. The cloth is draped over the bannister, stiff with old spill. The place smells of cold and of something nobody wiped. I wait on a day for a call that does not come. A vase holds three stems and no water. An older one comes out with the paper and wants to hug me. I drive him the long way first. The spade leans by the door and I do not move it. He has been dead since half past ten, and he is by the thing that holds. The signal turns and nobody goes.

## night · others.advance · `S/02/night/600/0`

> TODAY: You have told her the bench gets moved on Sunday, and you have not told her about Hanover, the leave request due Monday, or Weronika's test on Wednesday.
> MOOD: -

## night · others.advance · `S/02/night/601/0`

> TODAY: You practised the yard manoeuvre with Dorota and said nothing about your left eye, the cataract, or Paweł's request to sell the Fabia.
> MOOD: -


# Day 3

28 calls, $0.0096, 45930 tokens in, 3351 out; 0 failed parses, 0 fallbacks.

Plan: `{"weekday": "Friday", "date": "2026-11-13", "event": null, "social": {"cards": ["s_zbigniew_hour_sheet"], "opener": "she speaks first", "when": "the evening", "where": "the school office on Kolejowa; a house on Słoneczna", "who": "zbigniew"}, "arrivals": [{"card": "r_arrival_alicja_wrobel", "pupil": "alicja_wrobel", "time": "15:00"}, {"card": "r_arrival_michal_czarnecki", "pupil": "michal_czarnecki", "time": "17:00"}]}`

## wake · person.wake · `S/03/wake/0/0`

> The kettle goes on before I am properly awake. The window in the kitchen is shut and the window in the hall is shut, so the cold that gets in is only what the door lets in when Marek goes out at ten to six with his sandwiches in a bag. The dream was nonsense. The vase holds three of what — I never got to see it.
> 
> At the table I turn the photocopied page round again. Left needle skips, thick cloth. The other model's page shows the looper I do not have. Nine months.
> 
> I drink the coffee standing up. The Rio is at the office. I do not know yet whether I am in it today.

## routine · person.routine · `S/03/routine/0/0`

> I go out at ten past seven with the mints in my pocket and the fleece over my arm, and I open the kitchen window wide for the gas man and shut it again after ten minutes, because the house has to breathe but not all morning.
> 
> The Rio is at the office. I take the second bus, the 7:34, and I am in the yard by 8:05. Zbyszek is not in yet; Patryk's i20 is, still with the seat where he left it. I put my bag on the Rio's bonnet and wait for Julia, and I do not read anything into the date, because it is not a pupil of mine booked for today beyond the two that are.
> 
> At nine she is at the gate before I am properly out of the yard. She sets the seat back twice before she starts, and then a third time, and she keeps looking at the mirror as though the gate were still there behind her.
> 
> Julia Stachowiak, hour 2. Her mother's car is not at the gate; it has gone, and Julia looks for it anyway. I say nothing about that. I say: clutch, first, go. She goes.
> 
> Between them I sit with the crossword on my knee and the pen uncapped, and the wind comes through the office window that Patryk opened on both sides of the room, so I shut one.
> 
> At eleven Mrs Teresa Bąk keeps the engine running at the kerb. I get in and she does not turn it off, and I do not tell her to, not yet.
> 
> WRITE notebook-hours.md:
> Friday 13. 8 degrees.
> Julia, hour 2 — normal. Seat back 3 times, looks for the gate. Mother drove her. Smooth on the clutch, which I did not expect. Helped a little.
> Mrs Teresa, hour 52 — engine running at the kerb, says she ate. We will see.

## routine · person.routine · `S/03/routine/1/0`

> I take the card and the PKK and put them in the folder, and I put the folder on the dash, not in the back. Wiktor Maćkowiak is at the gate at one o'clock and his mother's car pulls off before he is through it. He sets the seat back twice. He keeps looking at the gate.
> 
> At the lights he has the workbook open at the gear ratios and asks whether the Rio's first is lower than the Passat's. I tell him I teach driving, not gearboxes. He says it is the same thing. I ask what he ate this morning. He says his mother drove him here. I write normal, and in my head: second time. He puts the book away when the light changes and he goes well after that, both hands, and he checks the mirror before the lane change because he wants to know, not because I said.
> 
> At two I sit in the office with the crossword. Patryk has the window open on both sides again and the draught goes across my neck, so I shut one and sit with my back to it.
> 
> Alicja Wróbel is at the gate at three with the folder in both hands, her name in blue pen in the corner. I ask if she ate. She says she ate before she came. I take the folder and set it on the back seat. Seat, mirrors, then the yard: I tell her to put her own glasses on, not to bring them, to wear them. She holds the wheel at ten and two like it is one thing and not two. First and clutch, and I put my hand on the handbrake and say the yellow line, go to it. She goes to it and stops with the nose over.
> 
> WRITE notebook-hours.md
> Alicja (1) good. Ate. Glasses on from the start. Nose over the line, foot late on the clutch.
> Wiktor (22) normal. Mother drove him. Book away after the lights, then he drove.

- *routine · referee.verdict*: none

- *routine · referee.verdict*: none

## social · person.social · `S/03/social/0/0`

> (pulls the hour sheet round, signs the two blocks in his hand and writes the missing one in mine, then puts the pen down on the paper tag) The i20 keys I take tomorrow for Mirogoszcz. And the tag is Patryk's, not mine, so he can write on his own keys.

## social · other.zbigniew · `S/03/social/1/0`

> (puts the pen back in the cup)
> Mirogoszcz, that's fine. The tag, that's fine too.
> (elbows on the desk, then)
> Dorotka. The evening theory — if one a week were yours, it would be a help. And Saturdays. I'm not saying anything more than that.

## social · person.social · `S/03/social/2/0`

> (nothing, looks at him)
> 
> END

- *social · referee.social*: friction_swallowed

- *social · referee.event*: corrects_it

## free · person.free · `S/03/free/1/0`

> The tag is on my desk by the pencil cup and I take it across the office and put it on Patryk's desk, on the open page of his diary, and I do not say anything. Zbyszek has his head in the drawer again. I go back and sit down and pull the crossword round to me and look at the i20 keys where they hang.
> 
> ACTION: project:notebook-hours

## free · person.free · `S/03/free/2/0`

> I sit with the crossword but the clues do not go in. The i20 keys hang on the board for tomorrow, and the Rio is on the yard with the clutch at the top. I think about the left looper on the overlock, the photocopy that is not for this model, and the nine months it has stood there. I put the pen down on the crossword and go out to the garage. I switch on the bench lamp and look at the needle plate and the looper again.
> 
> ACTION: project:overlock

- *free · referee.project*: default

## free · person.free · `S/03/free/3/0`

> NOTES:
> Friday. 19:10. Garage.
> The needle. Bent a little. Not the looper at all.
> Take it out, put a new one in the left bar. Then run the thick wool.
> 
> ACTION: project:overlock

- *free · referee.project*: looper_distance, restore_looper

## free · person.free · `S/03/free/4/0`

> I stand at the bench with the lamp on it. The photocopy is under the machine, a page for another model, and it has been wrong for nine months. I have turned the looper both ways. What I have not done is look at the needle itself. I take the left needle out and hold it up to the lamp. I run my thumb down it. Then I put in the spare from the tin and sew the grey serge.
> 
> ACTION: project:overlock

- *free · referee.project*: new_needles

## journal · person.journal · `S/03/journal/0/0`

> Friday 13 November. 5 hours. Rio.
> 
> Julia (hour 2) good. At the gate before I am out of the yard. Set the seat back 3 times. Looked for her mother's car and it had gone. Clutch, first, go. She went.
> 
> Mrs Teresa Bąk (hour 52) kept the engine running at the kerb. I got in and did not tell her to turn it off, not yet.
> 
> Wiktor (hour 22) normal. Mother drove him. Book open at the gear ratios at the lights. I told him I teach driving, not gearboxes. Asked what he ate — his mother drove him here. Book away after the lights and then he drove, both hands, mirror before the lane change because he wanted to know. Second time, I think.
> 
> Alicja (1) good. Ate. Her name in blue pen on the folder. I told her to put her glasses on, not bring them. Yellow line, go to it, and she went to it and stopped with the nose over. Foot late on the clutch.
> 
> Patryk had the office window open on both sides again, draught across my neck. I shut one. Then a can under the i20 seat, seat all the way back. I put the can on his diary. Zbyszek found something to look at in the drawer.
> 
> Later: the i20 tag was Patryk's, not mine, so I put it on his desk on the open page.
> 
> The gas man comes Thursday 8 to 12, and the window in the kitchen was open ten minutes this morning and shut again.
> 
> Weronika did not call. It is the 13th, not the 10th, so I do not count it.
> 
> Evening in the garage. Took the left needle out of the overlock and held it to the lamp. Put in the spare from the tin and sewed the grey serge. Nine months on a photocopy for another model. I will see in the morning whether it skips.
> 
> Marek's sandwiches at 13. Egg. Too much pepper again.
> 
> The window stays shut tonight.
> * * *
> M. Soup in the blue pot. The gas man comes Thursday 8 to 12, you are home. The box on the garage table stays where it is. D.

- *night · fragmenter*: {"src":"t2","quote":"At nine she is at the gate before I am properly out of the yard. She sets the seat back twice before she starts, and then a third time, and she keeps looking at the mirror as thou

## night · dream.strip · `S/03/night/1010/0`

> 1. Someone's evening idea — if one a week were yours, it would be a help. And the weekend. I'm not saying anything more than that.
> 2. Someone had the window open on both sides again, draught across my neck. I shut one. Then something under the seat, seat all the way back. I put it on his something.
> 3. Someone's food at midday. It. Too much of something again.
> 4. Someone. First lesson, ten minutes: hands like wood, eyes on the front. I wrote "never". She passed the first time, no errors, on a day. The way was the easy one and the one who judges was in a good mood. One swallow.
> 5. A day, hot, the ground was soft. Someone's second try. The one who judges got out first and shook his head: she had cut in front of something big on the roundabout. Two of the same kind were standing by me. I said, "I would have failed you too." She went home by something. She has not sat behind it with me since.

## night · dream.strip · `S/03/night/1010/1`

> 1. The evening theory — if one a week were yours, it would be a help. And the last day of the week. I'm not saying anything more than that.
> 2. Someone had the window open on both sides again, draught across my neck. I shut one. Then something under the seat, seat all the way back. I put it on his notes.
> 3. Someone's food at midday. Too much of the sharp stuff again.
> 4. Someone. First lesson, ten minutes: hands like wood, eyes on the front. I wrote "never". She passed the first time, no errors, on a day. The way was the easy one and the one who judges was in a good mood. One swallow.
> 5. A hot day, the ground was soft. Someone's second try. The one who judges got out first and shook his head: she had cut in front of a large vehicle on the roundabout. Two of the same trade were standing by me. I said, "I would have failed you too." She took the large vehicle away. She has not sat behind a wheel with me since.

## night · dream.recombine · `S/03/night/1020/0`

> I pull the plug and the bath water goes down with a worm in it. The worm is long as a bus. Someone has the window open on both sides again, draught across my neck, and I shut one. A broom leans in the corner of the roundabout, and a carrot lies across the seat all the way back. I put the onion on his notes. Someone's food at midday, too much of the sharp stuff again. Hands like wood on the wheel, eyes on the front, and I write "never". The worm passes the first time, no errors, on a day. The one who judges is in a good mood and eats one swallow. The ground is soft and a large vehicle cuts in front of the broom. Two of the same trade stand by me and I say, "I would have failed you too." The onion takes the large vehicle away.

## night · others.advance · `S/03/night/600/0`

> TODAY: You spent the morning on Mrs Fabiś's deposit and the seating plan, and when Dorota rang about the Textima you talked over her about the cake.
> MOOD: -

## night · others.advance · `S/03/night/601/0`

> TODAY: You moved the bench to your half of the garage and said nothing about Hanover, the leave request due Monday, or Weronika's test on Wednesday.
> MOOD: -

## night · others.advance · `S/03/night/602/0`

> TODAY: You spent the morning at the kitchen window watching her yard, and the afternoon at your bench with the manual open, not reading it.
> MOOD: -

## night · others.advance · `S/03/night/603/0`

> TODAY: You ran the yard manoeuvre with Dorota, kept quiet about the cataract and Paweł's request, and said nothing about the back seat on the 26th.
> MOOD: -

## night · others.advance · `S/03/night/604/0`

> TODAY: You counted the hours to Wednesday's exam at WORD and told your mother only that the shop was busy and the weather cold.
> MOOD: -

## night · others.advance · `S/03/night/605/0`

> TODAY: You are still in the office at ten, the hour sheet open, waiting for Wednesday's 16:00 and the answer you have not given, and for Dorota's word on the evenings.
> MOOD: -

