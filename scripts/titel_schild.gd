@tool
extends Control
## Titel im Startmenue: Holzschild an Ketten (art/ui/rustikal/titel.png, aus tools/make_ui_kit.py),
## das leicht schwingt; die rote Lampe am Funkmast blinkt.

@export var skala := 3                  # ganze Zahl, damit die Pixel scharf bleiben
@export var schwingen_grad := 0.8
@export var schwingen_dauer := 4.5

var _schild: TextureRect
var _licht: TextureRect
var _t := 0.0


func _ready() -> void:
	var tex: Texture2D = load("res://art/ui/rustikal/titel.png")
	custom_minimum_size = tex.get_size() * skala
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_schild = _bild(tex)
	_licht = _bild(load("res://art/ui/rustikal/titel_licht.png"))
	_schild.add_child(_licht)
	add_child(_schild)


func _bild(tex: Texture2D) -> TextureRect:
	var r := TextureRect.new()
	r.texture = tex
	r.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.size = tex.get_size() * skala
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return r


func _process(delta: float) -> void:
	_t += delta
	# an der Mitte der Oberkante aufgehaengt, schwingt langsam
	_schild.position = Vector2((size.x - _schild.size.x) * 0.5, 0.0)
	_schild.pivot_offset = Vector2(_schild.size.x * 0.5, 0.0)
	_schild.rotation_degrees = sin(_t / schwingen_dauer * TAU) * schwingen_grad
	# Lampe: kurz an, lang aus
	_licht.visible = fmod(_t, 1.6) < 0.5
