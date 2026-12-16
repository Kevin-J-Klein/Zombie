class_name Tageszeit
extends CanvasLayer
## Tag und Nacht fuer eine Welt: Uhrzeit laeuft, Farbe und Dunkelheit folgen einer Tageskurve,
## Laternen, Feuer und beleuchtete Haeuser werfen nachts Licht, der Spieler hat eine Fackel.
## Alles zeichnet ein Bildschirm-Shader (art/ui/shader/tageszeit.gdshader) - es braucht keine
## eigenen Nacht-Grafiken.
##
## Einbinden: var tz := Tageszeit.new(); tz.welt = $Welt; tz.spieler = $Welt/Spieler; add_child(tz)
## Lichtquellen werden am Namen erkannt (LICHTQUELLEN), neue Arten einfach dort eintragen.
## Tasten (nur wenn tasten = true): T halten = Zeit vorspulen, N = zur naechsten Tageszeit springen.

signal stunde_gewechselt(stunde: int)

## Spielminuten pro echter Sekunde (6 = ein Tag dauert 4 Minuten)
@export var tempo := 6.0
@export var uhrzeit := 17.0              # Stunden, 0-24
@export var tasten := true
var welt: Node
var spieler: Node2D
## Zusaetzliche Einfaerbung durch das Wetter (Wetter setzt das, z. B. grau bei Regen)
var wetter_farbe := Color.WHITE

## Tageskurve: Stunde -> [Farbe, Dunkelheit]. Dazwischen wird weich gemischt.
const KURVE := [
	[0.0, Color(0.26, 0.30, 0.52), 1.0],
	[4.5, Color(0.28, 0.31, 0.54), 1.0],
	[6.0, Color(0.72, 0.58, 0.66), 0.55],    # Morgengrauen, rosa
	[7.5, Color(1.00, 0.90, 0.80), 0.1],
	[9.0, Color(1.0, 1.0, 1.0), 0.0],
	[17.0, Color(1.0, 1.0, 1.0), 0.0],
	[18.5, Color(1.00, 0.80, 0.62), 0.2],   # Abendsonne, orange
	[19.7, Color(0.70, 0.52, 0.62), 0.55],  # Daemmerung
	[21.0, Color(0.34, 0.34, 0.58), 0.9],
	[22.0, Color(0.26, 0.30, 0.52), 1.0],
	[24.0, Color(0.26, 0.30, 0.52), 1.0],
]
const PHASEN := [[6.0, "Morgen"], [9.0, "Tag"], [18.0, "Abend"], [21.0, "Nacht"]]

## Namensanfang -> [Hoehe der Lampe ueber dem Fusspunkt, Radius, Staerke, Farbe, Flackern]
const LICHTQUELLEN := {
	"Lagerfeuer": [6.0, 120.0, 1.0, Color(1.0, 0.72, 0.42), 0.25],
	"Brennfass": [14.0, 85.0, 1.0, Color(1.0, 0.68, 0.40), 0.25],
	"Laterne": [22.0, 80.0, 1.0, Color(1.0, 0.86, 0.58), 0.06],
	"Wachturm": [48.0, 70.0, 0.85, Color(1.0, 0.86, 0.58), 0.06],
	"Heldenhaus": [20.0, 95.0, 0.8, Color(1.0, 0.82, 0.55), 0.0],
	"Wohnhaus": [18.0, 70.0, 0.6, Color(1.0, 0.82, 0.55), 0.0],
	"Jagdhuette": [12.0, 55.0, 0.6, Color(1.0, 0.82, 0.55), 0.0],
	"TankstelleDach": [10.0, 130.0, 0.9, Color(0.82, 0.92, 1.0), 0.03],
	"TankstelleShop": [10.0, 70.0, 0.6, Color(0.82, 0.92, 1.0), 0.0],
	"Telefonzelle": [12.0, 40.0, 0.7, Color(0.85, 0.95, 1.0), 0.04],
	"Preisschild": [24.0, 45.0, 0.6, Color(1.0, 0.55, 0.45), 0.0],
	"Generator": [6.0, 30.0, 0.5, Color(1.0, 0.75, 0.4), 0.1],
}
## Haeuser mit beleuchteten Fenstern: werfen kein Licht auf den Boden, aber ihre Fenster leuchten
const LEUCHTENDE_FENSTER := ["Bauernhaus", "Backsteinhaus", "Holzhuette", "Vorstadthaus", "Laden",
	"Kapelle", "Werkstatt", "HausKlein", "Scheune", "Huehnerstall"]
const MAX_LICHTER := 48
const FACKEL := [10.0, 105.0, 0.95, Color(1.0, 0.8, 0.52), 0.12]

var _lichter: Array = []                # [Node2D, Werte]
var _leuchten: Array = []               # [Original-Sprite, Kopie] fuer Fenster und Glut
var _leucht_ebene: CanvasLayer
var _leucht_mat: ShaderMaterial
var _rect: ColorRect
var _mat: ShaderMaterial
var _t := 0.0
var _letzte_stunde := -1


func _ready() -> void:
	layer = 1
	_rect = ColorRect.new()
	_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_mat = ShaderMaterial.new()
	_mat.shader = load("res://art/ui/shader/tageszeit.gdshader")
	_rect.material = _mat
	add_child(_rect)
	# Leuchtebene: folgt der Kamera wie die Welt, liegt aber ueber der Dunkelheit
	_leucht_ebene = CanvasLayer.new()
	_leucht_ebene.layer = layer + 1       # direkt ueber der Dunkelheit (Oberflaeche liegt hoeher)
	_leucht_ebene.follow_viewport_enabled = true
	add_child(_leucht_ebene)
	_leucht_mat = ShaderMaterial.new()
	_leucht_mat.shader = load("res://art/ui/shader/leuchten.gdshader")
	if welt:
		_sammle(welt)


func _sammle(knoten: Node) -> void:
	for k in knoten.get_children():
		if not k is Node2D:
			continue
		var n := String(k.name)
		var leuchtet := false
		for name: String in LICHTQUELLEN:
			if n.begins_with(name):
				_lichter.append([k, LICHTQUELLEN[name]])
				leuchtet = true
				break
		for name: String in LEUCHTENDE_FENSTER:
			if n.begins_with(name):
				leuchtet = true
		if leuchtet:
			_leuchtkopien(k)


## Fuer jedes Sprite der Lichtquelle eine Kopie, die nur die warmen Pixel zeigt
func _leuchtkopien(knoten: Node) -> void:
	for s in knoten.find_children("*", "Sprite2D", true, false):
		var o: Sprite2D = s
		var kopie := Sprite2D.new()
		kopie.texture = o.texture
		kopie.centered = o.centered
		kopie.offset = o.offset
		kopie.flip_h = o.flip_h
		kopie.region_enabled = o.region_enabled
		kopie.region_rect = o.region_rect
		kopie.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		kopie.material = _leucht_mat
		_leucht_ebene.add_child(kopie)
		_leuchten.append([o, kopie])


## Aktuelle Farbe und Dunkelheit aus der Tageskurve
func zustand() -> Array:
	for i in range(1, KURVE.size()):
		var b: Array = KURVE[i]
		if uhrzeit <= b[0]:
			var a: Array = KURVE[i - 1]
			var f := smoothstep(a[0], b[0], uhrzeit)
			return [(a[1] as Color).lerp(b[1], f), lerpf(a[2], b[2], f)]
	return [KURVE[0][1], KURVE[0][2]]


func ist_nacht() -> bool:
	return zustand()[1] > 0.5


func phase() -> String:
	var p: String = PHASEN[PHASEN.size() - 1][1]
	for e: Array in PHASEN:
		if uhrzeit >= e[0]:
			p = e[1]
	return p


func uhr_text() -> String:
	return "%02d:%02d  %s" % [int(uhrzeit), int(fmod(uhrzeit, 1.0) * 60.0), phase()]


## Zur naechsten Tageszeit (Morgen, Tag, Abend, Nacht) springen
func naechste_phase() -> void:
	for e: Array in PHASEN:
		if e[0] > uhrzeit + 0.01:
			uhrzeit = e[0]
			return
	uhrzeit = PHASEN[0][0]


func _unhandled_input(event: InputEvent) -> void:
	if tasten and event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_N:
		naechste_phase()


func _process(delta: float) -> void:
	_t += delta
	var schnell := 30.0 if tasten and Input.is_key_pressed(KEY_T) else 1.0
	uhrzeit = fmod(uhrzeit + delta * tempo * schnell / 60.0, 24.0)
	if int(uhrzeit) != _letzte_stunde:
		_letzte_stunde = int(uhrzeit)
		stunde_gewechselt.emit(_letzte_stunde)
	var z := zustand()
	var dunkel: float = z[1]
	var f: Color = z[0] * wetter_farbe
	_mat.set_shader_parameter("farbe", Vector3(f.r, f.g, f.b))
	_mat.set_shader_parameter("dunkel", dunkel)
	_leucht_mat.set_shader_parameter("dunkel", smoothstep(0.2, 0.7, dunkel))
	_leucht_ebene.visible = dunkel > 0.2
	if _leucht_ebene.visible:
		for e: Array in _leuchten:
			var o: Sprite2D = e[0]
			var kopie: Sprite2D = e[1]
			if not is_instance_valid(o):
				kopie.visible = false
				continue
			kopie.visible = o.is_visible_in_tree()
			kopie.global_transform = o.global_transform
			kopie.modulate.a = _alpha(o)
	var vp := get_viewport()
	var groesse := vp.get_visible_rect().size
	_mat.set_shader_parameter("bildschirm", groesse)
	# Lichter nur nachts und nur die, die gerade zu sehen sind
	var xf := vp.get_canvas_transform()
	var zoom := xf.get_scale().x
	var pos := PackedVector4Array()
	var farben := PackedVector3Array()
	var sicht := Rect2(Vector2.ZERO, groesse).grow(200.0)
	var licht_an := smoothstep(0.15, 0.6, dunkel)
	if licht_an > 0.0:
		var alle := _lichter.duplicate()
		if is_instance_valid(spieler):
			alle.push_front([spieler, FACKEL])
		for e: Array in alle:
			if pos.size() >= MAX_LICHTER:
				break
			var n: Node2D = e[0]
			if not is_instance_valid(n) or not n.is_visible_in_tree():
				continue
			var w: Array = e[1]
			var p: Vector2 = xf * (n.global_position - Vector2(0, w[0]))
			if not sicht.has_point(p):
				continue
			var flackern: float = 1.0 - w[4] * (0.5 + 0.5 * sin(_t * 9.0 + p.x * 0.1) * sin(_t * 5.3 + p.y))
			pos.append(Vector4(p.x, p.y, w[1] * zoom, w[2] * licht_an * flackern))
			var c: Color = w[3]
			farben.append(Vector3(c.r, c.g, c.b))
	while pos.size() < MAX_LICHTER:
		pos.append(Vector4.ZERO)
		farben.append(Vector3.ZERO)
	_mat.set_shader_parameter("anzahl", mini(_anzahl_echt(pos), MAX_LICHTER))
	_mat.set_shader_parameter("lichter", pos)
	_mat.set_shader_parameter("licht_farben", farben)


func _anzahl_echt(pos: PackedVector4Array) -> int:
	var n := 0
	for v in pos:
		if v.z > 0.0:
			n += 1
	return n


## Sichtbarkeit eines Sprites inklusive seiner Eltern (Dach und Wand begehbarer Haeuser blenden aus)
func _alpha(n: CanvasItem) -> float:
	var a := 1.0
	var k: Node = n
	while k and k is CanvasItem:
		a *= (k as CanvasItem).modulate.a * (k as CanvasItem).self_modulate.a
		k = k.get_parent()
	return a
