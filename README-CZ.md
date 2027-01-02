# Tourney stats

**Offline dashboard statistik turnajů libovolné deskové hry, sestavený z více turnajových webů.**

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/database-SQLite-003B57?logo=sqlite)](https://www.sqlite.org/)
[![Apache ECharts](https://img.shields.io/badge/charts-Apache%20ECharts-AA344D?logo=apacheecharts)](https://echarts.apache.org/)
[![Jazyky: CS | EN](https://img.shields.io/badge/jazyky-CS%20%7C%20EN-lightgrey)](#jazyky-a-vzhled)
[![Licence: WTFPL](https://img.shields.io/badge/licence-WTFPL-brightgreen)](http://www.wtfpl.net/)

*English version: [README.md](README.md)*

![Dashboard Kill Teamu, záložka Přehled](docs/img/overview-cs.png)

Tourney stats stahuje výsledky turnajů z **Best Coast Pairings** (BCP), **ChampionsHub** (CH),
**New Recruit** (NR), **T³ TableTop Tournaments** (T3) a u Warhammer Underworlds také ze **Shadeglass** (SG), spojí
je do jedné sady dat
a udělá z nich dashboard: počet turnajů za měsíc, účasti hráčů a úspěšnost frakcí (warband, armád, týmů…),
vše s drill-downem Svět → kontinent → země. Výstup je složka s `index.html`, která funguje bez internetu
i bez serveru, a k ní sešity Excelu v češtině a angličtině.

## Obsah

- [Funkce](#funkce)
- [Požadavky](#požadavky)
- [Instalace](#instalace)
- [Rychlý start](#rychlý-start)
- [Nastavení](#nastavení)
- [Ovládání dashboardu](#ovládání-dashboardu)
- [Úvodní stránka](#úvodní-stránka)
- [Jak se počítají statistiky](#jak-se-počítají-statistiky)
- [Formáty hry](#formáty-hry)
- [Funkce pro jednotlivé hry](#funkce-pro-jednotlivé-hry)
- [Zdroje dat](#zdroje-dat)
- [Denní aktualizace a publikování](#denní-aktualizace-a-publikování)
- [Jak to funguje](#jak-to-funguje)
- [Testy](#testy)
- [Řešení problémů](#řešení-problémů)
- [Upozornění](#upozornění)
- [Licence](#licence)
- [Poděkování](#poděkování)

## Funkce

- **Libovolná hra**, kterou zná aspoň jeden zdroj; název nemusí být přesný (`40k`, `aos`, `kill team`, `underworlds`, `whu`…).
- **Spojení více zdrojů**: stejný turnaj zveřejněný na dvou webech se počítá jednou.
- **Čistá data**: testovací turnaje, zástupné názvy, ligy, turnaje, které neproběhly, a omylem zapsané jiné hry se vynechávají – patička říká kolik a proč.
- **Drill-down regionů** Svět → kontinent → země, s teplotní mapou světa a mapou měst každé země.
- **Filtr období**: aktuální edice hry, nejnovější rok, poslední 1 / 3 / 6 měsíců, starší roky.
- **Statistiky frakcí**: výskyty, win rate, percentil, výhry / remízy / prohry, 1. místa, pódia, vzestupy a pády mezi obdobími.
- **Rozpoznání formátu** z polí zdroje, názvů a popisů turnajů v mnoha jazycích (Nemesis, Rivals, 2000 pts, Classified…).
- **Kill Team**: Classified / Declassified týmy i turnaje, automaticky podle oficiální rotace.
- **Warhammer Underworlds**: rozpoznávání Nemesis decklistů (decky, kombinace decků, karty), warbandy povolené na turnajích / Legacy.
- Přepínač **Pouze velké turnaje** (aspoň 16 hráčů a 4 kola).
- **Plně offline výstup**: jedna složka, otevíraná přes `file://`, kterou lze zkopírovat nebo komukoli poslat.
- **Sešity Excelu** v češtině a angličtině.
- Dashboard v **češtině a angličtině**, **světlý a tmavý režim**, použitelný na telefonu i tabletu.
- **Přírůstkový crawler**: ohleduplný (jedno volání API za 2 s), lze ho kdykoli přerušit, znovu stahuje jen změněné turnaje.
- **Denní aktualizace** s uploadem změněných souborů přes FTP; nenáročná, zvládne ji i malý domácí server.

## Požadavky

- **Python 3.11** (verze dodávaného [Docker obrazu](#spuštění-v-dockeru)). Crawler používá jen standardní knihovnu.
  Starší verze až po 3.6 dosud fungovaly (na 3.6 nainstalujte poslední podporované verze: `openpyxl` 3.1.3 a
  `pypdf` 3.17.4), ale už se netestují a nejsou zaručené.
- [`openpyxl`](https://openpyxl.readthedocs.io/) pro export do Excelu (`requirements.txt`).
- [`pypdf`](https://pypdf.readthedocs.io/) pro seznam Classified týmů Kill Teamu (`requirements.txt`).
- Internet pro stahování dat a pro generování dashboardů Kill Teamu (seznam Classified týmů).
- Volitelné přístupové tokeny: Shadeglass (bez něj se zdroj přeskočí) a prémiový účet BCP (decklisty Warhammer
  Underworlds) – viz [Přístupové tokeny](#přístupové-tokeny).
- Libovolný moderní prohlížeč pro otevření dashboardu.

## Instalace

```bash
git clone https://github.com/honzaskypala/tourney-stats.git
cd tourney-stats
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Rychlý start

1. **Stáhněte data** do `data/tourney.sqlite`. Hra se hledá v každém zdroji; zdroje, které ji nemají,
   se přeskočí.

   ```bash
   .venv/bin/python crawl.py --game underworlds --start 2025-01-01 --end 2026-10-31
   ```

2. **Vygenerujte dashboard** do `dashboards/<hra>_<od>_<do>/`.

   ```bash
   .venv/bin/python generate.py --game underworlds --start 2025-01-01 --end 2026-10-31
   ```

3. **Otevřete `index.html`** ve vygenerované složce dvojklikem. Celou složku můžete zkopírovat nebo poslat dál.

Oba skripty navíc zapisují vše, co vypisují, do logu ve složce `logs/` (`crawl-<datum-čas>-<hra>.log`,
`generate-<datum-čas>-<hra>.log`), takže dlouhé stahování lze zkontrolovat i později.

> [!TIP]
> Crawler je **přírůstkový**: při dalším spuštění stáhne znovu jen turnaje, které se ve zdroji změnily.
> Přerušení (Ctrl+C) nic nepokazí, další běh naváže. Doba běhu ≈ počet turnajů × 2 s (např. 700 turnajů
> ≈ 25 min). U velkých her (40k, AoS) to mohou být hodiny, proto se vyplatí stahovat po kratších obdobích.

## Nastavení

### Parametry příkazové řádky

| Parametr | Skript | Význam | Výchozí |
|---|---|---|---|
| `--game` | oba | Název hry. Nemusí být přesný: `40k`, `aos`, `kill team`, `"Warhammer Underworlds"`, `warhammer-underworlds`, `WarhammerUnderworlds`, `underworlds`, `whu`… Při nejednoznačném zadání skript vypíše kandidáty. | povinný |
| `--start` | oba | První den `YYYY-MM-DD` (alias `--startDate`). | povinný |
| `--end` | oba | Poslední den `YYYY-MM-DD` (alias `--endDate`). | dnešek |
| `--sources` | oba | Zdroje oddělené čárkou. | `bcp,championshub,shadeglass,newrecruit,t3` |
| `--db` | oba | Cesta k databázi. | `data/tourney.sqlite` |
| `--delay` | crawl | Sekund mezi voláními API. | `2` |
| `--refresh` | crawl | Stáhne znovu výsledky všech turnajů, i nezměněných. | vypnuto |
| `--out` | generate | Výstupní složka. | `dashboards/<hra>_<od>_<do>/` |
| `--no-excel` | generate | Nevytvářet sešity Excelu. | vypnuto |

### Přístupové tokeny

Tokeny se ukládají do složky `secrets/`, která se necommituje. Bez tokenu pro Shadeglass se celý zdroj přeskočí;
bez tokenu pro BCP chybí jen decklisty.

**Shadeglass** bez přihlášení nevrací přes své API žádné turnaje (web ukazuje posledních 30 dnů), proto crawler
používá váš token:

1. přihlaste se na https://shadeglass.eu ve svém prohlížeči,
2. na té stránce otevřete konzoli vývojářských nástrojů (Chrome: `Cmd+Option+J`) a spusťte
   `copy(JSON.parse(localStorage.getItem('ngStorage-currentUser')).token)` – token se zkopíruje do schránky,
3. uložte ho: `pbpaste > secrets/shadeglass.token` (funguje i proměnná prostředí `SHADEGLASS_TOKEN`).

Token platí 7 dní. Aby se obnovoval sám, uložte své přihlašovací údaje ke Shadeglass do
`secrets/shadeglass.login`:

```json
{"email": "vy@example.com", "password": "vaše heslo"}
```

Když token chybí, vypršel nebo ho server odmítne, crawler se pak přihlásí, nový token uloží do
`secrets/shadeglass.token` a pokračuje. Heslo zůstává jen v tom souboru; použijte heslo, které nemáte nikde
jinde. Bez souboru s přihlášením, nebo když se přihlásit nepodaří, crawler vypíše varování, Shadeglass přeskočí
a ostatní zdroje proběhnou normálně.

**BCP**: army listy z turnajů, kterých se uživatel nezúčastnil, vidí jen uživatelé s prémiovým předplatným.
Výsledky se stáhnou i bez něj;
pro decklisty Warhammer Underworlds použije crawler váš token:

1. přihlaste se na https://www.bestcoastpairings.com ve svém prohlížeči,
2. na té stránce otevřete konzoli vývojářských nástrojů a spusťte
   `copy(localStorage.getItem('AuthIdentityServiceProvider.web-app.refreshToken'))`,
3. uložte ho: `pbpaste > secrets/bcp.token` (nebo nastavte proměnnou prostředí `BCP_TOKEN`).

Je to dlouhodobý refresh token; krátkodobý přístupový token si z něj crawler vyrobí sám. Bez tokenu, nebo když
účet nemá prémiové předplatné, crawler vypíše varování, že decklisty z BCP nelze získat, a pokračuje. Jeden army
list = jedno volání API, takže první stažení u velké hry trvá hodiny (každý seznam se stahuje jen jednou).

Na **Google Drive** leží player packy turnajů Warhammer Open a National Tournament Series (viz
[Formáty hry](#formáty-hry)). Stahovací adresy Drive zakazují roboty, proto crawler čte soubory přes Drive API, ke
kterému je potřeba API klíč (zdarma):

1. v [Google Cloud konzoli](https://console.cloud.google.com/) vytvořte projekt,
2. v *APIs & Services → Library* zapněte **Google Drive API**,
3. v *APIs & Services → Credentials* zvolte *Create credentials → API key* a klíč omezte na Google Drive API,
4. uložte ho: `pbpaste > secrets/drive.key` (nebo nastavte proměnnou prostředí `DRIVE_API_KEY`).

Bez klíče crawler vypíše varování a tyto turnaje zůstanou bez rulespacku do některého z dalších crawlů.

## Ovládání dashboardu

<!-- TODO PICTURE: Snímek hlavičky s drobečkovou navigací regionu, tlačítky období a přepínači.
     Navržený soubor: docs/img/filters.png -->

### Filtry

Region, období a přepínače platí pro všechno na všech záložkách.

- **Region**: kliknutím na kontinent nebo zemi (v tabulce nebo v grafu) se přiblížíte; zpět vede drobečková navigace nahoře.
- **Časové období**: tlačítka vedle regionu:
  - **aktuální edice** – „11. edice“ u Warhammer 40,000 (od 20. 6. 2026), „4. edice“ u Age of Sigmar
    (od 13. 7. 2024), „KT24“ u Kill Teamu (od 5. 10. 2024 – Hivestorm), „2. edice“ u Warhammer Underworlds
    (od 16. 11. 2024 – Embergard), „2. edice“ u Warcry (od 6. 8. 2022 – Heart of Ghur), „Third Season“ u Blood Bowlu (od 15. 11. 2025), „3. edice“ u Horus Heresy (od 26. 7. 2025 –
    Saturnine), „2. edice“ u Middle-earth (od 14. 12. 2024 – War of the Rohirrim); od toho dne do nejnovějšího turnaje. Je to výchozí volba a existuje jen tehdy, když data
    obsahují turnaje před tímto dnem i po něm;
  - **Vše**;
  - **nejnovější kalendářní rok** (jen když data pokrývají víc let);
  - **Poslední měsíc**, **Poslední 3 měsíce** a **Posledních 6 měsíců**, klouzavě zpět od nejnovějšího turnaje
    v datech (např. 1. 10.–31. 10. nebo 10. 9.–9. 10., i přes přelom roku; jen když jsou kratší než celá data). Jen u her,
    kde Games Workshop mění metu čtvrtletními balančními updaty (40K, AoS, Spearhead, Kill Team, Underworlds);
    The Old World má jen poslední 3 a 6 měsíců, Warcry, Blood Bowl, Horus Heresy a Middle-earth jen kalendářní roky. Underworlds se mění méně často, takže tam se každé
    tlačítko ukáže, jen když nedávno vyšlo něco nového: poslední měsíc, když je nejnovější novinka méně než 3 měsíce
    před nejnovějším turnajem, poslední 3 měsíce pod 6, posledních 6 měsíců pod 12. Novinka je nová verze Core Rules,
    Rules Update nebo Organised Play: Format Rules na stránce ke stažení Warhammer Community, pravidla warbandy
    zveřejněná tamtéž, nebo warbanda či deck, které se v datech poprvé objeví a hned mají aspoň 10 záznamů;
  - **Starší**: nabídka se staršími kalendářními roky, která pak ukazuje vybraný rok.

  Po najetí myší na tlačítko edice se ukáže, odkdy platí, u posledních 1 / 3 / 6 měsíců přesná data klouzavého
  období. Na telefonu jsou jen tři tlačítka – edice (bez ní „Vše“), nejnovější rok a „3 měsíce“ – a ostatní
  období jsou v nabídce „Jiné“; přepínače tam jsou bez slova „Pouze“.
- **Pouze 2000 pts / Pouze Classified / Pouze Nemesis** (Age of Sigmar a Warhammer 40,000 / Kill Team / Warhammer Underworlds, za
  tlačítky časového období; výchozí vypnuto): všechny statistiky se počítají jen z turnajů, u kterých byl rozpoznán
  formát 2000 bodů / Classified / Nemesis (viz [Formáty hry](#formáty-hry)).
- **Pouze velké turnaje** (všechny hry; výchozí vypnuto): všechny statistiky se počítají jen z velkých turnajů
  = turnajů s alespoň 16 hráči a alespoň 4 odehranými koly. Turnaje s neznámým počtem kol (např. jsou zadané jen
  konečné výsledky) velké turnaje nejsou. Přepínač jde kombinovat s přepínačem formátu.

### Boxy

- **Box frakce (Warband)**: kliknutím přepnete mezi nejúspěšnější frakcí (výchozí; nejvyšší win rate mezi frakcemi
  s alespoň minimálním počtem hráčů a aspoň 0,25 % všech výskytů frakcí) a nejhranější. Tabulka nejúspěšnějších frakcí
  v Přehledu používá stejné dvě hranice.
- **Box Zemí**: země s nejvíc turnaji a pod ní země s nejvíc turnaji na milion obyvatel (jen země s aspoň
  1 milionem obyvatel a aspoň 5 turnaji za období kratší než 3 měsíce, 10 od 3 měsíců – u Warhammer Underworlds
  2 a 5; `countries.POPULATION`).
- **Box Zdroje**: malý prstencový graf s podílem turnajů z jednotlivých zdrojů v aktuálním výběru (po najetí myší
  plný název a počet); zobrazí se, když data pocházejí aspoň ze dvou zdrojů.
- **Boxy decku a kombinace decků** (jen Warhammer Underworlds): viz [Nemesis decky](#nemesis-decky-warhammer-underworlds).

### Záložky

- **Turnaje a účasti za měsíc** (Přehled, Turnaje, Hráči): měsíc, který ještě neskončil (data končí před jeho
  posledním dnem, např. u denně aktualizovaného dashboardu), se v těchto grafech nezobrazuje – třetina měsíce
  by vypadala jako prudký propad; součty v nadpisech ho započítávají. „Poslední měsíc“ ukazuje oba své neúplné měsíce.
  „Ø / měsíc“ na dlaždici Turnaje počítá takový měsíc jen podílem, který už uběhl (13 z 31 dní = 0,42 měsíce),
  takže průměr 1. dne v měsíci nepropadne a během měsíce zase neroste.
- **Záložka Turnaje**: turnaje podle formátu, panel **Velké turnaje** (velké proti ostatním turnajům: počet, podíl,
  účast, průměrná velikost a měsíční graf) a seznam turnajů se sloupcem Velký.
- **Mapa** (záložka Turnaje): počet turnajů v jednotlivých zemích jako teplotní mapa pro aktuální region a období,
  nad ní přepínač „Počet turnajů | Na milion obyvatel“; kliknutím na zemi se na ni přiblížíte. Při vybraném
  kontinentu nebo zemi se mapa přiblíží; dá se posouvat tažením a přibližovat tlačítky + / − (na telefonu a tabletu i roztažením dvěma prsty, na počítači kolečkem se stisknutým Ctrl / Cmd). Online turnaje na mapě
  nejsou (kolik jich je, říká poznámka pod mapou). Při vybrané zemi ukazuje mapa místo toho kolečko za každé město
  (čím větší kolečko, tím víc turnajů); vzdálené části země s turnaji a vždy Kanárské ostrovy, Aljaška a Havaj jsou
  v orámovaných výřezech. Polohy měst pocházejí ze souřadnic míst konání v BCP; města z ostatních zdrojů se přiřadí
  podle názvu, případně z malé tabulky v `countries.py` (`CITY_COORDS`) – chybějící města vypíše generátor. Celý stát
  nebo země místo města (Shadeglass „USA - Connecticut“, ChampionsHub „Polska“) kolečko nedostane, turnaj je jen
  v poznámce pod mapou.
- **Záložka frakcí (Warbandy)**: graf úspěšnosti nad tabulkou s výskytem, win rate, percentilem, podílem, počtem
  turnajů, výher, remíz, proher, 1. míst a pódií (1. až 3. místo). Pod ní:
  - **Pódium**: sloupcový graf 15 frakcí s nejvíce pódii (rozdělený na 1., 2. a 3. místo) a vedle něj tabulka
    s podílem pódií (pódia / výskyty se známým umístěním);
  - **Vzestupy a pády**: 10 frakcí s největším zlepšením a 10 s největším zhoršením win rate ve zvoleném období proti
    stejně dlouhému období těsně před ním (rok proti předchozímu roku, posledních N měsíců proti N měsícům před nimi),
    jen frakce s alespoň nastaveným minimem výskytů v každém z obou období (vlastní posuvník; výchozí 10, u Warhammer
    Underworlds 3). U „Vše“, aktuální edice a nejstaršího roku není s čím srovnávat, panel se tam nezobrazuje.
  - přepínače **Classified / Declassified** (Kill Team, záložka Týmy) a **Povolené na turnajích / Legacy** (Warhammer
    Underworlds) – viz [Funkce pro jednotlivé hry](#funkce-pro-jednotlivé-hry).
- **Záložka Nemesis** (jen Warhammer Underworlds): kliknutím na warbandu nebo deck v kterékoli tabulce zobrazíte,
  co se s ní / s ním hraje (při vybraném decku ukazují tabulky karet jen karty tohoto decku; štítky nad tabulkami
  filtr zruší); „Řadit podle“ přepíná tabulky mezi nejhranějšími a nejúspěšnějšími (win rate, s minimálním počtem
  hráčů).

<!-- TODO PICTURE: Snímek mapy světa na záložce Turnaje a mapy měst jedné země s výřezy.
     Navržený soubor: docs/img/map.png -->

### Jazyky a vzhled

Dashboard je v **češtině a angličtině**. Jazyk se volí automaticky podle nastavení prohlížeče a systému (pořadí
preferovaných jazyků); slovenština dostane českou verzi. Když mezi nimi není žádný podporovaný jazyk, použije se
**angličtina**. Excel se generuje v obou jazycích (`…_cs.xlsx`, `…_en.xlsx`) a dashboard odkazuje na ten, který
odpovídá zvolenému jazyku. Názvy turnajů, měst a frakcí zůstávají tak, jak jsou ve zdroji. List Excelu pojme nejvýš 1 048 576 řádků: když se do něj výsledky (nebo turnaje)
nevejdou, oba sešity obsahují jen nejnovější turnaje – od nejstarších se vynechávají celé dny, a to na všech
listech, a list Info uvádí, od kterého data. Samotný dashboard má vždy celé období.

Dashboard se řídí nastavením vzhledu (světlý/tmavý) v operačním systému nebo prohlížeči a přepíná se automaticky,
i když je zrovna otevřený. Barvy obou režimů jsou definované jako proměnné CSS na začátku `template/style.css`.
Hlavička (název hry, záložky, filtry) má slabý nádech barvy hry, aby se hry daly na první pohled odlišit:
Warhammer 40,000 šedomodrá, Age of Sigmar šarlatová, Kill Team oranžová, Warhammer Underworlds karmínová,
Magic: The Gathering hnědooranžová, Spearhead tmavě červená, Warcry fialová, Blood Bowl zelená, Horus Heresy zlatá,
Middle-earth SBG smaragdová, The Old World indigová (jen tyto přesné názvy her; ostatní hry mají neutrální pozadí).

<!-- TODO PICTURE: Stejný pohled ve světlém a tmavém režimu vedle sebe a na telefonu.
     Navržený soubor: docs/img/light-dark-phone.png -->

## Úvodní stránka

`python3 landing.py` vytvoří „Warhammer statistiky“ do `dashboards/landing/` z `data.js` dashboardů uvedených
v `dashboards.json` (bez tohoto souboru ze všech). Porovnává hry: turnaje za měsíc, hráče na turnaj, podíl her na
turnajích a hráčích a mapu světa s tabulkou zemí. Počítají se jen celé kalendářní měsíce. Výchozí období jsou
poslední 3 měsíce; nabízejí se i kalendářní roky, aktuální od května, a Vše
(bez porovnání; měsíční průměr hry začíná jejím prvním turnajem). Dlaždice nahoře shrnují období: turnaje, hráče, hráče na turnaj, země (dvě první, po kliknutí na milion obyvatel),
meziročně nejvíc rostoucí (po kliknutí klesající) hru – z her s aspoň 20 turnaji v obou obdobích – a zdroje dat.
Přepínač vyřadí z celé stránky Warhammer 40,000 a Age of Sigmar. Názvy her odkazují na jejich dashboardy
a rozbalovací nabídka dashboardů má úvodní stránku jako první položku.

Na webu je v kořeni domény. Zapíná se klíčem `"home"` na nejvyšší úrovni `dashboards.json`:
`{"remote": "/www", "url": "https://example.com/", "description": {"en": "…", "cs": "…"}}` (`remote` je kořen webu na
hostingu). `daily.py` ji pak po dashboardech znovu vytvoří v prvních 7 dnech měsíce (a po změně kódu nebo s
`--only landing`), nahraje ji `publish.py landing`, rozbalovací nabídka dashboardů na webu na ni odkazuje a přidá se
do sitemap s `<lastmod>` = dnem posledního přepočtu.

## Jak se počítají statistiky

### Které turnaje se počítají

Turnaj se počítá, pokud už proběhl a neplatí nic z tohoto (dashboard v patičce uvádí, kolik jich bylo vynecháno
a proč):

- **Testovací turnaje**: označené tak ve zdroji, nebo s testovacím slovem v názvu bez ohledu na velikost písmen:
  „test“, „Test01“, „PS_TEST“, „Testi“, „tester“, „Testing 123“, španělské „prueba“/„testeo“,
  nebo jednoslovný název začínající na „test“ („Testklero“).
  Zůstává turnaj s aspoň 4 hráči a 2 koly, jehož název říká, co se zkoušelo („Terrain Test RTT“, „11th Ed Test
  Event“), nebo „test“ znamená něco jiného („Test Your List“, „Test & Tune“).
- **Zástupné názvy**: celý název je jen „New Tournament“, „Nowy turniej“… (pokusy pořadatelů); „Warhammer
  Underworlds Tournament“ je skutečný název a zůstává.
- **Jiná hra** v názvu: „Unmatched“ – pražská skupina zapisovala své turnaje Unmatched v BCP jako Warhammer Underworlds;
  „Yu-Gi-Oh“, „Digimon“, „Magic: the Gathering“ – turnaje karetních her zapsané v BCP jako Warhammer 40,000 (dashboard
  té hry je ponechá; obchod nazvaný „MTG …“ se nepočítá); u Warhammer 40,000 také „AoS“ / „Age of Sigmar“.
- **Ligy** – dlouhodobé soutěže, ne jednorázové turnaje. Zdroje je označují jen výjimečně (ChampionsHub ano, BCP
  v praxi ne), takže za ligu se považuje i akce, která trvá 7 a více dní, nebo 3 a více dní a má v názvu slovo
  liga/league/ligue/lega… Jednodenní „4. kolo české ligy“ je normální turnaj.
- **Méně než 2 hráči** nebo **méně než 2 odehraná kola** (testovací turnaj; kola se berou z výsledků, u BCP i ze
  stavu turnaje). Turnaje s vyplněným umístěním se ponechávají vždy, kromě případu, kdy mají všichni hráči stejné
  umístění – BCP dává všem 1. místo v turnaji, který nikdy nezačal. Ponechávají se i turnaje z T³ bez zveřejněných
  výsledků (viz níže).
- **Nedohrané nebo zrušené** turnaje se vůbec nenačítají.
- **Duplicity** (níže).

### Duplicity

Stejný turnaj může být zveřejněný ve více zdrojích. Turnaje z různých zdrojů ve stejný nebo sousední den a ve
stejné zemi se počítají jednou, když mají podobný název, nebo stejný počet hráčů (aspoň 4) a k tomu stejné město
či z velké části stejné složení frakcí (např. „Faraos Casual turnering april 2026“ na Shadeglass = „CPH Monthly
April 2026“ na BCP) – nikdy ale, když je známé místo konání obou a je od sebe aspoň 10 km („Store Championship
Brno“ a „Store Championship Praha“ zůstanou dva turnaje). Ponechá se kopie s odehranými hrami (zdroj, ve kterém se turnaj
řídí – párování, výsledky kol – má přednost před T³, který má jen konečné pořadí), pak kopie s více výsledky. Generátor vypíše
každou odstraněnou duplicitu.

### Ukazatele

- **Účasti hráčů** = součet hráčů zapsaných na turnajích (jeden hráč na více turnajích se počítá vícekrát).
- **Win rate** = (výhry + ½ remíz) / odehrané hry.
- **Ø percentil** = průměrné umístění přepočtené na 0–100 (100 = vítěz, 0 = poslední), takže je srovnatelné mezi
  malými a velkými turnaji.

### Statistiky frakcí

Statistiky frakcí nezahrnují (do počtu turnajů a účastí se vše počítá dál):

- turnaje se skrytými výsledky (BCP `hidePlacings`, turnaje z T³, které nemají zveřejněné výsledky – počítají se
  s počtem registrovaných hráčů);
- turnaje s méně než 6 hráči (jeden výsledek by příliš pohnul percentilem);
- turnaje, kde má aspoň 75 % hráčů (a aspoň 5) stejnou frakci – frakce nebyly vyplněné (BCP pak ukáže první frakci
  hry, třeba v Age of Sigmar „Beasts of Chaos“), nebo šlo o tematický turnaj (generátor je vypíše);
- hráče, kteří turnaj nedohráli (BCP `dropped`, Shadeglass `dnf`, odhlášení v New Recruit).

**Volná kola** a **zrcadlové zápasy** (stejná frakce na obou stranách) se do win rate nepočítají tam, kde je zdroj
rozliší: volná kola (bye) u BCP, ChampionsHub, Shadeglass a New Recruit, zrcadlové zápasy u BCP, Shadeglass a New
Recruit (u ChampionsHub by bylo potřeba stahovat párování každého kola). U BCP crawler stahuje párování kol každého
turnaje (jedno volání API navíc na turnaj). Patička dashboardu uvádí, kolik výsledků se vynechalo.

**Frakce** se mezi zdroji párují podle názvu bez ohledu na velikost písmen, diakritiku, apostrofy a úvodní „The“
(„Borgit’s Beastgrabbaz“ = „Borgit's Beastgrabbaz“, „The Jaws of Itzl“ = „Jaws of Itzl“); sloučí se i názvy
lišící se jen překlepem (podobnost nad 90 %, např. „Condemners“ / „Condemnors“). Názvy, které se liší víc, jsou
v seznamu `FACTION_ALIASES` v `common.py`. Warhammer 40,000: seznamy BCP z 9. edice vedou podfrakce jako frakce
(Hive Fleet Hydra, Goffs, Cadian Shock Troops, Kabal of the Black Heart…); počítají se jako jejich mateřská armáda
(`_MERGE_40K` v `common.py`) a jména, která mohou být víc armád nebo nejsou frakce (Astral Claws, Raptors, Fallen,
Lamenters, holé Khorne / Nurgle / Tzeentch, Adeptus Titanicus…), se berou jako bez frakce (`_UNSURE_40K`).

### Země a města

- **Země**: BCP ji vrací nejednotně (`CZ`, `Česko`, `Czechia`, `España`, `Россия`…). Normalizuje se přes tabulku
  v `countries.py`. Neznámý název se odhadne podle nejbližšího turnaje se známou zemí (do 300 km). Nerozpoznané
  hodnoty vypíše generátor a dashboard je uvede v patičce, takže je lze doplnit do `countries.py`.
- **Města**: kraj v BCP, který je celý jedním městem („Hlavní město Praha“ → Praha, Oslo, Bangkok…), určí město,
  i když místo konání uvádí městskou část („Praha 14“); na mapě se česká městská část („Liberec-Nové Město“,
  „Pardubice II-Polabiny“) počítá pod své město, pokud se to město v datech objevuje samo. Řada turnajů na BCP nemá vyplněné město; doplní se
  (`countries.py`) z takového kraje, jinak z adresy (část před názvem země bez PSČ a čísel:
  „Dvorská 258, Hradec Králové 503 11, Česko“ → Hradec Králové; část, která je kraj, hrabství nebo ulice, se
  přeskočí). Ve Velké Británii stačí i samotné PSČ – podle jeho oblasti (NG7 2WS → Nottingham), město uvedené
  v adrese má ale přednost („…, Addlestone KT15 2GB, UK“ → Addlestone).
  Místo konání z BCP, které má jen PSČ (bez města i adresy), dostane město, které u stejného PSČ v téže zemi uvádí
  nejvíc jiných událostí z celé databáze („602 00“, Česko → Brno); když žádná taková není, zůstane bez města.
  New Recruit pole pro město nemá, jen místo konání jako volný text („Location“): město je to za PSČ, kde se PSČ
  píše před městem („…, 37000 Tours“; české PSČ 1xx xx = Praha), pokud ho známe (z kteréhokoli zdroje a hry v databázi), jinak
  známé město uvedené v textu jako poslední („Olomouc, Stupkova 952/18“ → Olomouc), jinak i neznámé město za PSČ
  („1815 Montreux“). Starší turnaje z T³ bez místa konání dostanou město stejně, z „PSČ město“ v seznamu turnajů T³. Adresa, která je jen odkaz na Discord nebo mapu, město nedá.
  Polohu na mapě takových měst berou z míst konání v celé databázi.
  Anglický nebo přepsaný název města s místním názvem se u všech zdrojů mění na místní (Pilsen → Plzeň,
  Moscow / Moskva → Москва).

## Formáty hry

U her, které se hrají ve více formátech, se každému turnaji určí formát podle názvu a popisu:

0. vlastní pole formátu ve zdroji uvádí právě jeden formát (ChampionsHub „Nemezis“, „Rivals“, „2000“…) → ten;
1. název zmiňuje právě jeden formát → ten;
2. jinak popis výslovně uvádí právě jeden formát („Format: Nemesis“, „formato Némesis“, „Rivals format“,
   „formát Nemesis“…) → ten;
3. jinak popis zmiňuje vůbec jen jeden formát (jen u názvů formátů, které nejsou běžná slova – např. Nemesis,
   ale ne Standard) → ten;
4. jinak **Neznámý**.

**World Championships of Warhammer**, které pořádá Games Workshop, formát v BCP neuvádějí. Když ho neprozradí ani
název a popis turnaje, stáhne crawler rulespack dané hry a roku, na který odkazuje
[článek na Warhammer Community](https://www.warhammer-community.com/en-gb/articles/jwrtgdna/world-championships-of-warhammer-everything-you-need-to-know/),
vezme formát z jeho oddílu „Event essentials“ a natrvalo ho uloží do databáze (na webu je totiž nahradí
rulespacky dalšího ročníku). Rulespack má pak přednost hned po názvu a popisu, před decklisty, hranými kill teamy i výchozím
bodovým limitem. Crawl si všímá jen turnajů ze svého období, takže pro Worlds, které už v databázi jsou, je potřeba
jednou spustit crawl za jejich dny.

Totéž se dělá pro Grand Tournamenty sérií **Warhammer Open** (dříve US Open) a **UK National Tournament Series**:
turnaje Games Workshopu mimo Warhammer World v Nottinghamu, které mají v názvu „Warhammer Open“, „US Open“,
„Edmonton Open“ nebo „Grand Tournament“ (kromě doubles, týmových, narrative, casual a dalších doprovodných akcí).
Jejich player packy jsou odkazované ze stránek turnajů na
[Warhammer Global Events](https://web.cvent.com/event/d0504e1f-b8f2-4d08-a314-2a0e60e5e3ce/summary) na cventu a leží na
Google Drive (je potřeba [API klíč](#přístupové-tokeny)). Turnaj, který už tam uvedený není, dostane obecný player
pack své hry; ten platí jen tehdy, když formát neprozradí nic jiného – název, popis, decklisty ani hrané kill teamy.
Turnaje Underworlds před 2. edicí (16. 11. 2024) player pack nedostanou.
`python3 -m games.gw_series` doplní rulespacky k turnajům, které už v databázi jsou.

Rozpoznávají se jazykové varianty a překlepy (např. Némesis, Némésis, Nemezis, Nemesi, Rivales, Rivali, Rywale).
Spojení, která o formátu nejsou, se ignorují – např. „Rivals decks“ u Underworlds (balíčky karet používané ve všech
formátech), španělské „rival“ (soupeř) nebo „World Championship“. Formáty, které existovaly jen ve starší edici, se
rozpoznávají jen u turnajů před vydáním nové edice (Underworlds Championship a Relic jen před 16. 11. 2024).

Statistika formátů (panel v Přehledu a na záložce Turnaje, sloupec Formát v seznamu turnajů a v Excelu) se zobrazí
jen tehdy, když kompletní data obsahují aspoň dva různé rozpoznané formáty. Filtr regionu ani období ji neskryje,
takže je vidět i to, že se v některé zemi hraje jen jeden formát. Formáty jsou v tabulce i v legendě grafu seřazené
podle počtu turnajů ve vybraném regionu a období sestupně, neznámý formát je vždy poslední.

| Hra | Poznámky |
|---|---|
| Warhammer 40,000 | velikost armády: 2000 pts (standard, i „Strike Force“), 1000 pts (i „Incursion“), 1500 pts, jinak neznámý; turnaj, který velikost neuvádí, se bere jako 2000, když má aspoň 8 hráčů nebo 3 kola. **Combat Patrol** (malé hry; od 10. edice pevné armády z jednoho boxu, v 9. edici velikost hry 500 bodů) je samostatný formát a má přednost, když ho uvádí název turnaje (i „Patrol“, „Patrulla“, „Patrulha“ a jeho překlady; ne samotné „CP“), nebo když ho popis výslovně uvádí jako formát; jeho výsledky se do statistik frakcí počítají jako u ostatních formátů. Turnaje **Boarding Actions** (i „Boarding Patrol“) jsou samostatná hra a nepočítají se, stejně jako turnaje Age of Sigmar, Warcry, Trench Crusade a The Old World zapsané jako 40K. |
| Age of Sigmar | velikost armády: 2000 pts (standard), 1000 pts, 1500 pts, jinak neznámý; turnaj, který velikost neuvádí, se bere jako 2000, když má aspoň 8 hráčů nebo 3 kola. Turnaje **Spearhead** jsou samostatná hra a do AoS se nepočítají. |
| Horus Heresy | velikost armády: 3000 pts (standard), 3500, 2500, 2000, 1500, 1000 pts, jinak neznámý; turnaj, který velikost neuvádí, se bere jako 3000, když má aspoň 8 hráčů nebo 3 kola. **Zone Mortalis** (boje v uzavřených chodbách) je samostatný formát a má přednost, když ho uvádí název turnaje. |
| The Old World | velikost armády: 2000 pts (standard), 2500, 1500, 1250, 1000 pts, jinak neznámý; turnaj, který velikost neuvádí, se bere jako 2000, když má aspoň 8 hráčů nebo 3 kola. **Battle March** (malé hry na 500–750 bodů s vlastními pravidly pro armádu, stejné frakce) je samostatný formát (od 18. 10. 2025, kdy vyšla jeho první pravidla v Arcane Journal: The War of Settra's Fury) a má přednost, když ho uvádí název turnaje; jeho výsledky se do statistik frakcí počítají jako u ostatních formátů. |
| Middle-earth SBG | rozsahy bodů – ≤500, 501–700, 701–850, 851+ pts, jinak neznámý; velikost se hodně liší (800, 500, 600, 700, 650…), takže žádný standard ani výchozí velikost. |
| Kill Team | Classified / Declassified (viz [Kill Team Classified](#kill-team-classified)) |
| Warhammer Underworlds | Nemesis, Rivals…; u turnajů s neznámým formátem rozhodují decklisty (viz [Nemesis decky](#nemesis-decky-warhammer-underworlds)) |
| Magic: The Gathering, Star Wars Unlimited, Lorcana, X-Wing, Blood Bowl, Star Wars Legion, Pokémon, Yu-Gi-Oh! | formáty definované v `formats.py` |

Další hry lze doplnit v `formats.py`.

## Funkce pro jednotlivé hry

### Age of Sigmar: Spearhead

Spearhead má vlastní dashboard (`--game spearhead`). Jeho data:

- **Kategorie BCP „Age of Sigmar: Spearhead“** – stahuje ji crawler, frakce jsou armády Spearheadu
  zobrazené jako „frakce AoS – armáda“ („Skaven – Crixxit’s Kill-Pack“, „Skaven – Gnawfeast Clawpack“…, ať je BCP zapisuje jakkoli).
- **Hra T³ „Warhammer Age of Sigmar: Spearhead“** – stahuje ji crawler. T³ většinou uvádí jen frakci Age of Sigmar
  („Skaven“), což není armáda Spearheadu: takové výsledky se počítají do statistik turnajů, ne do statistik frakcí
  (kromě „Helsmiths of Hashut“, která má jedinou armádu, Helforge Host).
- **Spearhead turnaje zapsané jako Age of Sigmar** na BCP, ChampionsHubu a New Recruitu (poznané podle názvu, stejným
  pravidlem, které je vyřazuje z AoS) – pro Spearhead se nestahují, berou se jen z dat Age of Sigmar, která už v databázi
  jsou (např. kvůli dashboardu AoS). Počítají se do statistik turnajů (turnaje, účast, země), ale ne do statistik frakcí:
  tyto zdroje uvádějí jen frakci Age of Sigmar („Skaven“), ne armádu Spearheadu.

Testovací turnaje, ligy a duplicity se vyřazují stejně jako u ostatních her. V `dashboards.json` patří Spearhead až za
Age of Sigmar, aby využil turnaje AoS stažené týž den.

### Kill Team Classified

Přepínač **Všechny / Classified / Declassified** na záložce Týmy zobrazí všechny týmy, jen Classified nebo jen
Declassified. U Classified se výhry, remízy, prohry a win rate počítají jen ze zápasů proti týmům, které byly
v den turnaje Classified; Declassified týmy mají vždy všechny zápasy.

Seznam Classified týmů si `generate.py` při každém spuštění vezme z nejnovějšího PDF Approved Ops Tournament
Companion na Warhammer Community ([downloads](https://www.warhammer-community.com/en-gb/downloads/kill-team/))
a přidá týmy vydané po něm (jejich pravidla vyšla na stejné stránce později, nebo tým poprvé hraný až po PDF, který
se hned hodně hraje) – sleduje tak rotaci bez změny kódu. Bez internetu se použije naposledy stažený seznam
(`data/kt_classified.json`).

Týmy odrotují (stanou se Declassified) jen s novým vydáním Approved Ops. Když tým z nového PDF zmizí, zapíše si
`generate.py` (i denní běh) do databáze (tabulka `kt_rotations`), že je od data vydání PDF Declassified – při
dalším vydání se tedy nic v kódu měnit nemusí. Výchozí stav (rotace k 10. 11. 2025 a 9. 12. 2026) je v
`games/kt_classified.py` (`ROTATIONS`).

Classified turnaje (povolené jen Classified týmy) se poznají z názvu a popisu turnaje, případně jako Declassified,
když aspoň dva hráči hráli tým, který byl Declassified v den turnaje; záložka Turnaje je ukazuje v panelu „Turnaje
podle formátu“. Turnaje před Kill Teamem 2024 (5. 10. 2024) formát nemají – Classified tehdy neexistoval.

### Nemesis decky (Warhammer Underworlds)

<!-- TODO PICTURE: Snímek záložky Nemesis s vybranou warbandou (štítky, tabulka warbanda + decky).
     Navržený soubor: docs/img/nemesis.png -->

Záložka **Nemesis** a dva boxy v horním řádku (nejhranější deck a nejhranější kombinace decků, se zkratkami decků
jako „BA+CC“) se zobrazí jen u Warhammer Underworlds. Počítají se jen turnaje formátu Nemesis a stejní hráči jako
ve statistikách warband (bez turnajů s méně než 6 hráči a bez hráčů, kteří turnaj nedohráli). Tabulky (prvních 12):
warbanda + decky a kombinace decků (počet hráčů, podíl, win rate, výhry, remízy, prohry, pódia), jednotlivé decky
(počet hráčů, podíl, win rate) a nejčastější objectives, ploys a upgrades.

Ve **2. edici** (Embergard, od 16. 11. 2024) se Nemesis deck skládá z karet dvou Rivals balíčků, v **1. edici**
z frakčních karet warbandy a jednoho univerzálního Rivals balíčku (kombinace decků proto existují jen ve 2. edici).
Karty stejného jména jsou stejná karta a v decku smí být každé jméno jen jednou, takže karta, která je v několika
balíčcích, může pocházet z kteréhokoli z nich.

**Katalog karet**: crawler stahuje karty všech Rivals balíčků pro formát Nemesis z
[UnderworldsDB](https://www.underworldsdb.com) do tabulky `cards` – 2. edici při každém spuštění (nový balíček se
objeví, jakmile ho UnderworldsDB zařadí), uzavřenou 1. edici jen tehdy, když v databázi žádné její karty nejsou (ani s `--refresh` ne – stránka má
~23 MB).

**Odkud jsou decklisty**: registrace na ChampionsHub a Shadeglass ukládají oba zvolené balíčky; seznamy ze Shadeglass
a New Recruit a army listy z BCP jsou volný text (BCP vyžaduje prémiový účet, viz
[Přístupové tokeny](#přístupové-tokeny)). Text se rozpoznává v tomto pořadí:

1. odkaz na UnderworldsDB (`shared.php?deck=0,ES2,EK3,…`) nebo kódy karet na začátku řádků
   (`ES1 - Sally Forth`, i v jiném jazyce) – kompletní seznam karet;
2. názvy karet, jedna na řádek (počty, odrážky a glory se ignorují) – aspoň 10 karet;
3. názvy balíčků nebo jejich zkratky („Blazing Assault + Countdown to Cataclysm“, „BA+CtC“, „P&P / W&R“, „BARF“,
   „DS/EoK“), i s překlepy („Cauntdown to Cataclism“, „Void cursed“) nebo španělsky („Asalto-Furia“,
   „Pillaje y saqueo“). Když text obsahuje i slova, která nejsou balíčky, počítají se jen celé názvy balíčků.

Kompletní seznam karet je Nemesis deck, když všechny jeho karty pokryjí dva Rivals balíčky (1. edice: karty warbandy
a jeden univerzální balíček); seznam celý z jednoho balíčku je Rivals deck. Když je možných kombinací víc, vyhraje
ta, jejíž balíčky přispívají nejvíc karet, které jinde nejsou. Odkazy na underworlds-deckers.com (už nefunguje)
a wunderworlds.club (jeho čísla karet nejde přeložit) se nerozpoznávají. Generátor vypíše, kolik decklistů a jakým
způsobem rozpoznal.

Turnaj, u kterého název ani popis formát neprozradí, je turnaj formátu Nemesis, když aspoň 75 % hráčů zadalo
rozpoznaný decklist a aspoň 90 % z nich (alespoň 3) jsou Nemesis decky.

### Warbandy povolené na turnajích (Warhammer Underworlds)

Přepínač **Všechny / Povolené na turnajích / Legacy** na záložce Warbandy zobrazí všechny warbandy, jen povolené na
turnajích nebo jen Legacy. Seznamy (`wu_nemesis.LEGAL_WARBANDS` / `LEGACY_WARBANDS`) vycházejí z pravidel Organised
Play z února 2026: formáty Rivals a Nemesis povolují všechny warbandy se symbolem sezóny Embergard nebo Spitewood
a 13 warband ke stažení zdarma; ostatní jsou Legacy. Seznamy jsou vypsané jmény podle
[UnderworldsDB](https://www.underworldsdb.com/warbands.php), která stejné warbandy označuje jako povolené (OP legal);
po vydání nového dokumentu s formáty je aktualizujte. Filtr používá dnešní povolení pro celé období. Warbandu, která
není v žádném seznamu, generátor vypíše a zobrazí se jen pod volbou „Všechny“.

## Zdroje dat

| Zdroj | Zkr. | Co se čte |
|---|---|---|
| [Best Coast Pairings](https://www.bestcoastpairings.com) | BCP | neoficiální API (`newprod-api.bestcoastpairings.com`): hledání turnajů, hráči turnaje s umístěním, párování kol; u Warhammer Underworlds i army listy (prémiový účet, viz [Přístupové tokeny](#přístupové-tokeny)) |
| [ChampionsHub](https://championshub.app) | CH | veřejné API webové aplikace (`api.championshub.app`): ukončené turnaje, detail turnaje, přihlášení hráči s konečnými výsledky. Seznam her se čte přímo z webové aplikace, takže hry, které ChampionsHub přidá později, se najdou automaticky. |
| [New Recruit](https://www.newrecruit.eu) | NR | otevřené RPC API tvůrce armád (`newrecruit.eu/api/rpc`): ukončené turnaje, detail turnaje, zápisy zápasů (skóre a frakce obou hráčů) a soupisky |
| [T³ TableTop Tournaments](https://www.tabletoptournaments.net) | T3 | HTML stránky webu (API nemá): seznam proběhlých turnajů hry a u každého skončeného turnaje stránky Overview (data, popis, místo konání s PSČ a polohou na mapě), Results (konečné pořadí: umístění a armáda) a Information/Rules. Hlavně Německo, Rakousko a Švýcarsko. |
| [Shadeglass](https://shadeglass.eu) | SG | API webové aplikace (`shadeglass.eu`): turnaje s hráči (výhry/remízy/prohry, body, glory, warbanda). Jen Warhammer Underworlds (hlavně Polsko, 2018–2026); u jiných her se zdroj přeskočí. Potřebuje váš přístupový token, viz [Přístupové tokeny](#přístupové-tokeny). |

Zvláštnosti zdrojů:

- **ChampionsHub** ukládá datum jako místní půlnoc převedenou do UTC bez časového pásma; místní datum se proto
  dopočítá přibližným posunem podle kontinentu.
- **New Recruit** počítá všechny edice hry jako jednu hru („Age of Sigmar 3.0“ + „4.0“). Turnajů je v něm málo
  (např. u AoS 4.0 celkem 25), ale může doplnit turnaje, které jinde nejsou. Výsledky se počítají ze zápisů zápasů
  (vyšší skóre vyhrává, stejné skóre je remíza); pořadí podle bodů a pak součtu skóre, pokud turnaj nemá vlastní pořadí.
- **Shadeglass** neukládá konečné pořadí; dopočítá se z turnajových bodů a rozhodovacího kritéria turnaje (výsledky
  soupeřů nebo rozdíl glory). Použije se i formát zvolený pořadatelem: Nemesis a Rivals přímo, Championship jen když
  název ani popis formát nezmiňují (je to nejspíš výchozí volba formuláře).
- **T³** pojmenovává armády Middle-earth podle vlastního katalogu, který nebyl aktualizován pro edici 2024: do roku
  2024 se počítají do statistik frakcí, výsledky Middle-earth z T³ od roku 2025 frakci nemají (turnaje a účasti se
  počítají dál).
- **T³** zveřejňuje jen konečné pořadí (umístění a armádu) – žádná kola, párování ani výhry/remízy/prohry. Jeho
  turnaje přidávají účasti, umístění a pódia, ale nic k win rate, a nikdy nejsou Grand Tournament (počet kol
  neznámý). Turnaje bez zveřejněných výsledků („no tournament results yet“) se přesto počítají do počtu turnajů
  a účastí s počtem registrovaných hráčů; stahují se znovu až do 30 dnů po skončení, kdyby výsledky přibyly později.
  Zrušené turnaje se vynechávají. Seznam proběhlých turnajů má nejvýš 25 stránek (po 75 turnajích; další stránka
  ukáže znovu stránku 25) – k 30. 11. 2026 u Warhammer 40,000 zpět do června 2024 a u Age of Sigmar do listopadu
  2021. Když období sahá dál, crawler přečte i seznamy zemí z přepínače zemí na T³ (Německo, Rakousko, Švýcarsko,
  Benelux, Polsko, Francie, Velká Británie, Itálie, Srbsko, Maďarsko, USA, Rumunsko; každý také nejvýš 25 stránek –
  německý 40K zpět do července 2022); seznam, který i tak skončí na limitu, ohlásí varováním, a starší turnaje
  ostatních zemí dostupné nejsou. Jednou stažené
  turnaje v databázi zůstávají, proto databázi při přechodu na jiný stroj zkopírujte, nestahujte znovu. T³ pojmenovává hry jinak („Warhammer 40K: Kill Team“); se všemi zdroji dostane hra
  název z BCP a T³ se přidá do stejného dashboardu.

## Denní aktualizace a publikování

Veřejné dashboardy lze aktualizovat jednou denně. Jejich seznam je v `dashboards.json` (není v repozitáři –
zkopírujte `dashboards.json-example` a upravte ho):

```json
{"footer": {"en": "This is an unofficial fan project, not affiliated with or endorsed by [owner], [sources]. [marks] and all associated names, logos and artwork are either ® or TM, and/or © [owner], variably registered around the world.",
            "cs": "Toto je neoficiální fanouškovský projekt, který není nijak spojen se společnostmi [owner], [sources] ani jimi není podporován. [marks] a všechny související názvy, loga a ilustrace jsou ® nebo TM, případně © [owner], variabilně registrované po celém světě."},
 "owner": "Games Workshop Limited",
 "description": {"en": "[game] tournament statistics – events, players, factions, win rates and trends. Data from tournaments run on [sources].",
                 "cs": "Statistiky turnajů ve hře [game] – akce, hráči, frakce, úspěšnost a vývoj v čase. Data z turnajů pořádaných přes [sources]."},
 "dashboards": [
   {"slug": "warhammer-underworlds", "game": "underworlds", "start": "2018-01-01", "excel": true,
    "remote": "/www/underworlds", "url": "https://example.com/underworlds/"}
 ]}
```

`daily.py` je projde: znovu stáhne turnaje od data nejnovějšího uloženého turnaje dané hry minus 7 dní do dneška (po výpadku tak nevznikne díra) (`--refresh`, aby se zachytily později doplněné
detaily, třeba decklisty), přegeneruje dashboard (od `start` do dneška) do `dashboards/<slug>/` a nahraje ho pomocí
`publish.py`.

- **Další dashboardy se stahují, zatímco se generuje předchozí** (crawler většinou čeká mezi voláními API), nikdy ale
  dva crawly (limit API) ani dvě generování (malý server) najednou; crawl hry, kterou ještě musí vygenerovat dřívější
  dashboard, na něj počká; `--serial` to vypne. Výstup crawleru se drží, dokud se generuje předchozí dashboard, pak
  se vypíše a dál jde rovnou; log uvádí špičkovou paměť každého crawlu a generování.
- Dashboard se **přegeneruje, jen když se od minulého generování změnilo něco, z čeho vzniká**: data hry v databázi
  (turnaje, detaily, párování – znovu stažený stejný obsah není změna), seznam Classified týmů Kill Teamu, kód
  (`*.py`, `sources/`, `games/`, `template/`), jeho položka v `dashboards.json` nebo nejnovější už proběhlý turnaj
  (ohlášený turnaj se počítá od svého dne); otisk těchto částí je
  v `data/generated/<slug>.json`. Jinak dashboard zůstane přesně takový, jaký je (i s datem v patičce), a nic se
  nenahrává; `--force` ho přegeneruje vždy.
- `"manual": true` označí dashboard, který se aktualizuje ručně jinde (např. velká hra na jiném stroji): `daily.py` ho
  přeskočí (pokud není v `--only`), jen se nabízí v nabídkách ostatních dashboardů. `dashboards.json` každého stroje
  by měl vypisovat všechny veřejné dashboardy, jinak v nabídce chybí.
- `"excel": false` vynechá excelové sešity – hodí se u her, kde by jejich generování trvalo velmi dlouho,
  například Warhammer 40,000.
- Webhosting nespouští žádné skripty: `publish.py` nahraje přes FTP (lftp, explicit TLS) jen soubory, jejichž obsah se
  od minulého uploadu změnil (SHA-256 v `data/published/<slug>.json`), `index.html` jako poslední, a smaže soubory,
  které už neexistují. Přihlášení k hostingu je v `secrets/hosting.json` (`{"host", "port", "user", "password"}`, FTP;
  `tls_fingerprint` = SHA-1 self-signed certifikátu hostingu, jen ten se přijme). Změna hostu nebo `remote` nahraje
  vše znovu.
- `remote` je adresář pod kořenem webu (např. `/www/underworlds`, stránka `https://example.com/underworlds/`).
  Soubory společné všem dashboardům jdou vedle něj, do nadřazeného adresáře: `echarts.min.js` a `world.js` do
  `common/`, `favicon.ico` přímo do něj (kořen domény); nahrávají se jen při změně (`data/published/_shared.json`)
  a nahraný `index.html` na ně odkazuje relativně (`../common/echarts.min.js`). Lokální složka zůstává úplný
  dashboard, který jde otevřít offline.
- `robots.txt` (povolí všechny roboty, odkaz na sitemap) a `sitemap.xml` (`url` všech dashboardů z `dashboards.json`
  se stejným nadřazeným adresářem, `<lastmod>` = den posledního vygenerování podle jeho lokálního `about.json`) se
  vytvoří z `dashboards.json` při každém uploadu a nahrají se do kořene webu jako `favicon.ico` – jen když se změnily.
  Dashboard bez `url` je nemá. Nadřazený adresář `remote` musí být kořen webu domény. Nepovinné `"sitemap_extra"`
  na nejvyšší úrovni (pole adres) přidá do sitemap jejich domény stránky, které nejsou dashboardy (např. stránku
  jednoho turnaje), za dashboardy a bez `<lastmod>` – každý upload je zapíše znovu, takže tam zůstanou.

- **Další dashboardy**: vedle názvu hry má každý dashboard rozbalovací nabídku s ostatními dashboardy. Složka
  v `dashboards/` v ní nabízí ostatní složky (`about.json` + `dashboards.js` v každé složce, přepisuje je
  `generate.py`; relativní odkazy, fungují i z `file://`); kopie nahraná na webhosting nabízí místo toho položky
  z `dashboards.json` (jejich `url`, tedy i dashboardy nahrávané jen ručně, např. Warhammer 40,000) – `publish.py`
  při uploadu `dashboards.js` vymění, lokální složka zůstane beze změny. Nepovinné `"name"` v položce je název hry
  v nabídce (jinak ten z vygenerovaného dashboardu, jinak `game`). Hra s více dashboardy má za názvem období.
- **Extra řádek v patičce**: nepovinné `"footer"` (`{"en": …, "cs": …}`) přidá do patičky dashboardů řádek –
  na nejvyšší úrovni pro všechny dashboardy, v položce jen pro ten dashboard (pak nahradí ten globální; `null` tam
  znamená žádný řádek). Česká verze použije `cs`, jinak `en`. `[sources]` v textu se nahradí zdroji dashboardu
  („Best Coast Pairings, ChampionsHub nebo New Recruit“), `[game]` názvem hry („Kill Team“). `[owner]` je
  vlastník ochranných známek hry (`"owner"` na nejvyšší úrovni nebo v položce, např. „Games Workshop Limited“)
  a `[marks]` položkové `"marks"` – chráněné názvy té hry („GW, Games Workshop, Warhammer, Warhammer Underworlds“);
  bez `"marks"` se použije název hry a vypíše se varování. Jedna šablona tak platí pro všechny dashboardy, i pro hry
  jiných vydavatelů (vlastní `"owner"` a `"marks"`, nebo vlastní `"footer"`, kde se znění liší, např. u Middle-earth,
  jehož známky jsou licencované). Zásady Games Workshopu pro fan weby chtějí, aby web jasně uvedl, že je neoficiální
  (proto to slovo v šabloně), nepoužíval jeho loga a nekopíroval oficiální texty ani pravidla. Řádek se přenáší v `dashboards.js` (i lokálně, podle
  názvu složky = `slug`), takže jeho změna nepotřebuje přegenerování – nahraje ho další upload. Starší tvar
  `dashboards.json` (holé pole položek) dál funguje, jen bez řádku.
- **Reklamní pruh**: nepovinné `"banner"` (`{"text": {"en": …, "cs": …}, "url": …, "until": "2026-12-07T00:00:00+01:00"}`,
  na nejvyšší úrovni nebo v položce, vybírá se stejně jako `"footer"`) zobrazí nad dlaždicemi odkaz až do `until`
  (podle hodin čtenáře; bez `until` = stále). Přenáší se v `dashboards.js` jako řádek patičky, takže jeho přidání nebo
  odebrání nepotřebuje přegenerování.
- **Google Analytics**: nepovinné `"analytics"` (měřicí ID GA4, `"G-…"`, na nejvyšší úrovni nebo v položce, vybírá
  se stejně jako `"footer"`; `null` v položce = bez měření) přidá značku gtag.js jen do `index.html` nahrávaného na web. Neplatné ID jen vypíše varování.
- **Popis pro vyhledávače**: nepovinné `"description"` (`{"en": …, "cs": …}`, na nejvyšší úrovni nebo v položce,
  vybírá se stejně jako `"footer"`) se stane `<meta name="description">` v `index.html`, `[game]` a `[sources]` se
  nahradí stejně. Stránka nese anglický text (jinak první uvedený jazyk); česká verze ho při otevření přepne na `cs`.
  Do `index.html` se zapíše lokálně při každém generování dashboardu a na webu při každém uploadu. Spolu s ním se
  zapíše název hry do `<title>` („Kill Team – tournament stats“; dashboard pak titulek přepne do svého jazyka),
  značky Open Graph pro náhledy odkazů (`og:title`, `og:description` anglicky) a u položky s `url`
  `<link rel="canonical">` a `og:url` s touto adresou. Název hry a podtitulek (období a zdroje) jsou v obou jazycích
  stejné, proto je `generate.py` zapíše rovnou do stránky; ostatní statické texty (záložky, nadpisy panelů,
  poznámky) se tam zapíšou anglicky a česká verze je při otevření přepne.

```bash
python3 daily.py [--only SLUG] [--days 7] [--no-upload] [--force] [--serial]
python3 publish.py SLUG [--all]       # ruční upload; --all = všechny soubory
```

**Přidání dashboardu**: přidat položku do `dashboards.json`, jednou ručně stáhnout historii
(`crawl.py --game … --start …`; velké hry trvají hodiny) – další denní běh ho převezme.

**Plánování**: spouštějte `daily.py` jednou denně, třeba z cronu:

```
0 5 * * * cd /cesta/k/tourney-stats && python3 daily.py
```

`cron/run-daily.sh-example` je ukázkový obal (zkopírujte ho jako `cron/run-daily.sh`), který nejdřív aktualizuje kód přes `git pull` a pak spustí `daily.py`.

### Spuštění v Dockeru

`docker/Dockerfile` sestaví jen prostředí: Python 3.11, `git`, `lftp`, `ssh`, `openpyxl` a `pypdf`. Kód, `data/`,
`logs/`, `dashboards/`, `secrets/` a `dashboards.json` zůstávají v repozitáři na hostiteli a do kontejneru se
připojují, takže `git pull` dál nasazuje nový kód bez nového sestavení obrazu.

```bash
docker build -t tourney-stats --build-arg USER_ID=$(id -u) --build-arg GROUP_ID=$(id -g) \
    --build-arg HOME_DIR=$HOME --build-arg TZ=Europe/Prague docker/

# denní úloha (stejně funguje řádek v cronu); po skončení se kontejner smaže
docker run --rm --init --name tourney-stats --user $(id -u):$(id -g) -e HOME=$HOME -w $HOME/tourney-stats \
    -v $HOME/tourney-stats:$HOME/tourney-stats tourney-stats cron/run-daily.sh
```

Repozitář připojte na stejnou cestu jako na hostiteli (cesty v logech a v `data/` pak zůstanou stejné) a složku s
deploy klíčem a `known_hosts` jen pro čtení, pokud `git pull` běží přes ssh (viz `cron/run-daily.sh-example`).
Uživatel a časové pásmo jsou argumenty sestavení, protože kontejner zapisuje do připojených složek pod tímto
uživatelem a `daily.py` bere „dnešek“ z hodin. Díky `--name tourney-stats` navíc druhý start za běhu
úlohy selže.

Totéž jako compose soubor: `docker/daily.yaml-example` (zkopírujte ho jako `daily.yaml` vedle své kopie Dockerfile).
`docker compose -f daily.yaml run --rm -T --name tourney-stats daily` sestaví obraz, jen pokud ještě neexistuje, a pak
spustí úlohu; záměrné nové sestavení je `docker compose -f daily.yaml build`.

### Týdenní kontrola logů

Každé pondělí v 7:00 spustí cron na hostiteli `docker compose run` souboru `monitoring.yaml` (kopie `docker/monitoring.yaml-example`),
který nastartuje krátce žijící kontejner: skript spočítá běhy, chyby a varování uplynulého týdne a určí stav (OK / Varování / Chyby),
potom je Claude Code na modelu Haiku nástroji jen pro čtení vysvětlí a projde k tomu logy uplynulého týdne
(denní běhy od úterý do pondělního rána), napíše česky report do `logs/reports/weekly-<datum>.md` a pošle ho do naplánované úlohy v
cloudu ve vašem projektu v Claude, kde se objeví jako nové vlákno (i na mobilu). Žádný jiný počítač nemusí běžet.

```bash
docker build -t tourney-stats-claude --build-arg USER_ID=$(id -u) --build-arg GROUP_ID=$(id -g) \
    --build-arg TZ=Europe/Prague -f docker/Dockerfile.claude docker/

# jednou, na libovolném počítači s Claude Code: token platný rok, na NAS uložit jako secrets/claude.token
claude setup-token
# secrets/weekly-report.json: fire URL a API token naplánované úlohy (claude.ai/code/routines → úloha → API)
#   {"url": "https://api.anthropic.com/v1/claude_code/routines/trig_…/fire", "token": "sk-ant-oat01-…"}

# řádek v cronu (hostitel); obraz se z docker/Dockerfile.claude sestaví, jen pokud ještě neexistuje
0 7 * * 1 docker compose -f /cesta/k/monitoring.yaml run --rm -T --name tourney-stats-weekly monitoring

# ručně: --no-fire report jen zapíše, --today 2026-12-14 zkontroluje 7 dní končících tímto dnem
docker compose -f /cesta/k/monitoring.yaml run --rm -T --name tourney-stats-weekly monitoring --no-fire
```

Když Claude Code selže (např. vypršel token), report se pošle se seznamem problémů od samotného skriptu; 30 dní před
koncem platnosti tokenu na to report upozorní. Výstup posledního běhu je v `logs/weekly-last.out`. Podrobnosti:
`docs/production.md`.

## Jak to funguje

1. **Stažení** (`crawl.py`): název hry se vyhledá v každém zdroji, vypíšou se turnaje zdroje v daném období a stáhnou
   se jejich detaily – jen nové nebo změněné – přes společného HTTP klienta s omezením rychlosti a opakováním při
   chybě. Turnaj (z kteréhokoli zdroje), u kterého server chybuje i po opakování, se s varováním přeskočí (příští běh ho zkusí znovu).
   Původní JSON ze zdroje se ukládá do SQLite, takže generátor se může měnit bez nového stahování.
2. **Načtení**: každý zdroj převede svá surová data na společný formát turnaje (název, datum, země, hráči, nápovědy
   formátu, výsledky s frakcí, umístěním a výhrami/remízami/prohrami).
3. **Vyčištění**: pravidla pro vynechání turnajů, pak odstranění duplicit mezi zdroji.
4. **Sestavení** (`generate.py`): normalizace zemí a měst, sloučení frakcí mezi zdroji, rozpoznání formátů; výsledek
   se zapíše jako úsporná sloupcová pole do `data.js` vedle kopie `template/`, k tomu sešity Excelu.
5. **Zobrazení**: `app.js` počítá všechny statistiky v prohlížeči z `data.js`, takže filtry reagují okamžitě a není
   potřeba server.

**Datový model** (`data/tourney.sqlite`, stejný pro všechny zdroje): `games` (katalog her každého zdroje), `events`
(položky seznamu turnajů), `event_details` (hráči a výsledky) a `event_extra` (párování kol a army listy z BCP).
Klíčem je vždy `source` + vlastní id ve zdroji a ukládá se původní JSON ze zdroje; `cards` obsahuje katalog karet
Underworlds. Starší databáze jen z BCP (`data/bcp.sqlite`) se při prvním spuštění převede automaticky (starý soubor
zůstane).

### Struktura projektu

| Cesta | Obsah |
|---|---|
| `crawl.py` | Stahování dat ze všech zdrojů do SQLite |
| `generate.py` | Spojení zdrojů (ligy, duplicity), výpočty a sestavení dashboardu a Excelu |
| `sources/` | Modul pro každý zdroj (`bcp.py`, `championshub.py`, `shadeglass.py`, `newrecruit.py`, `t3.py`) a společné rozhraní (`__init__.py`) |
| `common.py` | HTTP klient (omezení rychlosti, opakování při chybě), databáze, párování názvů |
| `countries.py` | Normalizace zemí, kontinentů a měst |
| `formats.py` | Definice formátů her a jejich rozpoznávání |
| `games/wu_nemesis.py` | Katalog karet Warhammer Underworlds (UnderworldsDB) a rozpoznávání decklistů |
| `games/gw_worlds.py` | Formáty GW World Championships z jejich rulespacků |
| `games/gw_series.py` | Formáty turnajů Warhammer Open a National Tournament Series z jejich player packů |
| `games/kt_classified.py` | Seznam Classified týmů Kill Teamu z Warhammer Community |
| `daily.py`, `publish.py`, `dashboards.json-example`, `cron/run-daily.sh-example` | Denní aktualizace a upload na webhosting |
| `monitor/`, `docker/Dockerfile.claude`, `docker/monitoring.yaml-example` | Týdenní kontrola logů s Claude Code, report do projektu v Claude |
| `template/` | HTML, CSS, JS dashboardu, překlady (`i18n.js`), lokální kopie knihovny Apache ECharts 5.6.0 (jedna úprava: zoom dvěma prsty, viz `docs/dashboard-map.md`) a `world.js` (hranice zemí pro mapu světa) |
| `tests/` | Regresní testy pravidel pro data |

### Rozšíření

- **Přidání zdroje**: napište modul ve složce `sources/` s funkcemi `list_games`, `crawl` a `load` (převod dat
  zdroje na společný formát turnaje popsaný v `sources/__init__.py`) a přidejte ho do `SOURCES`.
- **Přidání jazyka**: doplňte blok se stejnými klíči do `template/i18n.js` a další sloupec překladů v `generate.py`
  (Excel) a `countries.py` (země).
- **Přidání formátů hry**: nadefinujte je v `formats.py`.

## Testy

```bash
python3 tests/run.py            # všechny testy
python3 tests/run.py formats    # jen testy, které mají v názvu „formats“
```

Testy pokrývají pravidla pro data (formáty, duplicity, země a města, slučování frakcí, decklisty, výsledky každého
zdroje). Nepotřebují další knihovny, internet ani databázi.

Git hook pre-commit je spustí (spolu s kontrolou syntaxe dashboardu) před každým commitem a při chybě commit
zastaví. V každém klonu ho jednou zapněte: `git config core.hooksPath hooks`.

## Řešení problémů

| Problém | Co dělat |
|---|---|
| Skript vypíše několik kandidátů hry | Název hry je nejednoznačný. Použijte přesnější název ze seznamu. |
| `Shadeglass` se přeskočí s varováním | Token pro Shadeglass chybí, vypršel nebo ho server odmítl a chybí funkční `secrets/shadeglass.login`. Získejte nový token nebo doplňte přihlášení, viz [Přístupové tokeny](#přístupové-tokeny). |
| „decklists cannot be downloaded from BCP“ | Token pro BCP chybí nebo účet nemá prémiové předplatné. Výsledky se stáhnou i tak. |
| Stahování trvá hodiny | U velkých her normální (jedno volání API za 2 s). Můžete ho kdykoli přerušit a spustit znovu, nebo stahovat kratší období. |
| Generátor vypíše neznámou zemi | Doplňte hodnotu do tabulky aliasů v `countries.py`. |
| Generátor vypíše město bez polohy | Doplňte ho do `CITY_COORDS` v `countries.py`. |
| Dashboard Kill Teamu bez internetu | Použije se naposledy stažený seznam Classified týmů (`data/kt_classified.json`). |
| Statistiky frakcí vypadají rozdělené | Dva zápisy jedné frakce se nesloučily. Doplňte je do `FACTION_ALIASES` v `common.py`. |

## Upozornění

Projekt není spojený s Best Coast Pairings, ChampionsHub, New Recruit, T³ TableTop Tournaments, Shadeglass,
UnderworldsDB ani Games Workshop, ani jimi podporovaný či schválený. Všechny zdroje jsou neoficiální API nebo webové
stránky; jejich podoba se může kdykoli změnit nebo mohou přestat fungovat. Názvy her a frakcí jsou ochranné známky svých vlastníků.

## Licence

Vydáno pod licencí [WTFPL](http://www.wtfpl.net/) – Do What The F*ck You Want To Public License, viz [LICENSE](LICENSE).

## Poděkování

- [Apache ECharts](https://echarts.apache.org/) 5.6.0 za grafy a mapy
- [Natural Earth](https://www.naturalearthdata.com/) za hranice zemí 1:50m (volné dílo), zjednodušené pro mapu světa
- [openpyxl](https://openpyxl.readthedocs.io/) za sešity Excelu
- [pypdf](https://pypdf.readthedocs.io/) za čtení Tournament Companion Kill Teamu
- [UnderworldsDB](https://www.underworldsdb.com) za katalog karet Warhammer Underworlds
- [Best Coast Pairings](https://www.bestcoastpairings.com), [ChampionsHub](https://championshub.app),
  [New Recruit](https://www.newrecruit.eu), [T³ TableTop Tournaments](https://www.tabletoptournaments.net) a
  [Shadeglass](https://shadeglass.eu) za data turnajů
