shader_type canvas_item;
// Nur die warmen, hellen Pixel einer Lichtquelle (Fenster, Glut, Laternenglas) - liegt nachts
// ueber der Dunkelheit, damit genau diese Stellen leuchten. Alles andere bleibt durchsichtig.
uniform float dunkel = 0.0;

void fragment() {
	vec4 c = texture(TEXTURE, UV);
	float warm = smoothstep(0.86, 0.94, c.r) * smoothstep(0.50, 0.66, c.g) * smoothstep(0.38, 0.48, c.r - c.b);
	COLOR = vec4(c.rgb * 1.08, c.a * warm * dunkel);
}
