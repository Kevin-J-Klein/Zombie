shader_type canvas_item;
// Grosse, weiche Zonen auf dem Boden: Gras mal satter und dunkler, mal trocken und gelblich,
// Erde mal feuchter. Haengt an der Weltposition statt an der Kachel - daher keine Naehte.
// Die Uebergaenge sind gerastert (4x4-Bayer auf Kunstpixeln), damit es nach Pixel-Art aussieht.

uniform float groesse = 380.0;       // Weltpixel pro Zone (ungefaehr)
uniform float staerke = 0.9;
uniform float nass = 0.0;            // Regen: 0 = trocken, 1 = durchnaesst (setzt scripts/wetter.gd)

varying vec2 welt;

void vertex() {
	welt = (MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy;
}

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

float bayer(vec2 p) {
	ivec2 q = ivec2(mod(p, 4.0));
	int i = q.x + q.y * 4;
	int m[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
	return (float(m[i]) + 0.5) / 16.0;
}

// Menge (0-1) in Stufen von 1/3, dazwischen gerastert
float stufig(float a, vec2 p) {
	float s = a * 3.0;
	return (floor(s) + step(bayer(p), fract(s))) / 3.0;
}

void fragment() {
	vec4 c = texture(TEXTURE, UV);
	vec2 p = welt * vec2(1.0, 2.0);                     // Iso: Zonen auf dem Boden, nicht auf dem Bild
	float n = rauschen(p / groesse) * 0.65 + rauschen(p / groesse * 2.6 + 13.0) * 0.35;
	vec2 px = floor(welt);
	// Gras ist im rustikalen Stil oliv (gruen ~ rot), Erde braun (gruen deutlich unter rot)
	float verh = c.g / max(c.r, 0.01);
	float gruen = smoothstep(0.82, 0.9, verh) * step(c.b, c.g * 0.8);
	float braun = (1.0 - smoothstep(0.7, 0.8, verh)) * step(c.b, c.r * 0.8);
	float satt = stufig(clamp((0.46 - n) * 3.2, 0.0, 1.0), px) * staerke;
	float trocken = stufig(clamp((n - 0.56) * 3.2, 0.0, 1.0), px) * staerke;
	vec3 farbe = c.rgb;
	farbe = mix(farbe, c.rgb * vec3(0.78, 0.96, 0.82), gruen * satt);
	farbe = mix(farbe, c.rgb * vec3(1.16, 1.08, 0.80), gruen * trocken);
	farbe = mix(farbe, c.rgb * vec3(0.86, 0.84, 0.86), braun * satt);   // feuchte Erde
	// nasser Boden: dunkler und etwas kuehler; in den satten Mulden glaenzen Pfuetzen-Pixel
	farbe = mix(farbe, farbe * vec3(0.72, 0.76, 0.84), nass);
	float glanz = step(0.985, zufall(floor(welt / 2.0))) * step(0.5, satt) * nass;
	farbe = mix(farbe, vec3(0.62, 0.68, 0.78), glanz * 0.6);
	COLOR = vec4(farbe, c.a);
}
