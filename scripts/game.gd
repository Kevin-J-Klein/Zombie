extends Node2D
## Spielleitung: Runden, Zombie-Spawns, Punkte, Strom, Perks, Power-ups,
## Shop und die Quest (Easter Egg), mit der man das Level durchspielt.
## Haengt an der Wurzel jeder Level-Szene (z. B. scenes/vorstadt.tscn); das Kind «Level» ist die
## im Editor gebaute Karte (siehe level.gd).

const PLAYER_SCENE := preload("res://scenes/player.tscn")
## Zombie-Arten (scenes/zombies/). Beim Spawnen wird in dieser Reihenfolge ausgewuerfelt
## (Anteil je Runde steht in der Szene, Gruppe «Spawn»); der letzte Eintrag nimmt den Rest.
## Neue Art: geerbte Szene von zombie.tscn anlegen und hier eintragen.
const ZOMBIE_ARTEN: Array[PackedScene] = [
	preload("res://scenes/zombies/zombie_panzer.tscn"),
	preload("res://scenes/zombies/zombie_renner.tscn"),
	preload("res://scenes/zombies/zombie.tscn"),
]
const MAX_DECALS := 140

var level: Level
var player: Player
var hud: Hud

var points := G.START_POINTS
var total_points := 0
var kills := 0
var time_played := 0.0

var round_num := 0
var in_round := false
var to_spawn := 0
var spawn_t := 0.0
var intermission_t := 4.0
var powerups_this_round := 0

var power_on := false
var perks: Array[String] = []
var insta_kill_t := 0.0
var double_points_t := 0.0

# Quest
var parts := 0
var radio_fixed := false
var defend_t := 0.0
var extraction_open := false
var gnomes := 0

var seen_kinds := {}                     # Arten, die schon angekuendigt wurden
var used_revive := false   # fuer den Auftrag "ohne Zweite Chance"
var revive_uses := 0       # so oft hat Gospel schon gerettet (Preis verdoppelt sich jedes Mal)
var song_t := 0.0          # Restzeit des Jukebox-Lieds
var song_id := ""          # Perk-ID des Lieds, das gerade laeuft

var menu_open := false
var menu_kind := "shop"    # welches Kaufmenue offen ist: "shop" oder "jukebox"
var shop_block_t := 0.0
var over := false
var won := false


func _ready() -> void:
	randomize()
	Audio.musik("")   # Theme ausblenden (spaeter: Level-Musik)
	level = $Level
	level.build(self)

	# Gewaehlter Charakter (im Haus, Kleiderschrank); jeder ist eine geerbte Szene von player.tscn
	var scene: PackedScene = PLAYER_SCENE
	var chosen: Dictionary = HubData.CHARACTERS.get(Save.character(), {})
	if chosen.get("scene", "") != "" and ResourceLoader.exists(chosen["scene"]):
		scene = load(chosen["scene"])
	player = scene.instantiate()
	player.game = self
	player.position = level.player_start
	level.entities.add_child(player)
	var b := level.bounds()
	player.camera.limit_left = int(b.position.x)
	player.camera.limit_top = int(b.position.y)
	player.camera.limit_right = int(b.end.x)
	player.camera.limit_bottom = int(b.end.y)
	player.camera.reset_smoothing()
	# Startwaffe aus dem Dorf (im Haus gewaehlt) statt der Pistole
	var start_weapon := Save.start_weapon()
	if start_weapon != "pistol":
		player.weapons.clear()
		player.give_weapon(start_weapon)
	Save.begin_run()

	hud = Hud.new()
	hud.name = "HUD"
	add_child(hud)
	hud.setup(self)

	level.refresh_spawns(player.global_position)
	Input.set_default_cursor_shape(Input.CURSOR_CROSS)
	announce("Überlebe die Zombies!", "WASD bewegen  ·  Maus zielen  ·  Linksklick schiessen  ·  E benutzen")


func _process(delta: float) -> void:
	if over:
		return
	time_played += delta
	shop_block_t -= delta
	if song_t > 0.0:
		song_t -= delta
		if song_t <= 0.0:
			song_id = ""
			Audio.musik("")   # zurueck zur Level-Musik (im Moment: keine)
	insta_kill_t = maxf(0.0, insta_kill_t - delta)
	double_points_t = maxf(0.0, double_points_t - delta)

	if in_round:
		spawn_t -= delta
		var alive := zombie_count()
		var defending := defend_t > 0.0
		if (to_spawn > 0 or defending) and alive < G.MAX_ZOMBIES_ALIVE and spawn_t <= 0.0 \
				and not level.active_spawns.is_empty():
			_spawn_zombie()
			if to_spawn > 0:
				to_spawn -= 1
			spawn_t = maxf(0.3, 2.0 - round_num * 0.15) * (0.5 if defending else 1.0)
		# neu zaehlen: der letzte Zombie kann gerade eben erst erschienen sein
		if to_spawn == 0 and zombie_count() == 0 and not defending:
			_end_round()
	else:
		intermission_t -= delta
		if intermission_t <= 0.0:
			_start_round()

	if defend_t > 0.0:
		defend_t -= delta
		if defend_t <= 0.0:
			_open_extraction()
	if extraction_open and level.is_extraction(player.global_position):
		_finish(true)


# ------------------------------------------------------------------ Runden

func zombie_count() -> int:
	return get_tree().get_nodes_in_group("zombies").size()


func _start_round() -> void:
	round_num += 1
	in_round = true
	to_spawn = G.zombies_for_round(round_num)
	spawn_t = 1.0
	powerups_this_round = 0
	hud.show_round(round_num)
	Save.contract_event("round", round_num)
	if not used_revive:
		Save.contract_event("round_no_revive", round_num)


func _end_round() -> void:
	in_round = false
	intermission_t = 6.0
	announce("Runde %d überstanden" % round_num)
	Save.write()   # automatisch speichern (Auftragsfortschritt)


func _spawn_zombie() -> void:
	var z: Zombie = pick_zombie(round_num).instantiate()
	z.setup(self, round_num)
	z.position = level.random_spawn() + Vector2(randf_range(-3, 3), randf_range(-3, 3))
	level.entities.add_child(z)
	if z.ankuendigung != "" and not seen_kinds.has(z.art_name):
		seen_kinds[z.art_name] = true
		announce(z.ankuendigung, z.ankuendigung_text)


## Waehlt die Zombie-Art fuer einen Spawn (siehe ZOMBIE_ARTEN).
func pick_zombie(r: int) -> PackedScene:
	for scene in ZOMBIE_ARTEN.slice(0, ZOMBIE_ARTEN.size() - 1):
		if randf() < zombie_chance(scene, r):
			return scene
	return ZOMBIE_ARTEN[-1]


## Anteil einer Art in Runde r (liest die Spawn-Werte aus der Szene).
static func zombie_chance(scene: PackedScene, r: int) -> float:
	var z: Zombie = scene.instantiate()
	var c := z.chance(r)
	z.free()
	return c


func on_zombie_killed(z: Zombie, melee: bool, award: bool) -> void:
	kills += 1
	Save.contract_event("kill")
	if melee:
		Save.contract_event("melee_kill")
	if z.auftrag_kill != "":
		Save.contract_event(z.auftrag_kill)
	if not award:
		return
	add_points((130 if melee else 60) + z.kill_bonus)
	# Power-ups nur dort fallen lassen, wo der Spieler auch hinkommt
	if powerups_this_round < 4 and randf() < 0.045 and level.reached.has(level.to_cell(z.global_position)):
		powerups_this_round += 1
		var p := Powerup.new()
		p.setup(self, G.POWERUPS.keys().pick_random())
		p.position = z.global_position
		level.entities.add_child(p)


# ------------------------------------------------------------------ Punkte

func add_points(n: int) -> void:
	if double_points_t > 0.0:
		n *= 2
	points += n
	total_points += n
	Save.contract_event("points", total_points)


## Ein Brett wurde an einer Barrikade angebracht (zaehlt fuer Auftraege)
func on_plank_repaired() -> void:
	Save.contract_event("repair")


func try_spend(cost: int) -> bool:
	if points >= cost:
		points -= cost
		return true
	announce("Nicht genug Punkte (%d fehlen)" % (cost - points))
	return false


# ------------------------------------------------------------------ Strom, Perks, Power-ups

func set_power() -> void:
	power_on = true
	announce("Strom eingeschaltet!", "Jukebox und Upgrade-Werkbank sind jetzt aktiv")


func has_perk(id: String) -> bool:
	return perks.has(id)


func give_perk(id: String) -> void:
	if perks.has(id):
		return
	perks.append(id)
	if id == "revive":
		used_revive = true
	match id:
		"health":
			player.set_max_hp(250.0)
			player.hp = player.max_hp
		"stamina":
			player.max_stamina = 200.0
	announce("Perk: %s" % G.PERKS[id]["name"], G.PERKS[id]["desc"])


func remove_perk(id: String) -> void:
	perks.erase(id)


## Preis eines Lieds an der Jukebox. Gospel wird nach jedem Gebrauch doppelt so teuer.
func perk_cost(id: String) -> int:
	var cost: int = G.PERKS[id]["cost"]
	if id == "revive":
		cost *= int(pow(2, revive_uses))
	return cost


func jukebox_items() -> Array[Dictionary]:
	var items: Array[Dictionary] = []
	for id in G.PERKS:
		var p: Dictionary = G.PERKS[id]
		var owned := has_perk(id)
		items.append({"id": id, "label": "%s  –  %s%s" % [p["name"], p["desc"], "  (läuft)" if owned else ""],
			"cost": perk_cost(id), "enabled": power_on and not owned})
	return items


func buy_song(id: String) -> void:
	if not power_on or has_perk(id) or not G.PERKS.has(id):
		return
	if not try_spend(perk_cost(id)):
		return
	give_perk(id)
	_play_song(id)


## Spielt das Lied SONG_SECONDS lang. Fehlt die Datei (audio/music/jukebox/<song>),
## bleibt es still; die Anzeige oben zeigt trotzdem, welches Lied laeuft (Platzhalter).
func _play_song(id: String) -> void:
	song_id = id
	song_t = G.SONG_SECONDS
	Audio.musik("jukebox/" + G.PERKS[id]["song"])


func apply_powerup(kind: String) -> void:
	announce(G.POWERUPS[kind]["name"] + "!")
	match kind:
		"max_ammo":
			player.refill_all()
		"insta_kill":
			insta_kill_t = 30.0
		"double_points":
			double_points_t = 30.0
		"nuke":
			for z in get_tree().get_nodes_in_group("zombies"):
				z.die(false, false)
			add_points(400)
			hud.flash(Color(1, 1, 1, 0.8))


func splash(pos: Vector2, radius: float, amount: float) -> void:
	fx_ring(pos + Player.AIM_HEIGHT, radius, Color("#9dff9a"))
	for area in get_tree().get_nodes_in_group("hurtbox"):
		var target: Node2D = area.get_parent()
		if target.global_position.distance_to(pos) <= radius:
			target.hit(amount, (target.global_position - pos).normalized(), false)


# ------------------------------------------------------------------ Shop

func open_shop() -> void:
	_open_menu("shop", "SHOP")


func open_jukebox() -> void:
	_open_menu("jukebox", "JUKEBOX")


func _open_menu(kind: String, title: String) -> void:
	if shop_block_t > 0.0:
		return
	menu_kind = kind
	menu_open = true
	player.input_enabled = false
	hud.open_shop(title)


## Eintraege des offenen Kaufmenues (Shop oder Jukebox)
func menu_items() -> Array[Dictionary]:
	return jukebox_items() if menu_kind == "jukebox" else shop_items()


func buy_menu_item(id: String) -> void:
	if menu_kind == "jukebox":
		buy_song(id)
	else:
		buy_shop_item(id)


func close_shop() -> void:
	menu_open = false
	shop_block_t = 0.25
	player.input_enabled = true
	hud.close_shop()


func shop_items() -> Array[Dictionary]:
	var items: Array[Dictionary] = []
	var w := player.weapon()
	items.append({"id": "ammo", "label": "Munition auffüllen (%s)" % G.weapon_name(w["id"], w["level"]),
		"cost": 250 * (w["level"] + 1), "enabled": not player.ammo_full(w["id"])})
	items.append({"id": "armor", "label": "Panzerung (fängt Schaden ab)", "cost": G.COST_ARMOR,
		"enabled": player.armor < 100.0})
	for id in G.SHOP_WEAPONS:
		var owned := player.has_weapon(id)
		items.append({"id": id, "label": G.WEAPONS[id]["name"] + ("  (im Besitz)" if owned else ""),
			"cost": G.WEAPONS[id]["cost"], "enabled": not owned})
	return items


func buy_shop_item(id: String) -> void:
	for it in shop_items():
		if it["id"] != id or not it["enabled"]:
			continue
		if not try_spend(it["cost"]):
			return
		match id:
			"ammo":
				player.refill(player.weapon()["id"])
			"armor":
				player.armor = 100.0
			_:
				player.give_weapon(id)


# ------------------------------------------------------------------ Quest / Easter Eggs

func objective_text() -> String:
	if won:
		return ""
	if not power_on:
		return "Finde den Stromschalter und schalte den Strom ein"
	if parts < 3:
		return "Finde 3 Funkteile (%d/3)" % parts
	if not radio_fixed:
		return "Repariere das Funkgerät im Markt"
	if defend_t > 0.0:
		return "Halte durch! Helikopter in %d:%02d" % [int(defend_t) / 60, int(defend_t) % 60]
	return "Lauf zum Landeplatz im Garten!"


func collect_part() -> void:
	parts += 1
	announce("Funkteil gefunden (%d/3)" % parts)


func fix_radio() -> void:
	radio_fixed = true
	defend_t = G.DEFEND_SECONDS
	announce("Funkspruch abgesetzt!", "Der Lärm lockt Zombies an – halte durch, bis der Helikopter kommt")


func _open_extraction() -> void:
	defend_t = 0.0
	extraction_open = true
	for d: Door in level.doors.values().duplicate():
		if d.opens_on_escape:
			d.open()
	announce("Der Helikopter ist da!", "Lauf zum Landeplatz im Garten")


func gnome_shot(pos: Vector2) -> void:
	gnomes += 1
	Save.contract_event("gnomes", gnomes)
	fx_ring(pos, 10.0, Color("#ffd84a"))
	if gnomes < 3:
		announce("Glückspilz erwischt (%d/3)" % gnomes)
		return
	add_points(1000)
	var missing: Array[String] = []
	for id in G.PERKS:
		if not perks.has(id):
			missing.append(id)
	if missing.is_empty():
		announce("Alle Glückspilze erwischt!", "+1000 Punkte")
	else:
		var gift: String = missing.pick_random()
		give_perk(gift)
		announce("Alle Glückspilze erwischt!", "+1000 Punkte und Gratis-Perk: %s" % G.PERKS[gift]["name"])


# ------------------------------------------------------------------ Spieler-Ereignisse

func on_player_hurt() -> void:
	hud.flash(Color(0.8, 0.0, 0.0, 0.35))
	if menu_open:
		close_shop()


func on_player_down() -> void:
	if has_perk("revive"):
		remove_perk("revive")
		revive_uses += 1
		player.hp = player.max_hp * 0.6
		player.invuln = 3.0
		for z in get_tree().get_nodes_in_group("zombies"):
			if z.global_position.distance_to(player.global_position) < 60.0:
				z.die(false, false)
		fx_ring(player.global_position, 60.0, Color("#4aa8e0"))
		announce("Gospel verbraucht!", "Wieder kaufbar für %d Punkte" % perk_cost("revive"))
		return
	_finish(false)


func _finish(victory: bool) -> void:
	if over:
		return
	over = true
	won = victory
	player.dead = not victory
	player.input_enabled = false
	G.last_result = {"won": victory, "round": round_num, "kills": kills, "points": total_points, "time": time_played}
	# Schrott, Rekorde und Auftraege fuer das Dorf
	if victory:
		Save.contract_event("escape")
	G.last_result.merge(Save.finish_run(G.last_result, gnomes >= 3))
	if not victory:
		player.play_death()
	hud.show_end(victory)


func announce(text: String, sub := "") -> void:
	if hud != null:
		hud.announce(text, sub)


# ------------------------------------------------------------------ Effekte

func fx_tracer(from: Vector2, to: Vector2, color: Color) -> void:
	var l := Line2D.new()
	l.points = PackedVector2Array([from, to])
	l.width = 1.0
	l.default_color = color
	level.fx.add_child(l)
	var tw := l.create_tween()
	tw.tween_property(l, "modulate:a", 0.0, 0.08)
	tw.tween_callback(l.queue_free)


func fx_slash(pos: Vector2, dir: Vector2) -> void:
	var l := Line2D.new()
	var pts := PackedVector2Array()
	for i in 7:
		pts.append(pos + dir.rotated(deg_to_rad(-60.0 + i * 20.0)) * 16.0)
	l.points = pts
	l.width = 2.0
	l.default_color = Color(1, 1, 1, 0.9)
	level.fx.add_child(l)
	var tw := l.create_tween()
	tw.tween_property(l, "modulate:a", 0.0, 0.15)
	tw.tween_callback(l.queue_free)


func fx_ring(pos: Vector2, radius: float, color: Color) -> void:
	var l := Line2D.new()
	var pts := PackedVector2Array()
	for i in 25:
		pts.append(Vector2.RIGHT.rotated(TAU * i / 24.0) * radius)
	l.points = pts
	l.position = pos
	l.width = 2.0
	l.default_color = color
	l.scale = Vector2(0.2, 0.2)
	level.fx.add_child(l)
	var tw := l.create_tween()
	tw.tween_property(l, "scale", Vector2.ONE, 0.18)
	tw.parallel().tween_property(l, "modulate:a", 0.0, 0.25)
	tw.tween_callback(l.queue_free)


func fx_blood(pos: Vector2, dir: Vector2) -> void:
	var p := CPUParticles2D.new()
	p.position = pos
	p.one_shot = true
	p.explosiveness = 1.0
	p.amount = 7
	p.lifetime = 0.3
	p.direction = dir
	p.spread = 35.0
	p.gravity = Vector2(0, 160)
	p.initial_velocity_min = 30.0
	p.initial_velocity_max = 90.0
	p.scale_amount_min = 1.0
	p.scale_amount_max = 2.0
	p.color = Color("#7a2a3a")
	level.fx.add_child(p)
	p.emitting = true
	get_tree().create_timer(0.6, false).timeout.connect(p.queue_free)
	# Treffer-Spritzer aus dem Pack
	var shot := SheetAnims.one_shot(level.fx, "fx", "shot_%d" % (randi() % 2 + 1), pos)
	shot.flip_h = dir.x < 0.0

	var s := Sprite2D.new()
	s.texture = Pack.file("Enemies/Blood/Blood_%d.png" % randi_range(1, 3))
	s.position = pos + Vector2(0, 8) + dir * randf_range(2.0, 10.0)
	s.rotation = randf() * TAU
	s.modulate.a = 0.85
	level.decals.add_child(s)
	if level.decals.get_child_count() > MAX_DECALS:
		for c in level.decals.get_children():
			if c is Sprite2D and not c.is_queued_for_deletion():
				c.queue_free()
				break
