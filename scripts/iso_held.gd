class_name IsoHeld
extends Sprite2D
## Der Held als isometrische Figur: liest die Sheets aus art/figuren_iso/held/ (tools/make_iso_held.py)
## und spielt Ruhe, Gehen, Schiessen und Tod in 8 Richtungen. Der Knoten sitzt im Fusspunkt der Figur.
##
##   var held := IsoHeld.new(); spieler.add_child(held)
##   held.steuern(eingabe, sprint)      # jedes Bild: Eingaberichtung (wie Input.get_vector), sonst Ruhe
##   held.schiessen(richtung)           # ein Schuss in diese Bildschirmrichtung
##   held.sterben() / held.aufstehen()

const ORDNER := "res://art/figuren_iso/held/"
## Bildschirmwinkel 0, 45, 90 ... Grad (0 = rechts, 90 = unten) -> Name der Richtung im Sheet
const WINKEL_NAMEN := ["o", "so", "s", "sw", "w", "nw", "n", "no"]
const GEH_FPS := 17.0
const SPRINT_FPS := 24.0

var _info: Dictionary
var _sheets := {}
var _richtung := "s"
var _anim := ""
var _bild := 0.0
var _schuss_t := -1.0             # >= 0: Schuss laeuft (Sekunden)
var tot := false


func _ready() -> void:
	centered = false
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_info = JSON.parse_string(FileAccess.get_file_as_string(ORDNER + "held.json"))
	for anim in _info["animationen"]:
		_sheets[anim] = load(ORDNER + anim + ".png")
	_zeige("ruhe")


## Richtung aus einer Eingabe (x rechts, y unten, wie Input.get_vector) - ohne die 2:1-Stauchung
static func richtung_von(v: Vector2) -> String:
	var w := fposmod(rad_to_deg(v.angle()), 360.0)
	return WINKEL_NAMEN[int(round(w / 45.0)) % 8]


func steuern(eingabe: Vector2, sprint: bool, delta: float) -> void:
	if tot:
		_weiter("tod", 8.0, delta, false)
		return
	if _schuss_t >= 0.0:
		_schuss_t += delta
		# Bild 1 (Feuer) kurz, dann 2, dann wieder Zielen (0)
		frame_setzen("schiessen", 1 if _schuss_t < 0.07 else (2 if _schuss_t < 0.17 else 0))
		if _schuss_t > 0.32:
			_schuss_t = -1.0
		return
	if eingabe != Vector2.ZERO:
		_richtung = richtung_von(eingabe)
		_weiter("gehen", SPRINT_FPS if sprint else GEH_FPS, delta, true)
	else:
		_weiter("ruhe", 4.0, delta, true)


func schiessen(bildschirm_richtung: Vector2) -> void:
	if tot:
		return
	if bildschirm_richtung != Vector2.ZERO:
		# Bildschirm -> Boden: y verdoppeln (2:1), damit die schraegen Richtungen stimmen
		_richtung = richtung_von(Vector2(bildschirm_richtung.x, bildschirm_richtung.y * 2.0))
	_schuss_t = 0.0


func sterben() -> void:
	tot = true
	_schuss_t = -1.0
	_zeige("tod")


func aufstehen() -> void:
	tot = false
	_zeige("ruhe")


func _weiter(anim: String, fps: float, delta: float, schleife: bool) -> void:
	if anim != _anim:
		_zeige(anim)
	var n: int = _anim_info(anim)["bilder"]
	_bild += delta * fps
	var i := int(_bild)
	i = i % n if schleife else mini(i, n - 1)
	frame_setzen(anim, i)


func _zeige(anim: String) -> void:
	_anim = anim
	_bild = 0.0
	frame_setzen(anim, 0)


func _anim_info(anim: String) -> Dictionary:
	return _info["animationen"][anim]


func frame_setzen(anim: String, i: int) -> void:
	var a := _anim_info(anim)
	if texture != _sheets[anim]:
		texture = _sheets[anim]
		hframes = a["bilder"]
		vframes = 8
	var anker: Array = a.get("anker", _info["anker"])
	offset = Vector2(-anker[0], -anker[1])
	var zeile: int = _info["richtungen"].find(_richtung)
	frame = zeile * hframes + clampi(i, 0, hframes - 1)
	if anim != _anim and anim == "schiessen":
		_anim = anim
