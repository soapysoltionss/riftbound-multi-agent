# Riftbound Rules Reference
*Compiled from official Rules Hub: Core Rules (3/30/26), Tournament Rules (4/29/26), all Patch Notes, Errata, and Unleashed FAQ (4/30/26).*

---

## Deck Construction

- **Main Deck:** exactly **40 cards** (not counting the Legend or Battlefields).
- **Legend:** chosen separately; 1 Champion Legend card placed in the Champion Zone. Defines **Domain Identity**.
- **Battlefields:** exactly **3**; no duplicate battlefields allowed. In 2v2, partners cannot share battlefields.
- **Card limit:** up to **3 copies** of any non-legend card.
- **Legal card types for the 40-card deck:** Unit, Spell (Action), Spell (Reaction), Gear, Rune.
- **Legends and Battlefields do NOT count in the 40.**
- **Domain Identity** is keyed off the Champion Legend. Cards requiring specific rune (domain) colors must match.
- **Rune colors (Domains):** Fury, Mind, Calm, Body, Chaos, Order. Cards with only Rainbow can go in any deck.

### Banned Cards (Sanctioned Constructed — as of 4/29/26)
| Type | Name |
|------|------|
| Card | Called Shot |
| Card | Draven *(the spell)* |
| Card | Vanquisher |
| Card | Fight or Flight |
| Card | Scrapheap |
| Battlefield | Dreaming Tree |
| Battlefield | Obelisk of Power |
| Battlefield | Reaver's Row |

### Format Legality
All sets (Origins, Spiritforged, Unleashed) are currently legal. Standard rotation planned for 2028.

---

## Turn Structure

1. **Awakening Phase** — ready all game objects.
2. **Beginning Phase** — score battlefields you control.
3. **Draw Phase** — draw 1 card.
4. **Main Phase** *(formerly "Action Phase")* — play cards and take actions.
5. **Ending Phase** *(formerly "End of Turn Phase")* — expiration step, then end of turn cleanup.

---

## Winning the Game

- **Victory Score:** default 10 points (standard 1v1). Aspirant's Climb battlefield increases it.
- Win condition (cleanup): have points ≥ Victory Score AND more points than any opponent.
- If you gain 2+ points from burn outs processed in sequence and fulfill the win condition, you win **immediately** without waiting for cleanup.

---

## Scoring

- Score points by **conquering** battlefields.
- When a player tries to gain a point and their total is already ≥ Victory Score − 1, the final-point rule applies (draw 1 instead of gaining the point, unless they've scored every battlefield that turn).

---

## Battlefields & Control

- A unit played to a battlefield you don't control applies **Contested** status.
- In the next cleanup, a **Showdown** is staged at contested battlefields.
- A Showdown becomes a **Combat** when units controlled by different players are both present.
- You **cannot lose control** of a battlefield while there are items on the chain.
- You lose control of a battlefield without your units in an open state (no combat/showdown ongoing).

---

## Combat

**Steps:**
1. Attacker moves a unit / declares attack.
2. Initial chain (Attacker → Everyone Else → Defender).
3. Combat Damage Step — assign and deal combat damage simultaneously.
4. Combat Cleanup — heal units, recall attackers.
5. Determine Combat Result — winner = player with units remaining (no result if attackers were recalled, both have units, or neither has units).
6. Establish Control / Conquer.
7. Combat Ends — remove attacker/defender designations, expire "this combat" effects.

- **Attacker designation** and **Defender designation** are gained once per combat (first time, only).
- Units with **Backline** must be assigned combat damage *after* all other friendly units without Backline.
- **Tank** — must be assigned combat damage first.

---

## Chain, Priority & HOT FEPR

- **FEPR** = Finalize → Execute → Pass → Resolve.
- **HOT FEPR** = Handle Outstanding Tasks *first*, then FEPR.
- Outstanding Tasks (cleanups, phase procedures) pause FEPR until resolved.
- A cleanup **cannot** occur during the process of finalizing a card or ability.
- **Priority** = exclusive right to take discretionary actions (one player at a time).
- **Focus** = tracks who gets to act in showdowns; does not grant actions without priority.
- Players can refuse Deflect costs from triggered abilities, causing them to fail finalization.

---

## Keywords (all sets)

| Keyword | Summary |
|---------|---------|
| **Action** | Play on your turn or in showdowns. |
| **Reaction** | Play any time, even before spells/abilities resolve. |
| **Hidden** | Hide for [A]; react from facedown for [0]. Hidden cards gain Reaction when played from facedown. |
| **Quick-Draw** | Equipment keyword — play from hand at Reaction speed; auto-attaches to a unit. |
| **Equip [cost]** | Pay cost to attach Equipment to a unit you control. |
| **Weaponmaster** | Play effect — equip an Equipment you control for its Equip cost −[A]. Can target already-attached Equipment. |
| **Repeat [cost]** | Optional additional cost to execute the spell's effect a second time. Still counts as one play. |
| **Deflect** | Opponents must pay [A] to choose this with a spell or ability. |
| **Tank** | Must be assigned combat damage first. |
| **Backline** | Must be assigned combat damage last (after all non-Backline friendlies). |
| **Ganking** | Can move from battlefield to battlefield. |
| **Ambush** | Can be played as a Reaction to a battlefield where you control units. Also allows play to battlefields with enemy units even without your own. |
| **Deathknell [>]** | Triggered ability that fires when this card dies. |
| **Legion [>]** | Dependent keyword — ability is active only once a card has been played this turn. |
| **Level [N] [>]** | Dependent keyword — ability is active when controller has ≥ N XP. |
| **Hunt [N]** | Give controller N XP when this unit conquers or holds. |
| **Unique** | You cannot control multiple copies of a card with Unique simultaneously. |
| **Temporary** | Kill at the start of its controller's next Beginning Phase (before scoring). |
| **Accelerate [C]** | Can be paid as an alternative cost to play this from any zone. Unit enters ready if paid. |
| **Predict** | Look at top N cards of Main Deck; recycle any, return rest in any order. |
| **Assault [N]** | +N Might while attacking. |
| **Vision** | When you play this, look at the top card of your Main Deck; you may recycle it. |

---

## XP System (Unleashed)

- **XP** is a resource gained and spent like energy/power.
- **Hunt [N]:** gain N XP when unit conquers or holds.
- **Level [N] [>]:** dependent ability becomes active when you have ≥ N XP.
- Spend XP by reducing your total by that amount.

---

## Attachment Rules (Spiritforged+)

- Attaching overlays the Equipment on the unit. Equipment's printed Rules Text becomes **inactive** while attached.
- Granted/non-printed text (e.g., granted Temporary) remains **active** while attached.
- An Equipment's Equip ability cannot be used while already attached (inactive).
- Attaching to a *new* unit automatically detaches from the current one.
- Attaching to the *same* unit it's already on has no effect.
- Might Bonus on Equipment adds to the unit's Might while attached.

---

## Key Game Actions

| Action | Definition |
|--------|-----------|
| **Deal** | Apply damage to a game object. |
| **Heal** | Remove all marked damage from a unit. |
| **Kill** | Move a unit to its owner's Trash. |
| **Recall** | Send a unit to its controller's base. Not a move. Does not change the unit's state. |
| **Move** | Change a unit's location on the board. |
| **Banish** | Remove a card from play (goes to the Banished zone, not Trash). |
| **Attach / Detach** | Link / unlink an Equipment to a unit. |
| **Predict** | Look at top N cards; recycle any; return rest in chosen order. |
| **Replace** | Create a token in place of another card, inheriting all effects/statuses. Can "Swap Back." |
| **Create** | Immediately generate a token in the appropriate zone (no chain). |
| **Double** | Set a value to twice its current amount (for a limited duration). |
| **Swap** | Exchange two values (for a limited duration). |
| **Prevent [N]** | Create a pool of N prevented damage as a delayed replacement effect. |
| **Add [domain]** | Add a power of the specified domain. Finalizes immediately. Focus does not pass. |

---

## Replacement Effects (Unleashed update)

- If multiple simultaneous events can be replaced, the controller of the replacement effect chooses the order.
- Each replacement effect can be applied in only one uninterrupted sequence.
- Controller of a replacement effect = player who controls the effect's *source*.
- A replacement effect **inherits modifications** from game effects applied to the replaced event.

---

## Triggered Abilities (Unleashed update — current rules)

A triggered ability has up to 4 sequential elements:
1. **Trigger condition** ("When you conquer…")
2. **Extra conditional** ("…if you assigned 3 or more excess damage…")
3. **"You may"** — decision whether to place on the chain
4. **Cost within instructions** ("…exhaust me to…") — becomes the base cost

Elements that appear *later* than expected in the sequence are **resolved on execution**, not finalization.

- Triggered abilities with "**you may**" as the first part of the effect are **optional** to place on the chain.
- Costs within instructions: paid when *finalizing* the ability.
- "If you do" templates: condition checked on *resolution*, not finalization.

### Common Trigger Shapes
- **Play triggers** — fire when the card resolves from the chain.
- **Conquer triggers** — fire when control is established at a battlefield.
- **Hold triggers** — fire when a player with control scores a battlefield they already controlled.
- **Attack triggers** — fire the first time a unit gains the Attacker designation in a combat.
- **Defend triggers** — fire the first time a unit gains the Defender designation in a combat.

---

## Layers & Copy Effects

- Layers apply **repeatedly** until all applicable effects are applied or disqualified once and no objects have changed.
- **Copy effects** copy "copyable traits" — all printed or previously copied traits. Granted/appended text is not copied.
- Copying a copy makes you a copy of the original.
- When an object becomes a copy, the copied traits become its new copyable traits.

---

## Silver Rules

1. **Can't beats Can** — an effect saying you can't do something overrides one saying you can.
2. **Do As Much As You Can (DAMAYC)** — if you can't fully comply with an instruction, do as much as possible.

---

## Rulings & Clarifications (Unleashed FAQ — 4/30/26)

- **Mandatory actions on private information:** A player cannot be compelled to perform an action targeting cards with secret/private information that specifies a type or quality — they may ignore it.
- **Lethal damage:** Default = non-zero damage ≥ unit's Might. Some effects (e.g., Elder Dragon) modify this threshold.
- **Control of battlefield abilities:** If an ability specifies a player to make a choice, that player controls the ability.
- **Combat result — No Result** if: units were recalled in Combat Cleanup, OR both players have units, OR neither player has units.
- **Jhin, Meticulous Killer:** Checks energy *spent*, not whether the spell resolved. Countered spells still count.
- **Accelerate + additional cost:** Atakhan enters ready from Accelerate's delayed replacement effect even if Rek'Sai is killed as the additional cost.
- **Prevent:** Prevents the specified amount from being dealt; if fully prevented, damage is not dealt at all.

---

## Errata (Current official text)

### Origins
| Card | Current Text |
|------|-------------|
| Dark Child, Starter | At the end of your turn, ready **up to** 2 runes. |
| Sona, Harmonious | At the end of your turn, **if I'm at a battlefield**, ready **up to** 4 friendly runes. |
| Targon's Peak | When you conquer here, ready **up to** 2 runes at the end of this turn. |
| The Boss | If a buffed unit you control would die, you may pay [C], exhaust me, and spend its buff to heal it, exhaust it, and recall it instead. When you conquer, ready me. |
| The Dreaming Tree | *(BANNED)* When a **player** chooses a friendly unit here with a spell for the first time each turn, they draw 1. |
| Ava Achiever | When I attack, you may pay [C] to play a card with Hidden from your hand, ignoring its cost. If it's a unit, play it here. |
| Baited Hook | [1][C], [E]: Kill a friendly unit. Look at the top 5 cards of your Main Deck. You may **banish** a unit from among them that has Might up to 1 more than the killed unit and play it, ignoring its cost. Then recycle the rest. |
| Blind Fury | Each opponent reveals the top card of their Main Deck. Choose one and **banish** it, then play it, ignoring its cost. Then recycle the rest. |
| Nocturne, Horrifying | As you **look at or reveal** me from the top of your deck, you may **banish** me. If you do, you may play me for [A]. |
| Zhonya's Hourglass | If a friendly unit would die, kill this instead. Heal that unit, exhaust it, and recall it. |
| Highlander | Choose a friendly unit. The next time it would die this turn, **heal it, exhaust it, and recall it** instead. |

### Spiritforged
| Card | Current Text |
|------|-------------|
| Jax, Unmatched | [Deflect]. Your Equipment **everywhere** have Quick-Draw. |
| Rek'Sai, Swarm Queen | When I attack, you may reveal the top 2 cards of your Main Deck. You may **banish** one, then play it. If it is a unit, you may play it here. Recycle the rest. |
| Void Burrower | When you conquer, you may exhaust me to reveal the top 2 cards of your Main Deck. You may **banish** one, then play it. Recycle the rest. |
| Tianna Crownguard | [Deflect]. While I'm at a battlefield, opponents can't **gain** points. |
| Arise! | Play a 2[M] Sand Soldier for each Equipment you control. Then do this: Ready **up to** two of them. |
| Janna, Savior | When you play me, heal your units here, then move **up to** one enemy unit from here to its base. |

### Unleashed
| Card | Current Text |
|------|-------------|
| LeBlanc, Deceiver | When you conquer or hold, you may discard 1 and exhaust me to play a ready Reflection token there. **Then do this:** It becomes a copy of another unit there. Give it [Temporary]. |
| Rengar, Trophy Hunter | [Ambush]. I can Ambush to a battlefield where there are enemy units, even if you don't have units there. |
| Mirror Image | Choose a unit. Play a ready Reflection token to your base. **Then do this:** It becomes a copy of that unit. Give it [Temporary]. |
| Death from Below | Kill a unit at a battlefield. **Then**, if it had 3[M] or less, **do this:** You may play this from your trash for [A]. |
| Bone Skewer | …They play that unit to that battlefield, ignoring any and all costs. If they do, **then do this:** [Stun] it. |
