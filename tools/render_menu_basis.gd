extends SceneTree
## Aufruf: godot --path . --script tools/render_menu_basis.gd  (schreibt art/ui/menu_basis.png)
## Rendert die Iso-Basis 1:1 (ein Kunstpixel = ein Bildpixel) als Menue-Hintergrund.
var n := 0
var welt: Node
var vp: SubViewport
func _process(_d: float) -> bool:
	n += 1
	if n == 2:
		vp = SubViewport.new()
		vp.size = Vector2i(1600, 900)
		vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		vp.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST
		get_root().add_child(vp)
		welt = load("res://scenes/test/iso_test.tscn").instantiate()
		vp.add_child(welt)
	if n == 6:
		for c in welt.get_children():
			if c is CanvasLayer:
				c.visible = false
		var boden: TileMapLayer = welt.get_node("Boden")
		var sp: Node2D = welt.get_node("Welt/Spieler")
		sp.global_position = boden.to_global(boden.map_to_local(Vector2i(18, 27)))
		sp.get_node("Kamera").zoom = Vector2.ONE
		sp.set_physics_process(false)
		sp.set_process(false)
		for k in sp.get_children():
			if k is CanvasItem:
				k.visible = false
		welt.set_process(false)
		welt.set_physics_process(false)
		var z := welt.get_node_or_null("Welt/Zombie")
		if z:
			z.visible = false
			z.process_mode = Node.PROCESS_MODE_DISABLED
	if n == 40:
		vp.get_texture().get_image().save_png("res://art/ui/menu_basis.png")
		return true
	return false
