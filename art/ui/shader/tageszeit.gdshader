shader_type canvas_item;
// Tag und Nacht ueber dem ganzen Bild (liegt als ColorRect ueber der Welt, unter der Oberflaeche).
// farbe faerbt alles ein (Tag = weiss, Nacht = dunkelblau). Lichtquellen geben ellipsenfoermige
// Lichtkegel auf dem Boden (Iso: halb so hoch wie breit), in wenigen Stufen wie in Pixel-Art.
// Fenster und Glut der Lichtquellen leuchten ueber eine eigene Ebene (leuchten.gdshader).

uniform sampler2D bild : hint_screen_texture, filter_nearest;
uniform vec3 farbe = vec3(1.0);
uniform float dunkel = 0.0;          // 0 = Tag, 1 = tiefe Nacht
uniform vec2 bildschirm = vec2(1280.0, 720.0);
uniform int anzahl = 0;
uniform vec4 lichter[48];            // xy = Bildschirmposition, z = Radius, w = Staerke
uniform vec3 licht_farben[48];
uniform float stufen = 5.0;

void fragment() {
	vec4 c = texture(bild, SCREEN_UV);
	vec2 p = SCREEN_UV * bildschirm;
	vec3 licht = vec3(0.0);
	float menge = 0.0;
	for (int i = 0; i < anzahl; i++) {
		vec4 l = lichter[i];
		float a = 1.0 - clamp(length((p - l.xy) * vec2(1.0, 1.8)) / l.z, 0.0, 1.0);
		a = floor(a * a * l.w * stufen + 0.5) / stufen;
		if (a > menge) {
			menge = a;
			licht = licht_farben[i];
		}
	}
	vec3 umgebung = c.rgb * farbe;
	vec3 beleuchtet = c.rgb * licht * 1.15;
	vec3 aus = mix(umgebung, max(umgebung, beleuchtet), menge);
	COLOR = vec4(aus, 1.0);
}
