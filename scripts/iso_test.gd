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

const WALK_SPEED := 190.0        # px pro Sekunde (Held 48 px gross)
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

## Zoomstufen fuers Mausrad. Ganze Zahlen zeigen jeden Kunstpixel gleich gross; 1,5 ist ein
## Kompromiss (manche Pixel minimal breiter), dafuer sieht man deutlich mehr von der Karte.
const ZOOM_STUFEN: Array[float] = [1.0, 1.5, 2.0, 3.0]
var _zoom_index := 2
var _zoom_tween: Tween
var info_label: Label
var tageszeit: Tageszeit
var held: IsoHeld                  # Spielfigur mit Animationen (art/figuren_iso/held)
var wetter: Wetter
var uhr: Label

var show_grid := false
var t := 0.0
var hinweis: Label
var meldung: Label
var meldung_t := 0.0
var punkte := 1000
var reparatur_t := 0.0
var reiss_t := 0.0


func _ready() -> void:
	# Spielfigur: der Held mit 8 Richtungen statt des alten Testbilds
	spieler.get_node("Bild").visible = false
	held = IsoHeld.new()
	held.name = "Held"
	spieler.add_child(held)
	var ui := CanvasLayer.new()
	ui.layer = 3                       # ueber Tag und Nacht (Ebene 1) und Leuchten (Ebene 2)
	tageszeit = Tageszeit.new()
	tageszeit.welt = $Welt
	tageszeit.spieler = spieler
	add_child(tageszeit)
	wetter = Wetter.new()
	wetter.tageszeit = tageszeit
	wetter.boden = $Boden
	add_child(wetter)
	add_child(ui)
	var info := Label.new()
	info.position = Vector2(16, 12)
	info.add_theme_font_size_override("font_size", 18)
	info.add_theme_color_override("font_color", G.UI_TEXT)
	info.add_theme_constant_override("outline_size", 6)
	info.add_theme_color_override("font_outline_color", Color("#18141c"))
	info_label = info
	_zoom_index = ZOOM_STUFEN.find(kamera.zoom.x)
	if _zoom_index < 0:
		_zoom_index = ZOOM_STUFEN.size() - 2
	_info_text()
	ui.add_child(info)
	uhr = Label.new()
	uhr.add_theme_font_size_override("font_size", 26)
	uhr.add_theme_color_override("font_color", G.UI_TEXT)
	uhr.add_theme_constant_override("outline_size", 8)
	uhr.add_theme_color_override("font_outline_color", Color("#18141c"))
	uhr.anchor_left = 1.0
	uhr.anchor_right = 1.0
	uhr.offset_left = -420
	uhr.offset_right = -16
	uhr.offset_top = 10
	uhr.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	ui.add_child(uhr)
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
	# Zoom: Mausrad oder + / -
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoomen(1)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoomen(-1)
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode in [KEY_PLUS, KEY_KP_ADD, KEY_EQUAL]:
			_zoomen(1)
		elif event.keycode in [KEY_MINUS, KEY_KP_SUBTRACT]:
			_zoomen(-1)
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_K:
		if held.tot:
			held.aufstehen()
		else:
			held.sterben()
	if event.is_action_pressed("shoot"):
		held.schiessen(get_global_mouse_position() - spieler.global_position)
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
	uhr.text = tageszeit.uhr_text() + ("  ·  " + wetter.name_text() if wetter.name_text() != "" else "")
	var dir := Input.get_vector("move_left", "move_right", "move_up", "move_down") if not Fade.busy else Vector2.ZERO
	if held.tot:
		dir = Vector2.ZERO
	# Auf dem 2:1-Raster wirkt senkrechtes Laufen gleich schnell, wenn y halbiert wird
	var speed := WALK_SPEED * (SPRINT if Input.is_action_pressed("sprint") else 1.0)
	spieler.velocity = Vector2(dir.x, dir.y * 0.5) * speed
	spieler.move_and_slide()
	var zu := spieler.position - zombie.position
	zombie.velocity = zu.normalized() * ZOMBIE_SPEED if zu.length() > 20.0 else Vector2.ZERO
	zombie.move_and_slide()
	_spielobjekte(delta)
	_begehbare(delta)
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
	held.steuern(dir, Input.is_action_pressed("sprint"), delta)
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


## Begehbare Häuser: steht der Spieler im Innenraum, blendet das Dach aus und die Vorderwände werden
## gegen die kniehohe Version getauscht (weich überblendet). Draussen umgekehrt.
func _begehbare(delta: float) -> void:
	for h: Node2D in get_tree().get_nodes_in_group("iso_begehbar"):
		var drin := ist_drinnen(h)
		h.set_meta("drinnen", drin)
		var ziel := 0.0 if drin else 1.0
		var tempo := delta * 5.0
		var dach: Node2D = h.get_node("Dach")
		var vorne: Node2D = h.get_node("Vorne")
		var tief: Node2D = h.get_node("VorneTief")
		dach.modulate.a = move_toward(dach.modulate.a, ziel, tempo)
		vorne.modulate.a = move_toward(vorne.modulate.a, ziel, tempo)
		tief.modulate.a = move_toward(tief.modulate.a, 1.0 - ziel, tempo)


func ist_drinnen(h: Node2D) -> bool:
	return Geometry2D.is_point_in_polygon(spieler.position, h.get_meta("raum"))


func einsammeln(p: Node2D) -> void:
	var art: String = p.get_meta("art", "")
	melde("%s eingesammelt" % PICKUP_NAMEN.get(art, art))
	p.remove_from_group("iso_pickup")
	p.queue_free()


func _wippen(k: CharacterBody2D, laeuft: bool) -> void:
	var s: Sprite2D = k.get_node("Bild")
	s.position.y = -round(abs(sin(t * 10.0)) * 2.0) if laeuft else 0.0


func _draw() -> void:
	if not show_grid:
		return
	var c := Color(1, 1, 1, 0.22)
	for cell in boden.get_used_cells():
		var m := boden.map_to_local(cell)
		draw_polyline(PackedVector2Array([m + Vector2(0, -16), m + Vector2(32, 0), m + Vector2(0, 16),
			m + Vector2(-32, 0), m + Vector2(0, -16)]), c, 1.0)


func _zoomen(richtung: int) -> void:
	var neu := clampi(_zoom_index + richtung, 0, ZOOM_STUFEN.size() - 1)
	if neu == _zoom_index:
		return
	_zoom_index = neu
	var ziel := Vector2.ONE * ZOOM_STUFEN[neu]
	if _zoom_tween:
		_zoom_tween.kill()
	_zoom_tween = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_zoom_tween.tween_property(kamera, "zoom", ziel, 0.18)
	_info_text()


func _info_text() -> void:
	info_label.text = "Iso-Testgelände – Kacheln 64 × 32 px  ·  Zoom ×%s (Mausrad oder + / −)\nLinksklick  schiessen   ·   K  sterben / aufstehen   ·   G  Kachelraster   ·   E  ausbauen / Tür öffnen / Barrikade reparieren (halten)   ·   T  Zeit vorspulen (halten)   ·   N  nächste Tageszeit   ·   R  Wetter   ·   Esc  zurück ins Dorf" % \
		str(ZOOM_STUFEN[_zoom_index]).replace(".", ",")
