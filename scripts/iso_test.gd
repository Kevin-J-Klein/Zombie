class_name IsoTest
extends Node2D
## Testgelände für die isometrische Grafik: Bodenkacheln 64x32 (Gras, Erde, Übergänge) und die
## Häuser aus tools/make_iso_houses.py. Nur zum Anschauen: herumlaufen (Häuser blockieren),
## G = Kachelraster, E = Gebäude ausbauen (der Laden steht anfangs als Ruine da), Esc = zurück ins Dorf.
## Nur in der Entwicklungsversion im Navi (HubData).
##
## Die Szene wird von tools/build_iso_test.gd gebaut (Boden bemalt, Häuser platziert). Im Editor kann
## man auf "Boden" mit dem Terrain-Werkzeug weiter malen: Terrain-Set 0, Gras / Erde, Ecken-Abgleich.
## Sortierung: "Welt" hat Y-Sort. Jedes Haus steht mit seinem Ursprung auf der Linie zwischen linker
## und rechter Grundstücksecke - was davor steht (Fassade), wird über die Figur gezeichnet, sonst darunter.

const WALK_SPEED := 120.0        # px pro Sekunde
const SPRINT := 1.6
const ZOMBIE_SPEED := 45.0
const AUSBAU_RADIUS := 120.0     # so nah (px) muss man an einem Gebäude mit Ausbaustufe stehen
const NAH := 40.0                # Reichweite für Tür und Barrikade (px)
const MAX_BRETTER := 5
const PICKUP_NAMEN := {"munition": "Max. Munition", "sofort_kill": "Sofort-Kill", "doppelte_punkte": "Doppelte Punkte",
	"bombe": "Bombe", "funkteil": "Funkteil"}

@onready var boden: TileMapLayer = $Boden
@onready var spieler: CharacterBody2D = $Welt/Spieler
@onready var zombie: CharacterBody2D = $Welt/Zombie
@onready var kamera: Camera2D = $Welt/Spieler/Kamera

var show_grid := false
var t := 0.0
var hinweis: Label
var meldung: Label
var meldung_t := 0.0
var punkte := 1000
var reparatur_t := 0.0
var reiss_t := 0.0
var blick := 0          # Zeile im Figuren-Sheet: 0 SO, 1 SW, 2 NO, 3 NW
var lauf_t := 0.0


func _ready() -> void:
	var ui := CanvasLayer.new()
	add_child(ui)
	var info := Label.new()
	info.position = Vector2(16, 12)
	info.add_theme_font_size_override("font_size", 18)
	info.add_theme_color_override("font_color", G.UI_TEXT)
	info.add_theme_constant_override("outline_size", 6)
	info.add_theme_color_override("font_outline_color", Color("#18141c"))
	var titel: String = HubData.DESTINATIONS.get(Save.current_dest, {}).get("name", "Iso-Testgelände")
	info.text = titel + " – Kacheln 64 × 32 px  ·  Zoom ×%s\nG  Kachelraster   ·   E  ausbauen / Tür öffnen / Barrikade reparieren (halten)   ·   Esc  zurück ins Dorf" % \
		str(kamera.zoom.x).replace(".", ",")
	ui.add_child(info)
	hinweis = Label.new()
	hinweis.add_theme_font_size_override("font_size", 22)
	hinweis.add_theme_color_override("font_color", G.UI_TEXT)
	hinweis.add_theme_constant_override("outline_size", 8)
	hinweis.add_theme_color_override("font_outline_color", Color("#18141c"))
	hinweis.anchor_left = 0.5
	hinweis.anchor_right = 0.5
	hinweis.anchor_top = 1.0
	hinweis.anchor_bottom = 1.0
	hinweis.offset_left = -200
	hinweis.offset_right = 200
	hinweis.offset_top = -70
	hinweis.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hinweis.visible = false
	ui.add_child(hinweis)
	meldung = hinweis.duplicate()
	meldung.offset_top = -110
	meldung.offset_bottom = -80
	ui.add_child(meldung)


func haeuser() -> Array[Node]:
	return get_tree().get_nodes_in_group("iso_haus")


## Nächstes Gebäude mit Ausbaustufe 0 in Reichweite des Spielers (oder null)
func ausbau_in_reichweite() -> Node2D:
	var best: Node2D = null
	var best_d := AUSBAU_RADIUS
	for n: Node2D in get_tree().get_nodes_in_group("iso_ausbau"):
		var d := n.position.distance_to(spieler.position)
		if n.get_meta("stufe", 0) == 0 and d < best_d:
			best = n
			best_d = d
	return best


## Nächstes Objekt der Gruppe in Reichweite (bedingung prüft z.B. "noch zu")
func naechstes(gruppe: String, radius: float, bedingung: Callable) -> Node2D:
	var best: Node2D = null
	var best_d := radius
	for n: Node2D in get_tree().get_nodes_in_group(gruppe):
		var d := n.position.distance_to(spieler.position)
		if d < best_d and bedingung.call(n):
			best = n
			best_d = d
	return best


func tuer_in_reichweite() -> Node2D:
	return naechstes("iso_tuer", NAH, func(n: Node2D) -> bool: return not n.get_meta("offen", false))


func barrikade_in_reichweite() -> Node2D:
	return naechstes("iso_barrikade", NAH, func(n: Node2D) -> bool: return n.get_meta("bretter", 0) < MAX_BRETTER)


## Tür kaufen: Bild auf "offen", Kollision weg. Benachbarte Torstücke gehen mit auf.
func tuer_oeffnen(t: Node2D) -> bool:
	var preis: int = t.get_meta("preis", 0)
	if punkte < preis:
		melde("Zu wenig Punkte (%d nötig)" % preis)
		return false
	punkte -= preis
	for n: Node2D in get_tree().get_nodes_in_group("iso_tuer"):
		if n == t or (n.position.distance_to(t.position) < 110 and n.get_meta("preis", 0) == preis):
			n.set_meta("offen", true)
			n.get_node("Bild").visible = false
			n.get_node("BildOffen").visible = true
			n.get_node("Grundflaeche").set_deferred("disabled", true)
	melde("Tor geöffnet  (-%d Punkte)" % preis)
	return true


## Barrikade: Bretterzahl setzen und das passende Bild zeigen
func setze_bretter(b: Node2D, n: int) -> void:
	n = clampi(n, 0, MAX_BRETTER)
	b.set_meta("bretter", n)
	for i in MAX_BRETTER + 1:
		b.get_node("Stufe%d" % i).visible = i == n


func melde(text: String) -> void:
	meldung.text = text
	meldung.visible = true
	meldung_t = 2.0


## Ruine -> ausgebautes Gebäude: Bild umschalten, kurz aufblitzen
func ausbauen(n: Node2D) -> void:
	if n.get_meta("stufe", 0) != 0:
		return
	n.set_meta("stufe", 1)
	n.get_node("BildKaputt").visible = false
	var bild: Sprite2D = n.get_node("Bild")
	bild.visible = true
	bild.modulate = Color(1.8, 1.6, 1.2)
	create_tween().tween_property(bild, "modulate", Color.WHITE, 0.6)


func _unhandled_input(event: InputEvent) -> void:
	if Fade.busy:
		return
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_G:
		show_grid = not show_grid
		queue_redraw()
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_E:
		var tuer := tuer_in_reichweite()
		if tuer:
			tuer_oeffnen(tuer)
		else:
			var n := ausbau_in_reichweite()
			if n:
				ausbauen(n)
	if event.is_action_pressed("pause"):
		Fade.to_village()


func _physics_process(delta: float) -> void:
	t += delta
	var dir := Input.get_vector("move_left", "move_right", "move_up", "move_down") if not Fade.busy else Vector2.ZERO
	# Auf dem 2:1-Raster wirkt senkrechtes Laufen gleich schnell, wenn y halbiert wird
	var speed := WALK_SPEED * (SPRINT if Input.is_action_pressed("sprint") else 1.0)
	spieler.velocity = Vector2(dir.x, dir.y * 0.5) * speed
	spieler.move_and_slide()
	var zu := spieler.position - zombie.position
	zombie.velocity = zu.normalized() * ZOMBIE_SPEED if zu.length() > 20.0 else Vector2.ZERO
	zombie.move_and_slide()
	_spielobjekte(delta)
	var n := ausbau_in_reichweite()
	var tuer := tuer_in_reichweite()
	var barr := barrikade_in_reichweite()
	hinweis.visible = n != null or tuer != null or barr != null
	if tuer:
		hinweis.text = "E  Tor öffnen  –  %d Punkte   (du hast %d)" % [tuer.get_meta("preis", 0), punkte]
	elif barr:
		hinweis.text = "E halten  Barrikade reparieren  (%d/%d)" % [barr.get_meta("bretter", 0), MAX_BRETTER]
	elif n:
		hinweis.text = "E  %s wieder aufbauen" % String(n.name)
	_richtung(spieler, dir, delta)
	_wippen(spieler, dir != Vector2.ZERO)
	_wippen(zombie, zombie.velocity != Vector2.ZERO)


## Pickups schweben und werden beim Drüberlaufen eingesammelt; Barrikaden: E halten repariert,
## der Zombie reisst Bretter ab, wenn er davorsteht.
func _spielobjekte(delta: float) -> void:
	for p: Node2D in get_tree().get_nodes_in_group("iso_pickup"):
		var b: Sprite2D = p.get_node("Bild")
		if not p.has_meta("bild_y"):
			p.set_meta("bild_y", b.position.y)
		b.position.y = p.get_meta("bild_y") - 4.0 + sin(t * 4.0 + p.position.x) * 2.0
		if p.position.distance_to(spieler.position) < 16.0:
			einsammeln(p)
	var barr := barrikade_in_reichweite()
	if barr and Input.is_key_pressed(KEY_E):
		reparatur_t += delta
		if reparatur_t >= 0.6:
			reparatur_t = 0.0
			setze_bretter(barr, barr.get_meta("bretter", 0) + 1)
			punkte += 10
	else:
		reparatur_t = 0.0
	reiss_t += delta
	if reiss_t >= 1.5:
		reiss_t = 0.0
		for b: Node2D in get_tree().get_nodes_in_group("iso_barrikade"):
			if b.position.distance_to(zombie.position) < 45.0 and b.get_meta("bretter", 0) > 0:
				setze_bretter(b, b.get_meta("bretter", 0) - 1)
	if meldung_t > 0.0:
		meldung_t -= delta
		meldung.visible = meldung_t > 0.0


func einsammeln(p: Node2D) -> void:
	var art: String = p.get_meta("art", "")
	melde("%s eingesammelt" % PICKUP_NAMEN.get(art, art))
	p.remove_from_group("iso_pickup")
	p.queue_free()


## Figur mit Richtungs-Sheet (Spalten = Laufbilder, 4 Zeilen = SO/SW/NO/NW; tools/make_iso_figur.py): Blickrichtung und Laufbild
## wählen. Senkrecht laufen behält die Seite (links/rechts) der letzten Richtung.
func _richtung(k: CharacterBody2D, dir: Vector2, delta: float) -> void:
	var s: Sprite2D = k.get_node("Bild")
	if s.vframes < 4 or s.hframes < 2:
		return
	# Füsse unten Mitte, egal wie gross die Bilder im Sheet sind (tools/prepare_sprite.py)
	var bild_gr := s.texture.get_size() / Vector2(s.hframes, s.vframes)
	s.offset = Vector2(-bild_gr.x / 2.0, -bild_gr.y)
	if dir != Vector2.ZERO:
		var links := dir.x < 0.0 if absf(dir.x) > 0.01 else blick % 2 == 1
		var oben := dir.y < 0.0 if absf(dir.y) > 0.01 else blick >= 2
		blick = (2 if oben else 0) + (1 if links else 0)
		lauf_t += delta * 10.0 * (SPRINT if Input.is_action_pressed("sprint") else 1.0)
	else:
		lauf_t = 0.0
	s.frame = blick * s.hframes + (int(lauf_t) % s.hframes)


func _wippen(k: CharacterBody2D, laeuft: bool) -> void:
	var s: Sprite2D = k.get_node("Bild")
	if s.vframes > 1:   # Laufbilder wippen schon selbst
		s.position.y = 0.0
		return
	s.position.y = -round(abs(sin(t * 10.0)) * 2.0) if laeuft else 0.0


func _draw() -> void:
	if not show_grid:
		return
	var c := Color(1, 1, 1, 0.22)
	for cell in boden.get_used_cells():
		var m := boden.map_to_local(cell)
		draw_polyline(PackedVector2Array([m + Vector2(0, -16), m + Vector2(32, 0), m + Vector2(0, 16),
			m + Vector2(-32, 0), m + Vector2(0, -16)]), c, 1.0)
