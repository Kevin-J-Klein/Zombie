shader_type canvas_item;
// Abenddaemmerung fuer den Menue-Hintergrund: alles wird dunkler und blauer, nur warmes Licht
// (Fenster, Feuer, Laternen) bleibt hell und flackert leicht. Dazu ziehen Nebelschwaden.

uniform vec3 daemmerung = vec3(0.40, 0.42, 0.66);
uniform vec3 nebel_farbe = vec3(0.50, 0.54, 0.70);
uniform float nebel_staerke = 0.30;

float zufall(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float rauschen(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(zufall(i), zufall(i + vec2(1.0, 0.0)), f.x),
		mix(zufall(i + vec2(0.0, 1.0)), zufall(i + vec2(1.0, 1.0)), f.x), f.y);
}

void fragment() {
	vec4 c = texture(TEXTURE, UV);
	// warmes Licht: hell, rot deutlich ueber blau, genug gruen (gelb/orange, nicht braun)
	float warm = smoothstep(0.78, 0.92, c.r) * smoothstep(0.55, 0.72, c.g) * step(c.b + 0.25, c.r);
	float flackern = 0.88 + 0.12 * rauschen(vec2(TIME * 7.0, UV.x * 40.0));
	vec3 farbe = mix(c.rgb * daemmerung, c.rgb * 1.1 * flackern, warm);
	vec2 n = UV * vec2(5.0, 3.0) + vec2(TIME * 0.025, TIME * 0.008);
	float nebel = rauschen(n) * 0.6 + rauschen(n * 2.3 + 7.0) * 0.4;
	farbe = mix(farbe, nebel_farbe, smoothstep(0.5, 0.92, nebel) * nebel_staerke);
	COLOR = vec4(farbe, c.a);
}
