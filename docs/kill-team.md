# Kill Team: Classified

**Kill Team Classified** (`games/kt_classified.py`, Kill Team only – `applies(game name)`; called by `generate.py`,
which therefore needs the internet for Kill Team): the downloads list of Warhammer Community
(`POST /api/search/downloads/` – what the page calls; one call) → the newest "Approved Ops … Tournament
Companion" (by last update) → its PDF, read with pypdf only when the file or its update date changed; the
pages with "CLASSIFIED ROTATION" are kept as upper-case letters only (table cells are split over lines and
sometimes glued: "MANDRAKESNEMESIS CLAW"). A team is Classified when its name in letters is on that page
(covers singular names: "Hernkyn Yaegir"), or its rules (category `team-rules`) were published after the
PDF's update ("+ Future Kill Teams"), or – decided from the data – it was first played after the PDF and
has ≥20 entries (only when the data starts ≥90 days before the PDF). Everything is re-read on each run, so
teams added to the rotation become Classified and rotated-out teams Declassified. Cache with the last list:
`data/kt_classified.json` (used when the site is unreachable).

**Status on the event's day** (agreed 2026-12-13): teams rotate out only with a new Approved Ops companion and none
has come back so far. `Classified.at(team, day)` = False before the 2024 edition (`EDITION_START` 2024-10-05);
True when the team is Classified now, or rotated out after that day. Rotation days (agreed 2026-12-13: recorded
automatically, no code change per companion): `ROTATIONS` is only the starting state (Approved Ops 2025:
Octarius-season teams from 2025-11-10, after the World Championships 6–9 Nov 2025; Approved Ops 2026: Gallowdark-season
teams from 2026-12-09, its publication); later rotations are noticed by `load` (`rotated_out`: a team on the cached
PDF page that the new list does not make Classified gets the new companion's update day) and recorded in the database
table `kt_rotations` (`record_rotations`, before the cache moves on; a recorded team keeps its first day). `load`
returns them as `rotated` also when the site is down or the cache is gone. Names are compared without the plural
ending (BCP "Legionary" = "Legionaries"). Teams never on any list (2021 edition names) are always Declassified. `factionLegal` (the team switch) still shows today's status. Classified tournaments
(`detect_format`): Declassified when the text allows all teams ("declassified/unclassified/non-classified
… allowed", "Classified and Declassified teams", "not using the classified format", "all teams accepted"),
unless negated right next to it ("NEM lesznek választhatóak (non-classified)" → Classified); Classified when
it says so ("only Classified", "Classified event/format/teams", "Classified" in the name, "formato
clasificado", "TYLKO zespoły Classified"); Italian "classifica" (ranking) and Spanish "clasificados"
(qualified) are ignored; otherwise Declassified when ≥2 players used Declassified teams (one may be a wrongly
entered team – even World Championship qualifiers have one) on the event's day (`at`); events before the 2024
edition have no format at all (neither text nor teams). Formats "Classified"/"Declassified" are only
named in `formats.py`. Sources give per-game opponents (`opp`: BCP pairings, New Recruit reports) and the
generator writes `results.wc/tc/lc` = W/D/L only against teams Classified on the event's day (`vs_classified`; without
opponents: all games at Classified tournaments, none elsewhere). The Formats panels (Overview, Events) of Kill Team
have their own note (`noteFormatsKT`): the formats exist only since the 2024 edition.


- Kill Team: the same switch as Všechny / Classified / Declassified (`meta.legalKind` = "classified",
  `data.factionLegal` from kt_classified). Under Classified, wins/draws/losses/win rate of Classified teams
  count only games against Classified teams (`R.wc/tc/lc`, also the win-rate-over-time chart); entries,
  percentile, 1st places and podiums use all events. Declassified and All count every game. Events tab:
  "Turnaje podle formátu" shows Classified / Declassified / Unknown.

