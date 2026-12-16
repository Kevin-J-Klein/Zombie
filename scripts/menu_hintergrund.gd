extends TextureRect
## Hintergrund des Startmenues: die Basis (art/ui/menu_basis.png, gerendert mit
## tools/render_menu_basis.gd) in der Abenddaemmerung, langsam hin und her geschwenkt.
## Die Daemmerung selbst macht der Shader (art/ui/shader/daemmerung.gdshader).
## Der Schwenk passt sich der Fenstergroesse an, damit das Bild immer alles bedeckt.

@export var schwenk_dauer := 40.0     # Sekunden fuer einen Weg hin
@export var rand_oben := 60.0         # oben links liegt der dunkle Kartenrand: so viel Bild bleibt oben verdeckt

var _t := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	stretch_mode = TextureRect.STRETCH_KEEP
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	size = texture.get_size()
	_t = randf() * schwenk_dauer


func _process(delta: float) -> void:
	_t += delta
	var frei := (texture.get_size() - get_viewport_rect().size).max(Vector2.ZERO)
	var y := -clampf(frei.y * 0.75, minf(rand_oben, frei.y), frei.y)
	var a := 0.5 - 0.5 * cos(_t / schwenk_dauer * PI)    # sanft hin und zurueck
	position = Vector2(lerpf(-frei.x * 0.1, -frei.x, a), y).round()
