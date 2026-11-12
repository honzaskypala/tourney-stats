# Tourney stats

*English version: [README.md](README.md)*

Offline dashboard turnajů pro libovolnou hru, který spojuje data z více turnajových webů –
zatím **Best Coast Pairings** (BCP), **ChampionsHub** (CH), **New Recruit** (NR) a u Warhammer
Underworlds také **Shadeglass** (SG):
počet turnajů za měsíc, počty hráčů a úspěšnost frakcí (warband, armád…),
vše s drill-downem Svět → kontinent → země. Výstup je složka s `index.html`,
která funguje bez internetu i bez serveru, a k ní sešit Excelu.

## Instalace (jednou)

Potřeba je Python 3.6+ (server, na kterém běží denní aktualizace, má 3.6). Crawler používá jen standardní knihovnu,
pro export do Excelu je potřeba `openpyxl` a pro seznam Classified týmů Kill Teamu `pypdf`:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Použití

**1. Stažení dat**: uloží se do `data/tourney.sqlite`. Hra se hledá v každém zdroji; zdroje,
které ji nemají, se přeskočí.

```bash
.venv/bin/python crawl.py --game underworlds --start 2025-01-01 --end 2026-10-31
```

**2. Vygenerování dashboardu**: vznikne `dashboards/<hra>_<od>_<do>/`.

```bash
.venv/bin/python generate.py --game underworlds --start 2025-01-01 --end 2026-10-31
```

Pak stačí otevřít `index.html` ve vygenerované složce dvojklikem. Celou složku
můžete zkopírovat nebo poslat dál.

Oba skripty navíc zapisují vše, co vypisují, do logu ve složce `logs/`
(`crawl-<datum-čas>-<hra>.log`, `generate-<datum-čas>-<hra>.log`), takže dlouhé stahování lze zkontrolovat i později.

### Jazyky

Dashboard je v **češtině a angličtině**. Jazyk se volí automaticky podle nastavení
prohlížeče a systému (pořadí preferovaných jazyků); slovenština dostane českou verzi. Když mezi nimi není žádný
podporovaný jazyk, použije se **angličtina**. Excel se generuje v obou jazycích
(`…_cs.xlsx`, `…_en.xlsx`) a dashboard odkazuje na ten, který odpovídá zvolenému
jazyku. Názvy turnajů, měst a frakcí zůstávají tak, jak jsou ve zdroji.

Další jazyk přidáte doplněním bloku se stejnými klíči do `template/i18n.js`
a druhého sloupce překladů v `generate.py` (Excel) a `countries.py` (země).

### Světlý a tmavý režim

Dashboard se řídí nastavením vzhledu (světlý/tmavý) v operačním systému nebo
prohlížeči a přepíná se automaticky, i když je zrovna otevřený. Barvy obou
režimů jsou definované jako proměnné CSS na začátku `template/style.css`.

Hlavička (název hry, záložky, filtry) má slabý nádech barvy hry, aby se hry daly na první pohled odlišit: Warhammer Underworlds
karmínová, Age of Sigmar šarlatová, Kill Team oranžová, Warhammer 40,000 šedomodrá, Magic: The Gathering
hnědooranžová (jen tyto přesné názvy her; ostatní hry mají neutrální pozadí).

### Ovládání dashboardu

- **Region**: kliknutím na kontinent nebo zemi (v tabulce nebo v grafu) se přiblížíte; zpět vede drobečková navigace nahoře.
- **Časové období**: tlačítka vedle regionu – „Vše“, aktuální edice – „2. edice“ u Warhammer Underworlds (od 16. 11. 2024 –
  Embergard), „KT24“ u Kill Teamu (od 5. 10. 2024 – Hivestorm), „4. edice“ u Age of
  Sigmar (od 13. 7. 2024), „11. edice“ u Warhammer 40,000 (od 20. 6. 2026); jen když data obsahují turnaje před tímto dnem i po něm; od toho dne do nejnovějšího turnaje; výchozí volba, „Vše“ je třeba
  zvolit), nejnovější kalendářní rok (jen když data pokrývají víc
  let), „Poslední měsíc“, „Poslední 3 měsíce“ a „Posledních 6 měsíců“ (klouzavě zpět od nejnovějšího
  turnaje v datech, např. 1. 10.–31. 10. nebo 10. 9.–9. 10., i přes přelom roku; jen když jsou kratší než celá data). Starší kalendářní roky jsou v nabídce „Starší“,
  která pak ukazuje vybraný rok. Po najetí myší na tlačítko edice se ukáže, odkdy platí, u posledních
  1 / 3 / 6 měsíců přesná data klouzavého období. Na telefonu jsou jen tři tlačítka – edice (bez ní „Vše“), nejnovější rok a „3 měsíce“ –
  a ostatní období jsou v nabídce „Jiné“; přepínače tam jsou bez slova „Pouze“.
- **Turnaje a účasti za měsíc** (Přehled, Turnaje, Hráči): měsíc, který ještě neskončil (data končí před jeho
  posledním dnem, např. u denně aktualizovaného dashboardu), se v těchto grafech nezobrazuje – třetina měsíce
  by vypadala jako prudký propad; součty v nadpisech ho započítávají. „Poslední měsíc“ ukazuje oba své neúplné měsíce.
- **Pouze Nemesis / Pouze Classified / Pouze 2000 pts** (Warhammer Underworlds / Kill Team / Age of Sigmar, za tlačítky
  časového období; výchozí vypnuto): všechny statistiky se počítají jen z turnajů, u kterých byl rozpoznán formát
  Nemesis / Classified / 2000 bodů. Formát AoS je velikost armády (2000, 1000, 1500 nebo neznámý; turnaj, který
  velikost neuvádí, se bere jako 2000, když má aspoň 8 hráčů nebo 3 kola); turnaje AoS
  Spearhead jsou samostatná hra a do AoS se nepočítají.
- **Pouze velké turnaje** (všechny hry, vedle přepínače výše; výchozí vypnuto): všechny statistiky se počítají
  jen z velkých turnajů = turnajů s alespoň 16 hráči a alespoň 4 odehranými koly. Turnaje s neznámým počtem kol
  (např. jsou zadané jen konečné výsledky) velké turnaje nejsou. Přepínač jde kombinovat s přepínačem formátu.
  Na záložce Turnaje je panel **Velké turnaje** (velké proti ostatním turnajům: počet, podíl, účast, průměrná
  velikost a měsíční graf) a seznam turnajů má sloupec Velký.
- **Box frakce (Warband)**: kliknutím přepnete mezi nejúspěšnější frakcí (výchozí; nejvyšší win rate mezi frakcemi
  s alespoň minimálním počtem hráčů) a nejhranější.
- **Box Zemí**: země s nejvíc turnaji a pod ní země s nejvíc turnaji na milion obyvatel
  (jen země s aspoň 1 milionem obyvatel a aspoň 5 turnaji za období kratší než 3 měsíce, 10 od 3 měsíců –
  u Warhammer Underworlds 2 a 5; `countries.POPULATION`). Mapa světa na záložce Turnaje má nad sebou
  stejný přepínač („Počet turnajů | Na milion obyvatel“).
- **Box Zdroje**: malý prstencový graf s podílem turnajů z jednotlivých zdrojů v aktuálním výběru
  (po najetí myší plný název a počet); zobrazí se, když data pocházejí aspoň ze dvou zdrojů.
- **Mapa** (záložka Turnaje): počet turnajů v jednotlivých zemích jako teplotní mapa pro aktuální region
  a období; kliknutím na zemi se na ni přiblížíte. Při vybraném kontinentu nebo zemi se mapa přiblíží; dá se
  posouvat tažením a přibližovat tlačítky + / −. Online turnaje na mapě nejsou (kolik jich je, říká poznámka pod mapou). Při vybrané zemi
  ukazuje mapa místo toho kolečko za každé město (čím větší kolečko, tím víc turnajů); vzdálené části země
  s turnaji a vždy Kanárské ostrovy, Aljaška a Havaj jsou v orámovaných výřezech. Polohy měst pocházejí
  ze souřadnic míst konání v BCP; města z ostatních zdrojů se přiřadí podle názvu, případně z malé tabulky
  v `countries.py` (`CITY_COORDS`) – chybějící města vypíše generátor. Celý stát nebo země místo města
  (Shadeglass „USA - Connecticut“, ChampionsHub „Polska“) kolečko nedostane, turnaj je jen v poznámce pod mapou.
- **Záložka frakcí (Warbandy)**: graf úspěšnosti nad tabulkou s výskytem, win rate, percentilem, podílem,
  počtem turnajů, výher, remíz, proher, 1. míst a pódií (1. až 3. místo). Pod ní panel **Pódium**: sloupcový
  graf 15 frakcí s nejvíce pódii (rozdělený na 1., 2. a 3. místo) a vedle něj tabulka s podílem pódií
  (pódia / výskyty se známým umístěním). Pak panel **Vzestupy a pády**: 10 frakcí s největším zlepšením
  a 10 s největším zhoršením win rate ve zvoleném období proti stejně dlouhému období těsně před ním
  (rok proti předchozímu roku, posledních N měsíců proti N měsícům před nimi), jen frakce s alespoň nastaveným
  minimem výskytů v každém z obou období (vlastní posuvník; výchozí 10, u Warhammer Underworlds 3); u „Vše“,
  „2. edice“ / „KT24“ a nejstaršího roku není s čím srovnávat, panel se tam nezobrazuje.
- **Povolené na turnajích / Legacy** (jen Warhammer Underworlds, záložka Warbandy): zobrazí všechny warbandy,
  jen povolené na turnajích nebo jen Legacy (viz níže).
- **Classified / Declassified** (jen Kill Team, záložka Týmy): zobrazí všechny týmy, jen Classified nebo jen
  Declassified. U Classified se výhry, remízy, prohry a win rate počítají jen ze zápasů proti Classified týmům;
  Declassified týmy mají vždy všechny zápasy. Seznam Classified týmů si `generate.py` při každém spuštění vezme
  z nejnovějšího PDF Approved Ops Tournament Companion na Warhammer Community
  ([downloads](https://www.warhammer-community.com/en-gb/downloads/kill-team/)) a přidá týmy vydané po něm
  (jejich pravidla vyšla na stejné stránce později, nebo tým poprvé hraný až po PDF, který se hned hodně hraje) –
  sleduje tak rotaci bez změny kódu. Classified turnaje (povolené jen Classified týmy) se poznají z názvu a popisu
  turnaje, případně jako Declassified, když aspoň dva hráči hráli Declassified tým; záložka Turnaje je ukazuje
  v panelu „Turnaje podle formátu“. Bez internetu se použije naposledy stažený seznam (`data/kt_classified.json`).
- **Záložka Nemesis** (jen Warhammer Underworlds): kliknutím na warbandu nebo deck v kterékoli tabulce zobrazíte,
  co se s ní / s ním hraje (při vybraném decku ukazují tabulky karet jen karty tohoto decku; štítky nad tabulkami filtr zruší); „Řadit podle“ přepíná tabulky mezi nejhranějšími
  a nejúspěšnějšími (win rate, s minimálním počtem hráčů).

### Parametry

| Parametr | Skript | Význam |
|---|---|---|
| `--game` | oba | Název hry. Nemusí být přesný: `"Warhammer Underworlds"`, `warhammer-underworlds`, `WarhammerUnderworlds`, `underworlds`, `whu`, `aos`, `40k`, `kill team`… Při nejednoznačném zadání skript vypíše kandidáty. |
| `--start`, `--end` | oba | Období `YYYY-MM-DD` (alias `--startDate`, `--endDate`). |
| `--delay` | crawl | Sekund mezi voláními API, výchozí **2**. |
| `--refresh` | crawl | Stáhne znovu výsledky všech turnajů, i nezměněných. |
| `--sources` | oba | Zdroje oddělené čárkou, výchozí všechny: `bcp,championshub,shadeglass,newrecruit`. |
| `--db` | oba | Cesta k databázi (výchozí `data/tourney.sqlite`). |
| `--out` | generate | Výstupní složka. |
| `--no-excel` | generate | Nevytvářet sešit Excelu. |

Crawler je **přírůstkový**: při dalším spuštění stáhne znovu jen turnaje, které
se ve zdroji změnily. Přerušení (Ctrl+C) nic nepokazí, další běh naváže.
Doba běhu ≈ počet turnajů × 2 s (např. 700 turnajů ≈ 25 min).
U velkých her (40k, AoS) to mohou být hodiny, proto se vyplatí stahovat po
kratších obdobích.

## Jak se počítají statistiky

- **Turnaj se počítá**, pokud už proběhl, není testovací (označený tak ve zdroji,
  nebo má v názvu testovací slovo bez ohledu na velikost písmen: „test“, „Test01“, „PS_TEST“, „Testi“, „tester“, „Testing 123“, španělské „prueba“/„testeo“), není to liga, má aspoň 2 hráče
  a aspoň 2 odehraná kola (méně kol = testovací turnaj; kola se berou z výsledků, u BCP i ze stavu turnaje;
  turnaje s vyplněným umístěním se ponechávají vždy, kromě případu, kdy mají všichni hráči stejné umístění –
  BCP dává všem 1. místo v turnaji, který nikdy nezačal).
  Nedohrané nebo zrušené turnaje bez hráčů se vynechávají; dashboard v patičce
  uvádí, kolik jich bylo vynecháno a proč.
- **Ligy** jsou dlouhodobé soutěže, ne jednorázové turnaje, proto se vynechávají. Zdroje je označují
  jen výjimečně (ChampionsHub ano, BCP v praxi ne), takže za ligu se považuje i akce, která trvá
  7 a více dní, nebo 3 a více dní a má v názvu slovo liga/league/ligue/lega… Jednodenní „4. kolo
  české ligy“ je normální turnaj.
- **Duplicity**: stejný turnaj může být zveřejněný ve více zdrojích. Turnaje z různých zdrojů ve stejný
  nebo sousední den a ve stejné zemi se počítají jednou, když mají podobný název, nebo stejný počet
  hráčů (aspoň 4) a k tomu stejné město či z velké části stejné složení frakcí (např. „Faraos Casual
  turnering april 2026“ na Shadeglass = „CPH Monthly April 2026“ na BCP) – nikdy ale, když je známé místo
  konání obou a je od sebe aspoň 10 km („Store Championship Brno“ a „Store Championship Praha“ zůstanou dva
  turnaje). Ponechá se kopie s více výsledky. Generátor vypíše každou odstraněnou duplicitu.
- **Frakce** se mezi zdroji párují podle názvu bez ohledu na velikost písmen, diakritiku, apostrofy
  a úvodní „The“ („Borgit’s Beastgrabbaz“ = „Borgit's Beastgrabbaz“, „The Jaws of Itzl“ = „Jaws of Itzl“);
  sloučí se i názvy lišící se jen překlepem (podobnost nad 90 %, např. „Condemners“ / „Condemnors“).
  Názvy, které se liší víc, jsou v seznamu `FACTION_ALIASES` v `common.py`.
- **Účasti hráčů** = součet hráčů zapsaných na turnajích (jeden hráč na více
  turnajích se počítá vícekrát).
- **Win rate** = (výhry + ½ remíz) / odehrané hry.
- **Ø percentil** = průměrné umístění přepočtené na 0–100 (100 = vítěz, 0 = poslední),
  takže je srovnatelné mezi malými a velkými turnaji.
- Turnaje, jejichž celý název je jen **obecné slovo** („New Tournament“, „Nowy turniej“…), se vyřazují jako
  pokusy pořadatelů; „Warhammer Underworlds Tournament“ je skutečný název a zůstává. Vyřazují se i turnaje s **jinou
  hrou** v názvu („Unmatched“ – pražská skupina zapisovala své turnaje Unmatched v BCP jako Warhammer Underworlds).
- **Statistiky frakcí** nezahrnují (do počtu turnajů a účastí se vše počítá dál): turnaje se skrytými
  výsledky (`hidePlacings`), turnaje s méně než 6 hráči (jeden výsledek by příliš pohnul percentilem)
  a hráče, kteří turnaj nedohráli (BCP `dropped`, Shadeglass `dnf`, odhlášení v New Recruit), a turnaje, kde má
  aspoň 75 % hráčů (a aspoň 5) stejnou frakci – frakce nebyly vyplněné (BCP pak ukáže první frakci hry, třeba
  v Age of Sigmar „Beasts of Chaos“), nebo šlo o tematický turnaj (generátor je vypíše).
  **Volná kola** a **zrcadlové zápasy** (stejná frakce na obou stranách) se do win rate nepočítají tam,
  kde je zdroj rozliší: volná kola (bye) u BCP, ChampionsHub, Shadeglass a New Recruit, zrcadlové zápasy
  u BCP, Shadeglass a New Recruit (u ChampionsHub by bylo potřeba stahovat párování každého kola).
  U BCP crawler stahuje párování kol každého turnaje (jedno volání API navíc na turnaj). Patička
  dashboardu uvádí, kolik výsledků se vynechalo.
- **Země**: BCP ji vrací nejednotně (`CZ`, `Česko`, `Czechia`, `España`, `Россия`…).
  Normalizuje se přes tabulku v `countries.py`. Neznámý název se odhadne podle
  nejbližšího turnaje se známou zemí (do 300 km). Nerozpoznané hodnoty vypíše
  generátor a dashboard je uvede v patičce, takže je lze doplnit do `countries.py`.
- **Města**: řada turnajů na BCP nemá vyplněné město. Doplní se (`countries.py`) z kraje, který je celý
  jedním městem („Hlavní město Praha“ → Praha, Oslo, Bangkok…), jinak z adresy (část před názvem země bez
  PSČ a čísel: „Dvorská 258, Hradec Králové 503 11, Česko“ → Hradec Králové; část, která je kraj, hrabství
  nebo ulice, se přeskočí). Ve Velké Británii stačí i samotné PSČ – podle jeho oblasti (NG7 2WS →
  Nottingham), město uvedené v adrese má ale přednost („…, Addlestone KT15 2GB, UK“ → Addlestone).

## Formáty hry

U her, které se hrají ve více formátech, se každému turnaji určí formát podle názvu a popisu:

0. vlastní pole formátu ve zdroji uvádí právě jeden formát (ChampionsHub „Nemezis“, „Rivals“, „2000“…) → ten;
1. název zmiňuje právě jeden formát → ten;
2. jinak popis výslovně uvádí právě jeden formát („Format: Nemesis“, „formato Némesis“, „Rivals format“,
   „formát Nemesis“…) → ten;
3. jinak popis zmiňuje vůbec jen jeden formát (jen u názvů formátů, které nejsou běžná slova – např. Nemesis,
   ale ne Standard) → ten;
4. jinak **Neznámý**.

Rozpoznávají se jazykové varianty a překlepy (např. Némesis, Némésis, Nemezis, Nemesi, Rivales, Rivali, Rywale).
Spojení, která o formátu nejsou, se ignorují – např. „Rivals decks“ u Underworlds (balíčky karet používané ve všech
formátech), španělské „rival“ (soupeř) nebo „World Championship“. Formáty, které existovaly jen ve starší edici, se
rozpoznávají jen u turnajů před vydáním nové edice (Underworlds Championship a Relic jen před 16. 11. 2024).

Statistika formátů (panel v Přehledu a na záložce Turnaje, sloupec Formát v seznamu turnajů a v Excelu) se zobrazí jen tehdy, když kompletní
data obsahují aspoň dva různé rozpoznané formáty. Filtr regionu ani období ji neskryje, takže je vidět
i to, že se v některé zemi hraje jen jeden formát. Podporované hry: Warhammer Underworlds, Warhammer 40,000,
Star Wars Unlimited, Lorcana, X-Wing, Blood Bowl, Star Wars Legion, Pokémon, Yu-Gi-Oh! a Magic: The Gathering.
Další lze doplnit v `formats.py`.

U Warhammer Underworlds se využívají i decklisty hráčů: turnaj, u kterého název ani popis formát neprozradí,
je turnaj formátu Nemesis, když aspoň 75 % hráčů zadalo rozpoznaný decklist a aspoň 90 % z nich (alespoň 3)
jsou Nemesis decky.

## Nemesis decky (Warhammer Underworlds)

Záložka **Nemesis** a dva boxy v horním řádku (nejhranější deck a nejhranější kombinace decků, se zkratkami
decků jako „BA+CC“) se zobrazí jen u Warhammer Underworlds. Počítají se jen turnaje formátu Nemesis a stejní
hráči jako ve statistikách warband (bez turnajů s méně než 6 hráči a bez hráčů, kteří turnaj nedohráli).
Tabulky (prvních 12): warbanda + decky a kombinace decků (počet hráčů, podíl, win rate, výhry, remízy, prohry,
pódia), jednotlivé decky (počet hráčů, podíl, win rate) a nejčastější objectives, ploys a upgrades.

Ve **2. edici** (Embergard, od 16. 11. 2024) se Nemesis deck skládá z karet dvou Rivals balíčků, v **1. edici**
z frakčních karet warbandy a jednoho univerzálního Rivals balíčku (kombinace decků proto existují jen ve 2. edici).
Karty stejného jména jsou stejná karta a v decku smí být každé jméno jen jednou, takže karta, která je v několika
balíčcích, může pocházet z kteréhokoli z nich.

**Katalog karet**: crawler stahuje karty všech Rivals balíčků pro formát Nemesis z [UnderworldsDB](https://www.underworldsdb.com)
do tabulky `cards` – 2. edici při každém spuštění (nový balíček se objeví, jakmile ho UnderworldsDB zařadí),
uzavřenou 1. edici jednou (znovu s `--refresh`).

**Odkud jsou decklisty**: registrace na ChampionsHub a Shadeglass ukládají oba zvolené balíčky; seznamy ze
Shadeglass a New Recruit a army listy z BCP jsou volný text (BCP vyžaduje prémiový účet, viz níže). Text se
rozpoznává v tomto pořadí:

1. odkaz na UnderworldsDB (`shared.php?deck=0,ES2,EK3,…`) nebo kódy karet na začátku řádků
   (`ES1 - Sally Forth`, i v jiném jazyce) – kompletní seznam karet;
2. názvy karet, jedna na řádek (počty, odrážky a glory se ignorují) – aspoň 10 karet;
3. názvy balíčků nebo jejich zkratky („Blazing Assault + Countdown to Cataclysm“, „BA+CtC“, „P&P / W&R“, „BARF“,
   „DS/EoK“), i s překlepy („Cauntdown to Cataclism“, „Void cursed“) nebo španělsky („Asalto-Furia“,
   „Pillaje y saqueo“). Když text obsahuje i slova, která nejsou balíčky, počítají se jen celé názvy balíčků.

Kompletní seznam karet je Nemesis deck, když všechny jeho karty pokryjí dva Rivals balíčky (1. edice: karty
warbandy a jeden univerzální balíček); seznam celý z jednoho balíčku je Rivals deck. Když je možných kombinací víc,
vyhraje ta, jejíž balíčky přispívají nejvíc karet, které jinde nejsou. Odkazy na underworlds-deckers.com (už
nefunguje) a wunderworlds.club (jeho čísla karet nejde přeložit) se nerozpoznávají. Generátor vypíše, kolik
decklistů a jakým způsobem rozpoznal.

## Zdroje

| Zdroj | Co se čte |
|---|---|
| Best Coast Pairings | neoficiální API (`newprod-api.bestcoastpairings.com`): hledání turnajů, hráči turnaje s umístěním, párování kol; u Warhammer Underworlds i army listy (prémiový účet, viz níže) |
| ChampionsHub | veřejné API webové aplikace (`api.championshub.app`): ukončené turnaje, detail turnaje, přihlášení hráči s konečnými výsledky. Seznam her se čte přímo z webové aplikace, takže hry, které ChampionsHub přidá později, se najdou automaticky. |
| New Recruit | otevřené RPC API tvůrce armád (`newrecruit.eu/api/rpc`): ukončené turnaje, detail turnaje, zápisy zápasů (skóre a frakce obou hráčů) a soupisky. Všechny edice hry se počítají jako jedna hra („Age of Sigmar 3.0“ + „4.0“). Turnajů je v New Recruit málo (např. u AoS 4.0 celkem 25), ale může doplnit turnaje, které jinde nejsou. Výsledky se počítají ze zápisů zápasů (vyšší skóre vyhrává, stejné skóre je remíza); pořadí podle bodů a pak součtu skóre, pokud turnaj nemá vlastní pořadí. |
| Shadeglass | API webové aplikace (`shadeglass.eu`): turnaje s hráči (výhry/remízy/prohry, body, glory, warbanda). Jen Warhammer Underworlds (hlavně Polsko, 2018–2026); u jiných her se zdroj přeskočí. Potřebuje váš přístupový token, viz níže. |

ChampionsHub ukládá datum jako místní půlnoc převedenou do UTC bez časového pásma; místní datum se
proto dopočítá přibližným posunem podle kontinentu.

### Přístupový token pro Shadeglass

Shadeglass ukazuje turnaje starší 30 dnů jen přihlášeným uživatelům, proto crawler používá váš token:

1. přihlaste se na https://shadeglass.eu ve svém prohlížeči,
2. na té stránce otevřete konzoli vývojářských nástrojů (Chrome: `Cmd+Option+J`) a spusťte
   `copy(JSON.parse(localStorage.getItem('ngStorage-currentUser')).token)` – token se zkopíruje do schránky,
3. uložte ho: `pbpaste > secrets/shadeglass.token` (složka `secrets/` se necommituje; funguje i
   proměnná prostředí `SHADEGLASS_TOKEN`).

### Token pro BCP (decklisty)

BCP ukazuje army listy jen přihlášeným uživatelům s prémiovým předplatným. Výsledky se stáhnou i bez něj;
pro decklisty Warhammer Underworlds použije crawler váš token:

1. přihlaste se na https://www.bestcoastpairings.com ve svém prohlížeči,
2. na té stránce otevřete konzoli vývojářských nástrojů a spusťte
   `copy(localStorage.getItem('AuthIdentityServiceProvider.web-app.refreshToken'))`,
3. uložte ho: `pbpaste > secrets/bcp.token` (nebo nastavte proměnnou prostředí `BCP_TOKEN`).

Je to dlouhodobý refresh token; krátkodobý přístupový token si z něj crawler vyrobí sám. Bez tokenu, nebo když
účet nemá prémiové předplatné, crawler vypíše varování, že decklisty z BCP nelze získat, a pokračuje. Jeden army
list = jedno volání API, takže první stažení u velké hry trvá hodiny (každý seznam se stahuje jen jednou).

### Shadeglass

Když token chybí, vypršel nebo ho server odmítne, crawler vypíše varování, Shadeglass přeskočí a ostatní
zdroje proběhnou normálně. Shadeglass neukládá konečné pořadí; dopočítá se z turnajových bodů a
rozhodovacího kritéria turnaje (výsledky soupeřů nebo rozdíl glory). Použije se i formát zvolený
pořadatelem: Nemesis a Rivals přímo, Championship jen když název ani popis formát nezmiňují (je to
nejspíš výchozí volba formuláře).

**Datový model** (`data/tourney.sqlite`, stejný pro všechny zdroje): `games` (katalog her každého zdroje),
`events` (položky seznamu turnajů), `event_details` (hráči a výsledky) a `event_extra` (párování kol a army
listy z BCP). Klíčem je vždy `source` + vlastní id ve zdroji a ukládá se původní JSON ze zdroje; `cards` obsahuje
katalog karet Underworlds. Starší databáze jen z BCP (`data/bcp.sqlite`) se při
prvním spuštění převede automaticky (starý soubor zůstane).

**Warbandy povolené na turnajích** (`wu_nemesis.LEGAL_WARBANDS` / `LEGACY_WARBANDS`): pravidla Organised Play
z února 2026 povolují ve formátech Rivals a Nemesis všechny warbandy se symbolem sezóny Embergard nebo Spitewood
a 13 warband ke stažení zdarma; ostatní jsou Legacy. Seznamy jsou vypsané jmény podle
[UnderworldsDB](https://www.underworldsdb.com/warbands.php), která stejné warbandy označuje jako povolené (OP legal);
po vydání nového dokumentu s formáty je aktualizujte. Filtr používá dnešní povolení pro celé období. Warbandu,
která není v žádném seznamu, generátor vypíše a zobrazí se jen pod volbou „Všechny“.

**Přidání zdroje**: napište modul ve složce `sources/` s funkcemi `list_games`, `crawl` a `load` (převod dat
zdroje na společný formát turnaje popsaný v `sources/__init__.py`) a přidejte ho do `SOURCES`.

## Denní aktualizace a publikování

Veřejné dashboardy (Warhammer Underworlds na http://underworlds.example.com/, Kill Team na
http://kill-team.example.com/, Age of Sigmar na http://age-of-sigmar.example.com/, Warhammer 40,000 na
http://40k.example.com/) aktualizuje jednou denně
server. Seznam dashboardů je v `dashboards.json`:

```json
{"slug": "warhammer-underworlds", "game": "underworlds", "start": "2018-01-01", "excel": true,
 "remote": "/underworlds", "url": "http://underworlds.example.com/"}
```

`daily.py` je projde: znovu stáhne turnaje za posledních 7 dní (`--refresh`, aby se zachytily později
doplněné detaily, třeba decklisty), přegeneruje dashboard (od `start` do dneška) do `dashboards/<slug>/`
a nahraje ho pomocí `publish.py`. Dashboard se přegeneruje, jen když se od minulého generování změnilo něco,
z čeho vzniká: data hry v databázi (turnaje, detaily, párování – znovu stažený stejný obsah není změna),
seznam Classified týmů Kill Teamu, kód (`*.py`, `sources/`, `template/`) nebo jeho položka v `dashboards.json`;
otisk těchto částí je v `data/generated/<slug>.json`. Jinak dashboard zůstane přesně takový, jaký je (i s datem
v patičce), a nic se nenahrává; `--force` ho přegeneruje vždy. `"excel": false` vynechá excelové sešity – Age of Sigmar a
Warhammer 40,000 je mají vypnuté: na serveru trvaly většinu času. Webhosting nespouští žádné skripty: `publish.py` nahraje přes FTP (lftp, explicit TLS)
jen soubory, jejichž obsah se od minulého uploadu změnil (SHA-256 v `data/published/<slug>.json`),
`index.html` jako poslední, a smaže soubory, které už neexistují. Přihlášení k hostingu je
v `secrets/hosting.json` (`{"host", "port", "user", "password"}`, FTP; `tls_fingerprint` = SHA-1 self-signed certifikátu hostingu, jen ten se přijme).

```bash
python3 daily.py [--only SLUG] [--days 7] [--no-upload] [--force]
python3 publish.py SLUG [--all]       # ruční upload; --all = všechny soubory
```

**Přidání dashboardu**: přidat položku do `dashboards.json`, jednou ručně stáhnout historii
(`crawl.py --game … --start …`; velké hry trvají hodiny), pushnout na GitHub – další denní běh ho převezme.
Na serveru je `openpyxl` 3.1.3 a `pypdf` 3.17.4 (poslední verze pro Python 3.6; `pip install --user`).

**Server** (Python 3.6): repozitář je naklonovaný
v `~/tourney-stats` s read-only deploy klíčem GitHubu; v `~/tourney-stats-local/` je klíč, `git-ssh.sh`
a aktuální certifikáty CA (`cacert.pem` – systémové jsou zastaralé). Cron spouští `cron/run-daily.sh`,
který udělá `git pull` (push na GitHub se tedy nasadí při dalším běhu) a pak `daily.py`.
Crontab má jen root (webové rozhraní), každý den v 5:00:

```
su user -c "HOME=/home/user /home/user/tourney-stats/cron/run-daily.sh > /home/user/tourney-stats/logs/cron-last.out 2>&1"
```

## Soubory

- `crawl.py`: stahování dat ze všech zdrojů do SQLite
- `daily.py`, `publish.py`, `dashboards.json`, `cron/run-daily.sh`: denní aktualizace a upload na webhosting
- `generate.py`: spojení zdrojů (ligy, duplicity), výpočty a sestavení dashboardu a Excelu
- `sources/`: modul pro každý zdroj (`bcp.py`, `championshub.py`, `shadeglass.py`, `newrecruit.py`) a společné rozhraní (`__init__.py`)
- `common.py`: HTTP klient (omezení rychlosti, opakování při chybě), databáze, párování názvů
- `countries.py`: normalizace zemí a kontinentů
- `formats.py`: definice formátů her a jejich rozpoznávání
- `wu_nemesis.py`: katalog karet Warhammer Underworlds (UnderworldsDB) a rozpoznávání decklistů
- `template/`: HTML, CSS, JS dashboardu, překlady (`i18n.js`), lokální kopie knihovny Apache ECharts 5.6.0 a
  `world.js` (hranice zemí pro mapu světa: Natural Earth 1:50m, volné dílo, zjednodušené, klíčem je kód ISO 3166 alpha-2)
- `tests/`: regresní testy pravidel pro data – `python3 tests/run.py` (bez dalších knihoven, internetu i databáze;
  `python3 tests/run.py formats` spustí jen testy, které mají v názvu „formats“)

Všechny zdroje jsou neoficiální API; jejich podoba se může kdykoli změnit.
