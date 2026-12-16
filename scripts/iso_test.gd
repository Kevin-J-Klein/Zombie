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

@onready var boden: TileMapLayer = $Boden
@onready var spieler: CharacterBody2D = $Welt/Spieler
@onready var zombie: CharacterBody2D = $Welt/Zombie
@onready var kamera: Camera2D = $Welt/Spieler/Kamera

var show_grid := false
var t := 0.0
var hinweis: Label


func _ready() -> void:
	var ui := CanvasLayer.new()
	add_child(ui)
	var info := Label.new()
	info.position = Vector2(16, 12)
	info.add_theme_font_size_override("font_size", 18)
	info.add_theme_color_override("font_color", G.UI_TEXT)
	info.add_theme_constant_override("outline_size", 6)
	info.add_theme_color_override("font_outline_color", Color("#18141c"))
	info.text = "Iso-Testgelände – Kacheln 64 × 32 px  ·  Zoom ×%s\nG  Kachelraster   ·   E  ausbauen   ·   Esc  zurück ins Dorf" % \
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
	var n := ausbau_in_reichweite()
	hinweis.visible = n != null
	if n:
		hinweis.text = "E  %s wieder aufbauen" % String(n.name)
	_wippen(spieler, dir != Vector2.ZERO)
	_wippen(zombie, zombie.velocity != Vector2.ZERO)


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
