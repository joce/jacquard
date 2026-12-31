# How the Jacquard machine and its hand loom work

Technical reference for the film and the web app. Subject: the single-lift, single-cylinder Jacquard machine (*mécanique Jacquard*), 400 class, 8 rows of 50/51 hooks, over a Lyon-type hand loom weaving figured silk.

**How to read the evidence marks**

- `[Fox]`, `[Bell]` etc. = stated or clearly drawn in that source (list in section 11).
- **[I]** = inferred or chosen by me. Mechanically consistent with the sources, but no source states it.
- **[?]** = sources conflict, or I could not confirm it.

**Which machine is this?** Do not call the model "the machine of 1804". The 1804 model in Paris has *four* rows of hooks, and its cylinder sits on a wheeled carriage pulled out by a treadle and drawn back by weights [Bell]. The eight-row machine with a swinging batten driven by the griffe is the settled workshop form that came after improvements by Lyon mechanics between about 1805 and 1819 [Demoule] [Grace]. Safe caption: "a Jacquard machine of the type used in Lyon in the 19th century".

**Axes used below.** Everything is described in a side section of the *machine*: **card cylinder on the LEFT, spring box on the RIGHT**. "Outward" = left, away from the needles. "Back" = right, towards the springs.

---

## 0. The whole thing in one picture

```
   OUTWARD <----                                                   ----> BACK

      pivot of card batten
          o
          |  batten (swings)        GRIFFE (frame of 8 knives, moves only up/down)
          |                      ________________________________________
          |  roller on griffe   |  /    /    /    /    /    /    /    /  |   <- knives lean:
          |  arm runs in        | /    /    /    /    /    /    /    /   |      top edge BACK,
          |  swan-neck groove   |_____________________________________ __|      bottom edge OUTWARD
          |                       ,-.  ,-.  ,-.  ,-.  ,-.  ,-.  ,-.  ,-.
          |                       '  | '  | '  | '  | '  | '  | '  | '  |    <- crooks open OUTWARD
  cards   |                          |    |    |    |    |    |    |    |       (towards the cards)
  come up |                          |    |    |    |    |    |    |    |
  outside ,------.  needle board     |    |    |    |    |    |    |    |      spring box
     -->  |      | ---||-------------O----|----|----|----|----|----|----|---===[~~~~]  top needle
          | CYL. | ---||-------------|----O----|----|----|----|----|----|---===[~~~~]
          | (o)  | ---||-------------|----|----O----|----|----|----|----|---===[~~~~]
          |      | ---||-------------|----|----|----O----|----|----|----|---===[~~~~]
          |      | ---||-------------|----|----|----|----O----|----|----|---===[~~~~]
          |      | ---||-------------|----|----|----|----|----O----|----|---===[~~~~]
          |      | ---||-------------|----|----|----|----|----|----O----|---===[~~~~]
          '------' ---||-------------|----|----|----|----|----|----|----O---===[~~~~]  bottom needle
             |                       |    |    |    |    |    |    |    |
   used cards                     |  | |  | |  | |  | |  | |  | |  | |  |    <- lower bends, with the
   go down inside                 '--' '--' '--' '--' '--' '--' '--' '--'       anti-twist grid lying in them
                              ==============================================  <- rest board (bored)
                                 |    |    |    |    |    |    |    |        <- neck cords
```

`O` = the eye of that needle, wrapped round its own hook. All other hooks pass beside the needle without touching it.

---

## 1. Parts list

Dimensions are from the sources, converted to mm. The French terms are from [Demoule], [Roret] and standard use; those marked † are standard loom vocabulary that I did not find in the sources I opened.

### 1a. The machine

| Part | French | Material | Real size and form |
|---|---|---|---|
| Machine frame | bâti de la mécanique | Early and Lyon hand-loom machines: wood, usually **walnut** [Demoule]. Later: cast iron | 200-hook iron machine: frame about 240 mm wide, 413 mm main height [Posselt]. Wooden machines with a swinging batten are much taller [Fox] |
| Hook | crochet | Iron or steel wire, 11 to 15 gauge, about 2 to 3 mm [Fox] | 267 mm (short type) [Fox] to 422 mm [Posselt] tall. One per needle |
| Upper crook | bec / tête du crochet † | same wire | Short bend, opens **towards the cylinder** (drawn so in [Bell] figs 16A and 21, [Fox] fig 78, [Posselt] fig VII, [Kohl] pl. V) |
| Lower bend | talon du crochet [Demoule] | same wire | U-bend with an upturned leg. About 38 mm in a minimal hook, but it must be **longer than the lift**, e.g. 120 mm, if a loose grid lies in it [Fox]. "About five inches" (127 mm) on the old machine [ICS] |
| Anti-twist grid | (grille; German *Rahmen/Rechen*) | Wooden or iron frame with one bar per hook row | Lies loosely in the lower bends and **rises with the lifted hooks**; stops hooks turning, which would take the crook off the knife [Fox] [Bell] [Kohl]. Later iron machines used a fixed grate instead |
| Rest board (bottom board) | planche à collets [Demoule] | Hardwood | About 19 mm thick. One hole per hook, 6.86 mm apart along a row, each hole countersunk so the bend sits in it [Fox] |
| Needle | aiguille | Iron wire 13 to 16 gauge, about 1.6 to 2.3 mm [Fox] | 273 mm long in Posselt's machine [Posselt]. One straight end, one eye for its hook, one long flat loop (about 40 mm) at the back |
| Needle board | planchette (aux aiguilles) | Hardwood or iron | Bored to the pitch of the cylinder, 6.86 to 7 mm (0.27 to 0.275 in). Needle points stand out **6 to 13 mm** in front of it [Fox] [Posselt] [ICS] |
| Needle rack and pin | broches; épinglette [Demoule] | Iron wires | Horizontal wires carry the loops; a vertical pin through a whole column of loops limits their travel [Fox] |
| Spring box | étui (à élastiques) [Demoule] | Wood | Bored right through, one hole per needle |
| Springs | élastiques [Demoule] | **Brass** wire helix | 32 to 41 mm long, about 5 mm diameter [Fox] |
| Griffe | griffe; its frame: caisse / chariot mobile [Demoule] | Wood or iron block, iron knives | One vertical motion only, guided in grooves or on spindles |
| Knives | lames (de griffe), couteaux | Hoop iron with thinned edges | **One per hook row: 8.** About 25 mm deep, set on a slant [Fox]. Slant angle not given; drawings show about 20 to 30° from vertical **[I]** |
| Cylinder | cylindre (carré), prisme | Very hard seasoned wood, iron ends | A **square prism**. Face 62 mm; every face bored with one hole per needle [Posselt] [Bradbury] |
| Pegs | (pedonnes / tétons †) | Wood, horn or brass [Kohl] [Fox] | Two per face, tapered, standing out about 13 mm. They enter the card's peg holes and then two large holes in the needle board |
| Lantern | lanterne [Demoule] | Iron | On the cylinder end(s): four corner bars or a square casting for the catch to grip |
| Card batten | battant (du cylindre) [Demoule]; German *Lade* | Wood (hand loom) or iron | Frame hung from two pointed screws at the top of the machine; carries the cylinder at its foot [Fox] |
| Swan-neck, S-iron | **presse** (German text: *die sogenannte Presse*) [Kohl] | Iron | Grooved S-shaped bar screwed to the batten; a roller on an arm from the griffe runs in it |
| Catch (upper, lower) | loquet [Demoule]; crochet tournant †; German *Wendehaken*, *Hund* | Iron | Pivoted on the **fixed** machine frame. The upper one turns the cards forward. Pulling a cord lifts it and engages the lower one, which turns them back [Bradbury] [Roret] |
| Hammer | valet [Demoule]; German *Krücke* | Iron T-shaped foot, coil spring | Presses flat on the lantern; lets the cylinder turn a quarter and then holds it square |
| Neck cord | collet [Demoule] | Strong cord | Looped on the hook's lower bend, passes down through the rest board |

### 1b. The harness

| Part | French | Material | Real size and form |
|---|---|---|---|
| Harness cords | arcades | Linen twine | From neck cord to comber board. The hook-to-mail height is about 1.7 m for cloth 50 to 70 cm wide, 1.7 to 1.8 m for about 1 m [Bell] |
| Comber board | planche d'arcade(s), planche d'empoutage | Thin hardwood, often in slips | One hole per warp end; sits **200 to 250 mm above the mails** [Bell] |
| Leash (upper and lower loops) | maille (de corps) | Linen thread, often varnished | Loop below the mail 175 to 200 mm [Bell] |
| Mail | maillon | **Glass** in silk harness, later copper, brass or steel | Oval with 3 holes: top for the cord, middle for the warp, bottom for the weight. Historic glass ones about 27 mm (an inch) long [Demoule] [Hooper] |
| Lingo (weight) | plomb, fuseau, "aiguille de plomb" | Lead, later iron wire | 200 to 300 mm long, thin as a pencil lead [Demoule] [Bell]. Light hand-loom weights 35 to 60 to the pound, so 8 to 13 g each [Bell]. There are **no return springs**: gravity closes the shed |

### 1c. The Lyon hand loom

| Part | French | Notes |
|---|---|---|
| Frame | bâti: 4 **pieds**, 2 **estases** (long top rails), 2 **clefs** (cross rails) | Heavy squared timber, mortise and tenon with bolts. Posts **1.80 to 1.90 m**. Length between posts **2.0 to 3.3 m**. Width 1 to 3 m, at least 30 cm more than the cloth [Demoule]. Braced to the ceiling with struts (seen in the side view in [Demoule]) |
| Stand for the machine | brancard | Rests on the estases; the machine is on top of it, not on the frame itself [Demoule] |
| Warp beam | rouleau de chaîne, ensouple | At the back, braked by weighted ropes wound round it (*bascule*), so the warp stays under constant tension [Demoule] |
| Lease (cross) rods | verges, cannes d'envergure | Two rods; odd ends over one and under the other, even ends the opposite. Keep the threads in order [Demoule] |
| Reed | peigne | Fine steel blades, in the batten |
| Batten, sley | battant | Hung from **above** at about the height of the estases [Demoule]. Walnut. Its race carries the shuttle |
| Shuttle | navette | Boxwood or similar, metal tips. Thrown by hand, or by pulling a button on a cord (*battant à bouton*) [Demoule] |
| Quill, pirn | canette | Bobbin of weft in the shuttle |
| Cloth beam | rouleau d'étoffe | At the front, turned by a ratchet **regulator** (*régulateur*) worked by the machine or the treadle [Demoule] |
| Breast beam / work surface | (rouleau de façure); banque = the side shelf on each front post | On the Lyon loom the cloth often goes straight to the cloth beam, or over a small roller [Demoule] |
| Seat | banquette | A board the weaver leans on more than sits on [Demoule] |
| Treadle | **marche** | **A single treadle** works the machine. Hinged at the back of the loom, the foot presses near the front (side view in [Demoule]) |

**Linkage from treadle to griffe.** Two documented forms:

1. Shaft and pulley (use this for the 400 machine). A square iron shaft lies across the top of the machine. At one end is a large pulley with a hemp rope down to the treadle. In the middle is a wooden drum with a strap ending in a metal hook, which hooks onto the griffe [Demoule, "Bascule (de mécanique)"]. Bell's early machine is the same: two straps on two pulleys, and a third pulley for the treadle cord [Bell fig 16]. In [Photo-2] the shaft runs out to the front of the loom, where a tall iron stand carries the rope pulley well above the frame, with the rope hanging on the weaver's right.
2. Rocking lever above the machine: the rope pulls down the long arm, the short arm lifts the griffe (side view in [Demoule]; [Bradbury]).

In both, **foot down = griffe up. The griffe comes down by its own weight** when the foot is raised [Bell].

---

### 1d. How the cords are joined

| Joint | How it is made | Source |
|---|---|---|
| Hook to tail cord | The foot of the hook rests on the perforated bottom board. A strong twisted cotton **tail cord** (neck cord, *collet*) is looped on the bend of the hook, a loop drawn tight round the wire. Both its strands go down through the hook's hole in the board | [Bell pp. 28, 71-73] |
| Tail cord to harness cords | About 280 to 300 mm below the hook, all harness cords of that hook are looped on to the tail cord and drawn fast in one knot | [Bell pp. 71-73] |
| Harness cord to mail | A doubled twine, the **sleeper**, about 380 mm long. It goes through the upper hole of the mail and is tied **at the mail** with a weaver's knot, ends clipped short. Two strands go up through one hole of the comber board; 100 to 150 mm above the board they are knotted to the single harness cord | [Bell pp. 79-91] |
| Warp thread | Passes freely through the middle hole. No knot | [Bell p. 43] |
| Mail to weight | A second doubled twine, the **hanger**, 180 to 200 mm long when doubled (Hooper: a loop of 150 mm). Its bend sits in the lower hole of the mail, so **two** strands run down to the eye of the lead weight, where the ends are knotted and clipped | [Bell pp. 79-91] [Hooper pp. 253-255] |
| Rope of the treadle | Seen on the loom in Lyon: each rope of the top wheels is tied to an **iron eye** (there the rope is doubled through the eye and knotted above it; iron rods with hooks run on down to the ends of the treadles), and at the wheel its end comes through the wood and hangs out short [Photo-2]. The books read here say only that the cord is "attached to a treadle" [Bell ch. II]. Our choice **[I]**: one rope of three strands down to an eye bolted through the treadle, tied with a round turn and two half hitches, its cut end bound with thread; at the top it goes through the rim of the wheel and is stopped by an overhand knot. The film draws it so (`film/loomlib/ropework.py`); the browser model keeps a plain rope | [Photo-2]; knots **[I]** |
| Brake ropes of the warp beam | A rope wound about three times round each end of the beam, a heavy load on one end and a small weight on the other, so that it slips a little at every beat [Hooper pp. 90-91]. In [Photo-2] stones hang from knotted ropes. Ours: two and a half turns, a stone at the back (where the beam turns upwards when the warp draws on it), a small iron in front, both with iron eyes and the same knot **[I]** | [Hooper] [Photo-2] |

Bell describes later machines, and his mails are metal. Ours are glass, as in silk harnesses [Hooper].

What the model adds [I]: the loop on the hook is a lark's head; every knot of two twines is a weaver's knot (sheet bend); the bend of the hook stands on the loop of its own cord, 0.75 mm above the board; the tail cord hangs straight down from the front of the wire, so the holes stand 1.7 mm nearer the weaver than the hooks; the lead weight has a ring as its eye. While the weight pulls, the thread lies against the upper end of the glass eye; when the cord lifts, against the lower end. No cord changes its length: at the edge of the cloth, where the cords slant most, a mail rises up to 6 mm less than its hook (`loomlib/knots.py`, `pose.cord_lift`).

---

## 2. The causal chain

### HOLE in the card

1. The cylinder presses the card against the needle points.
2. The point goes through the hole **and into the bore of the cylinder behind it**. The needle does not move.
3. Its hook stays upright, with its crook above the top edge of its knife.
4. The griffe rises. The knife catches the crook and carries the hook up.
5. Neck cord, harness cords, mails and **warp ends go up**.
6. The shuttle passes **under** those ends.

### NO HOLE

1. The card pushes the needle point back, to the right, against its spring.
2. The needle's eye pushes the hook back at that height. The hook **tilts** about its foot: its top moves right, **away from the cylinder and off its knife**.
3. The griffe rises. The knife passes in front of the crook and misses it.
4. The hook stays on the rest board. The **warp ends stay down**, held by the lingoes.
5. The shuttle passes **over** those ends.
6. When the cylinder leaves, the spring pushes the needle, and with it the hook, upright again.

```
        HOLE                               NO HOLE

        ,-.                                    ,-.
        '  |                                   '  \
       /   |     crook above               /       \    crook pushed clear
      /    |     the knife                /         \   of the knife
           |                                         |
  [ ]------O-------~~~~              [#]=>-----------O---~~
           |      spring relaxed      card pushes    |    spring squeezed
           |                                        /
          _|_                                     _|_     foot does not move
```

Confirmed by all manuals: **hole = needle undisturbed = hook stays on the knife = lifted = warp up** [Bell] [Fox] [Posselt] [Bradbury] [Demoule] [Roret].

**Directions, checked against four section drawings** ([Bell] fig 21, [Fox] fig 78, [Posselt] fig VII, [Kohl] pl. V figs 13, 15 and 16):

| Question | Answer |
|---|---|
| Cylinder relative to springs | Opposite sides. Hooks stand between them |
| Which way a blank pushes | Away from the cylinder, towards the springs |
| Which way the hook moves | The same way; it tilts, it does not slide bodily |
| Which way the crook opens | Towards the cylinder |
| Where the knife sits | On the cylinder side of its hook, under the crook |
| How the knife leans | Top edge towards the hook (back), bottom edge towards the cylinder |

**Why the knives lean.** On the way down, the knives must pass the heads of the hooks left behind. A vertical blade would land on them and crush them. With the slant, the lower edge passes clear in front and the sloping face pushes the head gently aside [Bell] [Fox]. This small nudge and spring-back on every pass is a nice detail to animate.

**Fine clearance** [Bell] [Fox]: with the griffe at the bottom, the top edge of the knife is 5 to 6 mm **below** the inside of the crook. So the griffe rises a few millimetres before any hook moves. When a hook is pushed back, its tip should clear the blade by 5 to 6 mm.

---

## 3. Which needle works which hook

**Answer: the TOP needle row works the hook row NEAREST THE CYLINDER. The BOTTOM needle row works the row nearest the spring box.** The eyes descend in a straight diagonal from top-left to bottom-right (cylinder at left).

Agreeing sources: [ICS] in words (first needle at the top has its eye nearest the needle board, the eighth is at the bottom with its eye nearest the spring box); [Fox] fig 78 and text; [Bell] figs 20 and 21; [Posselt] fig VII; [Kohl] pl. V; the French diagram in [Demoule], which numbers from the bottom: needle 1, the lowest, goes to hook 1, next to the spring box.

**[?] One real variant.** Bell's fig 16A, of an *early* machine, draws the diagonal the other way: top needle to the hook row nearest the springs. Roret's text of 1844 may also describe that (its hook 8 is on the lowest needle), but its plate is unreadable in the scan I found. So the reverse is not impossible on an early machine. Use the majority form.

**Geometry**

- All the needles in one horizontal row are identical; there are **eight needle patterns**, differing only in where the eye is [Fox].
- Eye spacing along the needle = hook row pitch. Eye spacing vertically = needle pitch.
- Each hook passes through **one** eye and *beside* the other seven needles of its column [ICS]. In 3D, offset the needle axis about 2 mm sideways from the hook centreline and let the eye loop reach round the hook **[I]**.
- The same push at different heights gives different movement at the top. The bottom needle is nearer the foot of its hook, so that hook's head moves **more** [Fox]. Short machines therefore space the back rows wider: 21 mm between rows 1 and 2, 25 mm between rows 7 and 8. Long hooks have equal spacing of 22 to 25 mm [Fox].

---

## 4. Timing over one pick

### 4a. The key facts

1. **At rest, with the foot up, the griffe is at the bottom and the cylinder is IN, pressing its card on the needles.** The selection for the next pick has already been made before the weaver presses the treadle.
2. The card must press while the knives pass the crooks, that is **from just before the griffe's lowest point until just after it starts to rise** [Bell].
3. The cylinder starts to leave only when the knives are **8 to 9.5 mm above the heads of the hooks left down** [Fox]. By then the choice cannot be undone.
4. **The cylinder turns on the way OUT, during the lift, not on the way in.** The fixed catch holds the upper outer edge of the lantern while the cylinder keeps moving away; the held edge forces a quarter turn [Fox] [Bradbury]. Turning begins when the card is about **6 mm clear of the needle points** [ICS].
5. The hammer rides up over the corner at 45°, then snaps down flat and finishes and locks the quarter turn [Bradbury].
6. **It comes back in without turning**, while the griffe falls, and presses the *next* card.
7. Because the griffe itself drives the cylinder, the new card arrives slightly **before** the descending hooks are home. This is a known defect of the design. It wears the knives into a saw edge; it is tolerable at hand-loom speed [Bell] [Fox].

### 4b. How the griffe drives the cylinder (swan-neck)

```
     groove in the S-iron             roller (on an arm fixed to the griffe)
     fixed to the batten              moves only VERTICALLY

        |  |   top: vertical      ->  cylinder waits, fully OUT
        |  |
         \  \
          \  \  middle: slanted   ->  cylinder moves out (griffe rising)
           \  \                       or in (griffe falling)
            |  |
            |  | bottom: vertical ->  cylinder waits, pressed IN
```

The roller cannot move sideways, so the slanted part of the groove pushes the whole batten sideways. The two straight parts give the two pauses [Bradbury] [Bell] [Fox]. The lower straight part is what gives the knives time to catch the hooks. In the drawing, check the sign: in the model, the groove must be shaped so that **roller up = batten out**.

Total travel outward: **50 to 75 mm** [ICS].

Direction of turn: **the face on top turns down to meet the needles** [Posselt]. So cards come up on the *outside*, pass over the top, meet the needles on the *inside*, and leave underneath.

### 4c. A measured cycle, for checking

Bradbury gives a real timetable for a single-lift machine on a **power** loom, in degrees of the crank. I converted it so that phase 0 = griffe starts to rise (55°):

| Event | Crank | Phase |
|---|---|---|
| Card first touches the needles | 30° | 0.93 (previous cycle) |
| Griffe at rest at the bottom | 40° | 0.96 |
| Griffe starts to rise | 55° | 0.00 |
| Cylinder starts to leave | 70° | 0.04 |
| Catch takes hold | 110° | 0.15 |
| Cylinder at 45° | 170° | 0.32 |
| Shed fully open, cylinder fully out | 210° | 0.43 |
| Griffe starts to fall | 230° | 0.49 |
| Cylinder starts back in | 235° | 0.50 |

### 4d. Suggested hand-loom cycle

The *order* is sourced. The exact phases are **[I]**: a hand weaver is not a machine, and holds the shed open while throwing the shuttle. `h` = griffe height above its lowest point. Length of a pick: 1.5 to 2 s looks natural **[I]**.

| Phase | Foot / treadle | Griffe `h` | Cylinder | Hooks and shed | Batten and shuttle |
|---|---|---|---|---|---|
| 0.00 | up, starts down | 0 mm | IN; card N pressed | selection made; all warp level, shed closed | reed resting at the cloth |
| 0.05 | going down | 6 | in | knives touch the chosen crooks | weaver starts to push the batten back |
| 0.08 | | 15 | starts to leave; the rejected hooks spring back but only lean on the face of the blade, whose top edge is already above their crooks, so they cannot be caught | chosen hooks about 9 mm up | |
| 0.12 | | 27 | about 6 mm clear of the points; catch takes hold | shed opening | |
| 0.18 | | 52 | at 45°, hammer at its highest | | |
| 0.25 | | 80 | quarter turn complete, fully OUT; card N+1 faces the needles | | |
| 0.34 | fully down | 96 | waiting | **shed fully open** (hooks 90 mm up) | batten fully back |
| 0.38 to 0.55 | held | 96 | waiting | open | **shuttle crosses** |
| 0.60 | starts up | 96, falling | waiting | begins to close | weft drawn straight; batten released |
| 0.68 | | 80 | starts back in, no turning | | batten swinging forward |
| 0.75 | | about 48 | halfway in | about half closed | **beat-up** |
| 0.81 | | 22 | card N+1 touches the needle points | nearly closed | batten resting |
| 0.83 | | 15 | fully IN, pressing | rejected hooks for N+1 pushed back | |
| 0.90 | up | 0 | pressing | lifted hooks back on the board; shed closed | |
| 0.90 to 1.00 | pause | 0 | pressing | **card N+1 selected** | |

Notes

- **Beat-up.** In hand weaving, the batten is released as soon as the shuttle is out, and the shed is changed at the same moment so that the weft cannot spring back [Hooper]. Hand-loom damask was beaten with the shed about **half closed** [Bell]. A power loom with this machine beats on a closed shed [Bell].
- **Cloth take-up.** The regulator's lever is worked by the machine or treadle and moves a ratchet by one or more teeth each time the lever goes up [Demoule]. Show it at about 0.05 to 0.34 **[I]**. The step is tiny: at 50 picks per cm the cloth advances 0.2 mm.
- Use smoothstep for the griffe: up over 0 to 0.34, down over 0.60 to 0.90. The table's numbers come from that curve.

---

## 5. The cards

### Physical card

| Item | Value | Source |
|---|---|---|
| 400-class card | **416 x 62 mm** (16 3/8 x 2 7/16 in) | [Fox] |
| Material | Pasteboard, sometimes painted with red lead or shellac for hand looms | [Bell] |
| Weight | About 16 g each for hand looms (3.5 lb per 100) | [Fox] |
| Hole grid | 8 rows x 51 columns, pitch about 6.9 mm both ways, split into 26 + 25 columns with a gap in the middle for the lacing | [ICS] [Bell] |
| Peg holes | 2 large ones, one at each end, on the centre line | [Posselt] |
| Lacing holes | Pairs of small ones: outside the peg holes at both ends, and in the middle gap | [Posselt] [Bell]; middle row visible in [Photo-cards] |
| Diameters | Not found in a source. Use: pattern hole 4.5 mm, peg hole 9 mm, lacing hole 4 mm | **[I]** |
| Number | Written at one end. The numbered side faces the needles | [Bell] |

51 x 8 = 408, so a "400" machine has a few spare hooks, used for the selvages and for small jobs [Posselt].

```
 +--------------------------------------------------------------------------+
 |  o   . . . . . . . . . . . . .  o  . . . . . . . . . . . .    o          |
 |      . . . . . . . . . . . . .     . . . . . . . . . . . .               |
 | (O)  . . . . 26 columns  . . .     . . . 25 columns . . .   (O)    No. 7 |
 |      . . . . . . . . . . . . .     . . . . . . . . . . . .               |
 |  o   . . . . . . . . . . . . .  o  . . . . . . . . . . . .    o          |
 +--------------------------------------------------------------------------+
   (O) peg hole    o lacing hole    . possible pattern hole (8 rows, not all drawn)
```

### The chain

- Cards are laced edge to edge with two cords that **cross over between each pair of cards** [Bell]. Last card laced to first: an endless chain. **Any number of cards works**: the length of the pattern has no mechanical limit, only its width has [Hooper].
- With fewer than about 8 cards the chain is too short to go round the cylinder and hang. Weavers repeat the set. In the app: repeat the user's set until the visible chain has 8 or more cards **[I]**.
- Long chains hang in folds. A wire longer than the card is tied in every 12 to 24 cards. The wires rest on two curved rails (the **cradle**), the cards between them hang down in loops [Posselt] [Bell].
- **On Lyon looms the cards hang at the SIDE of the loom**, on the weaver's left in the photographs of one complete loom [Photo-1] [Photo-2]; a cradle is seen in [Photo-3]. See section 6.
- **One card = one pick (one pass of the shuttle)** [Demoule] [Roret]. Fabrics with several weft colours in one line need several cards for that line.

### From hole to thread

Convention for the app **[I]**, consistent with [ICS] and [Bell]:

- Column `c` = 1 to 50, counted from the numbered end. Row `r` = 1 (top) to 8 (bottom), as the card stands against the needles.
- Hook number `n = (c - 1) x 8 + r`. So **eight neighbouring warp ends are one COLUMN of the card**, not one row.
- Row `r` = needle row `r` = hook row `r` counted from the cylinder.
- Straight repeat: hook `n` lifts warp ends `n`, `n + 400`, `n + 800` ...

Because of this folding by eight, **a card does not look like a slice of the picture**. A single horizontal line of the design is chopped into groups of eight, each written as a vertical column.

```
 one line of the design (16 of 400 squares):   # . . # # . . .   . # # . . . . #
                                               1 2 3 4 5 6 7 8   9 ...        16
 on the card:            col 1   col 2
                 row 1     O       .
                 row 2     .       O
                 row 3     .       O
                 row 4     O       .
                 row 5     O       .
                 row 6     .       .
                 row 7     .       .
                 row 8     .       O
```

### Making the cards

1. **Mise en carte (point paper).** The design is redrawn enlarged on squared paper. One column of squares = one hook. One line of squares = one card. The weave that ties the threads down is drawn in too.
2. **Lisage (reading in).** A reader follows the paper line by line and selects cords, one per hook. The cords move needles, which select steel punches; the punches go through the card in a press [Roret] [Bell]. This is the right method for a 19th-century Lyon scene.
3. **Piano punch.** Later, a keyboard with one key per row of the card (8 for a 400 card) and a treadle that punches **one column at a time**. 100 to 150 cards an hour for a good worker [Bell]. Bell calls it the normal method by 1894. Do not show it in a scene set around 1810.
4. Lacing, numbering, wiring.

---

## 6. The harness: from hook to warp

- Each hook carries as many harness cords as the figure has repeats across the cloth. **The hook does not lift one thread; it lifts the same thread in every repeat.**
- Roret's worked example (1844): 2400 warp ends, 400 hooks, so **6 repeats (*chemins*)**, 72 cm wide, each repeat 12 cm, 6 cords per hook [Roret]. Use these numbers.
- To change the repeats, the whole harness must be rebuilt [Hooper]. To change the pattern, only the cards are changed.

```
 STRAIGHT REPEAT (empoutage suivi)            POINT TIE (empoutage à retour / à pointe)
 hooks   1  2  3  4                           hooks   1  2  3  4
 warp    1 2 3 4 | 1 2 3 4 | 1 2 3 4          warp    1 2 3 4 3 2 1 | 2 3 4 3 2 1 ...
         same figure side by side                     mirror image: one half is drawn,
                                                      the cloth shows it whole
```

In a point tie the thread at the turning point is not doubled [Hooper].

**How the machine sits over the loom**

- *Norwich tie*: the card cylinder faces the front or back of the loom; the harness goes straight down.
- *London tie*: the cylinder faces the side; the harness makes a **quarter twist**. It needs more height. Bell says the early French machines in the Paris museum, including Jacquard's, have the cards at the side in this way [Bell].
- **Use the London arrangement for a Lyon loom**: cylinder and cards at the weaver's left, spring box at the right, the 50-hook rows running from the front to the back of the loom. The photographs from the Maison des Canuts agree [Photo-1] [Photo-2].
- Film consequence: the hook/needle/card section is then seen **from the front** of the loom, and the shed is seen **from the side**. Plan a camera move of 90° between "how the card is read" and "how the shed opens".

A cord that slants to the edge of the cloth lifts its thread slightly less than a vertical one [Bell]. With the dimensions in section 10 the difference grows to 6 mm at the edges of the cloth; the film shows it.

---

## 7. Face down, holes, and binding

**Was silk woven face down?** Usually, yes, for satin-ground, damask and brocaded silks. Hooper says loom webs are generally woven face down, and brocades must be [Hooper].

Why:

1. **Less to lift.** A warp satin has nearly all the warp on its face. Face up, seven threads out of eight would have to be lifted on every pick. Face down, only one in eight. That means less work, and less wear on warp and harness [Hooper].
2. **Brocading.** The small shuttles and loose weft ends lie on the back, so the back must be on top within reach [Hooper].

**Exception:** velvet is woven face **up** [Demoule]. So "always face down" is wrong.

**What does a hole show?**

- Always true: **hole = warp passes over the weft = warp visible on the UPPER side in the loom.**
- Cloth woven face up: a hole shows warp on the face.
- Cloth woven face down: a hole shows warp on the *back*, so on the *face* that point shows **weft**.

**For the app [I]:** make the default view the upper side in the loom, where hole = warp colour. Offer "turn the cloth over", which swaps the colours and mirrors left and right. Say so on screen.

**Binding (*liage*).** If a figure were punched as solid holes, those threads would lie loose across the whole shape. So the holes also carry a weave: for example, in an 8-end satin every thread is tied down once every 8 picks, with the tie points scattered so that no line shows.

Hooper calls 8-end satin the most used satin for silk. On rich fabrics, the ground could instead be woven by separate shafts in front of the harness, and the hooks could each control several threads [Bell] [Hooper] [Demoule].

**App consequence:** a plain picture sent straight to cards gives long floats. Offer automatic binding: figure = 8-end satin of one face, ground = 8-end satin of the other face. That is simply damask.

---

## 8. History that is safe to narrate

| Claim | Status | Source |
|---|---|---|
| The drawloom needed a second person, the drawboy (*tireur de lacs*), who pulled groups of cords for each line and held them while the weaver worked | Safe | [Hooper] |
| How the helper pulled: every line of the pattern has one *lac*, a thread laid in loops, one loop round each chosen cord of the *semple*, gathered in a knot. Beside the *semple* stand two thick ropes, tied to the same bar at the bottom, and a thin cord (the *gavassinière*). A *gavassine*, a string about an ell long, has a loop in its middle, closed with a knot round the outer rope and the thin cord; its two ends carry two *lacs*. Handfuls of them were tied together (*ganse*) so that they did not all fall on the helper's hand. The helper faces the cords and draws the *lac*, the chosen cords come out of the row, and they are drawn down by hand. Heavy lines were held down with a lever and fork on a small carriage | Safe (the draw downwards is from the English books) | [Encyclopedie-Lacs] [Encyclopedie-Velours] [Hooper, fig. 105] [Barlow, figs. 115, 120] |
| **1725**, Basile Bouchon: a perforated **paper roll** pressed by hand on one row of needles | Safe | [Bradbury] |
| **1728**, Falcon: separate **cards** laced in a chain, several rows of needles, a square prism | Safe. Demoule instead places it "the year after" 1733 **[?]** | [Bradbury] [Demoule] |
| **About 1745**, Vaucanson: puts the mechanism on **top** of the loom, with upright hooks lifted by a griffe and a perforated paper band on a round cylinder | Safe with "about". Bradbury says 1745, Bell 1746 | [Bradbury] [Bell] |
| **1801**, Paris exhibition, bronze medal | Safe, **but it was not the card machine**. The patent delivered in January 1801 was a treadle-worked device for small patterns, without cards | [GrandLyon] |
| **1804**, Jacquard works at the Conservatoire in Paris, restores Vaucanson's loom, and combines his predecessors' ideas | Safe. A model dated 1804 is in the museum | [Kohl] [Bell] |
| **April 1805**, Napoleon and Joséphine see the loom in Lyon. A decree of 15 April grants 50 francs per loom put into use, for six years | Safe | [GrandLyon] [Napoleon] |
| **27 October 1806**, Berlin decree: 3000 franc pension from the city of Lyon in exchange for his inventions | Safe | [Napoleon] [Kohl] |
| It worked reliably only after improvements by **Breton** (patent 28 February 1815, and later) and **Skola** (1819) | Safe in general terms | [Demoule] [Grace] [HoI] |

**What Jacquard contributed.** Every main element existed before him: needles and perforated paper (Bouchon), card chain and prism (Falcon), hooks and griffe on top of the loom (Vaucanson). He combined them into something one weaver could use [Bradbury]. Good line: "He did not invent the punched card. He made it work."

**Numbers.** Do not use "11,000 looms in France by 1812". It is widely repeated and has been challenged [WP-en].

- Early sales were small: 41 machines delivered in Lyon in 1806 and 57 in 1811 [Napoleon]. Others give 16 for 1811 **[?]**.
- LyonMag: nearly 2,000 in Lyon about 1820, about 10,000 ten years later [LyonMag]. This is a press article, so say "thousands by 1830".

**Resistance**

- Documented in general: weavers feared for their work and were hostile; early machines worked badly.
- **Legend or unproven:** the public burning of a loom on the Place des Terreaux. It is told by [Kohl] (1873) and many later books. [LyonMag] says there is no proof. Say "the story goes that..." or leave it out.
- The **canut revolts of 1831 and 1834 were not against the machine**. The 1831 rising was about a minimum price list (*tarif*) that the merchants refused to honour [Larousse] [WP-canuts].

**The woven portrait.** Woven in silk in Lyon by Michel-Marie Carquillat for Didier, Petit et Cie, after the painting by Claude Bonnefond, 1839. About **24,000 cards** [SHI] [CHM]; each card had over 1000 hole positions [HoI]. Figure consistently repeated; I found no primary document for it. Babbage owned a copy and showed it to the Duke of Wellington and Prince Albert in 1842 [SHI].

It was woven on a machine far larger than our 400. Do not show our loom weaving it.

**Lovelace.** Exact words, Note A to her translation of Menabrea's paper on the Analytical Engine:

> "We may say most aptly, that the Analytical Engine weaves algebraical patterns just as the Jacquard-loom weaves flowers and leaves."

[Lovelace]. Published 1843 (date from general knowledge, not checked on that page).

**Hollerith.** Used punched cards for the 1890 US census. His own account credits a railway conductor punching a description of the passenger on the ticket. The Franklin Institute also mentions talks with John Shaw Billings about the Jacquard cards [Franklin]. Safe wording: "the same idea, a hole or no hole, returned in Hollerith's machines". Not safe: "Hollerith copied Jacquard".

---

## 9. Common mistakes to avoid

1. **Hole and no hole reversed.** A hole does not "let the hook drop". Hole = lifted.
2. **The card or the needle lifting the thread.** They only *choose*. The weaver's foot, through the griffe, does the lifting.
3. **A round cylinder.** It is a square prism with four faces.
4. **Cylinder turning while in contact, or while coming in, or spinning continuously.** It moves out, turns 90° on the way out, comes back square.
5. **Cylinder beside the needles and never moving.** The swing in and out is half of the mechanism.
6. **Needles poking a solid block.** The cylinder is bored on all faces, so that the points have somewhere to go.
7. **Needle pulling a hook onto the knife.** The hook's normal place is *on* the knife. The card only pushes hooks *off*.
8. **Hooks sliding sideways.** They tilt about the foot. The foot stays on the board.
9. **Crooks or knives facing the wrong way**, or vertical knives. See section 2.
10. **Every needle touching every hook**, or all the eyes in one vertical line. The eyes make a diagonal.
11. **Floating rejected hooks.** They stand on the rest board. Lifted hooks leave it.
12. **Selecting a card after the treadle is pressed.** The card is already pressed when the foot goes down.
13. **One hook = one warp thread.** Normally one hook = one thread *per repeat*.
14. **A card shown as one row of the picture.** Each column of 8 holes is 8 neighbouring threads.
15. **Springs pulling the warp down.** Weights do it. The springs only act on needles.
16. **Many treadles, or a drawboy, at a Jacquard loom.** One treadle for the machine. (Extra shafts for the ground weave are possible.)
17. **An automatic loom.** On the hand loom the weaver still pedals, throws the shuttle and beats. Jacquard automated only the *choice of threads*. A Lyon teaching sheet even credits him with automating the shuttle, which is wrong.
18. **Warp and weft confused.** The cards control the warp. The weft colour is chosen by the weaver's shuttle.
19. **A picture that appears face up in every silk.** Often the weaver sees the back.
20. **Shuttle flying through a closed shed, or the reed beating before the shuttle has left.**
21. **Harness cords drawn as rigid rods, or no comber board.** Without the board the cords would not reach the right threads.
22. **"Invented in 1801", "invented punched cards", "11,000 looms by 1812", "the canuts revolted against the loom", "the first computer".** It stores a pattern; it does not calculate.
23. **An iron, double-lift, two-cylinder or electronic machine in a scene set in Lyon around 1820.**

---

## 10. Design numbers

One self-consistent set, in mm. I ran the clearances through a short script: rejected hooks clear their own knife by 4.8 to 6.9 mm and the next knife by at least 2.6 mm, and the turning cylinder never touches the needle points. Values within a sourced range are marked S; the rest are **[I]**.

### 10a. Machine, local coordinates

`X = 0` is the front face of the needle board, `X` positive towards the springs. `Y = 0` is the top of the rest board. `Z` runs along the 50 columns.

| Item | Value | |
|---|---|---|
| Columns x rows | 50 x 8 (51 for a museum-exact machine) | S |
| Column pitch (Z) | 6.85, plus an extra gap of 14 between columns 26 and 27 | S / I |
| Needle row pitch (Y) | 6.85 | S |
| Hook row pitch (X) | 25 | S |
| Hook row 1 (nearest the cylinder) / row 8 | X = 50 / X = 225 | I |
| Hook wire diameter | 2.0 to 2.3 | S |
| Hook height, foot to inside of crook | 345 (overall about 350) | S range |
| Crook reach towards the cylinder | 7 | I |
| Lower bend | leg 120 high, 10 wide, on the cylinder side | S / I |
| Bottom needle (row 8) / top needle (row 1) | Y = 240 / Y = 288 | I |
| Needle wire diameter | 1.7 | S |
| Needle total length | about 320 (points at X = -12, loop ends at about X = 308) | I |
| Needle point projection | 12 | S |
| Needle travel when pushed | 9 | I |
| Movement of the hook head | 10.8 (row 1) to 12.9 (row 8) | computed |
| Needle board | 12 thick, 70 high, 420 long | I |
| Spring box | X = 295 to 345 | I |
| Springs | 5 diameter, 35 long at rest, 26 pushed | S |
| Knives | 8, each 26 deep, 2.5 thick, leaning 20° | S / I |
| Knife top edge, griffe down | Y = 339, 1 mm in front of its hook | S |
| Griffe stroke | **96** (6 idle + 90 lift) | S range |
| Hook lift = mail lift | **90** (sources: 76 to 89) | S range |
| Anti-twist grid | rests at Y = 5, rises 90 | I |
| Rest board | 19 thick, 230 x 400 | S / I |
| Tail cord | 1.2 thick, two strands; knot with the harness cords 290 below the board | I / S |

### 10b. Cylinder and batten

| Item | Value | |
|---|---|---|
| Cylinder face | 62 square; 430 long between the lanterns | S |
| Bores | 5.2 diameter, 15 deep, on all 4 faces | I |
| Pegs | 9 base, tapering, 13 high | S / I |
| Gap between cylinder face and needle board when IN | 3 | S |
| Batten pivot | 420 above the cylinder centre | I |
| Travel at the cylinder | **80** (swing of 11°, rise 7.7) | S range, slightly over |
| Catch takes hold after | 15 of travel | S |
| Quarter turn complete after | 77 of travel | computed |

**Exact turning law.** With half-face `a = 31` and travel `s`, for `s` between 15 and 77:

```
angle = arccos( (31 - (s - 15)) / (31 * sqrt(2)) ) - 45°
```

This follows from the held edge staying still while the axis moves away. It gives 45° at `s` = 46 and 90° at `s` = 77.

**Cylinder travel from griffe height `h`:**

```
h <= 15        s = 0
15 < h < 80    s = 80 * (h - 15) / 65      (round off both ends slightly)
h >= 80        s = 80
```

Turn only when `h` is rising. When `h` is falling, keep the cylinder square.

If the roller runs nearer the pivot than the cylinder, scale the groove's sideways offset: `80 x (pivot-to-roller distance) / 420`.

**Heads nudged by the blade.** With these numbers the slanted face of a passing knife touches the head of a hook left on the board while `h` is between 24 and 8 (both on the way up, once the card has gone, and on the way down). Push that head back by `d = 6 * (24 - h) / 16`, and use the larger of this and the push from the card. Below `h` = 8 the head is free again and springs over its knife, unless a blank holds it back. **[I]**

### 10c. Treadle linkage

| Item | Value | |
|---|---|---|
| Strap drum radius on the top shaft | 60 | I |
| Rope pulley radius | 150 | I |
| Rope travel for a 96 stroke | 240 | computed |
| Shaft rotation | 92° | computed |
| Treadle | 1900 long, hinged at the back, front end drops 240 | I |

### 10d. Loom and heights above the floor

| Item | Height or size | |
|---|---|---|
| Loom frame | posts 1850, top of the estases 2000 | S |
| Frame length / width | 2600 / 1300 (outside) | S range |
| Cloth at the breast beam / fell | 1000 | S from drawing scale |
| Mails at rest / lifted | 955 / 1045 (half a shed below, half above the cloth line) | S rule |
| Comber board | 1185 (230 above the mails) | S |
| Knot of harness cord and sleeper | 125 above the comber board, thread down | S range |
| Lingoes | 300 long, 3 diameter, tops at 755 | S / I |
| Rest board of the machine (`Y = 0`) | 2655 (1700 above the mails) | S |
| Needles | 2895 to 2943 | computed |
| Cylinder centre, IN | 2919, at local X = -34 | computed |
| Hook heads at rest / lifted | 3005 / 3095 | computed |
| Batten pivot | 3339 | computed |
| Top of the machine | about 3450 | I |
| Ceiling | 4000 or more | S: Lyon workshops had over 4 m [GrandLyon-2] |

### 10e. Cloth, shed, warp

| Item | Value | |
|---|---|---|
| Cloth width | 720 | S [Roret] |
| Warp ends | 2400 real; show 200 to 400 thicker ones | S / I |
| Repeats | 6 of 400 hooks, 120 wide each | S [Roret] |
| Distance from fell to mails | 350 | I |
| Reed position when fully back | 230 from the fell | I |
| Shed opening at the mails / at the reed | 90 / about 59 | computed |
| Shuttle | 250 x 35 x 25 | I |
| Batten pivot (loom) | about 1950 high, at the estases | S |
| Warp beam axis | about 1000 high, 2200 behind the cloth beam | S from drawing scale |
| Warp and cloth beam diameters | 200 and 150 | I |

**Simplified model for teaching.** Keep 8 rows, but show 8 to 12 columns. The proportions of the section in 10a then stay true and every hook can be seen. For the film's close-up, one column of 8 needles and 8 hooks is enough.

---

## 11. Sources

**Read in full for the relevant chapters**

- **[Bell]** T. F. Bell, *Jacquard Weaving and Designing*, 1895. https://www.gutenberg.org/ebooks/53318
- **[Fox]** T. W. Fox, *The Mechanism of Weaving*, 1894, pp. 121 to 137, fig 78. https://archive.org/details/mechanismofweavi00foxt
- **[Bradbury]** F. Bradbury, *Jacquard Mechanism and Harness Mounting*, 1912, pp. 61 to 83. https://archive.org/details/jacquardmechanis00brad
- **[Posselt]** E. A. Posselt, *The Jacquard Machine Analyzed and Explained*. https://www.gutenberg.org/ebooks/54193
- **[ICS]** American School of Correspondence, *Jacquard Machines: Instruction Paper*, 1909. https://www.gutenberg.org/ebooks/50532
- **[Hooper]** L. Hooper, *Hand-loom Weaving, Plain and Ornamental*. https://archive.org/details/handloomweavingp00hooprich
- **[Barlow]** A. Barlow, *The History and Principles of Weaving by Hand and by Power*, 1878. https://archive.org/stream/historyprinciple00barl/historyprinciple00barl_djvu.txt
- **[Encyclopedie-Velours]** *Encyclopédie*, 1st ed., vol. 16, article VELOURS, pp. 882-907. https://fr.wikisource.org/wiki/L%E2%80%99Encyclop%C3%A9die/1re_%C3%A9dition/VELOURS
- **[Encyclopedie-Lacs]** *Encyclopédie*, plates (about 1770), *Soierie, Lacqs: lacq à l'angloise, lacqs du sample, gavassine et formation d'un lacq*, photograph: https://leboisdebout.com/1362/soierie.jpg ; articles GAVASSINE, GAVASSINIERE, GANSE, LAC: https://www.philippedemoule.fr/cvmt/fr/c17b4cbd_dfae_400e_8302_cdb6b397b2cd.html
- **[Kohl]** *Geschichte der Jacquard-Maschine*, 1873, pp. 11 to 36, plates IV and V. https://archive.org/details/11155862bsb
- **[Roret]** Lorentz and Jullien, *Nouveau manuel complet du tisserand* (Encyclopédie Roret), 1844. https://ttm.utbm.fr/files/original/091e63d4fec52db152ddbe6fe1c2da84b3cd3955.pdf (plates unusable in this scan)
- **[Demoule]** P. Demoule, *L'atelier du canut lyonnais au XIXe siècle*, 2002. Best single source for the Lyon loom, with a scale side view and photographs of a wooden machine. In copyright: use for facts, do not copy its images. https://www2.cs.arizona.edu/patterns/weaving/webdocs/df1_work.pdf

**Photographs, Maison des Canuts, Lyon (Wikimedia Commons; I viewed reduced versions; check each licence before reuse)**

- **[Photo-1]** https://commons.wikimedia.org/wiki/File:Atelier_Maison_des_Canuts.jpg
- **[Photo-2]** https://commons.wikimedia.org/wiki/File:Maison_des_canuts-37_métier_jacquard.jpg
- **[Photo-3]** card cradle: https://commons.wikimedia.org/wiki/File:08._Maison_des_Canuts_-_métier_à_tisser.JPG
- **[Photo-cards]** laced cards: https://commons.wikimedia.org/wiki/File:17._Maison_des_Canuts_-_métier_à_tisser.JPG

**History**

- **[GrandLyon]** biography of Jacquard: https://millenaire3.grandlyon.com/content/download/1101/13807
- **[GrandLyon-2]** silk in Lyon (also the sheet with the shuttle error): https://millenaire3.grandlyon.com/content/download/3175/53862
- **[Napoleon]** Fondation Napoléon: https://www.napoleon.org/histoire-des-2-empires/biographies/jacquard-joseph-marie-1752-1834-mecanicien-tisserand/
- **[LyonMag]** https://www.lyonmag.com/article/140022/qui-etait-joseph-marie-jacquard-le-bricoleur-lyonnais-de-genie
- **[HoI]** https://historyofinformation.com/detail.php?id=441 (quotes the *Cambridge History of Western Textiles*)
- **[Grace]** https://www.gracesguide.co.uk/Jacquard
- **[WP-en]** https://en.wikipedia.org/wiki/Joseph_Marie_Jacquard (cites Huchard 1998 and Delve 2007 on the numbers)
- **[WP-canuts]** https://fr.wikipedia.org/wiki/Révolte_des_canuts
- **[Larousse]** https://www.larousse.fr/encyclopedie/divers/r%C3%A9volte_des_canuts/111578
- **[SHI]** Science History Institute: https://www.sciencehistory.org/stories/magazine/the-french-connection/
- **[CHM]** https://computerhistory.org/blog/artifact-adopted-preserving-the-legend-of-j-m-jacquard/
- **[Lovelace]** https://www.fourmilab.ch/babbage/sketch.html
- **[Franklin]** https://fi.edu/en/news/case-files-herman-hollerith (the conductor quotation itself: https://homepage.cs.uiowa.edu/~dwjones/cards/history.html, seen only in search results)
- Musée des Arts et Métiers, Jacquard model, inv. 07641: https://artsandculture.google.com/asset/jacquard-mechanical-loom-joseph-marie-jacquard/zwEV3xwu7A1p6Q

## 12. Open points

1. Direction of the needle diagonal on the *earliest* Lyon machines (section 3).
2. Real hole diameters in an old 400 card: measure one, or ask the Maison des Canuts.
3. The knife angle is read from drawings only.
4. Hand-loom phases (4d) are reasoned, not measured. A video of a Lyon weaver at work would settle the rhythm.
5. Cards on the weaver's left: read from photographs of one loom in Lyon, not stated in a text. (Bell does state that early French machines had them at the side.)
6. No museum technical drawing was found online. The Science Museum, Smithsonian and Deutsches Museum were not used for any mechanical claim here.
