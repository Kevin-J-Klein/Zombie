class_name SlotCard
extends PanelContainer
## Karte eines Speicherplatzes im Startmenue (scenes/slot_card.tscn). Aussehen im Editor
## anpassen; main_menu.gd fuellt beim Start Name und Werte ein und blendet «Leer» oder die
## Werte ein. Was im Editor als Text steht, ist nur Platzhalter.

signal play_pressed(slot: int)
signal delete_pressed(slot: int)

var slot := 1
var exists := false

const TINTE_HELL := Color("#6a5440")   # Beschriftung auf dem Zettel (Werte in UiStil.UI_INK)

@onready var title_label: Label = %Platz
@onready var last_label: Label = %Zuletzt
@onready var name_edit: LineEdit = %Name
@onready var stats: VBoxContainer = %Werte
@onready var empty_label: Label = %Leer
@onready var play_button: Button = %Spielen
@onready var delete_button: Button = %Loeschen


func _ready() -> void:
	name_edit.text_submitted.connect(func(_t: String) -> void: play_pressed.emit(slot))
	name_edit.focus_exited.connect(func() -> void:
		if exists:
			Save.rename_slot(slot, name_edit.text))
	play_button.pressed.connect(func() -> void: play_pressed.emit(slot))
	delete_button.pressed.connect(func() -> void: delete_pressed.emit(slot))
	_tagebuch_zettel()


## Werte und «Leer» kommen auf einen angepinnten, linierten Zettel (Tagebuch des Ueberlebenden)
func _tagebuch_zettel() -> void:
	var spalte := stats.get_parent()
	var zettel := PanelContainer.new()
	var stil := UiStil.tex_style("zettel", 12.0)
	stil.content_margin_left = 16.0
	stil.content_margin_right = 16.0
	stil.content_margin_top = 14.0
	stil.content_margin_bottom = 12.0
	zettel.add_theme_stylebox_override("panel", stil)
	zettel.size_flags_vertical = Control.SIZE_EXPAND_FILL
	spalte.add_child(zettel)
	spalte.move_child(zettel, stats.get_index())
	var innen := VBoxContainer.new()
	innen.add_theme_constant_override("separation", 2)
	zettel.add_child(innen)
	for k: Control in [stats, empty_label]:
		k.reparent(innen, false)
	for zeile in stats.get_children():
		(zeile.get_node("Name") as Label).add_theme_color_override("font_color", TINTE_HELL)
		(zeile.get_node("Wert") as Label).add_theme_color_override("font_color", UiStil.UI_INK)
	empty_label.add_theme_color_override("font_color", TINTE_HELL)
	empty_label.size_flags_vertical = Control.SIZE_EXPAND_FILL
	empty_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	var nadel: Texture2D = Pack.tex("ui/nadel")
	zettel.draw.connect(func() -> void:
		zettel.draw_texture(nadel, Vector2(roundf(zettel.size.x * 0.5 - nadel.get_width() * 0.5), -12.0)))


## Zeigt Platz n mit den Daten aus Save.slot_info(n).
func show_slot(n: int, info: Dictionary, last_played: bool, delete_armed: bool) -> void:
	slot = n
	exists = info["exists"]
	title_label.text = "PLATZ %d" % n
	last_label.visible = exists and last_played
	name_edit.text = info["name"]
	stats.visible = exists
	empty_label.visible = not exists
	empty_label.text = "Neues Tagebuch\nbeginnen"
	if exists:
		_set_stat("Schrott", HubData.num(info["scrap"]))
		_set_stat("BesteRunde", str(info["best_round"]) if info["best_round"] > 0 else "–")
		_set_stat("Partien", str(info["games"]))
		_set_stat("Datum", _date_text(info["played_at"]))
	play_button.text = "Spielen" if exists else "Neues Spiel"
	delete_button.visible = exists
	delete_button.text = "Wirklich löschen?" if delete_armed else "Löschen"


func _set_stat(row: String, value: String) -> void:
	(stats.get_node(row + "/Wert") as Label).text = value


## "2026-11-11 16:40:12" -> "11.11.2026 16:40"
static func _date_text(stamp: String) -> String:
	if stamp.length() < 16:
		return "–"
	return "%s.%s.%s %s" % [stamp.substr(8, 2), stamp.substr(5, 2), stamp.substr(0, 4), stamp.substr(11, 5)]
