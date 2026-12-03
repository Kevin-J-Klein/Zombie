class_name AufloesungTest
extends Node2D
## Testraum «Testgelände»: derselbe kleine Raum in drei Rastergroessen (16 / 24 / 32 Pixel
## pro Kachel). Nur zum Anschauen: herumlaufen, T = Groesse wechseln, G = Kachelraster,
## Esc = zurueck ins Dorf. Nur in der Entwicklungsversion im Navi (HubData).
##
## Die Kamera-Zoomstufe gleicht die Rastergroesse aus (16 -> x3, 24 -> x2, 32 -> x1,5),
## darum ist auf dem Bildschirm immer gleich viel Karte zu sehen - nur feiner gezeichnet.
## Grafiken: python3 tools/make_test_art.py  ->  art/test_aufloesung/<N>/

const SIZES := [16, 24, 32]
const SCREEN_PX_PER_TILE := 48.0   # so gross ist eine Kachel auf dem Bildschirm (bei 1280x720)
const W := 20
const H := 12
## Karte: # Wand, F Fenster, . Holzboden, , Gras
const MAP := [
	"####F####F##########",
	"#........#,,,,,,,,,#",
	"#........#,,,,,,,,,#",
	"#........#,,,,,,,,,#",
	"#.........,,,,,,,,,#",
	"#.........,,,,,,,,,#",
	"#........#,,,,,,,,,#",
	"#........#,,,,,,,,,#",
	"F........#,,,,,,,,,F",
	"#........#,,,,,,,,,#",
	"#........#,,,,,,,,,#",
	"##########FF########",
]
const TILE_INDEX := {".": 0, ",": 1, "#": 2, "F": 3}
const WALK_TILES_PER_S := 68.0 / 16.0   # wie Player.WALK_SPEED, in Kacheln pro Sekunde
const ZOMBIE_TILES_PER_S := 1.2

var size_i := 2                  # Start mit 32
var show_grid := false
var n := 32                      # aktuelle Rastergroesse
var player_tile := Vector2(5.0, 6.0)    # Positionen in Kachel-Einheiten (unabhaengig von n)
var zombie_tile := Vector2(15.0, 5.0)
var jukebox_tile := Vector2(2.0, 1.6)

var kacheln: Texture2D
var player_spr: Sprite2D
var zombie_spr: Sprite2D
var jukebox_spr: Sprite2D
var camera: Camera2D
var info: Label
var t := 0.0


func _ready() -> void:
	player_spr = _sprite()
	zombie_spr = _sprite()
	jukebox_spr = _sprite()
	camera = Camera2D.new()
	add_child(camera)
	camera.make_current()
	var ui := CanvasLayer.new()
	add_child(ui)
	info = Label.new()
	info.position = Vector2(16, 12)
	info.add_theme_font_size_override("font_size", 18)
	info.add_theme_color_override("font_color", G.UI_TEXT)
	info.add_theme_constant_override("outline_size", 6)
	info.add_theme_color_override("font_outline_color", Color("#18141c"))
	ui.add_child(info)
	set_size_index(size_i)


func _sprite() -> Sprite2D:
	var s := Sprite2D.new()
	s.centered = false
	add_child(s)
	return s


func set_size_index(i: int) -> void:
	size_i = i
	n = SIZES[i]
	var dir := "res://art/test_aufloesung/%d/" % n
	kacheln = load(dir + "kacheln.png")
	player_spr.texture = load(dir + "spieler.png")
	zombie_spr.texture = load(dir + "zombie.png")
	jukebox_spr.texture = load(dir + "jukebox.png")
	camera.zoom = Vector2.ONE * (SCREEN_PX_PER_TILE / n)
	_update_info()
	queue_redraw()


func _update_info() -> void:
	info.text = ("Testgelände – Raster %d × %d px  ·  Zoom ×%s  ·  Mensch %d px hoch\n"
		+ "T  Grösse wechseln (16 / 24 / 32)   ·   G  Kachelraster   ·   Esc  zurück ins Dorf") % [
		n, n, str(camera.zoom.x).replace(".", ","), player_spr.texture.get_height()]


func _unhandled_input(event: InputEvent) -> void:
	if Fade.busy:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_T:
			set_size_index((size_i + 1) % SIZES.size())
		elif event.keycode == KEY_G:
			show_grid = not show_grid
			queue_redraw()
	if event.is_action_pressed("pause"):
		Fade.to_village()


func _process(delta: float) -> void:
	t += delta
	var dir := Input.get_vector("move_left", "move_right", "move_up", "move_down") if not Fade.busy else Vector2.ZERO
	var speed := WALK_TILES_PER_S * (1.6 if Input.is_action_pressed("sprint") else 1.0)
	player_tile = _move(player_tile, dir * speed * delta)
	# Zombie schlurft langsam auf den Spieler zu und bleibt vor ihm stehen
	var to_p := player_tile - zombie_tile
	if to_p.length() > 1.0:
		zombie_tile = _move(zombie_tile, to_p.normalized() * ZOMBIE_TILES_PER_S * delta)
	_place(player_spr, player_tile, dir != Vector2.ZERO)
	_place(zombie_spr, zombie_tile, to_p.length() > 1.0)
	_place(jukebox_spr, jukebox_tile, false)
	camera.position = player_tile * n


## Bewegung mit einfacher Kollision gegen Waende (Fuesse = Punkt)
func _move(pos: Vector2, step: Vector2) -> Vector2:
	var nx := pos + Vector2(step.x, 0)
	if walkable(nx):
		pos = nx
	var ny := pos + Vector2(0, step.y)
	if walkable(ny):
		pos = ny
	return pos


func walkable(p: Vector2) -> bool:
	var x := int(floor(p.x))
	var y := int(floor(p.y))
	if x < 0 or y < 0 or x >= W or y >= H:
		return false
	var c: String = MAP[y][x]
	return c == "." or c == ","


## Sprite mit den Fuessen auf die Position stellen, auf ganze Pixel gerundet; beim Gehen wippen
func _place(s: Sprite2D, tile_pos: Vector2, walking: bool) -> void:
	var tex := s.texture
	var bob := 0.0
	if walking:
		bob = -round(abs(sin(t * 10.0)) * n / 16.0)
	var px := tile_pos * n - Vector2(tex.get_width() * 0.5, tex.get_height())
	s.position = Vector2(round(px.x), round(px.y) + bob)
	s.z_index = int(tile_pos.y * 10)


func _draw() -> void:
	for y in H:
		for x in W:
			var i: int = TILE_INDEX[MAP[y][x]]
			draw_texture_rect_region(kacheln, Rect2(x * n, y * n, n, n), Rect2(i * n, 0, n, n))
	if show_grid:
		var c := Color(1, 1, 1, 0.25)
		for x in W + 1:
			draw_line(Vector2(x * n, 0), Vector2(x * n, H * n), c, 1.0 / camera.zoom.x)
		for y in H + 1:
			draw_line(Vector2(0, y * n), Vector2(W * n, y * n), c, 1.0 / camera.zoom.x)
