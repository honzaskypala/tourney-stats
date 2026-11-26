# Nemesis decks (Warhammer Underworlds)

**Nemesis decks** (`games/wu_nemesis.py`, Warhammer Underworlds only – `applies(game name)`): the card
catalogue (`cards` table) comes from UnderworldsDB's `dbdata.php` (2nd edition on every crawl, 1st
edition `/1.0/` only when the table has none of its cards, not with `--refresh`: ~23 MB page, ~90 MB of RAM); sources put a `decklist` ({decks} from a form and/or free `text`) on each
result; `Catalog.parse` recognises it (UDB link codes → card names → deck names/abbreviations) and the
generator builds `data.nemesis` (decks, abbreviations, cards, lists → result index).


**Nemesis** (Warhammer Underworlds, agreed with the user): 2nd edition (since 2024-11-16) = two
Rivals decks from UnderworldsDB's Nemesis list; 1st edition = the warband's own cards + one universal
Rivals deck (a 1st-ed Rivals deck all of whose cards are universal) – so deck pairs are 2nd edition only,
1st-ed combos show "deck + own cards". Same card name = same card, once per deck; a card list is Nemesis
when two decks cover it (ties: the pair whose decks contribute most exclusive cards), fully inside one
deck = Rivals. Statistics use only Nemesis-format events and the same results as faction statistics;
cards are counted only from complete card lists and kept per edition. Unknown format + ≥75 % of players
with a recognised list + ≥90 % of them Nemesis (≥3) → the event is Nemesis. Sources: ChampionsHub
`metadata.deck1/deck2`, Shadeglass `DeckA/DeckB` (GUIDs → `ApiDeck/List`) and `deckUrl`, New Recruit
list `text`, BCP `armyListText`. underworlds-deckers.com (dead) and wunderworlds.club links (unmappable
ids) are not recognised.


- "Deck combination" (Kombinace decků), never "deck pair" (Dvojice decků), in all user-facing text.
- Nemesis tab (after the warband tab) and two extra tiles (most played deck / deck combination, deck
  abbreviations, full names on hover) exist only when `data.nemesis` exists (the tab button and the Nemesis section
  are left out of `index.html` otherwise, `generate.fill_header`; the tab is not hidden when present); with 8 tiles the row is
  4 + 4 (2 per row on phones). Clicking a warband or deck in a Nemesis table filters all Nemesis tables
  (chips remove it); tables show the top 12, sorted by players or by win rate (min players slider);
  warband + decks and deck combinations also show wins, draws, losses and podiums, one table per row.
  Phones: warband + decks shows the decks as abbreviations ("BA+RF", `decksAbbrCell`, full names on hover);
  links in tables stay `inline` with vertical padding as the tap area – an inline-block second deck vanished whole
  into "…" instead of being cut ("Countdown to Catacl…").

## Rolling periods and news (`games/wu_news.py`)

Underworlds offers the last 1 / 3 / 6 months only when news is less than 3 / 6 / 12 months before the newest event
(agreed with the user, `meta.newsDate`). News: a new version (`last_updated`) of the Core Rules, Rules Update or
Organised Play: Format Rules and the `created_at` of "warband-rules" downloads (downloads API with `gameSystem`
`warhammer-underworlds`, cache `data/wu_news.json`, part of the `daily.fingerprint`), and a warband or deck first played
more than 90 days after the start of the data with at least 10 results (new boxes are not on the downloads page;
e.g. Thyrielle's Zephyrites first played 2026-06-20, Nexus of Power 2026-03-08). News after the end of the dashboard's
period (`--end`, default today) is ignored, so a dashboard of an older period does not see later documents; news after
the newest event but before the end counts (documents of 2026-11-20, newest event 2026-11-18).
