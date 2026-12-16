shader_type canvas_item;
// Dunkle Raender, damit die Mitte (Titel, Spielstaende) hervorsticht.
uniform float staerke = 0.75;
uniform float innen = 0.35;

void fragment() {
	vec2 d = (UV - 0.5) * vec2(1.0, 1.25);
	COLOR = vec4(0.03, 0.03, 0.06, smoothstep(innen, 0.85, length(d)) * staerke);
}
