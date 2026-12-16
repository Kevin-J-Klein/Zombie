class_name Wetter
extends CanvasLayer
## Wetter: klar, Regen oder Gewitter. Regen sind schraege Pixelstriche ueber dem Bild, unten
## spritzen Tropfen auf; der Himmel wird grauer (ueber Tageszeit.wetter_farbe) und der Boden nass
## und dunkler (Parameter "nass" im Boden-Shader). Bei Gewitter blitzt es ab und zu.
## Das Wetter wechselt von selbst; Taste R schaltet weiter (wenn tasten = true).
##
## Einbinden: var w := Wetter.new(); w.tageszeit = tz; w.boden = $Boden; add_child(w)

signal gewechselt(art: String)

const ARTEN := ["klar", "regen", "gewitter"]
const NAMEN := {"klar": "", "regen": "Regen", "gewitter": "Gewitter"}
const MAX_TROPFEN := 520
const HIMMEL_REGEN := Color(0.70, 0.74, 0.84)      # so grau wird alles bei vollem Regen

@export var tasten := true
@export var art := "klar"
@export var wind := 0.28                 # Schraege der Tropfen (x pro y)
## Sekunden, bis das Wetter von selbst wechselt (zufaellig dazwischen); 0 = nie
@export var wechsel_min := 90.0
@export var wechsel_max := 200.0

var tageszeit: Tageszeit
var boden: CanvasItem

var staerke := 0.0                       # 0 = trocken, 1 = voller Regen (weich nachgefuehrt)
var nass := 0.0                          # Boden trocknet langsamer, als er nass wird
var _tropfen: Array[Vector3] = []        # x, y, Laenge (Bildschirm)
var _spritzer: Array[Vector3] = []       # x, y, Alter
var _zeichner: Node2D
var _blitz: ColorRect
var _blitz_t := 0.0
var _naechster_blitz := 6.0
var _wechsel_t := 0.0
var _rnd := RandomNumberGenerator.new()


func _ready() -> void:
	layer = 2
	_rnd.randomize()
	_zeichner = Node2D.new()
	_zeichner.draw.connect(_zeichne)
	add_child(_zeichner)
	_blitz = ColorRect.new()
	_blitz.color = Color(0.92, 0.94, 1.0, 0.0)
	_blitz.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_blitz.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_blitz)
	_wechsel_t = _rnd.randf_range(wechsel_min, wechsel_max)


func setze(neu: String) -> void:
	art = neu
	_wechsel_t = _rnd.randf_range(wechsel_min, wechsel_max)
	gewechselt.emit(art)


func naechstes() -> void:
	setze(ARTEN[(ARTEN.find(art) + 1) % ARTEN.size()])


func name_text() -> String:
	return NAMEN[art]


func _unhandled_input(event: InputEvent) -> void:
	if tasten and event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_R:
		naechstes()


func _process(delta: float) -> void:
	if wechsel_min > 0.0:
		_wechsel_t -= delta
		if _wechsel_t <= 0.0:
			# meist trocken, manchmal Regen, selten Gewitter
			var w := _rnd.randf()
			setze("klar" if w < 0.5 else ("regen" if w < 0.85 else "gewitter"))
	var ziel := 0.0 if art == "klar" else (0.75 if art == "regen" else 1.0)
	staerke = move_toward(staerke, ziel, delta * 0.25)
	nass = move_toward(nass, minf(staerke * 1.4, 1.0), delta * (0.2 if staerke > nass else 0.03))
	if tageszeit:
		tageszeit.wetter_farbe = Color.WHITE.lerp(HIMMEL_REGEN, staerke)
	if boden and boden.material is ShaderMaterial:
		(boden.material as ShaderMaterial).set_shader_parameter("nass", nass)
	_bewege(delta)
	_gewitter(delta)
	_zeichner.queue_redraw()


func _bewege(delta: float) -> void:
	var groesse := get_viewport().get_visible_rect().size
	var soll := int(MAX_TROPFEN * staerke)
	while _tropfen.size() < soll:
		_tropfen.append(Vector3(_rnd.randf_range(-100, groesse.x), _rnd.randf_range(-groesse.y, groesse.y),
			_rnd.randf_range(9, 17)))
	var tempo := 620.0 + 200.0 * staerke
	var i := 0
	while i < _tropfen.size():
		var t := _tropfen[i]
		t.y += tempo * delta * (t.z / 13.0)          # lange Tropfen sind naeher und schneller
		t.x += tempo * delta * wind * (t.z / 13.0)
		if t.y > groesse.y or t.x > groesse.x + 40:
			# unten auf dem Boden: manchmal ein Spritzer, dann oben neu
			if _rnd.randf() < 0.35:
				_spritzer.append(Vector3(t.x - t.z * wind, _rnd.randf_range(groesse.y * 0.1, groesse.y), 0.0))
			if _tropfen.size() > soll:
				_tropfen.remove_at(i)
				continue
			t = Vector3(_rnd.randf_range(-100, groesse.x), _rnd.randf_range(-60, -10), _rnd.randf_range(9, 17))
		_tropfen[i] = t
		i += 1
	i = 0
	while i < _spritzer.size():
		var s := _spritzer[i]
		s.z += delta
		if s.z > 0.18:
			_spritzer.remove_at(i)
			continue
		_spritzer[i] = s
		i += 1


func _gewitter(delta: float) -> void:
	_blitz_t = maxf(_blitz_t - delta, 0.0)
	if art == "gewitter" and staerke > 0.6:
		_naechster_blitz -= delta
		if _naechster_blitz <= 0.0:
			_blitz_t = 0.45
			_naechster_blitz = _rnd.randf_range(5.0, 14.0)
	# Doppelblitz: hell, kurz dunkel, nochmal hell, ausklingen
	var a := 0.0
	if _blitz_t > 0.0:
		var t := 0.45 - _blitz_t
		a = 0.55 if t < 0.06 else (0.08 if t < 0.12 else 0.42 * (1.0 - (t - 0.12) / 0.33))
	var dunkel: float = tageszeit.zustand()[1] if tageszeit else 0.0
	_blitz.color.a = a * (0.45 + 0.55 * dunkel)       # nachts wirkt ein Blitz staerker


func _zeichne() -> void:
	if _tropfen.is_empty() and _spritzer.is_empty():
		return
	# Pixelgroesse wie die Welt, damit der Regen nicht feiner ist als die Grafik
	var p := maxf(roundf(get_viewport().get_canvas_transform().get_scale().x), 1.0)
	var hell := 1.0
	if tageszeit:
		hell = lerpf(1.0, 0.45, tageszeit.zustand()[1])
	var farbe := Color(0.78 * hell, 0.84 * hell, 0.95 * hell, 0.55)
	for t in _tropfen:
		var schritte := int(t.z / p)
		for s in schritte:
			var y := t.y - s * p
			var x := t.x - s * p * wind
			_zeichner.draw_rect(Rect2(floorf(x / p) * p, floorf(y / p) * p, p, p), farbe)
	var spritz := Color(farbe.r, farbe.g, farbe.b, 0.7)
	for s in _spritzer:
		var r := 1.0 + floorf(s.z / 0.06)               # waechst in drei Stufen
		var x := floorf(s.x / p) * p
		var y := floorf(s.y / p) * p
		_zeichner.draw_rect(Rect2(x - r * p, y, p, p), spritz)
		_zeichner.draw_rect(Rect2(x + r * p, y, p, p), spritz)
		if r < 2.0:
			_zeichner.draw_rect(Rect2(x, y - p, p, p), spritz)
