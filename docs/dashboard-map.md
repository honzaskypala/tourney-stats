# Dashboard: Events-tab map (agreed with the user)

- Events tab: a world map (between "events per month" and the continent split; phones: legend below, the whole
  world centred between the top and the legend – `mapMid`, recomputed on resize/expand) – a heat map of event
  counts per country (`template/world.js`, Natural Earth 1:50m simplified, keyed by ISO2; regenerate it
  only if a country is missing), sequential blue in bins, click = drill to that country, a continent /
  country zooms in; online events are only counted in the note. With a country selected it becomes a town
  map: a `geo` component + scatter, circle area ∝ events, colour in the same bins, showing the box of the
  country's main polygon group + 8 % via `boundingCoords` (`fitBox`), so it fills a
  tall phone map as well as a wide one. Groups (`countryClusters`): polygons < 3° apart belong together (Jutland +
  Zealand with Copenhagen, New Zealand, the Philippines, Japan with Okinawa); the main group has the most events
  (Malaysia: the peninsula, not Borneo), other groups with events get framed insets (`geo` of their own map, max 3),
  and the Canaries, Alaska and Hawaii always do (`ALWAYS_INSET`, agreed with the user) – wide maps: frames shaped
  like the inset stacked from the bottom left, legend on the right; tall maps: a row at the top. Proportions: `aspectScale` = cos(latitude) and `layoutSize` in px
  computed from the chart size (four edges would stretch the map) – the map is re-rendered on resize/expand. Towns are `data.places` ([name, lat, lon]) + `events.place`
  (index or -1), built by `countries.places`: key = country + normalised town name, position = median of
  the BCP venue coordinates of that town, else of the whole database (`countries.KNOWN_COORDS`, filled only when the
  run has New Recruit addresses), else `countries.CITY_COORDS` (add towns the generator prints as
  missing – except ambiguous names: ChampionsHub "PL Brzozówka" (address "Owocowa 95") is one of several Polish
  villages, it stays without coordinates – agreed with the user, do not offer it again); a "town" that is a region (`countries.NOT_TOWNS`: Shadeglass "Connecticut") or the event's own country
  (ChampionsHub "Polska") is no town – no made-up position; events with coordinates but no town take the nearest town ≤30 km, others are counted in the note.
  Zoom buttons + / − in the map's top right corner (`.map-zoom`, like Google Maps; ×1.5 around the current centre,
  not below zoom 1 = the map as first drawn; a tall map's inset row leaves room for them; the main map's circles
  have z 2, under the inset frames); on touch screens also pinch with two fingers (`roam: true`, same `scaleLimit`; the zoom follows the distance of the
  fingers – ECharts 5.6 zoomed ×1.1 on every touch move, so `template/echarts.min.js` is patched in `_pinchHandler`:
  `scale:t.pinchScale` instead of `scale:t.pinchScale>1?1.1:1/1.1`; redo it after updating ECharts) – a plain
  mouse wheel is stopped in the capture phase on `#ev-map` before ECharts gets it, so it still scrolls the page; with Ctrl / Cmd
  (and a Mac trackpad pinch = wheel + Ctrl) it zooms the map and `preventDefault` stops the browser's page zoom; the map note
  says so (`mapWheelZoom`) only without a touch screen (`maxTouchPoints`, `any-pointer: coarse`), naming only this platform's key
  ("Cmd ⌘" on a Mac, else "Ctrl"). A ↕ button in the map's LED title (`.led-btn`, LED colour) stretches the map to the window height minus
  the sticky header and ~140 px (`sizeMap`, kept on window resize), scrolls the panel to the top; again = back.

