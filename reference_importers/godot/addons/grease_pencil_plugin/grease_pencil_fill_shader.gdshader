shader_type spatial;
render_mode cull_disabled;
#include "color_utils.gdshaderinc"

varying vec4 vertex_color;
uniform vec4 base_color: source_color;
uniform sampler2D fill_texture: source_color, hint_default_white;
group_uniforms UV;
uniform vec2 uv_offset = vec2(0);
uniform vec2 uv_scale = vec2(1);
uniform float uv_rotation: hint_range(-180.0, 180.0);
group_uniforms;
group_uniforms Randomize;
uniform sampler2D randomize_noise;
uniform float randomize_noise_scale = 1.0;
uniform float randomize_frame_rate: hint_range(0., 64) = 0;
uniform float randomize_boil_strength;
uniform float randomize_rotation: hint_range(0.0, 1.0);
uniform float randomize_uv_scale: hint_range(0.0, 1.0);
uniform float randomize_uv_offset: hint_range(0.0, 1.0);
uniform float randomize_hue: hint_range(0.0, 1.0);
uniform float randomize_saturation: hint_range(0.0, 1.0);
uniform float randomize_value: hint_range(0.0, 1.0);
group_uniforms;

vec3 randomize_color(vec3 color, vec3 noise_values) {
	vec3 hsv = get_hsv(color);
	noise_values = 2.*(noise_values - 0.5);
	hsv += vec3(randomize_hue, randomize_saturation, randomize_value) * noise_values;
	return get_rgb(hsv);
}

vec2 transform_uv(vec2 uv, vec2 scale, vec2 offset, float rotation) {
	vec2 result = uv - 0.5;
	float frame_rate = randomize_frame_rate > 0. ? floor(TIME * randomize_frame_rate) / randomize_frame_rate: 0.5;		
	vec2 noise_uv = fract(uv + frame_rate*13.7434);
	vec3 noise = texture(randomize_noise, noise_uv).rgb;
	rotation = uv_rotation / 180. * PI + rotation;
	rotation = rotation + (noise.r - 0.5) *2.*PI*randomize_rotation;
	float cos_rot = cos(rotation);
	float sin_rot = sin(rotation);
	result = vec2(result.x * cos_rot - result.y * sin_rot, result.x * sin_rot + result.y * cos_rot);
	result += 0.5;	
	result *= scale + (noise.rb - 0.5)*2.*randomize_uv_scale;
	result += offset + (noise.gb - 0.5)*2.*randomize_uv_offset;	
	return result;
}



void vertex() {
	// Called for every vertex the material is visible on.
	vertex_color = COLOR * base_color;	
	UV = UV;
	float frame_rate = randomize_frame_rate > 0. ? floor(TIME * randomize_frame_rate) / randomize_frame_rate: 0.5;	
	vec2 noise_uv = fract(vec2(randomize_noise_scale * UV.x, frame_rate));
	vec3 noise_value = texture(randomize_noise, noise_uv).rgb;
	VERTEX += randomize_boil_strength * ((noise_value.rgb - 0.5) * 2.);
}

void fragment() {
	vec2 uv = UV;
	uv = transform_uv(uv, uv_scale, uv_offset, 0);
	vec4 color_sample = texture(fill_texture, uv);
	EMISSION.rgb = vertex_color.rgb * color_sample.rgb;
	EMISSION = randomize_color(EMISSION, texture(randomize_noise, randomize_noise_scale*uv).rgb);
	ALPHA = vertex_color.a * color_sample.a;
	ALBEDO = vec3(0);
}
