extends SceneTree
## Baut das isometrische Testgelände neu (TileSet + Szene).
##
##   python3 tools/make_iso_houses.py
##   /Applications/Godot.app/Contents/MacOS/Godot --headless --path . --import
##   /Applications/Godot.app/Contents/MacOS/Godot --headless --path . --script tools/build_iso_test.gd
##
## Ergebnis:
## - art/haeuser_iso/boden_iso.tres   TileSet: isometrisch, 64x32, Raute "Diamond Down"
##     Quelle 0 = boden.png (4x Gras, 2x Erde, 2x Wasser), Quelle 1 = boden_uebergang.png (Gras/Erde),
##     Quelle 2 = boden_ufer.png (Gras/Wasser)
##     Terrain-Set 0 "Ecken abgleichen": 0 Gras, 1 Erde, 2 Wasser -> im Editor mit dem Terrain-Pinsel malen
## - scenes/test/iso_test.tscn        Boden bemalt (Wiese, Erdweg), 5 Häuser, die Basis (Heldenhaus, Laden,
##                                     Auftragsbrett, 2 Laternen, Lagerfeuer auf einem Erdhof), Zaun drumherum,
##                                     Bäume/Büsche/Steine/Gras und Müll verteilt, Spieler, Zombie.
##                                     Dazu Landschaft: Bach mit Brücke, Teich mit Steg und Boot, Felsgrat im
##                                     Norden, Weiler östlich vom Bach (Bauernhaus, Scheune, Kapelle, Felder),
##                                     Jagdhütte am Teich. Wasser blockiert (eigene Kollision "Wasser").

const OUT := "res://art/haeuser_iso/"
const SZENE := "res://scenes/test/iso_test.tscn"
const KARTE := 60                        # Kacheln pro Seite
const TEICH := Vector2(47, 45)           # Teichmitte (Kachelecken)
const TEICH_R := 4.6
const ECKEN := [TileSet.CELL_NEIGHBOR_TOP_CORNER, TileSet.CELL_NEIGHBOR_RIGHT_CORNER,
	TileSet.CELL_NEIGHBOR_BOTTOM_CORNER, TileSet.CELL_NEIGHBOR_LEFT_CORNER]
const REIHE1 := ["holzhuette", "backsteinhaus", "scheune"]
const REIHE2 := ["vorstadthaus", "ruine"]
## Basis (Hub): wie BASIS_PLAN in tools/make_iso_houses.py, verschoben um BASIS_OFF
const BASIS := [["heldenhaus", 4, 1], ["laden", 13, 6], ["auftragsbrett", 5, 10], ["laterne", 4, 10],
	["laterne", 10, 10], ["lagerfeuer", 10, 7]]
const BASIS_OFF := Vector2i(4, 22)
## Kram in und um die Basis (Kacheln relativ zu BASIS_OFF; Zaun läuft bei x 2/18 und y 0/13)
const BASIS_DEKO := [
	["wasserturm", 16, 1], ["brunnen", 13, 2], ["kistenstapel", 11, 1], ["generator", 11, 4],
	["waescheleine", 13, 5], ["gemuesebeet", 5, 7], ["werkbank", 3, 8], ["brennfass", 13, 11],
	["wachturm", 0, 13], ["wachturm", 19, 12], ["barrikade", 3, 15], ["barrikade", 13, 15],
	["zelt_sanitaet", 20, 2], ["heuballen", 20, 7], ["karren", 23, 8], ["plumpsklo", 20, 10],
	["graeber", -2, 4]]


var fertig := false
var _richtung_zaehler := 0                # wie oft _richtung schon gewaehlt hat
var wasser := {}                         # Rasterecken mit Wasser
var unter_bruecke := {}                  # Kacheln unter der Brücke (dort kein Wasser-Hindernis)
var asphalt := {}                        # Rasterecken mit Asphalt (Tankstelle)
## Zweite Zeile von boden.png (siehe BODEN_DETAIL in make_iso_houses.py): Terrain je Spalte
## 0-3 Gras: Klee, Moos, trockene Stelle, Maulwurfshuegel · 4-7 Erde: Steine, Pfuetze, Laub, Zweige
## 8-11 Asphalt: Oelfleck, Flicken, Gully, Gras im Riss · 12 Wasser: Wellenkreise
const DETAIL_ART := [0, 0, 0, 0, 1, 1, 1, 1, 3, 3, 3, 3, 2]
const DETAIL_ANTEIL := {0: 0.16, 1: 0.2, 2: 0.08, 3: 0.2}      # so oft kommt statt einer normalen Kachel ein Detail
const DETAIL_SELTEN := [3, 5, 10]                              # Maulwurf, Pfuetze, Gully: noch seltener
const DETAIL_OHNE_SPIEGEL := [3, 4, 10]                        # Licht kommt von links: diese nicht spiegeln
const TANKE := Vector2i(6, 41)           # obere Ecke des Tankstellen-Platzes


## x-Lage des Bachs in Zeile y (schlängelt sich von Nord nach Süd)
func bach_x(y: float) -> int:
	return 34 + int(round(1.6 * sin(y / 7.0) + 0.8 * sin(y / 3.1)))


## Erst im ersten Frame bauen: dann sind die Autoloads (Fade, G ...) da, die iso_test.gd braucht
func _process(_delta: float) -> bool:
	if fertig:
		return true
	fertig = true
	baue()
	return false


func baue() -> void:
	var ts := tileset()
	ResourceSaver.save(ts, OUT + "boden_iso.tres")
	ts = load(OUT + "boden_iso.tres")
	var szene := baue_szene(ts)
	var packed := PackedScene.new()
	packed.pack(szene)
	var err := ResourceSaver.save(packed, SZENE)
	print("Iso-Testgelände gespeichert: ", err == OK)
	szene.free()
	quit()


func tileset() -> TileSet:
	var ts := TileSet.new()
	ts.tile_shape = TileSet.TILE_SHAPE_ISOMETRIC
	ts.tile_layout = TileSet.TILE_LAYOUT_DIAMOND_DOWN
	ts.tile_size = Vector2i(64, 32)
	ts.add_terrain_set()
	ts.set_terrain_set_mode(0, TileSet.TERRAIN_MODE_MATCH_CORNERS)
	ts.add_terrain(0)
	ts.set_terrain_name(0, 0, "Gras")
	ts.set_terrain_color(0, 0, Color("#27502a"))
	ts.add_terrain(0)
	ts.set_terrain_name(0, 1, "Erde")
	ts.set_terrain_color(0, 1, Color("#57363a"))
	ts.add_terrain(0)
	ts.set_terrain_name(0, 2, "Wasser")
	ts.set_terrain_color(0, 2, Color("#22464e"))
	ts.add_terrain(0)
	ts.set_terrain_name(0, 3, "Asphalt")
	ts.set_terrain_color(0, 3, Color("#3c3a3e"))

	var boden := TileSetAtlasSource.new()
	boden.texture = load(OUT + "boden.png")
	boden.texture_region_size = Vector2i(64, 32)
	for i in 10:
		var art := 3 if i >= 8 else (2 if i >= 6 else (1 if i >= 4 else 0))
		_boden_kachel(boden, Vector2i(i, 0), art, true)
	for i in DETAIL_ART.size():                      # zweite Zeile: seltene Detailkacheln
		_boden_kachel(boden, Vector2i(i, 1), DETAIL_ART[i], i not in DETAIL_OHNE_SPIEGEL)
	ts.add_source(boden, 0)

	var ueb := TileSetAtlasSource.new()
	ueb.texture = load(OUT + "boden_uebergang.png")
	ueb.texture_region_size = Vector2i(64, 32)
	for i in range(1, 15):              # 0 = nur Gras, 15 = nur Erde: die kommen aus boden.png
		var k := Vector2i(i % 4, i / 4)
		ueb.create_tile(k)
		_terrain(ueb.get_tile_data(k, 0), [i & 1, (i >> 1) & 1, (i >> 2) & 1, (i >> 3) & 1])
	ts.add_source(ueb, 1)

	var ufer := TileSetAtlasSource.new()
	ufer.texture = load(OUT + "boden_ufer.png")
	ufer.texture_region_size = Vector2i(64, 32)
	for i in range(1, 15):
		var k := Vector2i(i % 4, i / 4)
		ufer.create_tile(k)
		_terrain(ufer.get_tile_data(k, 0), [(i & 1) * 2, ((i >> 1) & 1) * 2, ((i >> 2) & 1) * 2, ((i >> 3) & 1) * 2])
	ts.add_source(ufer, 2)

	var asph := TileSetAtlasSource.new()
	asph.texture = load(OUT + "boden_asphaltrand.png")
	asph.texture_region_size = Vector2i(64, 32)
	for i in range(1, 15):
		var k := Vector2i(i % 4, i / 4)
		asph.create_tile(k)
		_terrain(asph.get_tile_data(k, 0), [(i & 1) * 3, ((i >> 1) & 1) * 3, ((i >> 2) & 1) * 3, ((i >> 3) & 1) * 3])
	ts.add_source(asph, 3)
	return ts


## Ecken in der Reihenfolge oben, rechts, unten, links (1 = Erde)
## Bodenkachel anlegen; gespiegelt = zusaetzlich eine waagrecht gespiegelte Variante (Alternative 1),
## das verdoppelt die Abwechslung ohne neue Grafik.
func _boden_kachel(quelle: TileSetAtlasSource, k: Vector2i, art: int, gespiegelt: bool) -> void:
	quelle.create_tile(k)
	_terrain(quelle.get_tile_data(k, 0), [art, art, art, art])
	if gespiegelt:
		var alt := quelle.create_alternative_tile(k)
		var td := quelle.get_tile_data(k, alt)
		td.flip_h = true
		_terrain(td, [art, art, art, art])


## Eine Bodenkachel fuer eine Flaeche waehlen: meist eine der normalen Varianten, selten ein Detail.
## Gibt [Atlas-Koordinate, Alternative] zurueck.
func _boden_variante(art: int, rnd: RandomNumberGenerator) -> Array:
	var normal: Array = {0: [0, 1, 2, 3], 1: [4, 5], 2: [6, 7], 3: [8, 9]}[art]
	var k := Vector2i(normal[rnd.randi() % normal.size()], 0)
	var details: Array = []
	for i in DETAIL_ART.size():
		if DETAIL_ART[i] == art:
			details.append(i)
	if not details.is_empty() and rnd.randf() < DETAIL_ANTEIL[art]:
		var i: int = details[rnd.randi() % details.size()]
		if i not in DETAIL_SELTEN or rnd.randf() < 0.35:
			k = Vector2i(i, 1)
	var spiegeln := k.y == 0 or k.x not in DETAIL_OHNE_SPIEGEL
	return [k, 1 if spiegeln and rnd.randf() < 0.5 else 0]


func _terrain(td: TileData, ecken: Array) -> void:
	td.terrain_set = 0
	var gezaehlt := {}
	for i in 4:
		td.set_terrain_peering_bit(ECKEN[i], ecken[i])
		gezaehlt[ecken[i]] = gezaehlt.get(ecken[i], 0) + 1
	var mitte := 0
	for t: int in gezaehlt:
		if t != 0 and gezaehlt[t] >= 2:
			mitte = t
	td.terrain = mitte


func baue_szene(ts: TileSet) -> Node2D:
	var wurzel := Node2D.new()
	wurzel.name = "IsoTest"
	wurzel.set_script(load("res://scripts/iso_test.gd"))

	var boden := TileMapLayer.new()
	boden.name = "Boden"
	var zonen := ShaderMaterial.new()                 # grosse satte/trockene Zonen (ohne Kachelnaehte)
	zonen.shader = load(OUT + "boden_zonen.gdshader")
	boden.material = zonen
	boden.tile_set = ts
	boden.z_index = -10
	wurzel.add_child(boden)

	var welt := Node2D.new()
	welt.name = "Welt"
	welt.y_sort_enabled = true
	wurzel.add_child(welt)

	var infos: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OUT + "haeuser.json"))
	# Grundstücke wie in der Vorschau: Reihe 1 hinten, Erdweg, Reihe 2 vorne
	var plaetze := {}
	var tiefe1 := 0
	var rnd_richtung := RandomNumberGenerator.new()
	rnd_richtung.seed = 5
	var reihe1: Array = REIHE1.map(func(n: String) -> String: return _richtung(n, infos, rnd_richtung))
	var reihe2: Array = REIHE2.map(func(n: String) -> String: return _richtung(n, infos, rnd_richtung))
	for n in reihe1:
		tiefe1 = max(tiefe1, int(infos[n]["kacheln"][1]))
	var x0 := 6
	var y0 := 6
	var tx := x0
	for n in reihe1:
		plaetze[n] = Vector2i(tx, y0 + tiefe1 - int(infos[n]["kacheln"][1]))
		tx += int(infos[n]["kacheln"][0]) + 1
	var weg := y0 + tiefe1 + 1
	tx = x0 + 2
	for n in reihe2:
		plaetze[n] = Vector2i(tx, weg + 3)
		tx += int(infos[n]["kacheln"][0]) + 2

	_berechne_wasser()
	_berechne_asphalt()
	_male_boden(boden, weg)

	for n: String in plaetze:
		welt.add_child(_haus(boden, n, infos[n], plaetze[n]))
	var zaehler := {}
	for b: Array in BASIS:
		var n: String = b[0]
		zaehler[n] = zaehler.get(n, 0) + 1
		var h: Node2D
		if infos.has(n + "_begehbar"):
			h = _begehbar(boden, n, infos, BASIS_OFF + Vector2i(b[1], b[2]))
		else:
			h = _haus(boden, n, infos[n], BASIS_OFF + Vector2i(b[1], b[2]))
		if zaehler[n] > 1:
			h.name = h.name + str(zaehler[n])
		h.add_to_group("iso_basis", true)
		if n == "laden":
			_ausbaustufe(h, infos[n], infos["laden_kaputt"], "laden_kaputt")
		welt.add_child(h)

	var weiler := _weiler(welt, boden, infos, weg)
	weiler.merge(_tankstelle(welt, boden, infos))
	_wasser_kollision(wurzel, boden)
	_verteile_deko(welt, boden, infos, plaetze, weg, weiler)

	var spieler := _figur("Spieler", "res://art/test_aufloesung/32/spieler.png")
	spieler.position = _ecke(boden, BASIS_OFF + Vector2i(8, 12))   # vor dem Auftragsbrett
	var kamera := Camera2D.new()
	kamera.name = "Kamera"
	kamera.zoom = Vector2(2, 2)
	spieler.add_child(kamera)
	welt.add_child(spieler)
	var zombie := _figur("Zombie", "res://art/test_aufloesung/32/zombie.png")
	zombie.position = _ecke(boden, Vector2i(x0 + 16, weg + 2))
	welt.add_child(zombie)

	_besitzer(wurzel, wurzel)
	return wurzel


## Obere Ecke der Kachel (Kachelkreuzung) in Pixeln
func _ecke(boden: TileMapLayer, k: Vector2i) -> Vector2:
	return boden.map_to_local(k) - Vector2(0, 16)


## Wasser-Ecken: Bach (2 Kacheln breit) und Teich
func _berechne_wasser() -> void:
	wasser.clear()
	for y in range(-1, KARTE + 2):
		var cx := bach_x(y)
		for x in range(cx, cx + 3):
			wasser[Vector2i(x, y)] = true
	for y in range(int(TEICH.y - TEICH_R - 1), int(TEICH.y + TEICH_R + 2)):
		for x in range(int(TEICH.x - TEICH_R - 2), int(TEICH.x + TEICH_R + 3)):
			var d := Vector2((x - TEICH.x) / 1.25, y - TEICH.y).length()
			if d <= TEICH_R + 0.5 * sin(x * 1.7 + y):
				wasser[Vector2i(x, y)] = true


## Asphalt-Ecken: Platz der Tankstelle mit leicht ausgefranstem Rand
func _berechne_asphalt() -> void:
	asphalt.clear()
	var rnd := RandomNumberGenerator.new()
	rnd.seed = 41
	for y in range(TANKE.y, TANKE.y + 13):
		for x in range(TANKE.x, TANKE.x + 23):
			var rand := y == TANKE.y or y == TANKE.y + 12 or x == TANKE.x or x == TANKE.x + 22
			if not rand or rnd.randf() < 0.7:
				asphalt[Vector2i(x, y)] = true


## Anzahl Wasser-Ecken einer Kachel (0..4)
func wasser_ecken(k: Vector2i) -> int:
	var n := 0
	for e in [k, k + Vector2i(1, 0), k + Vector2i(1, 1), k + Vector2i(0, 1)]:
		if wasser.has(e):
			n += 1
	return n


func _male_boden(boden: TileMapLayer, weg: int) -> void:
	var rnd := RandomNumberGenerator.new()
	rnd.seed = 11
	# Erdweg über Rasterecken, mit zufälligen Ausbuchtungen
	var erde := {}
	for x in range(-1, KARTE + 2):
		for y in [weg, weg + 1, weg + 2]:
			erde[Vector2i(x, y)] = true
		if rnd.randf() < 0.35:
			erde[Vector2i(x, weg - 1)] = true
		if rnd.randf() < 0.35:
			erde[Vector2i(x, weg + 3)] = true
	# Erdhof der Basis und ein Pfad vom Weg dorthin
	var rb := RandomNumberGenerator.new()
	rb.seed = 5
	for x in range(3, 18):
		for y in range(1, 13):
			erde[BASIS_OFF + Vector2i(x, y)] = true
		for y in [0, 13]:
			if rb.randf() < 0.5:
				erde[BASIS_OFF + Vector2i(x, y)] = true
	for y in range(weg, BASIS_OFF.y + 2):
		for x in [BASIS_OFF.x + 8, BASIS_OFF.x + 9, BASIS_OFF.x + 10]:
			erde[Vector2i(x, y)] = true
	# Erdfleck vor dem Scheunentor
	for x in range(19, 25):
		erde[Vector2i(x, weg - 1)] = true
	# Weiler: Wege vom Hauptweg zum Bauernhaus, zur Scheune und zur Kapelle, Hof dazwischen
	for x in range(39, 52):
		for y in range(weg + 3, weg + 6):
			erde[Vector2i(x, y)] = true
	for y in range(weg + 5, weg + 18):
		for x in [52, 53]:
			erde[Vector2i(x, y)] = true
	for y in range(BASIS_OFF.y + 13, TANKE.y + 1):               # Pfad vom Basistor zur Tankstelle
		for x in [BASIS_OFF.x + 8, BASIS_OFF.x + 9, BASIS_OFF.x + 10]:
			erde[Vector2i(x, y)] = true
	for y in range(weg + 5, int(TEICH.y) - 4):                 # Pfad vom Hof hinunter zum Teich
		var px := 49 + int(round(sin(y / 2.5)))
		erde[Vector2i(px, y)] = true
		erde[Vector2i(px + 1, y)] = true
	for y in KARTE:
		for x in KARTE:
			var e := [Vector2i(x, y), Vector2i(x + 1, y), Vector2i(x + 1, y + 1), Vector2i(x, y + 1)]
			var w := 0
			for j in 4:
				if wasser.has(e[j]):
					w |= 1 << j
			if w == 15:
				var v := _boden_variante(2, rnd)
				boden.set_cell(Vector2i(x, y), 0, v[0], v[1])
				continue
			if w != 0:                       # Ufer: Erd-Ecken zählen hier als Gras
				boden.set_cell(Vector2i(x, y), 2, Vector2i(w % 4, w / 4))
				continue
			var a := 0
			for j in 4:
				if asphalt.has(e[j]):
					a |= 1 << j
			if a == 15:
				var v := _boden_variante(3, rnd)
				boden.set_cell(Vector2i(x, y), 0, v[0], v[1])
				continue
			if a != 0:                       # Asphaltkante: Erd-Ecken zählen hier als Gras
				boden.set_cell(Vector2i(x, y), 3, Vector2i(a % 4, a / 4))
				continue
			var i := 0
			for j in 4:
				if erde.has(e[j]):
					i |= 1 << j
			if i == 0:
				var v := _boden_variante(0, rnd)
				boden.set_cell(Vector2i(x, y), 0, v[0], v[1])
			elif i == 15:
				var v := _boden_variante(1, rnd)
				boden.set_cell(Vector2i(x, y), 0, v[0], v[1])
			else:
				boden.set_cell(Vector2i(x, y), 1, Vector2i(i % 4, i / 4))


## Blickrichtung waehlen: gibt es eine nach Suedost gedrehte Variante (name_se, aus make_iso_houses.py
## --gedreht), nimmt sie die Haelfte der Zeit. nur_quadratisch: nur wenn sich die Grundflaeche beim Drehen
## nicht aendert (fuer feste Plaetze, an denen eine andere Groesse anecken koennte).
func _richtung(name: String, infos: Dictionary, _rnd: RandomNumberGenerator, nur_quadratisch := false) -> String:
	var se := name + "_se"
	if not infos.has(se):
		return name
	# abwechselnd statt Zufall, damit es sicher gemischt ist (ein Zaehler ueber alle Objekte)
	_richtung_zaehler += 1
	if _richtung_zaehler % 2 == 0:
		return name
	if nur_quadratisch and infos[name]["kacheln"][0] != infos[name]["kacheln"][1]:
		return name
	return se


func _haus(boden: TileMapLayer, name: String, info: Dictionary, platz: Vector2i) -> StaticBody2D:
	var k := Vector2i(int(info["kacheln"][0]), int(info["kacheln"][1]))
	var oben := _ecke(boden, platz)
	var rechts := _ecke(boden, platz + Vector2i(k.x, 0))
	var unten := _ecke(boden, platz + k)
	var links := _ecke(boden, platz + Vector2i(0, k.y))
	var mitte := (oben + unten) / 2.0
	var haus := StaticBody2D.new()
	# gedrehte Variante heisst im Baum wie das Original (Lichter, Tests usw. gehen nach dem Namen)
	haus.name = name.trim_suffix("_se").capitalize().replace(" ", "")
	if name.ends_with("_se"):
		haus.set_meta("richtung", "suedost")
	haus.position = mitte
	var deko: bool = info.get("deko", false)
	haus.add_to_group("iso_deko" if deko else "iso_haus", true)
	var bild := Sprite2D.new()
	bild.name = "Bild"
	bild.texture = load(OUT + info.get("datei", name + ".png"))
	bild.centered = false
	bild.position = oben - mitte - Vector2(float(info["ursprung"][0]), float(info["ursprung"][1]))
	haus.add_child(bild)
	if deko and not info.get("fest", true):
		return haus                                 # Gras, Blumen, Papier: man läuft einfach darüber
	var form := CollisionPolygon2D.new()
	form.name = "Grundflaeche"
	if name.begins_with("zaun") or name.begins_with("palisade") or name.begins_with("wand") \
			or name.begins_with("tuer") or name.begins_with("fenster"):
		# Zaun: schmaler Streifen entlang der Kachelmitte, über die ganze Kachel -> Stücke schliessen dicht
		var r := Vector2(16, 8) if name.ends_with("_x") else Vector2(-16, 8)
		form.polygon = PackedVector2Array([-r + Vector2(0, -4), r + Vector2(0, -4), r + Vector2(0, 4), -r + Vector2(0, 4)])
		haus.add_child(form)
		return haus
	# Kollision: Grundstück, etwas eingerückt, damit man nah heran kann (Bäume, Steine: nur der Kern)
	var ein := 0.3 if deko else 0.25
	var pts := PackedVector2Array()
	for p in [oben + Vector2(0, 16) * ein * 2, rechts + Vector2(-32, 0) * ein * 2,
			unten + Vector2(0, -16) * ein * 2, links + Vector2(32, 0) * ein * 2]:
		pts.append(p - mitte)
	form.polygon = pts
	haus.add_child(form)
	return haus


## Natur, Zäune und Müll verteilen: Zaun um die Basis, Waldrand an der Kartengrenze, Bäume, Büsche,
## Steine und Gras auf freien Wiesenkacheln, Müll bei den alten Häusern und am Weg.
func _verteile_deko(welt: Node2D, boden: TileMapLayer, infos: Dictionary, plaetze: Dictionary, weg: int,
		belegt_vorher: Dictionary = {}) -> void:
	var belegt := belegt_vorher.duplicate()
	for y in range(-1, KARTE + 1):                       # Wasser und Ufer frei halten
		for x in range(-1, KARTE + 1):
			if wasser_ecken(Vector2i(x, y)) > 0:
				belegt[Vector2i(x, y)] = true
	var sperre := func(a: Vector2i, b: Vector2i) -> void:
		for y in range(a.y, b.y):
			for x in range(a.x, b.x):
				belegt[Vector2i(x, y)] = true
	for n: String in plaetze:
		var k := Vector2i(int(infos[n]["kacheln"][0]), int(infos[n]["kacheln"][1]))
		sperre.call(plaetze[n] - Vector2i.ONE, plaetze[n] + k + Vector2i.ONE)
	sperre.call(Vector2i(0, weg - 1), Vector2i(KARTE, weg + 4))                       # Weg
	sperre.call(BASIS_OFF + Vector2i(8, -10), BASIS_OFF + Vector2i(11, 1))            # Pfad zur Basis
	sperre.call(BASIS_OFF + Vector2i(2, 0), BASIS_OFF + Vector2i(19, 14))             # Basis
	sperre.call(BASIS_OFF + Vector2i(6, 14), BASIS_OFF + Vector2i(13, 16))            # vor dem Tor

	var zaehler := {}
	var rnd_fest := RandomNumberGenerator.new()
	rnd_fest.seed = 9
	var setze := func(name: String, k: Vector2i) -> void:
		zaehler[name] = zaehler.get(name, 0) + 1
		var v := _richtung(name, infos, rnd_fest, true)
		var h := _haus(boden, v, infos[v], k)
		h.name = h.name + str(zaehler[name])
		welt.add_child(h)

	# Zaun um die Basis: hinten und links Palisade, vorne und rechts Holzzaun, Lücken für Pfad und Tor
	var x0 := BASIS_OFF.x + 2
	var x1 := BASIS_OFF.x + 18
	var y0 := BASIS_OFF.y
	var y1 := BASIS_OFF.y + 13
	var rnd := RandomNumberGenerator.new()
	rnd.seed = 21
	for x in range(x0, x1 + 1):
		var tor := x >= BASIS_OFF.x + 8 and x <= BASIS_OFF.x + 10
		if not tor:
			setze.call("palisade_x", Vector2i(x, y0))
			setze.call("zaun_kaputt_x" if rnd.randf() < 0.15 else "zaun_x", Vector2i(x, y1))
	for y in range(y0 + 1, y1):
		setze.call("palisade_y", Vector2i(x0, y))
		setze.call("zaun_kaputt_y" if rnd.randf() < 0.15 else "zaun_y", Vector2i(x1, y))
	# Spielobjekte: Tür im vorderen Tor der Basis, Bretterwand mit zwei Barrikaden-Fenstern, Pickups auf dem Weg
	for i in 3:
		var t := _haus(boden, "tuer_x", infos["tuer_x"], BASIS_OFF + Vector2i(8 + i, 13))
		t.name = "Tor%d" % (i + 1)
		_tuer(t, infos["tuer_x"], infos["tuer_offen_x"], "tuer_offen_x", 250)
		welt.add_child(t)
	var w0 := Vector2i(22, weg + 5)
	var reihe := ["wand_x", "fenster", "fenster", "wand_x", "wand_x"]
	for i in reihe.size():
		var k := w0 + Vector2i(i, 0)
		if reihe[i] == "fenster":
			var b := _haus(boden, "fenster_x_5", infos["fenster_x_5"], k)
			b.name = "Barrikade%d" % i
			_barrikade(b, infos, "x", 2)
			welt.add_child(b)
		else:
			setze.call(reihe[i], k)
	setze.call("wand_y", w0 + Vector2i(-1, 1))
	sperre.call(w0 - Vector2i(2, 1), w0 + Vector2i(6, 3))
	var pickups := ["pickup_munition", "pickup_sofort_kill", "pickup_doppelte_punkte", "pickup_bombe", "pickup_funkteil"]
	for i in pickups.size():
		var p := _haus(boden, pickups[i], infos[pickups[i]], Vector2i(12 + i * 3, weg + 1))
		p.name = "Pickup_" + pickups[i].trim_prefix("pickup_")
		var sch := Sprite2D.new()
		sch.name = "Schatten"
		sch.texture = load(OUT + "spiel/schatten_pickup.png")
		h_schatten(sch)
		p.add_child(sch)
		p.move_child(sch, 0)
		p.add_to_group("iso_pickup", true)
		p.set_meta("art", pickups[i].trim_prefix("pickup_"))
		welt.add_child(p)

	# Lagerkram nach Plan, danach für die Natur sperren
	for b: Array in BASIS_DEKO:
		var k: Vector2i = BASIS_OFF + Vector2i(b[1], b[2])
		var g := Vector2i(int(infos[b[0]]["kacheln"][0]), int(infos[b[0]]["kacheln"][1]))
		setze.call(b[0], k)
		sperre.call(k - Vector2i.ONE, k + g + Vector2i.ONE)
	setze.call("sandsaecke", BASIS_OFF + Vector2i(6, 14))
	setze.call("sandsaecke", BASIS_OFF + Vector2i(11, 14))
	setze.call("wegweiser", BASIS_OFF + Vector2i(11, -1))

	# Müll und Wracks an festen Stellen bei den alten Häusern und am Weg
	var muell := [["autowrack", Vector2i(27, weg + 4)], ["schrotthaufen", Vector2i(16, weg + 9)],
		["muellsaecke", Vector2i(5, weg + 4)], ["reifenstapel", Vector2i(27, weg - 2)],
		["rostfass", Vector2i(4, weg - 2)], ["rostfass_liegend", Vector2i(17, weg + 4)],
		["kaputte_kiste", Vector2i(13, weg + 5)], ["papiermuell", Vector2i(11, weg + 4)],
		["papiermuell", Vector2i(24, weg + 4)], ["muellsaecke", Vector2i(36, weg - 2)],
		["militaerlaster", Vector2i(1, weg + 6)],
		# weitere Häuser: heile im Norden/Osten, verfallene im verwilderten Osten und Süden
		["wohnhaus", Vector2i(38, 3)], ["werkstatt", Vector2i(54, 2)], ["haus_klein", Vector2i(55, weg + 14)],
		["haus_verfallen", Vector2i(37, 34)], ["scheune_verfallen", Vector2i(54, 30)],
		["huette_schief", Vector2i(31, 54)]]
	for m: Array in muell:
		m[0] = _richtung(m[0], infos, rnd)               # Wracks und Häuser mal nach SW, mal nach SO
		# Wunschplatz; ist er belegt, den nächsten freien Platz in der Nähe nehmen
		var g := Vector2i(int(infos[m[0]]["kacheln"][0]), int(infos[m[0]]["kacheln"][1]))
		for r in range(0, 9):
			var gefunden := false
			for dy in range(-r, r + 1):
				for dx in range(-r, r + 1):
					var k: Vector2i = m[1] + Vector2i(dx, dy)
					var frei := true
					for yy in range(k.y, k.y + g.y):
						for xx in range(k.x, k.x + g.x):
							frei = frei and not belegt.has(Vector2i(xx, yy))
					if frei and not gefunden:
						setze.call(m[0], k)
						sperre.call(k - Vector2i.ONE, k + g + Vector2i.ONE)
						gefunden = true
			if gefunden:
				break

	# Hecke entlang des Wegs im Osten
	for x in range(52, KARTE - 1):
		var k := Vector2i(x, weg - 2)
		if not belegt.has(k):
			setze.call("hecke_x", k)
			belegt[k] = true

	# Natur: am Kartenrand dichter Wald, sonst locker verteilt. Bäume halten Abstand zueinander.
	var baeume := ["kiefer", "kiefer", "kiefer_klein", "laubbaum", "laubbaum_herbst", "laubbaum", "birke", "birke_klein", "baum_kahl"]
	var klein := ["busch", "busch_gross", "busch_klein", "busch_herbst", "busch_herbst_gross", "busch_beeren",
		"farn", "farn", "fels", "fels_gross", "baumstumpf", "totholz"]
	var bodendeko := ["grasbueschel", "grasbueschel", "hohes_gras", "hohes_gras", "trockenes_gras", "unkraut",
		"grasflecken", "grasflecken", "wildblumen", "blumen", "blumen_rot"]
	for y in KARTE:
		for x in KARTE:
			var k := Vector2i(x, y)
			if belegt.has(k):
				continue
			var rand := mini(mini(x, y), mini(KARTE - 1 - x, KARTE - 1 - y))
			var p := rnd.randf()
			var baum_chance := 0.34 if rand < 3 else (0.12 if rand < 6 else 0.04)
			if p < baum_chance:
				setze.call(baeume[rnd.randi() % baeume.size()], k)
				sperre.call(k - Vector2i.ONE, k + Vector2i(2, 2))
			elif p < baum_chance + 0.07:
				var n: String = klein[rnd.randi() % klein.size()]
				var g := Vector2i(int(infos[n]["kacheln"][0]), int(infos[n]["kacheln"][1]))
				var frei := true
				for yy in range(k.y, k.y + g.y):
					for xx in range(k.x, k.x + g.x):
						frei = frei and not belegt.has(Vector2i(xx, yy))
				if frei:
					setze.call(n, k)
					sperre.call(k, k + g)
			elif p < baum_chance + 0.22:
				setze.call(bodendeko[rnd.randi() % bodendeko.size()], k)
				belegt[k] = true


## Weiler östlich vom Bach, Felsgrat im Norden, Brücke, Teich mit Steg und Boot, Felder mit Mauern.
## Gibt die belegten Kacheln zurück, damit die Natur-Verteilung dort nichts hinstellt.
func _weiler(welt: Node2D, boden: TileMapLayer, infos: Dictionary, weg: int) -> Dictionary:
	var belegt := {}
	var zaehler := {}
	var groesse := func(n: String) -> Vector2i:
		return Vector2i(int(infos[n]["kacheln"][0]), int(infos[n]["kacheln"][1]))
	var rnd_fest := RandomNumberGenerator.new()
	rnd_fest.seed = 13
	var setze := func(n: String, k: Vector2i, rand: int = 1) -> void:
		zaehler[n] = zaehler.get(n, 0) + 1
		var v := _richtung(n, infos, rnd_fest, true)
		var h := _haus(boden, v, infos[v], k)
		if zaehler[n] > 1:
			h.name = h.name + str(zaehler[n])
		if not infos[n].get("deko", false):
			h.add_to_group("iso_weiler", true)
		welt.add_child(h)
		var g: Vector2i = groesse.call(n)
		for y in range(k.y - rand, k.y + g.y + rand):
			for x in range(k.x - rand, k.x + g.x + rand):
				belegt[Vector2i(x, y)] = true
	var rnd := RandomNumberGenerator.new()
	rnd.seed = 77

	# Brücke über den Bach, wo der Weg ihn kreuzt
	var bx := bach_x(weg + 1) - 1
	setze.call("bruecke", Vector2i(bx, weg), 0)
	for y in range(weg, weg + 4):
		for x in range(bx, bx + 4):
			unter_bruecke[Vector2i(x, y)] = true
	setze.call("wegkreuz", Vector2i(bx + 5, weg - 2))

	# Häuser des Weilers
	setze.call("bauernhaus", Vector2i(39, weg + 6))
	setze.call("huehnerstall", Vector2i(37, weg + 7))
	setze.call("scheune_holz", Vector2i(44, weg - 6))
	setze.call("kapelle", Vector2i(54, weg + 6))
	setze.call("jagdhuette", Vector2i(52, int(TEICH.y) + 3))
	setze.call("holzhaufen", Vector2i(56, int(TEICH.y) + 3))

	# Felder mit Trockenmauer, Vogelscheuche, Bienen
	var f0 := Vector2i(38, weg + 14)
	for fy in 3:
		for fx in 3:
			setze.call("gemuesebeet", f0 + Vector2i(fx * 3, fy * 2 + 1), 0)
	for x in range(f0.x - 1, f0.x + 10):
		if x != f0.x + 4:
			setze.call("feldmauer_x", Vector2i(x, f0.y), 0)
		setze.call("feldmauer_x", Vector2i(x, f0.y + 8), 0)
	for y in range(f0.y + 1, f0.y + 8):
		setze.call("feldmauer_y", Vector2i(f0.x - 1, y), 0)
		setze.call("feldmauer_y", Vector2i(f0.x + 9, y), 0)
	setze.call("vogelscheuche", f0 + Vector2i(4, 4), 0)
	setze.call("bienenstoecke", f0 + Vector2i(11, 2))
	setze.call("heuballen", Vector2i(52, weg - 4))

	# Teich: Steg, Boot, Schilf am Ufer, Seerosen
	var tc := Vector2i(int(TEICH.x), int(TEICH.y))
	setze.call("steg", tc + Vector2i(-7, 0), 0)
	setze.call("ruderboot", tc + Vector2i(-4, 1), 0)
	for i in 14:
		var a := rnd.randf() * TAU
		var k := Vector2i(int(TEICH.x + cos(a) * (TEICH_R + 0.6) * 1.25), int(TEICH.y + sin(a) * (TEICH_R + 0.6)))
		if not belegt.has(k):
			setze.call("schilf", k, 0)
	for i in 5:
		var k := tc + Vector2i(rnd.randi_range(-3, 3), rnd.randi_range(-3, 2))
		if not belegt.has(k) and wasser_ecken(k) == 4:
			setze.call("seerosen", k, 0)
	# Schilf und Steine am Bach
	for y in range(0, KARTE, 3):
		if abs(y - weg - 1) < 4:
			continue
		var k := Vector2i(bach_x(y) - 1 + (y % 2) * 3, y)
		if not belegt.has(k):
			setze.call("schilf" if rnd.randf() < 0.7 else "steinhaufen", k, 0)

	# Felsgrat im Norden (hinter dem alten Dorf), mit Lücke wo der Bach herauskommt
	var x := 0
	while x < KARTE - 1:
		if abs(x - bach_x(1)) > 2:
			setze.call("felswand_x", Vector2i(x, 1), 0)
			if rnd.randf() < 0.3:
				setze.call("felsbrocken", Vector2i(x, 3), 0)
		x += 2
	for y in range(3, weg - 2, 2):
		setze.call("felswand_y", Vector2i(0, y), 0)
	return belegt


## Tankstelle südlich der Basis: Shop, Dach über zwei Zapfsäulen, Preismast, Telefonzelle, Container,
## Kanister, zwei Autowracks, Parklinien; daneben eine Reihe der interaktiven Objekte zum Anschauen.
func _tankstelle(welt: Node2D, boden: TileMapLayer, infos: Dictionary) -> Dictionary:
	var belegt := {}
	var zaehler := {}
	var setze := func(n: String, k: Vector2i) -> Node2D:
		zaehler[n] = zaehler.get(n, 0) + 1
		var h := _haus(boden, n, infos[n], k)
		if zaehler[n] > 1:
			h.name = h.name + str(zaehler[n])
		h.add_to_group("iso_tankstelle", true)
		welt.add_child(h)
		return h
	var t := TANKE
	setze.call("tankstelle_shop", t + Vector2i(2, 1))
	var dach: Node2D = setze.call("tankstelle_dach", t + Vector2i(10, 3))
	dach.z_index = 5                                   # Dach liegt immer über den Figuren
	setze.call("zapfsaeule", t + Vector2i(10, 3))
	setze.call("zapfsaeule", t + Vector2i(10, 4))
	setze.call("preisschild", t + Vector2i(20, 1))
	setze.call("telefonzelle", t + Vector2i(7, 1))
	setze.call("muellcontainer", t + Vector2i(1, 5))
	setze.call("kanister", t + Vector2i(14, 3))
	setze.call("limousine", t + Vector2i(2, 6))
	setze.call("lieferwagen", t + Vector2i(16, 6))
	setze.call("polizeiauto", t + Vector2i(15, 1))
	for x in [8, 10, 12]:
		setze.call("parklinie_y", t + Vector2i(x, 9))
	for x in range(1, 22):
		if x % 2 == 0:
			setze.call("strich_x", t + Vector2i(x, 12))
	# Interaktive Objekte nebeneinander (zum Anschauen)
	var r := t + Vector2i(1, 10)
	setze.call("mysterybox", r)
	setze.call("upgrade_werkbank", r + Vector2i(3, 0))
	setze.call("stromschalter_aus", r + Vector2i(6, 0))
	setze.call("stromschalter_an", r + Vector2i(7, 0))
	setze.call("jukebox_iso", r + Vector2i(9, 0))
	setze.call("wand_x", r + Vector2i(11, 0))
	setze.call("wandkauf_x", r + Vector2i(12, 0))
	setze.call("wand_x", r + Vector2i(14, 0))
	for y in range(t.y - 1, t.y + 15):
		for x in range(t.x - 1, t.x + 24):
			belegt[Vector2i(x, y)] = true
	return belegt


## Wasser ist ein Hindernis: eine Raute pro Kachel mit mindestens 3 Wasser-Ecken (nicht unter der Brücke)
func _wasser_kollision(wurzel: Node2D, boden: TileMapLayer) -> void:
	var body := StaticBody2D.new()
	body.name = "Wasser"
	wurzel.add_child(body)
	for y in range(-1, KARTE + 1):
		for x in range(-1, KARTE + 1):
			var k := Vector2i(x, y)
			if wasser_ecken(k) < 3 or unter_bruecke.has(k):
				continue
			var m := boden.map_to_local(k)
			var form := CollisionPolygon2D.new()
			form.polygon = PackedVector2Array([m + Vector2(0, -16), m + Vector2(32, 0), m + Vector2(0, 16), m + Vector2(-32, 0)])
			body.add_child(form)


## Begehbares Haus: vier Bild-Ebenen (innen, vorne, vorne_tief, dach) als eigene, einzeln sortierte Knoten,
## Kollision nur an den Wänden (Lücke an der Tür). iso_test.gd blendet beim Betreten Dach und Vorderwände um.
func _begehbar(boden: TileMapLayer, name: String, infos: Dictionary, platz: Vector2i) -> Node2D:
	var b: Dictionary = infos[name + "_begehbar"]
	var k := Vector2i(int(b["kacheln"][0]), int(b["kacheln"][1]))
	var haus := Node2D.new()
	haus.name = name.capitalize().replace(" ", "")
	haus.y_sort_enabled = true
	haus.position = _ecke(boden, platz)
	haus.add_to_group("iso_haus", true)
	haus.add_to_group("iso_begehbar", true)
	# Anteil (fx, fy) des Grundstücks -> Pixel relativ zur oberen Grundstücksecke
	var punkt := func(fx: float, fy: float) -> Vector2:
		return Vector2(fx * k.x * 32.0 - fy * k.y * 32.0, fx * k.x * 16.0 + fy * k.y * 16.0)
	var r: Array = b["raum"]
	var hinten: Vector2 = punkt.call(r[0], r[1])
	var vorn: Vector2 = punkt.call(r[2], r[3])
	for e: String in b["ebenen"]:
		var info: Dictionary = infos[name + "_" + e]
		var knoten := Node2D.new()
		knoten.name = e.capitalize().replace(" ", "")
		# Sortierung: Innenraum an der Rückwand (Figuren drinnen stehen davor), Vorderwände/Dach an der Vorderkante
		knoten.position = hinten + Vector2(0, 2) if e == "innen" else vorn - Vector2(0, 1)
		var s := Sprite2D.new()
		s.name = "Bild"
		s.texture = load(OUT + info["datei"])
		s.centered = false
		s.position = -knoten.position - Vector2(float(info["ursprung"][0]), float(info["ursprung"][1]))
		knoten.add_child(s)
		if e == "vorne_tief":
			knoten.modulate.a = 0.0
		haus.add_child(knoten)
	# Wände als schmale Streifen (Anteile), vorne mit Lücke für die Tür
	var dx := 1.6 * 1.4 / (k.x * 16.0)
	var dy := 1.6 * 1.4 / (k.y * 16.0)
	var tuer: Array = b["tuer"]
	var streifen := [[r[0], r[1], r[2], r[1] + dy], [r[0], r[1], r[0] + dx, r[3]], [r[2] - dx, r[1], r[2], r[3]],
		[r[0], r[3] - dy, tuer[0], r[3]], [tuer[1], r[3] - dy, r[2], r[3]]]
	var body := StaticBody2D.new()
	body.name = "Waende"
	haus.add_child(body)
	for q: Array in streifen:
		var form := CollisionPolygon2D.new()
		form.polygon = PackedVector2Array([punkt.call(q[0], q[1]), punkt.call(q[2], q[1]), punkt.call(q[2], q[3]),
			punkt.call(q[0], q[3])])
		body.add_child(form)
	# Innenraum (für "bin ich drinnen?"), etwas eingerückt
	var innen := PackedVector2Array()
	for q in [[r[0] + dx, r[1] + dy], [r[2] - dx, r[1] + dy], [r[2] - dx, r[3] - dy], [r[0] + dx, r[3] - dy]]:
		innen.append(haus.position + punkt.call(q[0], q[1]))
	haus.set_meta("raum", innen)
	return haus


## Pickup-Schatten: kleines Oval genau auf dem Fusspunkt
func h_schatten(s: Sprite2D) -> void:
	s.centered = true
	s.position = Vector2(0, 0)


## Kaufbare Tür: zweites Bild "BildOffen" (aufgeschwungen), Preis als Meta; iso_test.gd öffnet sie
func _tuer(t: StaticBody2D, info: Dictionary, info_offen: Dictionary, name_offen: String, preis: int) -> void:
	var bild: Sprite2D = t.get_node("Bild")
	var ecke_oben := bild.position + Vector2(float(info["ursprung"][0]), float(info["ursprung"][1]))
	var o := Sprite2D.new()
	o.name = "BildOffen"
	o.texture = load(OUT + "spiel/" + name_offen + ".png")
	o.centered = false
	o.position = ecke_oben - Vector2(float(info_offen["ursprung"][0]), float(info_offen["ursprung"][1]))
	o.visible = false
	t.add_child(o)
	t.set_meta("preis", preis)
	t.set_meta("offen", false)
	t.add_to_group("iso_tuer", true)


## Barrikade: ein Bild pro Bretterzahl (Stufe0..Stufe5), nur das aktuelle ist sichtbar
func _barrikade(b: StaticBody2D, infos: Dictionary, achse: String, bretter: int) -> void:
	var bild: Sprite2D = b.get_node("Bild")
	var i5: Dictionary = infos["fenster_%s_5" % achse]
	var ecke_oben := bild.position + Vector2(float(i5["ursprung"][0]), float(i5["ursprung"][1]))
	bild.visible = false
	for n in 6:
		var info: Dictionary = infos["fenster_%s_%d" % [achse, n]]
		var s := Sprite2D.new()
		s.name = "Stufe%d" % n
		s.texture = load(OUT + info["datei"])
		s.centered = false
		s.position = ecke_oben - Vector2(float(info["ursprung"][0]), float(info["ursprung"][1]))
		s.visible = n == bretter
		b.add_child(s)
	b.set_meta("bretter", bretter)
	b.add_to_group("iso_barrikade", true)


## Gebäude mit Ausbaustufe: startet als Ruine (BildKaputt), "Bild" ist die ausgebaute Version.
## Beide Bilder haben dasselbe Grundstück; iso_test.gd schaltet beim Ausbauen um.
func _ausbaustufe(h: StaticBody2D, info: Dictionary, info_kaputt: Dictionary, name_kaputt: String) -> void:
	var bild: Sprite2D = h.get_node("Bild")
	var ecke_oben := bild.position + Vector2(float(info["ursprung"][0]), float(info["ursprung"][1]))
	var k := Sprite2D.new()
	k.name = "BildKaputt"
	k.texture = load(OUT + name_kaputt + ".png")
	k.centered = false
	k.position = ecke_oben - Vector2(float(info_kaputt["ursprung"][0]), float(info_kaputt["ursprung"][1]))
	h.add_child(k)
	bild.visible = false
	h.set_meta("stufe", 0)
	h.add_to_group("iso_ausbau", true)


func _figur(name: String, pfad: String) -> CharacterBody2D:
	var k := CharacterBody2D.new()
	k.name = name
	k.motion_mode = CharacterBody2D.MOTION_MODE_FLOATING
	var s := Sprite2D.new()
	s.name = "Bild"
	s.texture = load(pfad)
	s.centered = false
	s.offset = Vector2(-s.texture.get_width() / 2.0, -s.texture.get_height())
	k.add_child(s)
	var c := CollisionShape2D.new()
	c.name = "Fuesse"
	var r := RectangleShape2D.new()
	r.size = Vector2(12, 6)
	c.shape = r
	k.add_child(c)
	return k


func _besitzer(n: Node, wurzel: Node) -> void:
	for c in n.get_children():
		c.owner = wurzel
		_besitzer(c, wurzel)
