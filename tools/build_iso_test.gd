extends SceneTree
## Baut das isometrische Testgelände neu (TileSet + Szene).
##
##   python3 tools/make_iso_houses.py
##   /Applications/Godot.app/Contents/MacOS/Godot --headless --path . --import
##   /Applications/Godot.app/Contents/MacOS/Godot --headless --path . --script tools/build_iso_test.gd
##
## Ergebnis:
## - art/haeuser_iso/boden_iso.tres   TileSet: isometrisch, 64x32, Raute "Diamond Down"
##     Quelle 0 = boden.png (4x Gras, 2x Erde), Quelle 1 = boden_uebergang.png (14 Übergänge)
##     Terrain-Set 0 "Ecken abgleichen": 0 Gras, 1 Erde -> im Editor mit dem Terrain-Pinsel malen
## - scenes/test/iso_test.tscn        Boden bemalt (Wiese, Erdweg), 5 Häuser, Spieler, Zombie

const OUT := "res://art/haeuser_iso/"
const SZENE := "res://scenes/test/iso_test.tscn"
const KARTE := 44                        # Kacheln pro Seite
const ECKEN := [TileSet.CELL_NEIGHBOR_TOP_CORNER, TileSet.CELL_NEIGHBOR_RIGHT_CORNER,
	TileSet.CELL_NEIGHBOR_BOTTOM_CORNER, TileSet.CELL_NEIGHBOR_LEFT_CORNER]
const REIHE1 := ["holzhuette", "backsteinhaus", "scheune"]
const REIHE2 := ["vorstadthaus", "ruine"]


var fertig := false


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

	var boden := TileSetAtlasSource.new()
	boden.texture = load(OUT + "boden.png")
	boden.texture_region_size = Vector2i(64, 32)
	for i in 6:
		boden.create_tile(Vector2i(i, 0))
		var erde := 1 if i >= 4 else 0
		_terrain(boden.get_tile_data(Vector2i(i, 0), 0), [erde, erde, erde, erde])
	ts.add_source(boden, 0)

	var ueb := TileSetAtlasSource.new()
	ueb.texture = load(OUT + "boden_uebergang.png")
	ueb.texture_region_size = Vector2i(64, 32)
	for i in range(1, 15):              # 0 = nur Gras, 15 = nur Erde: die kommen aus boden.png
		var k := Vector2i(i % 4, i / 4)
		ueb.create_tile(k)
		_terrain(ueb.get_tile_data(k, 0), [i & 1, (i >> 1) & 1, (i >> 2) & 1, (i >> 3) & 1])
	ts.add_source(ueb, 1)
	return ts


## Ecken in der Reihenfolge oben, rechts, unten, links (1 = Erde)
func _terrain(td: TileData, ecken: Array) -> void:
	td.terrain_set = 0
	var summe := 0
	for i in 4:
		td.set_terrain_peering_bit(ECKEN[i], ecken[i])
		summe += ecken[i]
	td.terrain = 1 if summe >= 2 else 0


func baue_szene(ts: TileSet) -> Node2D:
	var wurzel := Node2D.new()
	wurzel.name = "IsoTest"
	wurzel.set_script(load("res://scripts/iso_test.gd"))

	var boden := TileMapLayer.new()
	boden.name = "Boden"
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
	for n in REIHE1:
		tiefe1 = max(tiefe1, int(infos[n]["kacheln"][1]))
	var x0 := 6
	var y0 := 6
	var tx := x0
	for n in REIHE1:
		plaetze[n] = Vector2i(tx, y0 + tiefe1 - int(infos[n]["kacheln"][1]))
		tx += int(infos[n]["kacheln"][0]) + 1
	var weg := y0 + tiefe1 + 1
	tx = x0 + 2
	for n in REIHE2:
		plaetze[n] = Vector2i(tx, weg + 3)
		tx += int(infos[n]["kacheln"][0]) + 2

	_male_boden(boden, weg)

	for n: String in plaetze:
		welt.add_child(_haus(boden, n, infos[n], plaetze[n]))

	var spieler := _figur("Spieler", "res://art/test_aufloesung/32/spieler.png")
	spieler.position = _ecke(boden, Vector2i(x0 + 4, weg + 1))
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
	# Erdfleck vor dem Scheunentor
	for x in range(19, 25):
		erde[Vector2i(x, weg - 1)] = true
	for y in KARTE:
		for x in KARTE:
			var e := [Vector2i(x, y), Vector2i(x + 1, y), Vector2i(x + 1, y + 1), Vector2i(x, y + 1)]
			var i := 0
			for j in 4:
				if erde.has(e[j]):
					i |= 1 << j
			if i == 0:
				boden.set_cell(Vector2i(x, y), 0, Vector2i(rnd.randi_range(0, 3), 0))
			elif i == 15:
				boden.set_cell(Vector2i(x, y), 0, Vector2i(rnd.randi_range(4, 5), 0))
			else:
				boden.set_cell(Vector2i(x, y), 1, Vector2i(i % 4, i / 4))


func _haus(boden: TileMapLayer, name: String, info: Dictionary, platz: Vector2i) -> StaticBody2D:
	var k := Vector2i(int(info["kacheln"][0]), int(info["kacheln"][1]))
	var oben := _ecke(boden, platz)
	var rechts := _ecke(boden, platz + Vector2i(k.x, 0))
	var unten := _ecke(boden, platz + k)
	var links := _ecke(boden, platz + Vector2i(0, k.y))
	var mitte := (oben + unten) / 2.0
	var haus := StaticBody2D.new()
	haus.name = name.capitalize().replace(" ", "")
	haus.position = mitte
	haus.add_to_group("iso_haus", true)
	var bild := Sprite2D.new()
	bild.name = "Bild"
	bild.texture = load(OUT + name + ".png")
	bild.centered = false
	bild.position = oben - mitte - Vector2(float(info["ursprung"][0]), float(info["ursprung"][1]))
	haus.add_child(bild)
	# Kollision: Grundstück, etwas eingerückt (ein Viertel Kachel), damit man nah heran kann
	var form := CollisionPolygon2D.new()
	form.name = "Grundflaeche"
	var ein := 0.25
	var pts := PackedVector2Array()
	for p in [oben + Vector2(0, 16) * ein * 2, rechts + Vector2(-32, 0) * ein * 2,
			unten + Vector2(0, -16) * ein * 2, links + Vector2(32, 0) * ein * 2]:
		pts.append(p - mitte)
	form.polygon = pts
	haus.add_child(form)
	return haus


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
