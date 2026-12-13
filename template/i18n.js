/* Dashboard translations. The language comes from the browser / OS settings
   (navigator.languages); Slovak readers get Czech (the two languages are mutually intelligible); if none of
   them is supported, English is used.
   New language = add a block with the same keys to STR.
   generate.english_texts reads STR.en to put the English texts into index.html: keep it JSON-like (double-quoted
   strings, no functions or variables; unquoted keys, trailing commas and // comments are fine). */
window.I18N = (function () {
  "use strict";
  const STR = {
    en: {
      locale: "en-US",
      months: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
      pageTitle: "{game} – tournament stats",
      // landing page (landing.js)
      siteName: "Warhammer Statistics", lpTournaments: "Tournaments",
      lpEvents: "Events per month", lpEventsShort: "Events", lpPlayers: "Players per event", lpPlayersShort: "Players",
      lpEventShare: "Share of events", lpEventShareShort: "Event share", lpPlayerShare: "Share of players", lpPlayerShareShort: "Player share",
      lpCountries: "Countries", lpGame: "Game", lpAllGames: "All games", lpWithoutBig: "Without 40K and AoS", lpWithoutBigShort: "No 40K/AoS", lpTotal: "Total",
      lpAvgEvents: "Avg events / month", lpAvgPlayers: "Avg players / event", lpSameLastYear: "Same period a year before",
      lpYearBefore: "Year before", lpYoY: "Change year on year", lpPrevious: "Previous 3 months", lpVsPrevious: "Change vs previous", lpYoYShort: "YoY", lpVsPreviousShort: "vs prev.",
      lpTilePerMillion: "{n} / million", lpTileCountriesToggle: "Click to switch between share of events and events per million inhabitants (countries with 1+ million inhabitants and 10+ events)", lpTileNoCompare: "nothing to compare with", lpTileYoY: "{c} year on year", lpTileAgo: "year before: {v}", lpTileGrowing: "Growing most", lpTileFalling: "Falling most", lpTileGrowingShort: "Growing", lpTileFallingShort: "Falling", lpTileToggle: "Click to switch between the game growing and falling most (only games with 20+ events in both periods)",
      lpTrend: "Trend", lpNow: "Now", lpAgo: "Year before",
      lpNoteEvents: "Average number of events per month. The Trend line shows the development month by month (the last 15 months, the selected year, or with All everything since the game's first event); each point is the average of that month and the two before it. * fewer than 6 events in one of the compared periods, the number is only indicative.",
      lpNotePlayers: "Average number of players per event, only events with a known number of players. The Trend line shows the development month by month (the last 15 months, the selected year, or with All everything since the game's first event); each point is the average of that month and the two before it.",
      lpNoteShare: "The number of players is the sum of attendances, not of unique players.",
      lpNoteMap: "Events of all counted games in each country in the selected period.",
      lpNotePerCapita: "Events of all counted games per million inhabitants (only countries with at least 1 million inhabitants and at least {n} events in the period).",
      lpWholeMonths: "Only whole calendar months are counted: data up to {date}.",
      overview: "Overview", events: "Events", players: "Attendance",
      region: "Region:", world: "World",
      // panels
      eventsPerMonth: "Events per month", eventsPerMonthShort: "Events", regions: "Regions", continents: "Continents", countries: "Countries",
      recentEvents: "Recent events", avgPlayersPerEvent: "Avg players/event", avgPlayersPerEventShort: "Avg players", topFactions: "Top {factions}", topFactionsShort: "Top {factions}",
      eventCountPerMonth: "Events per month", eventCountPerMonthShort: "Events", byCountry: "By country", byContinent: "By continent",
      eventList: "Event list", eventListShort: "Events", searchPlaceholder: "Search event or city…",
      attendancePerMonth: "Players per month", attendancePerMonthShort: "Players", eventSize: "Event size", eventsTitle: "Events",
      factionsSuccess: "{factions} – performance", factionsSuccessShort: "Performance", minEntriesShort: { one: "min {n} entry", other: "min {n} entries" }, minAuto: "(lowered to {n} automatically so that at least 5 are shown)",
      shareInMonth: "Share of players per month", winRateInMonth: "Win rate per month",
      noteEvents: "Solid line = events in the month, dashed = 3-month moving average.",
      noteSplit: "Click a coloured segment or a row in the regions table to drill down.",
      noteFactions: "Win rate = (wins + ½ draws) / games played. Percentile: 100 = event winner, 0 = last place. Events with hidden results, events with fewer than 6 players and players who did not finish are excluded; byes and mirror matches are not counted where the source shows them. Click a row or a point to see the trend over time.",
      factionExcluded: "Left out of {of} statistics – {list}.",
      factionOut: { dropped: "players who did not finish: {n}", smallEvent: "results from events with fewer than {min} players: {n}", mirrors: "mirror matches: {n}",
        sameFaction: "results from events where at least 75 % of players have the same one (probably not filled in, or a themed event): {n}",
        hostGame: "results of Spearhead events entered as Age of Sigmar (Age of Sigmar factions, not Spearhead armies): {n}",
        alignmentOnly: "results from Best Coast Pairings events (BCP records only Good / Evil, not the army): {n}" },
      minEntries: "Minimum entries:", sortBy: "Sort by:",
      sortWr: "Win rate", sortPct: "Avg placing percentile", sortN: "Entries", sortFirst: "Event wins",
      // tiles
      tileEvents: "Events", tileAttendance: "Attendance", tileAttendanceShort: "Players", tileAvg: "Avg players / event", tileAvgShort: "Avg size",
      tileCountries: "Countries", tileCountry: "Country", tileSources: "Sources",
      monthsN: { one: "{n} month", other: "{n} months" }, monthsShortN: { one: "{n} mo", other: "{n} mo" }, shareOfWorld: "{p} % of world", attendanceSub: "players registered at events",
      medianMax: "median {m} · max {x}", mostEvents: "most: {name} ({n})", zoomIn: "Zoom in", zoomOut: "Zoom out", mapModeCount: "Events", mapModePerCapita: "Per million inhabitants", noteMapPerCapita: "Events per million inhabitants in each country in the selected region and period (only countries with at least 1 million inhabitants and at least {n} events in the period). Click a country to show only its events.", mapFewEvents: "fewer than {n} events in the period – not compared", mapPerMillion: "{n} per million inhabitants", mapSmallCountry: "fewer than 1 million inhabitants – not compared", mostPerCapita: "per capita: {name} ({n} per million)", mostPerCapitaShort: "per cap.: {name} ({n}/M)",
      eventsN: { one: "{n} event", other: "{n} events" },
      mostPlayed: "most played: {name} ({p} %)", mostPlayedShort: "top: {name} ({p} %)", noData: "no data",
      // tables
      thDate: "Date", thEvent: "Event", thCity: "City", thCountry: "Country", thContinent: "Continent",
      thPlayers: "Players", thOccurrences: "Entries", thEvents: "Events", thAttendance: "Attendance", thAvgPlayers: "Avg players",
      thResults: "Results", thWinRate: "Win rate", thPct: "Avg pct.", thShare: "Share", thFirsts: "1st",
      thWins: "Wins", thDraws: "Draws", thLosses: "Losses", thPodium: "Podium", yes: "yes", hiddenOrMissing: "hidden / missing", empty: "No data.",
      listCut: "Showing the first {n} events – refine the search.",
      otherCountries: "Other countries", otherOnline: "Other / online",
      // charts
      seriesEvents: "Events", seriesMovingAvg: "Moving average (3 mo.)", seriesAvgPlayers: "Avg players",
      seriesAttendance: "Attendance", seriesShare: "Share of players", seriesWinRate: "Win rate",
      axisPlayers: "players", axisPopularity: "Entries (popularity)", axisWinRate: "Win rate %",
      tipEntries: "Entries", tipWinRate: "Win rate", tipPct: "Avg percentile", tipFirsts: "1st places",
      entriesN: { one: "{n} entry", other: "{n} entries" },
      // footer
      generatedFrom: "Generated {date} from {sources} data.", eventsBySource: "Events by source – {list}.", thSource: "Source",
      skippedEvents: "Excluded events – {list}.",
      notFetched: "Events whose results are not downloaded yet (counted in the events, run the crawler): {n}.",
      unknownCountries: "Unrecognised country names (country estimated from location): {list}.",
      excel: "Excel",
      total: "Total:", perMonth: "avg {n} / month", perMonthShort: "avg {n} / mo", formats: "Formats", eventsByFormat: "Events by format", eventsByFormatShort: "By format", thFormat: "Format", unknownFormat: "Unknown", thShareEvents: "Share",
      noteFormats: "The format is detected from the event name and description; events that do not mention a format are listed as Unknown.",
      // Kill Team: the formats exist only since the 2024 edition (kt_classified.EDITION_START)
      noteFormatsKT: "The format is detected from the event name and description; events that do not mention a format are listed as Unknown. The Classified and Declassified formats exist only since the Kill Team 2024 edition (5 October 2024); earlier events are Unknown.",
      gtOnly: "Grand Tournaments only", gtOnlyShort: "GT", gtOnlyHint: "Compute all statistics only from Grand Tournaments (16+ players, 4+ rounds)",
      gtTitle: "Grand Tournaments", gtTitleShort: "GT", gtShort: "GT", gtRow: "GT", gtOther: "Other events", thType: "Type",
      noteGt: "Grand Tournament = at least 16 players and at least 4 rounds played. Events whose number of rounds is not known (e.g. only the final standings were entered) count as other events.",
      period: "Period:", allYears: "All", editionN: "{n} Edition", editionNShort: "{n} Ed.", hintEditionN: "Data from the current {n} Edition, since {from}", hintEditionName: "Data from the current edition {name}, since {from}", hintRolling: "Rolling period back from the newest event: {from} – {to}", lastMonthsN: { one: "Last month", other: "Last {n} months" },
      lastMonthsShortN: { one: "1 month", other: "{n} months" }, olderYears: "Older", otherDashboards: "Other dashboards", otherPeriods: "Other", mostSuccessful: "most successful: {name} (WR {p} %)", mostSuccessfulShort: "best: {name} (WR {p} %)", tileToggleHint: "Click to switch between most successful and most played",
      skip: { league: "league (long-running competition, not a single tournament)", duplicate: "duplicate – the same event in another source", test: "test event", testName: "the word \"test\" in the name (also \"Test01\", \"prueba\"…)", future: "future event", fewPlayers: "fewer than 2 players (did not take place)", fewRounds: "fewer than 2 rounds played (test event)",
        genericName: "a generic placeholder name (e.g. \"New Tournament\")", otherGame: "another game in the name (e.g. \"Unmatched\", for AoS \"Spearhead\")" },
      factionPlural: { Warband: "Warbands", Faction: "Factions", Army: "Armies", Team: "Teams", Leader: "Leaders", Alliance: "Alliances" },
      factionOf: { Warband: "warband", Faction: "faction", Army: "army", Team: "team", Leader: "leader", Alliance: "alliance" },
      // Nemesis (Warhammer Underworlds)
      formatOnly: "{f} only", formatOnlyHint: "Compute all statistics only from events in the {f} format",
      nemMostPlayed: "Most played", nemMostSuccessful: "Most successful (win rate)",
      nemCombos: "Warband + decks", nemPairs: "Deck combinations", nemDecks: "Rivals decks",
      nemCombosShort: "Warb. + decks", nemPairsShort: "Combinations", nemDecksShort: "Decks",
      nemObjectives: "Objectives", nemPloys: "Ploys", nemUpgrades: "Upgrades",
      thWarband: "Warband", thDecks: "Decks", thDeck: "Deck", thCard: "Card", thLists: "Decks",
      nemOwnCards: "own cards", filterWarband: "Warband: {name}", filterDeck: "Deck: {name}",
      nemSummary: "{lists} from Nemesis events, {cards} of them with the complete card list.",
      listsN: { one: "{n} decklist", other: "{n} decklists" },
      tileTopDeck: "Most played deck", tileTopDeckShort: "Top deck", tileTopPair: "Most played combination", tileTopPairShort: "Combo",
      noteNemesis: "Only events in the Nemesis format. 2nd edition: two Rivals decks; 1st edition: the warband's own cards + one universal Rivals deck, so deck combinations show only the 2nd edition. Decklists come from the players' deck choice in the event registration, from UnderworldsDB links, from card lists or from deck names in the text. Cards: share of decklists with the complete card list. Click a warband or a deck to show what is played with it; with a deck selected, the card tables show only that deck's cards.",
      decklistsFooter: "Decklists recognised: {n} (Nemesis statistics: {nem}).",
      // world map
      worldMap: "Map", countriesN: { one: "{n} country", other: "{n} countries" },
      noteMap: "Number of events per country in the selected region and period. Click a country to show only its events.",
      mapOnline: "Online events and events without a known country are not on the map: {n}.",
      mapWheelZoom: "You can drag the map with the mouse. Zoom it in and out with the mouse wheel while holding {key}.",
      mapExpand: "Stretch the map to the full screen height", mapCollapse: "Shrink the map",
      noteMapTowns: "Number of events per town in the selected country and period: the bigger the circle, the more events.",
      mapNoTown: "Events without a known town are not on the map: {n}.", townsN: { one: "{n} town", other: "{n} towns" },
      // podium, warband legality
      sortPodium: "Podiums", podiumTitle: "Podium – top 3 finishes", podiumTitleShort: "Podium", th1st: "1st", th2nd: "2nd", th3rd: "3rd", thPodiumRate: "Podium rate",
      seriesFirst: "1st place", seriesSecond: "2nd place", seriesThird: "3rd place",
      // winners & losers: win rate in the period against the same-length period before it
      trendTitle: "Winners & losers", trendTitleShort: "Trends", trendUp: "Biggest improvement", trendDown: "Biggest decline",
      thBefore: "Before", thNow: "Now", thChange: "Change",
      noteTrend: "Win rate in the selected period compared with the period of the same length just before it ({range}); the change is in percentage points. Only {factions} with at least the minimum entries set above in each of the two periods.",
      notePodium: "Podium = 1st to 3rd place at an event. Podium rate = podiums / entries with a known placing. Uses the same results and minimum entries as the table above.",
      legalAll: "All", legalOnly: "Tournament legal", legacyOnly: "Legacy", classifiedOnly: "Classified", declassifiedOnly: "Declassified",
      noteClassified: "Classified = kill teams allowed in Classified tournaments, from the newest Approved Ops Tournament Companion on Warhammer Community (plus teams released after it); the others are Declassified. Under Classified, wins, draws, losses and win rate count only games against Classified teams (games without a known opponent count only at Classified tournaments); placings and podiums use all events. Under Declassified and All every game counts. Today's list applies to the whole period.",
      noteLegal: "Tournament legal = warbands allowed in the Rivals and Nemesis formats by the Organised Play format rules (February 2026): all warbands with the Embergard or Spitewood season icon plus 13 free downloads. The others are Legacy. The filter uses today's legality for the whole period.",
    },
    cs: {
      locale: "cs-CZ",
      months: ["led", "úno", "bře", "dub", "kvě", "čvn", "čvc", "srp", "zář", "říj", "lis", "pro"],
      pageTitle: "{game} – statistiky turnajů",
      // landing page (landing.js)
      siteName: "Warhammer statistiky", lpTournaments: "Turnaje",
      lpEvents: "Turnaje za měsíc", lpEventsShort: "Turnaje", lpPlayers: "Hráči na turnaj", lpPlayersShort: "Hráči",
      lpEventShare: "Podíl na turnajích", lpEventShareShort: "Podíl turnajů", lpPlayerShare: "Podíl na hráčích", lpPlayerShareShort: "Podíl hráčů",
      lpCountries: "Země", lpGame: "Hra", lpAllGames: "Všechny hry", lpWithoutBig: "Bez 40K a AoS", lpWithoutBigShort: "Bez 40K/AoS", lpTotal: "Celkem",
      lpAvgEvents: "Ø turnajů / měs.", lpAvgPlayers: "Ø hráčů / turnaj", lpSameLastYear: "Stejné období loni",
      lpYearBefore: "Předchozí rok", lpYoY: "Změna meziročně", lpPrevious: "Předchozí 3 měs.", lpVsPrevious: "Změna oproti předchozím", lpYoYShort: "Meziroč.", lpVsPreviousShort: "Vs předch.",
      lpTilePerMillion: "{n} / mil.", lpTileCountriesToggle: "Kliknutím přepnete mezi podílem turnajů a počtem na milion obyvatel (země s aspoň 1 milionem obyvatel a 10 turnaji)", lpTileNoCompare: "není s čím porovnat", lpTileYoY: "{c} meziročně", lpTileAgo: "rok předtím: {v}", lpTileGrowing: "Nejvíc roste", lpTileFalling: "Nejvíc klesá", lpTileGrowingShort: "Roste", lpTileFallingShort: "Klesá", lpTileToggle: "Kliknutím přepnete mezi nejvíc rostoucí a klesající hrou (jen hry s aspoň 20 turnaji v obou obdobích)",
      lpTrend: "Trend", lpNow: "Teď", lpAgo: "Rok předtím",
      lpNoteEvents: "Průměrný počet turnajů za měsíc. Čára Trend ukazuje vývoj po měsících (posledních 15 měsíců, u roku daný rok, u Vše celé období od prvního turnaje hry); každý bod je průměr daného a dvou předchozích kalendářních měsíců. * méně než 6 turnajů v jednom z porovnávaných období, číslo je jen orientační.",
      lpNotePlayers: "Průměrný počet hráčů na turnaj, jen turnaje se známým počtem hráčů. Čára Trend ukazuje vývoj po měsících (posledních 15 měsíců, u roku daný rok, u Vše celé období od prvního turnaje hry); každý bod je průměr daného a dvou předchozích kalendářních měsíců.",
      lpNoteShare: "Počet hráčů je součet účastí, ne unikátní hráči.",
      lpNoteMap: "Turnaje všech započtených her v jednotlivých zemích ve vybraném období.",
      lpNotePerCapita: "Turnaje všech započtených her na milion obyvatel (jen země s aspoň 1 milionem obyvatel a aspoň {n} turnaji v období).",
      lpWholeMonths: "Počítají se jen celé kalendářní měsíce: data do {date}.",
      overview: "Přehled", events: "Turnaje", players: "Účastníci",
      region: "Region:", world: "Svět",
      eventsPerMonth: "Turnaje za měsíc", eventsPerMonthShort: "Turnaje", regions: "Regiony", continents: "Kontinenty", countries: "Země",
      recentEvents: "Poslední turnaje", avgPlayersPerEvent: "Ø hráčů na turnaj", avgPlayersPerEventShort: "Ø hráčů", topFactions: "Nejúspěšnější {factions}", topFactionsShort: "Top {factions}",
      eventCountPerMonth: "Počet turnajů za měsíc", eventCountPerMonthShort: "Turnaje", byCountry: "Podle zemí", byContinent: "Podle kontinentů",
      eventList: "Seznam turnajů", eventListShort: "Turnaje", searchPlaceholder: "Hledat turnaj nebo město…",
      attendancePerMonth: "Účasti za měsíc", attendancePerMonthShort: "Účasti", eventSize: "Velikost turnajů", eventsTitle: "Turnaje",
      factionsSuccess: "{factions} – úspěšnost", factionsSuccessShort: "Úspěšnost", minEntriesShort: { one: "min {n} výskyt", few: "min {n} výskyty", other: "min {n} výskytů" }, minAuto: "(automaticky sníženo na {n}, aby jich bylo vidět aspoň 5)",
      shareInMonth: "Podíl hráčů v měsíci", winRateInMonth: "Win rate v měsíci",
      noteEvents: "Plná čára = počet turnajů v měsíci, přerušovaná = klouzavý průměr za 3 měsíce.",
      noteSplit: "Klikněte na barevný úsek nebo na řádek v tabulce regionů pro přiblížení.",
      noteFactions: "Win rate = (výhry + ½ remíz) / odehrané hry. Percentil: 100 = vítěz turnaje, 0 = poslední místo. Nezapočítávají se turnaje se skrytými výsledky, turnaje s méně než 6 hráči ani hráči, kteří turnaj nedohráli; volná kola (bye) a zrcadlové zápasy se nepočítají tam, kde je zdroj rozliší. Kliknutím na řádek nebo bod zobrazíte vývoj v čase.",
      factionExcluded: "Ze statistik {of} vynecháno – {list}.",
      factionOut: { dropped: "hráči, kteří turnaj nedohráli: {n}", smallEvent: "výsledky z turnajů s méně než {min} hráči: {n}", mirrors: "zrcadlové zápasy: {n}",
        sameFaction: "výsledky z turnajů, kde má aspoň 75 % hráčů totéž (nejspíš nevyplněno, nebo tematický turnaj): {n}",
        hostGame: "výsledky Spearhead turnajů zapsaných jako Age of Sigmar (frakce Age of Sigmar, ne armády Spearheadu): {n}",
        alignmentOnly: "výsledky z turnajů na Best Coast Pairings (BCP eviduje jen Good / Evil, ne armádu): {n}" },
      minEntries: "Minimum výskytů:", sortBy: "Řadit podle:",
      sortWr: "Win rate", sortPct: "Ø percentil umístění", sortN: "Výskyt", sortFirst: "Počet výher turnajů",
      tileEvents: "Turnaje", tileAttendance: "Účasti hráčů", tileAttendanceShort: "Hráči", tileAvg: "Ø hráčů / turnaj", tileAvgShort: "Ø hráčů",
      tileCountries: "Zemí", tileCountry: "Země", tileSources: "Zdroje",
      monthsN: { one: "{n} měsíc", few: "{n} měsíce", other: "{n} měsíců" }, monthsShortN: { one: "{n} měs.", other: "{n} měs." }, shareOfWorld: "{p} % ze světa", attendanceSub: "součet hráčů na turnajích",
      medianMax: "medián {m} · max {x}", mostEvents: "nejvíc: {name} ({n})", zoomIn: "Přiblížit", zoomOut: "Oddálit", mapModeCount: "Počet turnajů", mapModePerCapita: "Na milion obyvatel", noteMapPerCapita: "Počet turnajů na milion obyvatel v jednotlivých zemích ve zvoleném regionu a období (jen země s aspoň 1 milionem obyvatel a aspoň {n} turnaji ve zvoleném období). Kliknutím na zemi zobrazíte jen její turnaje.", mapFewEvents: "méně než {n} turnajů v období – neporovnává se", mapPerMillion: "{n} na milion obyvatel", mapSmallCountry: "méně než 1 milion obyvatel – neporovnává se", mostPerCapita: "na obyvatele: {name} ({n} na milion)", mostPerCapitaShort: "na obyv.: {name} ({n}/mil.)",
      eventsN: { one: "{n} turnaj", few: "{n} turnaje", other: "{n} turnajů" },
      mostPlayed: "nejhranější: {name} ({p} %)", mostPlayedShort: "nejvíc: {name} ({p} %)", noData: "bez dat",
      thDate: "Datum", thEvent: "Turnaj", thCity: "Město", thCountry: "Země", thContinent: "Kontinent",
      thPlayers: "Hráčů", thOccurrences: "Výskyt", thEvents: "Turnajů", thAttendance: "Účastí", thAvgPlayers: "Ø hráčů",
      thResults: "Výsledky", thWinRate: "Win rate", thPct: "Ø percentil", thShare: "Podíl", thFirsts: "1. místa",
      thWins: "Výher", thDraws: "Remíz", thLosses: "Proher", thPodium: "Pódium", yes: "ano", hiddenOrMissing: "skryté / chybí", empty: "Žádná data.",
      listCut: "Zobrazeno prvních {n} turnajů – zpřesněte hledání.",
      otherCountries: "Ostatní země", otherOnline: "Ostatní / online",
      seriesEvents: "Turnajů", seriesMovingAvg: "Klouzavý průměr (3 měs.)", seriesAvgPlayers: "Ø hráčů",
      seriesAttendance: "Účastí hráčů", seriesShare: "Podíl hráčů", seriesWinRate: "Win rate",
      axisPlayers: "hráčů", axisPopularity: "Výskyt (popularita)", axisWinRate: "Win rate %",
      tipEntries: "Výskyt", tipWinRate: "Win rate", tipPct: "Ø percentil", tipFirsts: "1. místa",
      entriesN: { one: "{n} výskyt", few: "{n} výskyty", other: "{n} výskytů" },
      generatedFrom: "Vygenerováno {date} z dat {sources}.", eventsBySource: "Turnaje podle zdroje – {list}.", thSource: "Zdroj",
      skippedEvents: "Vynechané turnaje – {list}.",
      notFetched: "Turnaje se zatím nestaženými výsledky (v počtu turnajů započítány, spusťte crawler): {n}.",
      unknownCountries: "Nerozpoznané názvy zemí (země odhadnuta podle polohy): {list}.",
      excel: "Excel",
      total: "Celkem:", perMonth: "Ø {n} / měsíc", perMonthShort: "Ø {n} / m", formats: "Formáty", eventsByFormat: "Turnaje podle formátu", eventsByFormatShort: "Podle formátu", thFormat: "Formát", unknownFormat: "Neznámý", thShareEvents: "Podíl",
      noteFormats: "Formát se určuje z názvu a popisu turnaje; turnaje, které formát nezmiňují, jsou vedené jako Neznámý.",
      noteFormatsKT: "Formát se určuje z názvu a popisu turnaje; turnaje, které formát nezmiňují, jsou vedené jako Neznámý. Formáty Classified a Declassified existují až od edice Kill Team 2024 (5. 10. 2024); dřívější turnaje jsou vedené jako Neznámý.",
      gtOnly: "Pouze velké turnaje", gtOnlyShort: "Velké", gtOnlyHint: "Počítat všechny statistiky jen z velkých turnajů (16+ hráčů, 4+ kola)",
      gtTitle: "Velké turnaje", gtTitleShort: "Velké turnaje", gtShort: "Velký", gtRow: "Velké turnaje", gtOther: "Ostatní turnaje", thType: "Typ",
      noteGt: "Velký turnaj = alespoň 16 hráčů a alespoň 4 odehraná kola. Turnaje, u kterých počet kol neznáme (např. jsou zadané jen konečné výsledky), se počítají mezi ostatní.",
      period: "Časové období:", allYears: "Vše", editionN: "{n} edice", editionNShort: "{n} edice", hintEditionN: "Data z aktuální {n} edice, od {from}", hintEditionName: "Data z aktuální edice {name}, od {from}", hintRolling: "Klouzavé období zpět od nejnovějšího turnaje: {from} – {to}", lastMonthsN: { one: "Poslední měsíc", few: "Poslední {n} měsíce", other: "Posledních {n} měsíců" },
      lastMonthsShortN: { one: "1 měsíc", few: "{n} měsíce", other: "{n} měsíců" }, olderYears: "Starší", otherDashboards: "Další dashboardy", otherPeriods: "Jiné", mostSuccessful: "nejúspěšnější: {name} (WR {p} %)", mostSuccessfulShort: "nejlepší: {name} (WR {p} %)", tileToggleHint: "Kliknutím přepnete mezi nejúspěšnější a nejhranější",
      skip: { league: "liga (dlouhodobá soutěž, ne jednorázový turnaj)", duplicate: "duplicita – stejný turnaj v jiném zdroji", test: "testovací turnaj", testName: "slovo „test“ v názvu (i „Test01“, „prueba“…)", future: "budoucí turnaj", fewPlayers: "méně než 2 hráči (neuskutečněný turnaj)", fewRounds: "méně než 2 odehraná kola (testovací turnaj)",
        genericName: "obecný název bez obsahu (např. „New Tournament“)", otherGame: "jiná hra v názvu (např. „Unmatched“, u AoS „Spearhead“)" },
      factionSingular: { Warband: "Warbanda", Faction: "Frakce", Army: "Armáda", Team: "Tým", Alliance: "Aliance" },
      factionPlural: { Warband: "Warbandy", Faction: "Frakce", Army: "Armády", Team: "Týmy", Leader: "Leadeři", Alliance: "Aliance" },
      factionOf: { Warband: "warband", Faction: "frakcí", Army: "armád", Team: "týmů", Leader: "leaderů", Alliance: "aliancí" },
      formatOnly: "Pouze {f}", formatOnlyHint: "Počítat všechny statistiky jen z turnajů formátu {f}",
      nemMostPlayed: "Nejhranější", nemMostSuccessful: "Nejúspěšnější (win rate)",
      nemCombos: "Warbanda + decky", nemPairs: "Kombinace decků", nemDecks: "Rivals decky",
      nemCombosShort: "Warb. + decky", nemPairsShort: "Kombinace", nemDecksShort: "Decky",
      nemObjectives: "Objectives", nemPloys: "Ploys", nemUpgrades: "Upgrades",
      thWarband: "Warbanda", thDecks: "Decky", thDeck: "Deck", thCard: "Karta", thLists: "Decků",
      nemOwnCards: "frakční karty", filterWarband: "Warbanda: {name}", filterDeck: "Deck: {name}",
      nemSummary: "{lists} z turnajů formátu Nemesis, z toho {cards} s kompletním seznamem karet.",
      listsN: { one: "{n} decklist", few: "{n} decklisty", other: "{n} decklistů" },
      tileTopDeck: "Nejhranější deck", tileTopDeckShort: "Top deck", tileTopPair: "Nejhranější kombinace", tileTopPairShort: "Kombo",
      noteNemesis: "Jen turnaje formátu Nemesis. 2. edice: dva Rivals balíčky; 1. edice: frakční karty warbandy + jeden univerzální Rivals balíček, proto kombinace decků ukazují jen 2. edici. Decklisty pocházejí z volby balíčků v registraci turnaje, z odkazů na UnderworldsDB, ze seznamů karet nebo z názvů balíčků v textu. Karty: podíl z decklistů s kompletním seznamem karet. Kliknutím na warbandu nebo deck zobrazíte, co se s ní / s ním hraje; při vybraném decku ukazují tabulky karet jen karty tohoto decku.",
      decklistsFooter: "Rozpoznané decklisty: {n} (ve statistikách Nemesis: {nem}).",
      worldMap: "Mapa", countriesN: { one: "{n} země", few: "{n} země", other: "{n} zemí" },
      noteMap: "Počet turnajů v jednotlivých zemích ve zvoleném regionu a období. Kliknutím na zemi zobrazíte jen její turnaje.",
      mapOnline: "Online turnaje a turnaje bez známé země na mapě nejsou: {n}.",
      mapWheelZoom: "Mapu můžete posouvat myší. Přiblížíte a oddálíte ji kolečkem myši se stisknutým {key}.",
      mapExpand: "Roztáhnout mapu na celou výšku obrazovky", mapCollapse: "Zmenšit mapu",
      noteMapTowns: "Počet turnajů v jednotlivých městech zvolené země a období: čím větší kolečko, tím víc turnajů.",
      mapNoTown: "Turnaje bez známého města na mapě nejsou: {n}.", townsN: { one: "{n} město", few: "{n} města", other: "{n} měst" },
      sortPodium: "Pódia", podiumTitle: "Pódium – umístění do 3. místa", podiumTitleShort: "Pódium", th1st: "1.", th2nd: "2.", th3rd: "3.", thPodiumRate: "Podíl pódií",
      seriesFirst: "1. místo", seriesSecond: "2. místo", seriesThird: "3. místo",
      trendTitle: "Vzestupy a pády", trendTitleShort: "Trendy", trendUp: "Největší zlepšení", trendDown: "Největší zhoršení",
      thBefore: "Předtím", thNow: "Nyní", thChange: "Změna",
      noteTrend: "Win rate ve zvoleném období proti stejně dlouhému období těsně před ním ({range}); změna je v procentních bodech. Jen {factions}, které mají v každém z obou období aspoň nastavené minimum výskytů.",
      notePodium: "Pódium = 1. až 3. místo na turnaji. Podíl pódií = pódia / výskyty se známým umístěním. Počítá se ze stejných výsledků a se stejným minimem výskytů jako tabulka výše.",
      classifiedOnly: "Classified", declassifiedOnly: "Declassified",
      noteClassified: "Classified = kill teamy povolené na Classified turnajích podle nejnovějšího Approved Ops Tournament Companion z Warhammer Community (a týmy vydané po něm); ostatní jsou Declassified. Při volbě Classified se výhry, remízy, prohry a win rate počítají jen ze zápasů proti Classified týmům (zápasy bez známého soupeře jen na Classified turnajích); umístění a pódia ze všech turnajů. U Declassified a Všech se počítají všechny zápasy. Dnešní seznam platí pro celé období.",
      legalAll: "Všechny", legalOnly: "Povolené na turnajích", legacyOnly: "Legacy",
      noteLegal: "Povolené na turnajích = warbandy povolené ve formátech Rivals a Nemesis podle pravidel Organised Play (únor 2026): všechny warbandy se symbolem sezóny Embergard nebo Spitewood a 13 warband ke stažení zdarma. Ostatní jsou Legacy. Filtr používá dnešní povolení pro celé období.",
    },
  };

  const supported = Object.keys(STR);
  const prefs = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || "en"];
  let lang = "en";
  const ALIAS = { sk: "cs" };   // Slovak → Czech
  for (const l of prefs) {
    const base = String(l).toLowerCase().split("-")[0], p = ALIAS[base] || base;
    if (supported.includes(p)) { lang = p; break; }
  }
  const S = STR[lang];

  function t(key, vars) {
    let s = S[key] ?? STR.en[key] ?? key;
    if (vars) s = s.replace(/\{(\w+)\}/g, (_, v) => (vars[v] ?? ""));
    return s;
  }
  // text with a shorter variant for phones (CSS .long / .short); without one plain text
  function setText(el, long, short) {
    if (!short) { el.textContent = long; return; }
    const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    el.innerHTML = `<span class="long">${esc(long)}</span><span class="short">${esc(short)}</span>`;
  }
  // static texts in HTML: data-i18n (text; a key + "Short" text is shown on phones), data-i18n-ph (placeholder),
  // data-i18n-faction (the factions tab)
  function apply(root = document) {
    document.documentElement.lang = lang;
    // the meta description from dashboards.json (see links.py): every language is in data-<lang>
    const desc = document.querySelector('meta[name="description"]');
    if (desc && desc.dataset[lang]) desc.content = desc.dataset[lang];
    // (only a text: "minEntriesShort" e.g. is a set of plural forms used elsewhere)
    root.querySelectorAll("[data-i18n]").forEach((el) => {
      const short = S[el.dataset.i18n + "Short"];
      setText(el, t(el.dataset.i18n), typeof short === "string" ? short : null);
    });
    root.querySelectorAll("[data-i18n-ph]").forEach((el) => { el.placeholder = t(el.dataset.i18nPh); });
    // the factions tab: the game's faction label (meta.factionLabel, e.g. "Warband") in the plural
    root.querySelectorAll("[data-i18n-faction]").forEach((el) => {
      const key = el.dataset.i18nFaction;
      el.textContent = S.factionPlural[key] || key;
    });
  }
  // count with the right plural form: plural("eventsN", 2, "2") → "2 turnaje"
  const rules = new Intl.PluralRules(S.locale);
  function plural(key, count, shown) {
    const forms = S[key] || STR.en[key];
    return (forms[rules.select(count)] || forms.other).replace("{n}", shown ?? count);
  }
  return { lang, t, plural, apply, setText, S, nameIndex: lang === "cs" ? 0 : 1 };
})();
